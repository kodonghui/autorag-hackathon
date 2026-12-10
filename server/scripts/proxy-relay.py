#!/usr/bin/env python3
"""Private dev-only TCP↔Unix socket relay; no request or credential logging."""
import os, socket, socketserver, sys, threading
from pathlib import Path

class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        if MODE == "host":
            peer = socket.create_connection(("127.0.0.1", 18765), timeout=10)
        else:
            peer = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            peer.connect(SOCKET)
        peer.settimeout(None)
        def pipe(a, b):
            try:
                while chunk := a.recv(65536):
                    b.sendall(chunk)
            except (OSError, ConnectionError):
                pass
            finally:
                try: b.shutdown(socket.SHUT_WR)
                except OSError: pass
        with peer:
            t = threading.Thread(target=pipe, args=(self.request, peer), daemon=True)
            t.start()
            pipe(peer,self.request)
            t.join()
class TCP(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True
class UNIX(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True
    def handle_error(self,*args): pass
TCP.handle_error = lambda *args: None
MODE, SOCKET = sys.argv[1:3]
if MODE == "host":
    p = Path(SOCKET)
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    # Never unlink an active relay: fail and leave the owner undisturbed.
    if p.exists():
        probe=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        try:
            probe.connect(SOCKET)
        except ConnectionRefusedError:
            p.unlink()
        else:
            raise SystemExit("relay already running")
        finally: probe.close()
    os.umask(0o077)
    with UNIX(SOCKET,Handler) as server:
        try: server.serve_forever()
        finally: p.unlink(missing_ok=True)
elif MODE == "container":
    with TCP(("127.0.0.1",18765),Handler) as server: server.serve_forever()
else: raise SystemExit("unknown relay mode")
