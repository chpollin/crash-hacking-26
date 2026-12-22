"""Serve the working site with the data of a local build.

`site/` is served as it stands in the working tree, and every request under
`/data/` is answered from a build's data folder, so a view under development
can be read against a build that lies in the ignored `data/` folder.

Usage: python scripts/preview_local.py <site-dir> <build-data-dir> <port>

The server binds to 127.0.0.1 only and sends no-store, because the build data
may be a local holding that is not meant to be cached or served elsewhere.
"""

import functools
import http.server
import sys
from pathlib import Path


class Handler(http.server.SimpleHTTPRequestHandler):
    data_root: Path

    def translate_path(self, path: str) -> str:
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean.startswith("/data/"):
            target = (self.data_root / clean[len("/data/") :]).resolve()
            # Trust boundary: a request path must not leave the build folder.
            if target == self.data_root or self.data_root in target.parents:
                return str(target)
        return super().translate_path(path)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args: object) -> None:
        pass


class Server(http.server.ThreadingHTTPServer):
    # The workspace asks for dozens of modules at once. Windows refuses a connection
    # beyond the default queue of five, and the page then stays without a view.
    request_queue_size = 128


def main() -> None:
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    site, data, port = (
        Path(sys.argv[1]).resolve(),
        Path(sys.argv[2]).resolve(),
        int(sys.argv[3]),
    )
    for folder in (site, data):
        if not folder.is_dir():
            sys.exit(f"not a directory: {folder}")
    Handler.data_root = data
    handler = functools.partial(Handler, directory=str(site))
    Server(("127.0.0.1", port), handler).serve_forever()


if __name__ == "__main__":
    main()
