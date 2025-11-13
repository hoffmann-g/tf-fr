"""
Protocol message builder.
Builds messages according to the protocol specification.
"""
from typing import List, Tuple
from src.models.routing_table import RoutingTable


def build_route_announcement(routing_table: RoutingTable) -> str:
    """
    Build a route announcement message from a routing table.
    Format: #IP-METRIC#IP-METRIC...

    Args:
        routing_table: Routing table to announce

    Returns:
        Formatted route announcement message

    Example:
        #192.168.1.2-1#192.168.1.3-1
    """
    routes = routing_table.get_routes_for_announcement()

    if not routes:
        # Empty announcement (no routes to share)
        return "#"

    # Build message: #IP-METRIC#IP-METRIC...
    parts = [f"#{ip}-{metric}" for ip, metric in routes]
    return "".join(parts)


def build_router_announcement(my_ip: str) -> str:
    """
    Build a router announcement message.
    Format: *IP

    Args:
        my_ip: IP address of this router

    Returns:
        Formatted router announcement message

    Example:
        *192.168.1.1
    """
    return f"*{my_ip}"


def build_text_message(source: str, destination: str, text: str) -> str:
    """
    Build a text message.
    Format: !SOURCE;DESTINATION;TEXT

    Args:
        source: Source IP address
        destination: Destination IP address
        text: Message text content

    Returns:
        Formatted text message

    Example:
        !192.168.1.2;192.168.1.1;Oi tudo bem?
    """
    return f"!{source};{destination};{text}"
