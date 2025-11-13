"""
Routing table management.
"""
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import threading
import time


@dataclass
class RoutingEntry:
    """
    Single entry in the routing table.
    """
    destination_ip: str
    metric: int
    next_hop_ip: str
    last_update: float  # Timestamp of last update

    def __str__(self):
        return f"{self.destination_ip} | Metric: {self.metric} | Next Hop: {self.next_hop_ip}"


class RoutingTable:
    """
    Thread-safe routing table with automatic timeout management.
    """

    def __init__(self, my_ip: str):
        self.my_ip = my_ip
        self._table: Dict[str, RoutingEntry] = {}
        self._lock = threading.Lock()

    def add_or_update(self, destination_ip: str, metric: int, next_hop_ip: str) -> bool:
        """
        Add or update a routing entry.

        Returns:
            True if the table was modified, False otherwise
        """
        with self._lock:
            current_time = time.time()

            # Don't add route to ourselves
            if destination_ip == self.my_ip:
                return False

            # Check if entry exists
            if destination_ip in self._table:
                existing = self._table[destination_ip]

                # Update if we received a better metric (lower is better)
                if metric < existing.metric:
                    self._table[destination_ip] = RoutingEntry(
                        destination_ip, metric, next_hop_ip, current_time
                    )
                    return True

                # Update timestamp if route came from the same next hop
                elif next_hop_ip == existing.next_hop_ip:
                    existing.last_update = current_time
                    # Update metric if it changed
                    if metric != existing.metric:
                        existing.metric = metric
                        return True

                return False
            else:
                # New route
                self._table[destination_ip] = RoutingEntry(
                    destination_ip, metric, next_hop_ip, current_time
                )
                return True

    def remove_route(self, destination_ip: str) -> bool:
        """
        Remove a route from the table.

        Returns:
            True if a route was removed, False otherwise
        """
        with self._lock:
            if destination_ip in self._table:
                del self._table[destination_ip]
                return True
            return False

    def remove_routes_via(self, next_hop_ip: str) -> int:
        """
        Remove all routes that go through a specific next hop.

        Returns:
            Number of routes removed
        """
        with self._lock:
            to_remove = [
                dest for dest, entry in self._table.items()
                if entry.next_hop_ip == next_hop_ip
            ]

            for dest in to_remove:
                del self._table[dest]

            return len(to_remove)

    def get_next_hop(self, destination_ip: str) -> Optional[str]:
        """
        Get the next hop IP for a destination.

        Returns:
            Next hop IP if route exists, None otherwise
        """
        with self._lock:
            entry = self._table.get(destination_ip)
            return entry.next_hop_ip if entry else None

    def get_routes_for_announcement(self) -> List[Tuple[str, int]]:
        """
        Get list of routes to announce to neighbors.
        Excludes the router's own IP.

        Returns:
            List of (destination_ip, metric) tuples
        """
        with self._lock:
            return [
                (entry.destination_ip, entry.metric)
                for entry in self._table.values()
            ]

    def get_all_entries(self) -> List[RoutingEntry]:
        """
        Get all routing entries (for display purposes).

        Returns:
            List of all routing entries
        """
        with self._lock:
            return list(self._table.values())

    def __str__(self):
        with self._lock:
            if not self._table:
                return "Routing Table: (empty)"

            lines = ["Routing Table:"]
            lines.append("-" * 70)
            lines.append(f"{'Destination IP':<20} {'Metric':<10} {'Next Hop':<20}")
            lines.append("-" * 70)

            for entry in sorted(self._table.values(), key=lambda e: e.destination_ip):
                lines.append(f"{entry.destination_ip:<20} {entry.metric:<10} {entry.next_hop_ip:<20}")

            lines.append("-" * 70)
            return "\n".join(lines)
