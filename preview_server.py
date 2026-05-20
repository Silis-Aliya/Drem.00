from __future__ import annotations

import argparse
import html
import json
import mimetypes
import os
import posixpath
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse


ROOT = Path(__file__).resolve().parent
DEFAULT_FILE = Path("my_work") / "home_screen_two_custom_widgets_preview (3).html"


def safe_path(relative_url_path: str) -> Path | None:
    relative_url_path = unquote(relative_url_path)
    relative_url_path = posixpath.normpath(relative_url_path).lstrip("/")
    candidate = (ROOT / relative_url_path).resolve()
    if candidate == ROOT or ROOT in candidate.parents:
        return candidate
    return None


def file_mtime(path: Path) -> float:
    try:
      return path.stat().st_mtime
    except OSError:
      return 0.0


class PreviewHandler(BaseHTTPRequestHandler):
    server_version = "CleanPreview/1.0"

    def log_message(self, format: str, *args: object) -> None:
        return

    @property
    def target_file(self) -> Path:
        return self.server.target_file  # type: ignore[attr-defined]

    def send_text(self, body: str, content_type: str = "text/html; charset=utf-8") -> None:
        data = body.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_not_found(self) -> None:
        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path in ("/", "/preview"):
            self.serve_preview()
            return

        if path == "/events":
            self.serve_events()
            return

        if path.startswith("/file/"):
            self.serve_file(path[len("/file/"):])
            return

        self.send_not_found()

    def serve_preview(self) -> None:
        relative = self.target_file.relative_to(ROOT).as_posix()
        title = html.escape(self.target_file.name)
        iframe_src = "/file/" + quote(relative, safe="/()")
        body = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Preview - {title}</title>
  <style>
    html, body {{
      width: 100%;
      height: 100%;
      margin: 0;
      background: #eae6ea;
      overflow: hidden;
    }}

    iframe {{
      width: 100%;
      height: 100%;
      border: 0;
      display: block;
      background: white;
    }}
  </style>
</head>
<body>
  <iframe id="preview-frame" src="{iframe_src}" title="{title}"></iframe>
  <script>
    const frame = document.getElementById("preview-frame");
    const source = new EventSource("/events");
    source.addEventListener("reload", () => {{
      const url = new URL(frame.src, location.href);
      url.searchParams.set("_t", Date.now().toString());
      frame.src = url.toString();
    }});
  </script>
</body>
</html>"""
        self.send_text(body)

    def serve_events(self) -> None:
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "keep-alive")
        self.end_headers()

        last_mtime = file_mtime(self.target_file)
        while True:
            time.sleep(0.5)
            current_mtime = file_mtime(self.target_file)
            try:
                if current_mtime != last_mtime:
                    last_mtime = current_mtime
                    self.wfile.write(b"event: reload\ndata: changed\n\n")
                else:
                    self.wfile.write(b": heartbeat\n\n")
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                break

    def serve_file(self, relative_url_path: str) -> None:
        path = safe_path(relative_url_path)
        if path is None or not path.is_file():
            self.send_not_found()
            return

        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        data = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Serve a clean iframe preview without injecting scripts into the UI.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8766, type=int)
    parser.add_argument("--file", default=str(DEFAULT_FILE))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    target_file = (ROOT / args.file).resolve()
    if not target_file.is_file():
        raise SystemExit(f"Target file does not exist: {target_file}")
    if ROOT not in target_file.parents:
        raise SystemExit("Target file must be inside this workspace.")

    server = ThreadingHTTPServer((args.host, args.port), PreviewHandler)
    server.target_file = target_file  # type: ignore[attr-defined]
    print(json.dumps({
        "preview": f"http://{args.host}:{args.port}/preview",
        "file": str(target_file),
    }, ensure_ascii=False), flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
