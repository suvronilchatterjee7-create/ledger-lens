"""Serve the local copy of the Ledger Lens site on http://localhost:8090.

Usage:  python tools/serve_local.py [port]
Run tools/mirror_site.py first. Assets the page requests that were not downloaded yet
are fetched once from Framer's CDN and cached in site-local/_ext/.
"""

import mimetypes
import sys
import urllib.error
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from framer_local import ASSET_HOSTS, EXT_DIR, PAGES, ROOT, local_path_for, page_file, save_asset

mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("font/woff2", ".woff2")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        path = self.path.split("?", 1)[0].split("#", 1)[0]
        if path in PAGES:
            self.path = "/" + page_file(path).name
        elif path.startswith("/_ext/"):
            host = path.split("/")[2]
            if host in ASSET_HOSTS:
                url = "https://" + path[len("/_ext/"):]
                if not local_path_for(url).exists():
                    try:
                        save_asset(url)
                        self.log_message("cached %s", url)
                    except (urllib.error.URLError, TimeoutError) as err:
                        self.send_error(502, f"Could not fetch {url}: {err}")
                        return
            self.path = path
        return super().do_GET()


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8090
    if not page_file(PAGES[0]).exists():
        sys.exit("site-local/ is empty: run  python tools/mirror_site.py  first.")
    EXT_DIR.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Ledger Lens local copy: http://localhost:{port}/  (Ctrl+C to stop)")
    server.serve_forever()


if __name__ == "__main__":
    main()
