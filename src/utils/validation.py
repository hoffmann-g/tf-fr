"""
Validation utilities.
"""


def is_valid_ip(ip: str) -> bool:
    """
    Basic IP address validation.

    Args:
        ip: IP address string to validate

    Returns:
        True if IP format is valid, False otherwise
    """
    parts = ip.split('.')

    if len(parts) != 4:
        return False

    try:
        for part in parts:
            num = int(part)
            if num < 0 or num > 255:
                return False
        return True
    except ValueError:
        return False
