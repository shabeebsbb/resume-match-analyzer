#!/usr/bin/env python3
"""Zero-dependency HTTP server and REST API for Resume Match Analyzer.

Run:
    python3 server.py
    python3 server.py --port 8080
"""

from __future__ import annotations

import argparse
import base64
import binascii
import json
import mimetypes
import os
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from analyzer import ExtractionError, analyze_resume, extract_text_from_bytes

BASE_DIR = Path(__file__).resolve().parent
PUBLIC_DIR = BASE_DIR / "public"
MAX_JSON_BODY = 16 * 1024 * 1024  # 16 MB (allows base64-encoded 10 MB uploads)

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")


class ResumeAnalyzerHandler(BaseHTTPRequestHandler):
    """Serves static UI files and JSON analysis/extraction endpoints."""

    server_version = "ResumeMatchAnalyzer/1.0"

    def log_message(self, fmt: str, *args) -> None:  # noqa: A002
        sys.stderr.write(f"[{self.log_date_time_string()}] {fmt % args}\n")

    def _send_json(self, status: int, payload: dict) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict:
        raw_len = self.headers.get("Content-Length")
        if raw_len is None:
            raise ValueError("Missing Content-Length header.")
        try:
            length = int(raw_len)
        except ValueError as exc:
            raise ValueError("Invalid Content-Length header.") from exc
        if length <= 0:
            raise ValueError("Request body is empty.")
        if length > MAX_JSON_BODY:
            raise ValueError("Request body exceeds maximum allowed size (16 MB).")

        body = self.rfile.read(length)
        try:
            parsed = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"Invalid JSON payload: {exc}") from exc
        if not isinstance(parsed, dict):
            raise ValueError("JSON payload must be an object.")
        return parsed

    def _serve_static(self, req_path: str) -> None:
        if req_path in ("", "/"):
            target = PUBLIC_DIR / "index.html"
        else:
            candidate = (PUBLIC_DIR / req_path.lstrip("/")).resolve()
            # Prevent path traversal outside public/.
            try:
                candidate.relative_to(PUBLIC_DIR.resolve())
            except ValueError:
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Forbidden path."})
                return
            target = candidate

        if target.is_dir():
            target = target / "index.html"

        if not target.exists() or not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Resource not found."})
            return

        content_type, _ = mimetypes.guess_type(str(target))
        content_type = content_type or "application/octet-stream"
        if content_type.startswith(("text/", "application/javascript")):
            content_type += "; charset=utf-8"

        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            self._send_json(
                HTTPStatus.OK,
                {"status": "ok", "service": "resume-match-analyzer", "version": "1.0.0"},
            )
            return
        self._serve_static(parsed.path)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)

        if parsed.path == "/api/analyze":
            try:
                payload = self._read_json()
                resume_text = payload.get("resume_text", "")
                jd_text = payload.get("job_description", "")
                if not isinstance(resume_text, str) or not isinstance(jd_text, str):
                    raise ValueError("'resume_text' and 'job_description' must be strings.")
                result = analyze_resume(resume_text, jd_text)
                self._send_json(HTTPStatus.OK, result)
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except Exception as exc:  # pragma: no cover
                self._send_json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"error": f"Analysis failed unexpectedly: {exc}"},
                )
            return

        if parsed.path == "/api/extract":
            try:
                payload = self._read_json()
                filename = payload.get("filename", "upload.txt")
                content_b64 = payload.get("content_base64", "")
                if not isinstance(filename, str) or not isinstance(content_b64, str):
                    raise ValueError("'filename' and 'content_base64' must be strings.")
                # Strip optional data URL prefix.
                if "," in content_b64 and content_b64.startswith("data:"):
                    content_b64 = content_b64.split(",", 1)[1]
                try:
                    raw_bytes = base64.b64decode(content_b64, validate=True)
                except (binascii.Error, ValueError) as exc:
                    raise ValueError("Invalid base64 file content.") from exc
                extracted = extract_text_from_bytes(filename, raw_bytes)
                self._send_json(HTTPStatus.OK, extracted)
            except (ExtractionError, ValueError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except Exception as exc:  # pragma: no cover
                self._send_json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"error": f"File extraction failed: {exc}"},
                )
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "API endpoint not found."})


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Resume Match Analyzer web server.")
    parser.add_argument(
        "--host",
        default=os.environ.get("HOST", "127.0.0.1"),
        help="Host interface to bind (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("PORT", "8000")),
        help="Port number to listen on (default: 8000)",
    )
    args = parser.parse_args()

    if not PUBLIC_DIR.exists():
        sys.exit(f"Error: static UI directory not found at {PUBLIC_DIR}")

    server = ThreadingHTTPServer((args.host, args.port), ResumeAnalyzerHandler)
    print(f"Resume Match Analyzer running at http://{args.host}:{args.port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

