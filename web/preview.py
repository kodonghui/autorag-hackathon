"""Standalone mock preview. No credentials; no external requests."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit
import os
import sys

ROUTES = {"/", "/draft", "/review", "/inquiries", "/handover", "/chat", "/versions"}

class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if urlsplit(self.path).path in ROUTES:
            self.path = "/index.html"
        super().do_GET()

if __name__ == "__main__":
    os.chdir(Path(__file__).parent)
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 8765), Handler).serve_forever()
