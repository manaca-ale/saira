"""Servidor HTTP estático SPA local (127.0.0.1) para servir services/frontend/dist sem backend."""
import http.server
import socketserver
import sys
from pathlib import Path
from urllib.parse import urlsplit

DIST = Path(__file__).resolve().parents[2] / "services" / "frontend" / "dist"


class SPAHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DIST), **kwargs)

    def do_GET(self):
        path = urlsplit(self.path).path
        target = DIST / path.lstrip("/")
        if path != "/" and not target.is_file():
            self.path = "/index.html"
        return super().do_GET()

    def log_message(self, format, *args):
        pass


class ReusableTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    porta = int(sys.argv[1]) if len(sys.argv) > 1 else 4173
    if not (DIST / "index.html").is_file():
        sys.exit(f"Build ausente em {DIST}. Rode npm run build em services/frontend.")
    with ReusableTCPServer(("127.0.0.1", porta), SPAHandler) as httpd:
        print(f"SAIRA SPA em http://127.0.0.1:{porta}", flush=True)
        httpd.serve_forever()
