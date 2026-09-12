"""Local-only HTTP server. No account, upload, or official test emulation."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json

from .engine import InterfaceClosed
from .protocol import MAX_BODY, PATHS


def make_server(session, port=2027):
    class Handler(BaseHTTPRequestHandler):
        # Explicit connection close simplifies completed-request framing.
        protocol_version = "HTTP/1.0"

        def log_message(self, *args):
            pass

        def __getattr__(self, name):
            if name.startswith("do_"):
                return self.handle_action
            raise AttributeError(name)

        def handle_action(self):
            self.connection.settimeout(5)
            if session.state == "ended":
                self.close_connection = True
                return
            if self.path not in PATHS:
                status, response = session.rejection(404)
            elif self.command != "POST":
                status, response = session.rejection(405)
            elif self.headers.get("Transfer-Encoding") is not None:
                status, response = session.rejection(415)
            else:
                lengths = self.headers.get_all("Content-Length", [])
                if len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit():
                    status, response = session.rejection(400)
                elif len(lengths[0].lstrip("0")) > 5 or int(lengths[0]) > MAX_BODY:
                    status, response = session.rejection(413)
                elif len(self.headers.get_all("Content-Type", [])) != 1 or len(self.headers.get_all("Content-Encoding", [])) > 1:
                    status, response = session.rejection(415)
                else:
                    size = int(lengths[0])
                    try:
                        body = self.rfile.read(size)
                        if len(body) != size:
                            self.close_connection = True
                            return
                        status, response = session.dispatch(self.path, body, self.command,
                                                            self.headers.get("Content-Type", ""),
                                                            self.headers.get("Content-Encoding"))
                    except (InterfaceClosed, OSError):
                        self.close_connection = True
                        return
            encoded = json.dumps(response, allow_nan=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.send_header("Connection", "close")
            self.end_headers()
            if self.command != "HEAD":
                try:
                    self.wfile.write(encoded)
                except (OSError, BrokenPipeError):
                    pass

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = False
    return server
