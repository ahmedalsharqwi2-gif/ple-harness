"""Local sanitizing proxy between Pi and the model endpoint.

Pi sends OpenAI request fields that some OpenAI-compatible endpoints reject
(for example Google's Gemini endpoint answers 400 "Unknown name \"store\"").
This proxy listens on 127.0.0.1 inside the serve container, drops the fields
the upstream refuses, and streams the upstream response back unchanged.

It is stdlib only, so it adds nothing to the build.
"""

import http.server
import json
import os
import re
import threading
import urllib.error
import urllib.request

# Fields known to be refused by strict OpenAI-compatible endpoints.
STRIP = ("store", "metadata", "service_tier")
# `Unknown name "store": Cannot find field.`
UNKNOWN_FIELD = re.compile(r'Unknown name \\?"([A-Za-z0-9_.]+)\\?"')
MAX_RETRIES = 6
CHUNK = 64 * 1024


def _upstream() -> str:
  return os.environ["MODEL_BASE_URL"].rstrip("/")


def _post(url: str, body: bytes, headers: dict[str, str]):
  request = urllib.request.Request(url, data=body, headers=headers, method="POST")
  return urllib.request.urlopen(request, timeout=1800)


class Handler(http.server.BaseHTTPRequestHandler):
  protocol_version = "HTTP/1.1"

  def log_message(self, *args):  # keep the serve log clean
    pass

  def _target(self) -> str:
    # Pi calls <baseUrl>/chat/completions where baseUrl is http://127.0.0.1:<port>/v1
    path = self.path
    if path.startswith("/v1"):
      path = path[3:]
    return _upstream() + path

  def do_POST(self):  # noqa: N802
    length = int(self.headers.get("Content-Length") or 0)
    raw = self.rfile.read(length)
    headers = {
        "Content-Type": self.headers.get("Content-Type", "application/json"),
        "Accept": self.headers.get("Accept", "application/json"),
    }
    if self.headers.get("Authorization"):
      headers["Authorization"] = self.headers["Authorization"]

    body = raw
    try:
      payload = json.loads(raw)
    except (ValueError, TypeError):
      payload = None
    if isinstance(payload, dict):
      for field in STRIP:
        payload.pop(field, None)
      body = json.dumps(payload).encode()

    url = self._target()
    response = None
    for _ in range(MAX_RETRIES):
      try:
        response = _post(url, body, headers)
        break
      except urllib.error.HTTPError as error:
        detail = error.read()
        match = UNKNOWN_FIELD.search(detail.decode("utf-8", "replace"))
        if (
            error.code == 400
            and match
            and isinstance(payload, dict)
            and match.group(1) in payload
        ):
          payload.pop(match.group(1), None)
          body = json.dumps(payload).encode()
          continue
        self._relay_error(error.code, detail)
        return
      except urllib.error.URLError as error:
        self._relay_error(502, str(error).encode())
        return

    if response is None:
      self._relay_error(502, b"upstream unreachable")
      return

    self.send_response(response.status)
    self.send_header(
        "Content-Type", response.headers.get("Content-Type", "application/json")
    )
    self.send_header("Transfer-Encoding", "chunked")
    self.end_headers()
    while True:
      chunk = response.read(CHUNK)
      if not chunk:
        break
      self.wfile.write(b"%X\r\n%s\r\n" % (len(chunk), chunk))
      self.wfile.flush()
    self.wfile.write(b"0\r\n\r\n")
    self.wfile.flush()

  def _relay_error(self, status: int, detail: bytes) -> None:
    self.send_response(status)
    self.send_header("Content-Type", "application/json")
    self.send_header("Content-Length", str(len(detail)))
    self.end_headers()
    self.wfile.write(detail)

  def do_GET(self):  # noqa: N802
    # /models and health probes: forward without a body.
    url = self._target()
    headers = {}
    if self.headers.get("Authorization"):
      headers["Authorization"] = self.headers["Authorization"]
    try:
      response = urllib.request.urlopen(
          urllib.request.Request(url, headers=headers), timeout=120
      )
      payload = response.read()
      self.send_response(response.status)
      self.send_header("Content-Type", "application/json")
      self.send_header("Content-Length", str(len(payload)))
      self.end_headers()
      self.wfile.write(payload)
    except urllib.error.HTTPError as error:
      self._relay_error(error.code, error.read())
    except urllib.error.URLError as error:
      self._relay_error(502, str(error).encode())


def start() -> str:
  """Starts the proxy on a free local port and returns its base URL."""
  server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
  threading.Thread(target=server.serve_forever, daemon=True).start()
  return "http://127.0.0.1:%d/v1" % server.server_address[1]
