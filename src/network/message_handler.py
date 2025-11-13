"""
Message reception and handling.
"""
import threading
from typing import Callable, Optional
from src.network.udp_socket import UDPCommunicator
from src.protocol.parser import parse_message, ParseError
from src.models.message import (
    RouteAnnouncementMessage,
    RouterAnnouncementMessage,
    TextMessage,
)


class MessageHandler:
    """
    Handles incoming messages in a separate thread.
    """

    def __init__(self, communicator: UDPCommunicator):
        """
        Initialize message handler.

        Args:
            communicator: UDP communicator instance
        """
        self.communicator = communicator
        self.running = False
        self.thread: Optional[threading.Thread] = None

        # Callback functions for different message types
        self.on_route_announcement: Optional[Callable[[str, RouteAnnouncementMessage], None]] = None
        self.on_router_announcement: Optional[Callable[[str, RouterAnnouncementMessage], None]] = None
        self.on_text_message: Optional[Callable[[str, TextMessage], None]] = None

    def set_route_announcement_handler(self, handler: Callable[[str, RouteAnnouncementMessage], None]):
        """
        Set callback for route announcement messages.

        Args:
            handler: Function that takes (sender_ip, message)
        """
        self.on_route_announcement = handler

    def set_router_announcement_handler(self, handler: Callable[[str, RouterAnnouncementMessage], None]):
        """
        Set callback for router announcement messages.

        Args:
            handler: Function that takes (sender_ip, message)
        """
        self.on_router_announcement = handler

    def set_text_message_handler(self, handler: Callable[[str, TextMessage], None]):
        """
        Set callback for text messages.

        Args:
            handler: Function that takes (sender_ip, message)
        """
        self.on_text_message = handler

    def start(self):
        """
        Start the message receiving thread.
        """
        if self.running:
            return

        self.running = True
        self.thread = threading.Thread(target=self._receive_loop, daemon=True)
        self.thread.start()
        print("[MessageHandler] Started receiving thread")

    def stop(self):
        """
        Stop the message receiving thread.
        """
        self.running = False
        if self.thread:
            self.thread.join(timeout=2.0)
            print("[MessageHandler] Stopped receiving thread")

    def _receive_loop(self):
        """
        Main loop for receiving and processing messages.
        Runs in a separate thread.
        """
        while self.running:
            try:
                # Receive message (with timeout)
                result = self.communicator.receive_message()

                if result is None:
                    continue

                message_str, sender_ip = result

                # Parse message
                try:
                    message = parse_message(message_str)
                    self._dispatch_message(sender_ip, message)

                except ParseError as e:
                    print(f"[MessageHandler] Parse error from {sender_ip}: {e}")

            except Exception as e:
                print(f"[MessageHandler] Unexpected error in receive loop: {e}")

    def _dispatch_message(self, sender_ip: str, message):
        """
        Dispatch parsed message to appropriate handler.

        Args:
            sender_ip: IP address of the sender
            message: Parsed message object
        """
        if isinstance(message, RouteAnnouncementMessage):
            if self.on_route_announcement:
                self.on_route_announcement(sender_ip, message)

        elif isinstance(message, RouterAnnouncementMessage):
            if self.on_router_announcement:
                self.on_router_announcement(sender_ip, message)

        elif isinstance(message, TextMessage):
            if self.on_text_message:
                self.on_text_message(sender_ip, message)

        else:
            print(f"[MessageHandler] Unknown message type from {sender_ip}: {type(message)}")
