"""NEON SENTINEL endpoint Agent."""
import logging
import queue
import signal
import threading
from queue import Empty
from agent.channels.clipboard import monitor_clipboard
from agent.channels.usb import monitor_usb
from agent.client import AgentClient
from agent.config import AgentConfig
from agent.detection import analyze_event
from agent.enforcement import apply_decision
from agent.policy import PolicyCache
from agent.polling import PolicyPoller

def configure_logging():
    logging.basicConfig(level=logging.INFO,format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",datefmt="%Y-%m-%d %H:%M:%S")

def _worker(source,events,stop):
    try:
        for event in source:
            if stop.is_set(): break
            try: events.put(event,timeout=1)
            except queue.Full: logging.error("Agent event queue full; event dropped id=%s",event.event_id)
    except Exception: logging.exception("Channel worker stopped")

def process_event(event,cache,client,config):
    logger=logging.getLogger(__name__)
    findings=analyze_event(event)
    decision=cache.evaluate(event,findings)
    status=apply_decision(event,decision,config.enforce_clipboard_block)
    logger.info("Event id=%s channel=%s types=%s decision=%s mode=%s enforcement=%s",
        event.event_id,event.channel,findings["sensitive_types"],decision["decision"],decision["mode"],status)
    if client:
        metadata=dict(event.metadata)
        metadata.update({"sensitive_types":findings["sensitive_types"],
            "matched_pattern_ids":findings["matched_pattern_ids"],
            "detection_count":findings["detection_count"]})
        report={"event_id":event.event_id,"channel":event.channel,"event_type":event.event_type,
            "event_timestamp":event.timestamp,"findings_metadata":metadata,
            "decision":decision["decision"],"policy_id":cache.bundle["policy_id"] if cache.bundle else None,
            "enforcement_status":status}
        try: client.report_event(report)
        except Exception: logger.warning("Metadata report failed; raw content was not transmitted",exc_info=True)

def main():
    configure_logging()
    config=AgentConfig().validate()
    logger=logging.getLogger(__name__)
    logger.info("NEON SENTINEL Agent starting")
    stop=threading.Event(); events=queue.Queue(maxsize=1000)
    cache=PolicyCache(config.state_dir/"policy.json")
    client=AgentClient(config.server_url,config.api_token) if config.server_url else None
    poller=PolicyPoller(client,cache,config.device_id,config.policy_id,config.poll_interval,stop)
    poller.start()
    workers=[]
    if config.enable_clipboard:
        workers.append(threading.Thread(target=_worker,args=(monitor_clipboard(stop,config.clipboard_interval),events,stop),daemon=True))
    if config.enable_usb:
        workers.append(threading.Thread(target=_worker,args=(monitor_usb(stop,config.usb_interval,config.max_file_bytes),events,stop),daemon=True))
    for worker in workers: worker.start()
    def shutdown(*_): logger.info("Shutdown requested"); stop.set()
    signal.signal(signal.SIGINT,shutdown)
    if hasattr(signal,"SIGTERM"): signal.signal(signal.SIGTERM,shutdown)
    try:
        while not stop.is_set():
            try: event=events.get(timeout=.5)
            except Empty: continue
            try: process_event(event,cache,client,config)
            except Exception: logger.exception("Event processing failed id=%s",event.event_id)
            finally: events.task_done()
    finally:
        stop.set()
        for worker in workers: worker.join(timeout=2)
        poller.join(timeout=2)
        logger.info("NEON SENTINEL Agent stopped")

if __name__=="__main__": main()
