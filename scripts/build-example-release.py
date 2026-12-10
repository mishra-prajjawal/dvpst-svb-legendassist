"""Assemble the script-free example and its scoped privacy notice for Vercel."""
import json
import os
import re
import shutil
import sys
from html import escape
from pathlib import Path


PUBLIC = Path(__file__).resolve().parents[1] / "apps/web/public"
HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'none'; object-src 'none'; style-src 'self'; img-src 'self'; "
        "base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
    ),
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
}
LIVE_LINK = '<p><a href="/">Start a document check</a></p>'
UNAVAILABLE = "The live checker is unavailable."


def text_setting(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value or len(value) > 200 or not value.isprintable():
        raise SystemExit(f"Supply the reviewed public value for {name}.")
    return value


def main(root: Path) -> None:
    operator = escape(text_setting("STATIC_PRIVACY_OPERATOR"))
    retention = escape(text_setting("STATIC_PRIVACY_LOG_RETENTION"))
    email = text_setting("STATIC_PRIVACY_CONTACT")
    if not re.fullmatch(r"[\w.%+\-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", email, re.ASCII):
        raise SystemExit("STATIC_PRIVACY_CONTACT must be a monitored public email address.")

    example = (PUBLIC / "example.html").read_text(encoding="utf-8")
    if example.count(LIVE_LINK) != 1:
        raise SystemExit("Check the live example link before building the static release.")
    example = example.replace(LIVE_LINK, f"<p>{UNAVAILABLE}</p>")
    privacy = f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Example site privacy · Credevia</title>
  <link rel="icon" href="/credevia-icon.svg">
  <link rel="stylesheet" href="/example.css">
</head>
<body>
  <header><a href="/">Credevia</a></header>
  <main>
    <h1>Example site privacy</h1>
    <p>{operator} operates this example site. It has no sign-in, document submission, or analytics.</p>
    <p>Vercel processes connection information to deliver and protect the site. {retention}</p>
    <p>For privacy questions or requests, contact <a href="mailto:{email}">{email}</a>.</p>
    <a href="/example">View the fictional example</a>
  </main>
</body>
</html>
'''
    output = root / ".vercel/output"
    static = output / "static"
    static.mkdir(parents=True)
    (static / "example.html").write_text(example, encoding="utf-8")
    (static / "privacy.html").write_text(privacy, encoding="utf-8")
    for asset in ("example.css", "credevia-icon.svg"):
        shutil.copyfile(PUBLIC / asset, static / asset)

    routes = [{"src": "/.*", "headers": HEADERS, "continue": True},
              {"src": "^/(?:example)?$", "dest": "/example.html"},
              {"src": "^/privacy$", "dest": "/privacy.html"},
              {"handle": "filesystem"}]
    (output / "config.json").write_text(json.dumps({"version": 3, "routes": routes}) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
