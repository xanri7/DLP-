"""Agent-local event contract; the endpoint does not need the Server/common package."""
from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class EventReport:
    event_id: str
    channel: str
    event_type: str
    timestamp: str
    content_type: str
    content_length: int

    def to_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class ChannelEvent:
    event_id: str
    channel: str
    event_type: str
    timestamp: str
    content_type: str
    content_length: int
    content: str = field(repr=False)
    metadata: dict = field(default_factory=dict, repr=False)

    def to_report(self):
        return EventReport(self.event_id, self.channel, self.event_type, self.timestamp,
                           self.content_type, self.content_length)
