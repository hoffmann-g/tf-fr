"""
UDP socket communication layer.
"""
import socket
from typing import List, Optional, Tuple


class UDPCommunicator:
    """
    Handles UDP socket communication for the router.
    """

    DEFAULT_PORT = 9000
    BUFFER_SIZE = 4096

    def __init__(self, my_ip: str, port: int = DEFAULT_PORT):
        """
        Initialize UDP communicator.

        Args:
            my_ip: IP address to bind to
            port: Port to bind to (default: 9000)
        """
        self.my_ip = my_ip
        self.port = port
        self.socket: Optional[socket.socket] = None

    def start(self):
        """
        Create and bind the UDP socket.
        """
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

            # Bind to specific IP to allow multiple routers on same machine
            # This allows receiving from any source on this specific IP
            self.socket.bind((self.my_ip, self.port))

            # Set socket to non-blocking mode for receiving
            self.socket.settimeout(1.0)

            print(f"[UDP] Socket bound to {self.my_ip}:{self.port}")

        except Exception as e:
            raise RuntimeError(f"Failed to start UDP socket: {e}") from e

    def send_message(self, destination_ip: str, message: str) -> bool:
        """
        Send a message to a specific destination.

        Args:
            destination_ip: IP address of the destination
            message: Message string to send

        Returns:
            True if message was sent successfully, False otherwise
        """
        if not self.socket:
            print("[UDP] Error: Socket not initialized")
            return False

        try:
            data = message.encode('utf-8')
            self.socket.sendto(data, (destination_ip, self.port))
            return True

        except Exception as e:
            print(f"[UDP] Error sending to {destination_ip}: {e}")
            return False

    def broadcast_to_neighbors(self, neighbors: List[str], message: str):
        """
        Broadcast a message to all neighbors.

        Args:
            neighbors: List of neighbor IP addresses
            message: Message string to send
        """
        for neighbor_ip in neighbors:
            self.send_message(neighbor_ip, message)

    def receive_message(self) -> Optional[Tuple[str, str]]:
        """
        Receive a message from the socket (non-blocking).

        Returns:
            Tuple of (message_string, sender_ip) if message received,
            None if no message available or timeout

        Raises:
            Exception: If socket error occurs (not timeout)
        """
        if not self.socket:
            return None

        try:
            data, addr = self.socket.recvfrom(self.BUFFER_SIZE)
            message = data.decode('utf-8')
            sender_ip = addr[0]
            return (message, sender_ip)

        except socket.timeout:
            # No message available (normal in non-blocking mode)
            return None

        except Exception as e:
            print(f"[UDP] Error receiving message: {e}")
            return None

    def close(self):
        """
        Close the UDP socket.
        """
        if self.socket:
            self.socket.close()
            self.socket = None
            print("[UDP] Socket closed")
