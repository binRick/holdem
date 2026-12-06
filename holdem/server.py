"""Local read-only broadcast server. Never serves raw decision logs or directories."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

WEB = Path(__file__).resolve().parent.parent / "web"


def serve(tape, port=8741, host="127.0.0.1"):
    tape = Path(tape).resolve()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            route = urlparse(self.path).path
            files = {
                "/": (WEB / "index.html", "text/html; charset=utf-8"),
                "/style.css": (WEB / "style.css", "text/css; charset=utf-8"),
                "/app.js": (WEB / "app.js", "text/javascript; charset=utf-8"),
                "/api/match": (tape, "application/json"),
                "/api/episode": (
                    tape.parent / "episode.md",
                    "text/markdown; charset=utf-8",
                ),
            }
            if route not in files or not files[route][0].is_file():
                self.send_error(404)
                return
            path, mime = files[route]
            data = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
            )
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer((host, port), Handler)
    print(
        f"Hold’em Lab: http://{host}:{server.server_port} (Ctrl-C to stop)", flush=True
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
