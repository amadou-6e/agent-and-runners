"""Validate the single local browser origin explicitly allowed to embed the app."""

from urllib.parse import urlsplit


def local_frame_origin(value: str) -> str:
    """Return an exact loopback HTTP origin or reject unsafe embedding policy.

    Args:
        value: Operator-supplied origin of the enclosing local editor browser.

    Returns:
        Canonical HTTP origin including its explicit port, without a path.

    Raises:
        ValueError: If the value is remote, malformed, contains credentials,
            whitespace/control characters, a wildcard, or anything beyond an origin.
    """
    if any(ord(character) < 33 or ord(character) > 126 for character in value):
        raise ValueError("Embedding requires an exact local HTTP origin.")
    try:
        parsed = urlsplit(value)
        port = parsed.port
        if (
            parsed.scheme != "http"
            or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
            or port is None
            or not 1 <= port <= 65535
        ):
            raise ValueError("Embedding requires an exact local HTTP origin.")
    except ValueError:
        raise ValueError("Embedding requires an exact local HTTP origin.") from None
    host = "[::1]" if parsed.hostname == "::1" else parsed.hostname
    return f"http://{host}:{port}"
