"""Refresh the Agent's local policy cache from the Server gateway."""
import logging
import threading
logger=logging.getLogger(__name__)

class PolicyPoller(threading.Thread):
    def __init__(self,client,cache,interval,stop_event,event_queue=None):
        super().__init__(name="policy-poller",daemon=True)
        self.client,self.cache,self.interval,self.stop_event=client,cache,interval,stop_event
        self.event_queue=event_queue

    def refresh_once(self):
        if not self.client: return False
        try:
            self.client.heartbeat()
            document=self.client.fetch_policy(self.cache.version)
            if document is not None:
                self.cache.update(document)
                logger.info("Server policy cache refreshed: version=%s policies=%d",
                            document["version"],len(document["policies"]))
            if self.event_queue:
                self.event_queue.flush(self.client)
            return True
        except Exception:
            logger.warning("Server policy refresh failed; retaining last valid cache",exc_info=True)
            return False

    def run(self):
        while not self.stop_event.wait(self.interval):
            self.refresh_once()
