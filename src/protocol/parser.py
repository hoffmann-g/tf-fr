"""
Protocol message parser.
Parses incoming messages according to the protocol specification.
"""
from typing import Union
from src.models.message import (
    RouteAnnouncementMessage,
    RouterAnnouncementMessage,
    TextMessage,
)
from src.utils.validation import is_valid_ip


class ParseError(Exception):
    """Exception raised when message parsing fails."""
    pass


def parse_message(raw_data: str) -> Union[RouteAnnouncementMessage, RouterAnnouncementMessage, TextMessage]:
    """
    Parse a raw message string into a message object.

    Args:
        raw_data: Raw message string received from network

    Returns:
        Parsed message object

    Raises:
        ParseError: If message format is invalid
    """
    if not raw_data:
        raise ParseError("Empty message")

    message_type = raw_data[0]

    if message_type == '#':
        return _parse_route_announcement(raw_data)
    elif message_type == '*':
        return _parse_router_announcement(raw_data)
    elif message_type == '!':
        return _parse_text_message(raw_data)
    else:
        raise ParseError(f"Unknown message type: {message_type}")


def _parse_route_announcement(raw_data: str) -> RouteAnnouncementMessage:
    """
    Parse route announcement message.
    Format: #IP-METRIC#IP-METRIC...

    Example: #192.168.1.2-1#192.168.1.3-1
    """
    if not raw_data.startswith('#'):
        raise ParseError("Route announcement must start with '#'")

    # Remove leading # and split by #
    parts = raw_data[1:].split('#')

    routes = []
    for part in parts:
        if not part:  # Skip empty parts
            continue

        try:
            # Split IP and metric
            if '-' not in part:
                raise ParseError(f"Invalid route format (missing '-'): {part}")

            ip, metric_str = part.split('-', 1)

            # Validate IP format (basic check)
            if not is_valid_ip(ip):
                raise ParseError(f"Invalid IP address: {ip}")

            # Parse metric
            metric = int(metric_str)
            if metric < 0:
                raise ParseError(f"Metric must be non-negative: {metric}")

            routes.append((ip, metric))

        except ValueError as e:
            raise ParseError(f"Invalid metric value in route: {part}") from e

    if not routes:
        raise ParseError("Route announcement contains no valid routes")

    return RouteAnnouncementMessage(routes=routes)


def _parse_router_announcement(raw_data: str) -> RouterAnnouncementMessage:
    """
    Parse router announcement message.
    Format: *IP

    Example: *192.168.1.1
    """
    if not raw_data.startswith('*'):
        raise ParseError("Router announcement must start with '*'")

    # Extract IP (everything after *)
    router_ip = raw_data[1:].strip()

    if not router_ip:
        raise ParseError("Router announcement missing IP address")

    if not is_valid_ip(router_ip):
        raise ParseError(f"Invalid IP address: {router_ip}")

    return RouterAnnouncementMessage(router_ip=router_ip)


def _parse_text_message(raw_data: str) -> TextMessage:
    """
    Parse text message.
    Format: !SOURCE;DESTINATION;TEXT

    Example: !192.168.1.2;192.168.1.1;Oi tudo bem?
    """
    if not raw_data.startswith('!'):
        raise ParseError("Text message must start with '!'")

    # Remove leading ! and split by ;
    content = raw_data[1:]
    parts = content.split(';', 2)  # Split into max 3 parts

    if len(parts) != 3:
        raise ParseError(f"Text message must have format !SOURCE;DEST;TEXT, got: {raw_data}")

    source, destination, text = parts

    # Validate IPs
    if not is_valid_ip(source):
        raise ParseError(f"Invalid source IP: {source}")

    if not is_valid_ip(destination):
        raise ParseError(f"Invalid destination IP: {destination}")

    if not text:
        raise ParseError("Text message cannot be empty")

    return TextMessage(source=source, destination=destination, text=text)
