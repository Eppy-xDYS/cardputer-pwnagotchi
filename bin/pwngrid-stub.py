#!/usr/bin/env python3
# Minimal localhost stand-in for pwngrid-peer API so pwnagotchi advertisement
# POSTs to 127.0.0.1:8666 succeed quietly. No radio, no broadcast. 127.0.0.1 only.
from http.server import BaseHTTPRequestHandler, HTTPServer

class H(BaseHTTPRequestHandler):
    def _ok(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b"{}")
    def do_GET(self):
        self._ok()
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n:
            self.rfile.read(n)
        self._ok()
    def log_message(self, *a):
        pass

if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 8666), H).serve_forever()
