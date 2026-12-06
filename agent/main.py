"""NEON SENTINEL Windows endpoint Agent."""
import logging
import queue
import signal
import threading
from queue import Empty
if __package__:
    from .channels.clipboard import monitor_clipboard
    from .channels.usb import monitor_usb
    from .client import AgentClient
    from .config import load_agent_config
    from .detection import analyze_event
    from .event_queue import PendingEventQueue
    from .enforcement import apply_decision
    from .policy import PolicyCache
    from .polling import PolicyPoller
else:
    from channels.clipboard import monitor_clipboard
    from channels.usb import monitor_usb
    from client import AgentClient
    from config import load_agent_config
    from detection import analyze_event
    from event_queue import PendingEventQueue
    from enforcement import apply_decision
    from policy import PolicyCache
    from polling import PolicyPoller

logger=logging.getLogger(__name__)
_SERVER_METADATA={"file_extension","file_size","source_type","destination_type","sensitive_types",
    "detection_count","matched_pattern_ids","clipboard_char_count","application","process_name",
    "mime_type","file_count","classification","source_pattern_id"}

def configure_logging():
    logging.basicConfig(level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S")

def _worker(source,events,stop,name):
    try:
        for event in source:
            if stop.is_set(): break
            try: events.put(event,timeout=1)
            except queue.Full: logger.error("Event queue full; event dropped id=%s channel=%s",event.event_id,name)
    except Exception:
        logger.exception("%s monitor stopped unexpectedly",name)

def build_event_report(event,findings,decision):
    """Create the strict metadata-only request accepted by the Server gateway."""
    metadata={key:value for key,value in event.metadata.items() if key in _SERVER_METADATA}
    metadata.update({"sensitive_types":findings["sensitive_types"],
        "matched_pattern_ids":findings["matched_pattern_ids"],
        "detection_count":findings["detection_count"]})
    if findings.get("source_pattern_id"):
        metadata["source_pattern_id"]=findings["source_pattern_id"]
    return {"event_id":event.event_id,"channel":event.channel,"event_type":event.event_type,
        "timestamp":event.timestamp,"content_type":event.content_type,
        "content_length":event.content_length,"findings_metadata":metadata,
        "decision":decision.get("decision"),"policy_id":decision.get("policy_id"),
        "policy_version":decision.get("policy_version"),
        "matched_rule_id":decision.get("matched_rule_id"),
        "enforcement_required":bool(decision.get("enforcement_required"))}

def process_event(event,cache,client,config,pending_queue=None):
    findings=analyze_event(event,cache.bundle)
    # The Agent always decides locally from the last validated Server policy bundle.
    # Server responses are telemetry acknowledgements only and never override enforcement.
    decision=cache.evaluate(event,findings)
    enforcement=apply_decision(event,decision,
        enforce_clipboard_block=config.enforce_clipboard_block,
        enforce_usb_removal=config.enforce_usb_removal)
    report=build_event_report(event,findings,decision)
    if pending_queue is not None:
        # Persist first, then attempt delivery; this survives a crash during network reporting.
        pending_queue.add(report,enforcement)
        if client:
            pending_queue.flush(client)
    elif client:
        try:
            client.report_event(report)
            client.report_enforcement(event.event_id,enforcement)
        except Exception:
            logger.warning("Could not report event; local decision and enforcement remain active",exc_info=True)
    logger.info("Event id=%s channel=%s types=%s decision=%s enforcement_required=%s enforcement=%s",
        event.event_id,event.channel,findings["sensitive_types"],decision.get("decision"),
        decision.get("enforcement_required",False),enforcement)
    return {"findings":findings,"decision":decision,"enforcement_status":enforcement}

def main():
    configure_logging()
    config=load_agent_config()
    logger.info("NEON SENTINEL Agent starting")
    stop=threading.Event()
    events=queue.Queue(maxsize=1000)
    cache=PolicyCache(config.state_dir/"policy.json")
    pending_queue=PendingEventQueue(config.state_dir/"pending_events.json")
    client=AgentClient(config.server_url,config.api_token) if config.server_url else None
    poller=PolicyPoller(client,cache,config.poll_interval,stop,pending_queue)
    if client:
        poller.refresh_once()
        poller.start()
    workers=[]
    if config.enable_clipboard:
        workers.append(threading.Thread(target=_worker,
            args=(monitor_clipboard(stop,config.clipboard_interval),events,stop,"clipboard"),daemon=True))
    if config.enable_usb:
        workers.append(threading.Thread(target=_worker,
            args=(monitor_usb(stop,config.usb_interval,config.max_file_bytes),events,stop,"usb"),daemon=True))
    for worker in workers: worker.start()
    def shutdown(*_):
        logger.info("Shutdown requested")
        stop.set()
    signal.signal(signal.SIGINT,shutdown)
    if hasattr(signal,"SIGTERM"): signal.signal(signal.SIGTERM,shutdown)
    try:
        while not stop.is_set():
            try: event=events.get(timeout=0.5)
            except Empty: continue
            try: process_event(event,cache,client,config,pending_queue)
            except Exception: logger.exception("Event processing failed id=%s",event.event_id)
            finally: events.task_done()
    finally:
        stop.set()
        for worker in workers: worker.join(timeout=3)
        if client: poller.join(timeout=3)
        logger.info("NEON SENTINEL Agent stopped")

if __name__=="__main__":
    main()
