"""Serve bundled UI assets on a ready loopback socket without DNS lookups."""

from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from threading import Thread
from urllib.parse import quote


class _Server(ThreadingHTTPServer):
    def server_bind(self):
        # The HTTPServer implementation performs reverse DNS before listening.
        TCPServer.server_bind(self)
        self.server_name = "localhost"
        self.server_port = self.server_address[1]


class _Assets(SimpleHTTPRequestHandler):
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript",
        ".css": "text/css",
    }

    def log_message(self, *_):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; font-src 'self'; frame-src 'self' about:; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
        )
        super().end_headers()

    def send_head(self):
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            self.send_error(403)
            return None
        target = Path(self.translate_path(self.path)).resolve()
        if not target.is_relative_to(Path(self.directory).resolve()):
            self.send_error(404)
            return None
        return super().send_head()

    def list_directory(self, path):
        self.send_error(404)
        return None


@contextmanager
def serve_assets(index: Path):
    root = index.resolve().parent
    with _Server(("127.0.0.1", 0), partial(_Assets, directory=str(root))) as server:
        worker = Thread(target=server.serve_forever, daemon=True, name="harns-assets")
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/{quote(index.name)}"
        finally:
            server.shutdown()
            worker.join()
