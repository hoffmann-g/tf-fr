"""User Interface for Router Simulator using prompt_toolkit."""

import threading
from datetime import datetime
from typing import Optional

from prompt_toolkit import Application
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import Layout, HSplit, VSplit, Window, FormattedTextControl
from prompt_toolkit.layout.controls import BufferControl
from prompt_toolkit.layout.dimension import Dimension as D
from prompt_toolkit.styles import Style
from prompt_toolkit.widgets import TextArea

from models.routing_table import RoutingTable


class RouterTUI:
    """Terminal User Interface for the router with separate panels."""

    def __init__(self, router_ip: str, routing_table: RoutingTable):
        self.router_ip = router_ip
        self.routing_table = routing_table
        self.logs: list[str] = []
        self.max_logs = 50
        self.lock = threading.Lock()
        self.app: Optional[Application] = None
        self.command_callback = None

        # Key bindings
        self.kb = KeyBindings()

        @self.kb.add('c-c')
        @self.kb.add('c-q')
        def exit_(event):
            """Exit the application."""
            event.app.exit()

    def log(self, message: str, level: str = "INFO"):
        """Add a log message with timestamp."""
        timestamp = datetime.now().strftime("%H:%M:%S")

        with self.lock:
            self.logs.append((timestamp, level, message))
            if len(self.logs) > self.max_logs:
                self.logs.pop(0)

        # Trigger redraw
        if self.app:
            self.app.invalidate()

    def _get_routing_table_text(self) -> str:
        """Get routing table as formatted text."""
        routes = self.routing_table.get_all_entries()

        lines = [
            "═" * 50,
            " ROUTING TABLE",
            "═" * 50,
            "",
        ]

        if routes:
            lines.append(f"{'Destination':<18} {'Metric':<8} {'Next Hop':<18}")
            lines.append("─" * 50)
            for route in sorted(routes, key=lambda r: r.destination_ip):
                lines.append(f"{route.destination_ip:<18} {route.metric:<8} {route.next_hop_ip:<18}")
        else:
            lines.append("  (No routes)")

        lines.append("═" * 50)
        return "\n".join(lines)

    def _get_network_graph_text(self) -> str:
        """Get network topology as ASCII graph."""
        routes = self.routing_table.get_all_entries()

        lines = [
            "═" * 50,
            " NETWORK TOPOLOGY",
            "═" * 50,
            "",
        ]

        # Build adjacency info
        # Map: neighbor -> list of (destination, metric)
        direct_neighbors = {}
        indirect_nodes = set()

        for route in routes:
            if route.metric == 1:
                # Direct neighbor
                direct_neighbors[route.destination_ip] = []
            else:
                # Indirect destination
                indirect_nodes.add(route.destination_ip)

        # Group indirect nodes by next hop
        for route in routes:
            if route.metric > 1 and route.next_hop_ip in direct_neighbors:
                direct_neighbors[route.next_hop_ip].append(
                    (route.destination_ip, route.metric)
                )

        # Draw the graph
        lines.append(f"        [YOU: {self.router_ip}]")
        lines.append("                │")

        if direct_neighbors:
            for i, (neighbor, destinations) in enumerate(direct_neighbors.items()):
                is_last = i == len(direct_neighbors) - 1
                connector = "└──" if is_last else "├──"

                lines.append(f"        {connector}─ [{neighbor}] (metric 1)")

                # Show destinations reachable through this neighbor
                if destinations:
                    for j, (dest, metric) in enumerate(destinations):
                        is_last_dest = j == len(destinations) - 1
                        prefix = "    " if is_last else "    │   "
                        dest_connector = "└──" if is_last_dest else "├──"
                        lines.append(f"{prefix}    {dest_connector}─ [{dest}] (metric {metric})")

                # Add spacing between neighbors
                if not is_last:
                    lines.append("        │")
        else:
            lines.append("        (no neighbors)")

        lines.append("")
        lines.append("═" * 50)
        return "\n".join(lines)

    def _get_logs_text(self):
        """Get logs as formatted text with colors."""
        with self.lock:
            if not self.logs:
                return [("", "No logs yet...")]

            # Color mapping for log levels
            level_colors = {
                "INFO": "ansiblue",
                "SUCCESS": "ansigreen",
                "WARNING": "ansiyellow",
                "ERROR": "ansired",
                "ROUTE": "ansicyan",
                "MESSAGE": "ansimagenta",
            }

            # Format last 20 logs with colors
            formatted_logs = []
            for timestamp, level, message in self.logs[-20:]:
                color = level_colors.get(level, "")
                formatted_logs.append(("", f"[{timestamp}] "))
                formatted_logs.append((color, f"[{level}]"))
                formatted_logs.append(("", f" {message}\n"))

            return formatted_logs

    def _get_header_text(self) -> str:
        """Get header text."""
        return f"═══ Router Simulator ═══ IP: {self.router_ip} ═══"

    def _get_help_text(self) -> str:
        """Get help text."""
        return (
            "Commands: send <ip> <msg> | routes | quit/exit | Ctrl+C to exit"
        )

    def set_command_callback(self, callback):
        """Set callback function to handle commands."""
        self.command_callback = callback

    def create_layout(self) -> Layout:
        """Create the application layout."""

        # Header
        header = Window(
            content=FormattedTextControl(
                text=self._get_header_text
            ),
            height=D.exact(1),
            style='reverse',
        )

        # Routing table (top left)
        routing_table_window = Window(
            content=FormattedTextControl(
                text=self._get_routing_table_text
            ),
            wrap_lines=True,
        )

        # Network graph (bottom left)
        graph_window = Window(
            content=FormattedTextControl(
                text=self._get_network_graph_text
            ),
            wrap_lines=True,
        )

        # Left side: routing table + graph stacked
        left_side = HSplit([
            routing_table_window,
            Window(height=D.exact(1), char='─'),  # Horizontal separator
            graph_window,
        ])

        # Logs (right side)
        logs_window = Window(
            content=FormattedTextControl(
                text=self._get_logs_text
            ),
            wrap_lines=True,
        )

        # Main content area (left side + logs side by side)
        main_content = VSplit([
            left_side,
            Window(width=D.exact(1), char='│'),  # Vertical separator
            logs_window,
        ])

        # Input field
        self.input_field = TextArea(
            height=D.exact(1),
            prompt='> ',
            multiline=False,
            wrap_lines=False,
        )

        # Help text
        help_window = Window(
            content=FormattedTextControl(
                text=self._get_help_text
            ),
            height=D.exact(1),
            style='reverse',
        )

        # Setup input handling
        def accept_input(buff):
            """Handle when user presses Enter."""
            command = self.input_field.text.strip()
            if command and self.command_callback:
                self.command_callback(command)
            self.input_field.text = ''

        self.input_field.buffer.on_text_insert += lambda _: None
        self.input_field.accept_handler = accept_input

        # Combine all components
        root_container = HSplit([
            header,
            Window(height=D.exact(1), char='─'),  # Horizontal separator
            main_content,
            Window(height=D.exact(1), char='─'),  # Horizontal separator
            help_window,
            self.input_field,
        ])

        return Layout(root_container)

    def start(self):
        """Start the TUI application."""
        self.app = Application(
            layout=self.create_layout(),
            key_bindings=self.kb,
            full_screen=True,
            refresh_interval=0.5,  # Refresh twice per second
        )

    def run(self):
        """Run the application (blocking)."""
        if self.app:
            self.app.run()

    def stop(self):
        """Stop the application."""
        if self.app:
            self.app.exit()
