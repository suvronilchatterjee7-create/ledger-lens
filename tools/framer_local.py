"""Shared helpers for making a local copy of the published Ledger Lens Framer site."""

import re
import urllib.parse
import urllib.request
from pathlib import Path

SITE = "https://tame-diversity-123377.framer.app"
PAGES = ["/"]
ASSET_HOSTS = ["framerusercontent.com", "fonts.gstatic.com"]
ROOT = Path(__file__).resolve().parent.parent / "site-local"
EXT_DIR = ROOT / "_ext"
TEXT_TYPES = (".html", ".mjs", ".js", ".css", ".json")
USER_AGENT = "Mozilla/5.0 (ledger-lens-local-mirror)"

_ASSET_RE = re.compile(r"https://(?:%s)/[^\s\"'`<>()\\,]+" % "|".join(re.escape(h) for h in ASSET_HOSTS))
_REL_IMPORT_RE = re.compile(r"""["'](\.{1,2}/[^"'\s]+?\.m?js)["']""")


def page_file(page: str) -> Path:
    """Local HTML file for a site path: "/" -> index.html, "/about" -> about.html."""
    name = page.strip("/")
    return ROOT / (name + ".html" if name else "index.html")


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def local_path_for(url: str) -> Path:
    """Map an asset URL to its file under site-local/_ext/<host>/<path> (query string dropped)."""
    parts = urllib.parse.urlsplit(url)
    path = urllib.parse.unquote(parts.path).lstrip("/") or "index"
    return EXT_DIR / parts.netloc / path


def rewrite(text: str) -> str:
    """Point asset hosts and the published origin at the local server."""
    for host in ASSET_HOSTS:
        text = text.replace("https://" + host, "/_ext/" + host)
    return text.replace(SITE, "")


def discover(url: str, text: str) -> set:
    """Find asset URLs referenced by a page, stylesheet or script."""
    found = {m.group(0).replace("&amp;", "&") for m in _ASSET_RE.finditer(text)}
    if url.endswith((".mjs", ".js")):
        found |= {urllib.parse.urljoin(url, m.group(1)) for m in _REL_IMPORT_RE.finditer(text)}
    return {u for u in found if urllib.parse.urlsplit(u).netloc in ASSET_HOSTS}


def save_asset(url: str) -> tuple:
    """Download one asset, rewrite it if it is text, store it. Returns (path, text or None)."""
    data = fetch(url)
    path = local_path_for(url)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = None
    if path.suffix in TEXT_TYPES:
        text = data.decode("utf-8", errors="replace")
        path.write_text(rewrite(text), encoding="utf-8")
    else:
        path.write_bytes(data)
    return path, text
