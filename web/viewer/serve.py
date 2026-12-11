#!/usr/bin/env python3
"""Local HTTP server for the Skeletal Biomechanics 3D Viewer.

Serves the project root directory so that:
  http://127.0.0.1:<port>/web/viewer/index.html
resolves relative paths ../../data/skeletal_metrics.csv and ../../data/meshes/*.stl
cleanly without CORS issues or external dependencies.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import mimetypes
import socketserver
import sys
from pathlib import Path


class ViewerRequestHandler(http.server.SimpleHTTPRequestHandler):
    """Static file handler with explicit MIME types and no-cache headers."""

    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "application/javascript; charset=utf-8",
        ".mjs": "application/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".html": "text/html; charset=utf-8",
        ".csv": "text/csv; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".svg": "image/svg+xml",
        ".stl": "application/octet-stream",
        ".obj": "text/plain; charset=utf-8",
    }

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        if not getattr(self.server, "quiet", False):
            super().log_message(format, *args)


class ReusableThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Serve the skeletal biomechanics workspace root for the local Three.js viewer."
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Bind address (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port to listen on (default: 8000)",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Optional workspace root directory (defaults to project root two levels above web/viewer/)",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress per-request access logs",
    )
    args = parser.parse_args()

    mimetypes.init()
    project_root = (
        args.root.resolve()
        if args.root is not None
        else Path(__file__).resolve().parents[2]
    )

    handler_cls = functools.partial(ViewerRequestHandler, directory=str(project_root))
    server = ReusableThreadingHTTPServer((args.host, args.port), handler_cls)
    server.quiet = args.quiet

    viewer_url = f"http://{args.host}:{args.port}/web/viewer/index.html"
    print(f"Serving workspace root: {project_root}", flush=True)
    print(f"Skeletal Biomechanics Viewer: {viewer_url}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down viewer server.", flush=True)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
