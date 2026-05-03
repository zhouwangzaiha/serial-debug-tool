def save_text_file(path: str, content: str) -> bool:
    """Save text content to a file. Returns True on success."""
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return True
    except OSError:
        return False


def load_text_file(path: str) -> str:
    """Load text content from a file."""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def load_binary_file(path: str) -> bytes:
    """Load binary content from a file."""
    with open(path, "rb") as f:
        return f.read()
