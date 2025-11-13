"""
Message definitions for the routing protocol.
"""
from dataclasses import dataclass
from typing import List, Tuple


@dataclass
class RouteAnnouncementMessage:
    """
    Route announcement message.
    Format: #IP-METRIC#IP-METRIC...
    """
    routes: List[Tuple[str, int]]  # List of (destination_ip, metric)

    def __str__(self):
        return f"RouteAnnouncement({len(self.routes)} routes)"


@dataclass
class RouterAnnouncementMessage:
    """
    Router announcement message (when entering the network).
    Format: *IP
    """
    router_ip: str

    def __str__(self):
        return f"RouterAnnouncement(ip={self.router_ip})"


@dataclass
class TextMessage:
    """
    Text message between routers.
    Format: !SOURCE;DESTINATION;TEXT
    """
    source: str
    destination: str
    text: str

    def __str__(self):
        text_preview = self.text[:20] + '...' if len(self.text) > 20 else self.text
        return f"TextMessage(from={self.source}, to={self.destination}, text='{text_preview}')"
