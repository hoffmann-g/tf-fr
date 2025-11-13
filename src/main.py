"""
Main entry point for the router application.
"""
import logging
import sys
import signal
import threading
from src.router import Router
from src.ui import RouterTUI
from src.utils.config_loader import load_neighbors
from src.utils.validation import is_valid_ip


logger = logging.getLogger(__name__)


def print_banner():
    """Print application banner."""
    print("=" * 70)
    print(" Router Simulator - Distance Vector Routing Protocol")
    print("=" * 70)
    print("")


def print_help():
    """Print available commands."""
    print("\nAvailable commands:")
    print("  send <destination_ip> <message>  - Send text message to destination")
    print("  table                             - Display routing table")
    print("  help                              - Show this help message")
    print("  quit / exit                       - Stop the router and exit")
    print("")


def main():
    """
    Main function.
    """
    # Check command line arguments
    if len(sys.argv) < 2 or len(sys.argv) > 4:
        print("Usage: python -m src.main <my_ip_address> [config_file] [--no-tui]")
        print("Example: python -m src.main 192.168.1.1")
        print("Example: python -m src.main 127.0.0.1 roteadores_r1.txt")
        print("Example: python -m src.main 127.0.0.1 roteadores_r1.txt --no-tui")
        sys.exit(1)

    my_ip = sys.argv[1]
    config_file = "roteadores.txt"
    use_tui = True

    # Parse optional arguments
    for arg in sys.argv[2:]:
        if arg == "--no-tui":
            use_tui = False
        elif not arg.startswith("--"):
            config_file = arg

    # Validate IP format
    if not is_valid_ip(my_ip):
        print(f"Error: Invalid IP address format: {my_ip}")
        sys.exit(1)

    if not use_tui:
        print_banner()
        logger.info(f"My IP: {my_ip}")
        logger.info(f"Config file: {config_file}")

    # Load neighbors from configuration file
    try:
        neighbors = load_neighbors(config_file)

        if not neighbors:
            logger.error("No neighbors configured. Exiting.")
            sys.exit(1)

    except FileNotFoundError as e:
        logger.error(str(e))
        sys.exit(1)

    # Create TUI if enabled
    tui = None
    if use_tui:
        from src.models.routing_table import RoutingTable
        temp_table = RoutingTable(my_ip)
        tui = RouterTUI(my_ip, temp_table)

    # Create and start router
    router = Router(my_ip, neighbors, tui=tui)

    # Update TUI reference to actual routing table
    if tui:
        tui.routing_table = router.routing_table

    # Handle Ctrl+C gracefully
    def signal_handler(sig, frame):
        if tui:
            tui.stop()
        print("\n")
        router.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)

    # Start router
    router.start()

    if use_tui:
        # Setup command handler
        def handle_command(command: str):
            """Handle commands from TUI input."""
            if not command:
                return

            parts = command.split(None, 2)
            cmd = parts[0].lower()

            if cmd in ["quit", "exit"]:
                tui.stop()
                router.stop()

            elif cmd == "routes":
                tui.log("Refreshing routing table...", "INFO")

            elif cmd == "send":
                if len(parts) < 3:
                    tui.log("Usage: send <destination_ip> <message>", "ERROR")
                    return

                destination_ip = parts[1]
                message_text = parts[2]

                if not is_valid_ip(destination_ip):
                    tui.log(f"Invalid destination IP: {destination_ip}", "ERROR")
                    return

                router.send_text_message(destination_ip, message_text)

            else:
                tui.log(f"Unknown command: {cmd}. Use 'send', 'routes', or 'quit'", "WARNING")

        # Start TUI
        tui.set_command_callback(handle_command)
        tui.start()
        tui.log("Router started successfully", "SUCCESS")
        tui.log(f"Neighbors: {', '.join(neighbors)}", "INFO")

        # Run TUI (blocking)
        try:
            tui.run()
        except (KeyboardInterrupt, EOFError):
            pass
        finally:
            router.stop()

    else:
        # Original command loop without TUI
        print_help()

        while True:
            try:
                command = input("> ").strip()

                if not command:
                    continue

                parts = command.split(None, 2)
                cmd = parts[0].lower()

                if cmd in ["quit", "exit"]:
                    router.stop()
                    break

                elif cmd == "help":
                    print_help()

                elif cmd == "table":
                    print("\n" + str(router.routing_table) + "\n")

                elif cmd == "send":
                    if len(parts) < 3:
                        print("Usage: send <destination_ip> <message>")
                        continue

                    destination_ip = parts[1]
                    message_text = parts[2]

                    if not is_valid_ip(destination_ip):
                        print(f"Error: Invalid destination IP: {destination_ip}")
                        continue

                    router.send_text_message(destination_ip, message_text)

                else:
                    print(f"Unknown command: {cmd}")
                    print("Type 'help' for available commands")

            except EOFError:
                print("\n")
                router.stop()
                break

            except Exception as e:
                logger.error(f"Command error: {e}")


if __name__ == "__main__":
    main()
