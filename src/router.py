"""
Main router implementation.
"""
import logging
import threading
import time
from typing import Dict, List, Set, Optional
from src.models.routing_table import RoutingTable
from src.models.message import (
    RouteAnnouncementMessage,
    RouterAnnouncementMessage,
    TextMessage,
)
from src.network.udp_socket import UDPCommunicator
from src.network.message_handler import MessageHandler
from src.protocol import builder


logger = logging.getLogger(__name__)


class Router:
    """
    Main router class that orchestrates all routing operations.
    """

    ROUTE_ANNOUNCEMENT_INTERVAL = 15  # seconds
    NEIGHBOR_TIMEOUT = 35  # seconds
    TABLE_DISPLAY_INTERVAL = 30  # seconds

    def __init__(self, my_ip: str, neighbors: List[str], tui=None):
        """
        Initialize the router.

        Args:
            my_ip: This router's IP address
            neighbors: List of neighbor IP addresses from config file
            tui: Optional TUI interface for displaying information
        """
        self.my_ip = my_ip
        self.neighbors = neighbors
        self.routing_table = RoutingTable(my_ip)
        self.tui = tui

        # Track last received time from each neighbor
        self.last_received: Dict[str, float] = {}

        # Track known destinations to detect removed routes
        self.known_destinations: Dict[str, Set[str]] = {}  # neighbor_ip -> set of destinations they advertise

        # Network communication
        self.communicator = UDPCommunicator(my_ip)
        self.message_handler = MessageHandler(self.communicator)

        # Threading
        self.running = False
        self.threads: List[threading.Thread] = []
        self.table_changed = threading.Event()

    def _log(self, message: str, level: str = "INFO"):
        """Helper method to log both to logger and TUI."""
        logger.info(message)
        if self.tui:
            self.tui.log(message, level)

    def start(self):
        """
        Start the router and all its threads.
        """
        self._log(f"Starting router {self.my_ip}", "INFO")
        self._log(f"Neighbors: {', '.join(self.neighbors)}", "INFO")

        # Initialize UDP socket
        self.communicator.start()

        # Initialize routing table with direct neighbors (metric 1)
        for neighbor_ip in self.neighbors:
            self.routing_table.add_or_update(neighbor_ip, 1, neighbor_ip)
            self.last_received[neighbor_ip] = time.time()
            self.known_destinations[neighbor_ip] = set()

        # Set up message handlers
        self.message_handler.set_route_announcement_handler(self._handle_route_announcement)
        self.message_handler.set_router_announcement_handler(self._handle_router_announcement)
        self.message_handler.set_text_message_handler(self._handle_text_message)

        # Start message receiving
        self.message_handler.start()

        # Send initial router announcement
        self._send_router_announcement()

        # Start background threads
        self.running = True
        self._start_threads()

        # Display initial routing table
        if not self.tui:
            print("\n" + str(self.routing_table) + "\n")

    def stop(self):
        """
        Stop the router and cleanup.
        """
        self._log("Stopping router...", "INFO")
        self.running = False

        # Stop message handler
        self.message_handler.stop()

        # Wait for threads to finish
        for thread in self.threads:
            thread.join(timeout=2.0)

        # Close socket
        self.communicator.close()

        self._log("Router stopped", "INFO")

    def send_text_message(self, destination: str, text: str):
        """
        Send a text message to a destination.

        Args:
            destination: Destination IP address
            text: Message text
        """
        # Check if we have a route to destination
        next_hop = self.routing_table.get_next_hop(destination)

        if next_hop is None:
            self._log(f"No route to destination {destination}", "ERROR")
            return

        # Build and send message
        message = builder.build_text_message(self.my_ip, destination, text)
        self.communicator.send_message(next_hop, message)
        self._log(f"Text message sent to {destination}: {text}", "MESSAGE")

    def _start_threads(self):
        """
        Start all background threads.
        """
        # Thread for periodic route announcements
        t1 = threading.Thread(target=self._periodic_route_announcement, daemon=True)
        t1.start()
        self.threads.append(t1)

        # Thread for checking neighbor timeouts
        t2 = threading.Thread(target=self._check_neighbor_timeouts, daemon=True)
        t2.start()
        self.threads.append(t2)

        # Thread for periodic table display
        t3 = threading.Thread(target=self._periodic_table_display, daemon=True)
        t3.start()
        self.threads.append(t3)

    def _send_router_announcement(self):
        """
        Send router announcement to all neighbors.
        """
        message = builder.build_router_announcement(self.my_ip)
        self.communicator.broadcast_to_neighbors(self.neighbors, message)
        self._log(f"Router announcement sent: {self.my_ip}", "INFO")

    def _periodic_route_announcement(self):
        """
        Periodically send route announcements to neighbors.
        Also sends immediately if table changes.
        """
        while self.running:
            # Send route announcement
            message = builder.build_route_announcement(self.routing_table)
            self.communicator.broadcast_to_neighbors(self.neighbors, message)

            route_count = len(self.routing_table.get_routes_for_announcement())
            self._log(f"Route announcement sent ({route_count} routes)", "ROUTE")

            # Wait for interval or until table changes
            if self.table_changed.wait(timeout=self.ROUTE_ANNOUNCEMENT_INTERVAL):
                # Table changed, send immediately
                self.table_changed.clear()
                self._log("Table changed, sending immediate update", "ROUTE")

    def _check_neighbor_timeouts(self):
        """
        Periodically check for neighbor timeouts and remove stale routes.
        """
        while self.running:
            time.sleep(5)  # Check every 5 seconds

            current_time = time.time()

            for neighbor_ip in list(self.last_received.keys()):
                time_since_last = current_time - self.last_received[neighbor_ip]

                if time_since_last > self.NEIGHBOR_TIMEOUT:
                    # Neighbor timed out
                    self._log(f"Neighbor timeout: {neighbor_ip}", "WARNING")

                    # Remove routes via this neighbor
                    removed_count = self.routing_table.remove_routes_via(neighbor_ip)

                    if removed_count > 0:
                        self._log(f"Routes removed via {neighbor_ip}: {removed_count}", "ROUTE")
                        self.table_changed.set()

                    # Remove from tracking
                    del self.last_received[neighbor_ip]
                    if neighbor_ip in self.known_destinations:
                        del self.known_destinations[neighbor_ip]

    def _periodic_table_display(self):
        """
        Periodically display the routing table.
        """
        while self.running:
            time.sleep(self.TABLE_DISPLAY_INTERVAL)
            if not self.tui:
                print("\n" + str(self.routing_table) + "\n")

    def _handle_route_announcement(self, sender_ip: str, message: RouteAnnouncementMessage):
        """
        Handle received route announcement.

        Args:
            sender_ip: IP address of the sender
            message: Route announcement message
        """
        self._log(f"Route announcement from {sender_ip} ({len(message.routes)} routes)", "ROUTE")

        # Update last received time
        self.last_received[sender_ip] = time.time()

        # Track destinations advertised by this neighbor
        current_destinations = set()
        table_modified = False

        # Process received routes
        for destination_ip, metric in message.routes:
            current_destinations.add(destination_ip)

            # Don't accept routes to ourselves
            if destination_ip == self.my_ip:
                continue

            # Increment metric (cost to reach via this neighbor)
            new_metric = metric + 1

            # Try to add or update route
            old_entry = self.routing_table._table.get(destination_ip)

            if self.routing_table.add_or_update(destination_ip, new_metric, sender_ip):
                table_modified = True

                if old_entry is None:
                    # New route
                    self._log(f"Route added: {destination_ip} via {sender_ip} (metric {new_metric})", "SUCCESS")
                else:
                    # Updated route
                    self._log(f"Route updated: {destination_ip} metric {old_entry.metric}->{new_metric}", "ROUTE")

        # Check for removed routes (destinations no longer advertised)
        if sender_ip in self.known_destinations:
            previously_known = self.known_destinations[sender_ip]
            removed_destinations = previously_known - current_destinations

            for destination_ip in removed_destinations:
                # Only remove if this neighbor was the next hop
                entry = self.routing_table._table.get(destination_ip)
                if entry and entry.next_hop_ip == sender_ip:
                    self.routing_table.remove_route(destination_ip)
                    self._log(f"Route removed: {destination_ip}", "WARNING")
                    table_modified = True

        # Update known destinations for this neighbor
        self.known_destinations[sender_ip] = current_destinations

        # If table was modified, trigger immediate announcement
        if table_modified:
            self.table_changed.set()

    def _handle_router_announcement(self, sender_ip: str, message: RouterAnnouncementMessage):
        """
        Handle received router announcement.

        Args:
            sender_ip: IP address of the sender
            message: Router announcement message
        """
        router_ip = message.router_ip
        self._log(f"Router announcement: {router_ip}", "INFO")

        # Update last received time
        self.last_received[router_ip] = time.time()

        # Add as direct neighbor with metric 1
        if self.routing_table.add_or_update(router_ip, 1, router_ip):
            self._log(f"New neighbor added: {router_ip} (metric 1)", "SUCCESS")
            self.table_changed.set()

        # Initialize known destinations for this neighbor
        if router_ip not in self.known_destinations:
            self.known_destinations[router_ip] = set()

    def _handle_text_message(self, sender_ip: str, message: TextMessage):
        """
        Handle received text message.

        Args:
            sender_ip: IP address of the sender
            message: Text message
        """
        is_for_me = message.destination == self.my_ip

        if is_for_me:
            self._log(f"Message received from {message.source}: '{message.text}'", "MESSAGE")
        else:
            self._log(f"Forwarding message {message.source}->{message.destination}: '{message.text}'", "MESSAGE")

            # Forward the message
            next_hop = self.routing_table.get_next_hop(message.destination)

            if next_hop is None:
                self._log(f"Cannot forward: no route to {message.destination}", "ERROR")
                return

            # Rebuild and forward the message
            forward_msg = builder.build_text_message(message.source, message.destination, message.text)
            self.communicator.send_message(next_hop, forward_msg)
