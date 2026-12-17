"""HTTP sidecar for Pinata.

Sends Pinata's requests to Pinterest with a browser's TLS and HTTP/2
fingerprint (curl_cffi / curl-impersonate) instead of Go's, which no browser
has. Pinata chooses every header and their order; the sidecar only changes how
the connection looks.

Protocol: POST /fetch with JSON {"url", "method", "headers": [[name, value],
...], "body": base64}. Answer: JSON {"status", "headers": [[name, value], ...],
"body": base64}, or {"error"} with HTTP 502. Headers travel as a list, so
repeated ones (Set-Cookie) keep apart, and bodies as base64, byte for byte.
"""

import base64
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from curl_cffi import requests
from curl_cffi.const import CurlOpt

IMPERSONATE = os.environ.get("IMPERSONATE", "firefox160")
ALLOWED_HOSTS = [
    host.strip().lower()
    for host in os.environ.get("ALLOWED_HOSTS", "pinterest.com").split(",")
    if host.strip()
]
TIMEOUT = float(os.environ.get("TIMEOUT", "30"))
PORT = int(os.environ.get("PORT", "35358"))
MAX_REQUEST = 2 << 20  # Pinata's requests are small: query strings and form bodies

# The body is returned already decoded, so these no longer describe it.
DROPPED_RESPONSE_HEADERS = {"content-encoding", "content-length", "transfer-encoding"}


def url_allowed(url):
    """Only HTTPS to Pinterest: the sidecar must not work as an open proxy."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    return parts.scheme == "https" and any(
        host == allowed or host.endswith("." + allowed) for allowed in ALLOWED_HOSTS
    )


def fetch(request):
    url = request.get("url") or ""
    if not url_allowed(url):
        raise ValueError("host not allowed")

    # Pinata chooses every header, in its order: without HTTPHEADER_ORDER,
    # curl-impersonate would put the ones its profile knows first.
    # accept-encoding goes through curl so that it can decode what it asks for.
    accept_encoding = None
    headers = []
    order = ["host"]
    for name, value in request.get("headers") or []:
        order.append(name.lower())
        if name.lower() == "accept-encoding":
            accept_encoding = value
        else:
            headers.append((name, value))
    body = base64.b64decode(request.get("body") or "")

    response = requests.request(
        request.get("method") or "GET",
        url,
        headers=headers,
        data=body or None,
        impersonate=IMPERSONATE,
        default_headers=False,
        accept_encoding=accept_encoding,
        allow_redirects=False,  # Pinata reads Pinterest's redirects itself.
        timeout=TIMEOUT,
        curl_options={CurlOpt.HTTPHEADER_ORDER: ",".join(order)},
    )
    return {
        "status": response.status_code,
        "headers": [
            [name, value]
            for name, value in response.headers.multi_items()
            if name.lower() not in DROPPED_RESPONSE_HEADERS
        ],
        "body": base64.b64encode(response.content).decode("ascii"),
    }


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/fetch":
            return self.answer(404, {"error": "not found"})
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_REQUEST:
            return self.answer(413, {"error": "request too large"})
        try:
            result = fetch(json.loads(self.rfile.read(length)))
        except Exception as error:  # noqa: BLE001 - reported to Pinata as a failed request
            return self.answer(502, {"error": f"{type(error).__name__}: {error}"})
        return self.answer(200, result)

    def do_GET(self):
        if self.path == "/health":
            return self.answer(200, {"ok": True, "impersonate": IMPERSONATE})
        return self.answer(404, {"error": "not found"})

    def answer(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):
        # Request lines would show what was searched: nothing is logged.
        pass


if __name__ == "__main__":
    print(f"pinata-sidecar on :{PORT}, impersonating {IMPERSONATE}, hosts {ALLOWED_HOSTS}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
