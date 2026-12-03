from __future__ import annotations

import functools
import socket
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from b66 import config


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {
        ".html": "text/html; charset=utf-8",
        ".js": "text/javascript",
        ".css": "text/css",
        ".json": "application/json",
        ".webmanifest": "application/manifest+json",
        ".png": "image/png",
        ".svg": "image/svg+xml",
        ".pdf": "application/pdf",
        ".md": "text/markdown; charset=utf-8",
        "": "application/octet-stream",
    }

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def list_directory(self, path):
        self.send_error(404, "File not found")
        return None


def make_server(host: str, port: int) -> ThreadingHTTPServer:
    handler = functools.partial(Handler, directory=str(config.APP_DIR))
    return ThreadingHTTPServer((host, port), handler)


def lan_addresses() -> list[str]:
    found = {info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)}
    return sorted(a for a in found if not a.startswith("127."))


def shown_addresses(host: str) -> list[str]:
    return lan_addresses() if host == "0.0.0.0" else [host]


def run(host: str, port: int) -> int:
    server = make_server(host, port)
    for address in shown_addresses(host):
        print(f"http://{address}:{port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
