import logging
import threading
logger = logging.getLogger(__name__)

class PolicyPoller(threading.Thread):
    def __init__(self, client, cache, device_id, policy_id, interval, stop_event):
        super().__init__(daemon=True, name="policy-poller")
        self.client,self.cache,self.device_id,self.policy_id=client,cache,device_id,policy_id
        self.interval,self.stop_event=interval,stop_event

    def run(self):
        if not (self.client and self.device_id and self.policy_id):
            logger.info("Remote policy polling disabled; local cache remains active")
            return
        while not self.stop_event.is_set():
            try:
                bundle=self.client.fetch_policy(self.device_id,self.policy_id)
                self.cache.update(bundle)
                logger.info("Policy cache updated to version %s",bundle["version"])
            except Exception:
                logger.warning("Policy refresh failed; retaining last valid policy",exc_info=True)
            self.stop_event.wait(self.interval)
