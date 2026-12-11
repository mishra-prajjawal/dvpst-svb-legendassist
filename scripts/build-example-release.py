"""Assemble the script-free example and its scoped privacy notice for Vercel."""
import json
import shutil
import sys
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


def main(root: Path) -> None:
    example = (PUBLIC / "example.html").read_text(encoding="utf-8")
    if example.count(LIVE_LINK) != 1:
        raise SystemExit("Check the live example link before building the static release.")
    example = example.replace(LIVE_LINK, f"<p>{UNAVAILABLE}</p>")
    privacy = '''<!doctype html>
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
    <p>This Credevia hackathon example has no sign-in, document submission, or analytics.</p>
    <p>Vercel hosts the example and may process connection information, such as your IP address, to deliver the pages.</p>
    <p><a href="https://vercel.com/legal/privacy-notice" rel="noreferrer">Vercel privacy notice</a></p>
    <a href="/example#unclear">Replay the fictional case</a>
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
