import re
from datetime import datetime


def bytes_to_hex(data: bytes, separator: str = " ") -> str:
    """Convert bytes to hex string like '30 31 32 33'."""
    return separator.join(f"{b:02X}" for b in data)


def bytes_to_ascii(data: bytes) -> str:
    """Convert bytes to ASCII string, replacing non-printable chars with '.'."""
    return "".join(chr(b) if 32 <= b < 127 else "." for b in data)


def bytes_to_display(data: bytes, mode: str = "ascii") -> str:
    """Convert bytes to display string based on mode (ascii/hex)."""
    if mode == "hex":
        return bytes_to_hex(data)
    else:
        return bytes_to_ascii(data)


def hex_to_bytes(hex_str: str) -> bytes:
    """Convert hex string like '30 31 0A' to bytes. Ignores spaces and newlines."""
    cleaned = re.sub(r"\s+", "", hex_str.strip())
    if not cleaned:
        return b""
    if not re.match(r"^[0-9A-Fa-f]+$", cleaned):
        raise ValueError(f"Invalid hex characters: {hex_str}")
    if len(cleaned) % 2 != 0:
        cleaned = "0" + cleaned
    return bytes.fromhex(cleaned)


def text_to_bytes(text: str, mode: str = "ascii") -> bytes:
    """Convert text input to bytes based on mode."""
    if mode == "hex":
        return hex_to_bytes(text)
    else:
        return text.encode("utf-8", errors="replace")


def format_with_timestamp(data: bytes, mode: str = "ascii") -> str:
    """Format received data with timestamp prefix."""
    ts = datetime.now().strftime("[%H:%M:%S.%f")[:-3] + "]"
    content = bytes_to_display(data, mode)
    return f"{ts} {content}"
