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
            or parsed.hostname not in {"127.0.0.1", "localhost"}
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
    return f"http://{parsed.hostname}:{port}"


def frame_ancestor_policy(origin: str | None, allow_vscode_webview: bool = False) -> str:
    """Build the explicitly selected parent-frame policy for the local app.

    Args:
        origin: Exact local editor origin or None to forbid embedding.
        allow_vscode_webview: Explicit opt-in for VS Code's nested CDN webviews.
            This admits HTTPS subdomains of vscode-cdn.net as framing ancestors;
            it never grants an API capability or changes request authentication.

    Returns:
        Validated CSP source list, defaulting to the literal 'none' policy.

    Raises:
        ValueError: If the origin is invalid or webview support has no local origin.
    """
    if origin is None:
        if allow_vscode_webview:
            raise ValueError("VS Code webview embedding also requires an exact local editor origin.")
        return "'none'"
    selected = local_frame_origin(origin)
    return selected + (" https://*.vscode-cdn.net" if allow_vscode_webview else "")
