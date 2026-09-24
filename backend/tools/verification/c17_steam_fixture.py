"""Serve exactly one public, synthetic C17 page on the existing test origin."""

from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/offline-steam-product/1145360":
            self.send_error(404)
            return
        repository = Path(__file__).resolve().parents[3]
        body = (repository / "webextension/test-fixtures/c17-page.html").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        del format, args


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 4179), Handler).serve_forever()
