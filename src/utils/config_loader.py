"""
Configuration loader for reading neighbor routers.
"""
from typing import List
import os
from src.utils.validation import is_valid_ip


def load_neighbors(filepath: str = "roteadores.txt") -> List[str]:
    """
    Load neighbor router IP addresses from configuration file.

    Args:
        filepath: Path to the configuration file (default: roteadores.txt)

    Returns:
        List of neighbor IP addresses

    Raises:
        FileNotFoundError: If configuration file doesn't exist
        ValueError: If file format is invalid
    """
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Configuration file not found: {filepath}")

    neighbors = []

    with open(filepath, 'r') as f:
        for line_num, line in enumerate(f, 1):
            # Strip whitespace and skip empty lines
            line = line.strip()

            if not line:
                continue

            # Skip comments (lines starting with #)
            if line.startswith('#'):
                continue

            # Validate IP format (basic check)
            if not is_valid_ip(line):
                print(f"Warning: Invalid IP on line {line_num}: {line}")
                continue

            neighbors.append(line)

    if not neighbors:
        print(f"Warning: No valid neighbor IPs found in {filepath}")

    return neighbors
