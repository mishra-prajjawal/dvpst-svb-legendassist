"""Single-origin local preview."""
import os

import uvicorn


def forwarded_host(port):
    """Codespaces rewrites Host to localhost while retaining the browser Origin."""
    name = os.getenv("CODESPACE_NAME")
    domain = os.getenv("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN")
    if name and domain:
        return f"{name}-{port}.{domain}"


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8188"))
    host = forwarded_host(port)
    if host:
        os.environ["FOODCONNECT_PREVIEW_HOST"] = host
        os.environ["FOODCONNECT_PREVIEW_PORT"] = str(port)
    uvicorn.run("foodconnect.asgi:application", port=port)
