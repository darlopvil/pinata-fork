"""HTTP sidecar for Pinata.

Sends Pinata's requests to Pinterest with a browser's TLS and HTTP/2
fingerprint (curl_cffi / curl-impersonate) instead of Go's, which no browser
has. Pinata chooses every header and their order; the sidecar only changes how
the connection looks.

Protocol: POST /fetch with JSON {"url", "method", "headers": [[name, value],
...], "body": base64, "client"}. Answer: JSON {"status", "headers": [[name,
value], ...], "body": base64}, or {"error"} with HTTP 502. Headers travel as a
list, so repeated ones (Set-Cookie) keep apart, and bodies as base64, byte for
byte.

A browser keeps its connections to a site open and sends every request over
them; it doesn't connect anew for each one. The sidecar does the same: each
client Pinata names ("guest", "account": two browsers) keeps its own
connections, which no other client's requests use. Cookies are Pinata's to
send; the sidecar keeps none.
"""

import base64
import json
import os
import re
import threading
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

# Connections each client keeps open at most, as sessions: a session carries
# one request at a time, so concurrent requests of a client use several, as
# a browser opens several connections to a host under load.
MAX_SESSIONS = int(os.environ.get("MAX_SESSIONS", "4"))
CLIENT_NAME = re.compile(r"[a-z]{1,16}")

# The body is returned already decoded, so these no longer describe it.
DROPPED_RESPONSE_HEADERS = {"content-encoding", "content-length", "transfer-encoding"}


def url_allowed(url):
    """Only HTTPS to Pinterest: the sidecar must not work as an open proxy."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    return parts.scheme == "https" and any(
        host == allowed or host.endswith("." + allowed) for allowed in ALLOWED_HOSTS
    )


class Pool:
    """A client's sessions: idle ones are reused, newest first, so that a
    client mostly talks over one connection, as a browser does."""

    def __init__(self):
        self.lock = threading.Lock()
        self.idle = []
        self.count = 0
        self.free = threading.Condition(self.lock)

    def take(self):
        with self.lock:
            while not self.idle and self.count >= MAX_SESSIONS:
                self.free.wait()
            if self.idle:
                return self.idle.pop()
            self.count += 1
        # Its own curl handle, whichever thread uses it: a thread-local one
        # (the default) would connect anew from each request's thread.
        return requests.Session(impersonate=IMPERSONATE, default_headers=False, use_thread_local_curl=False)

    def give(self, session, broken):
        with self.lock:
            if broken:
                self.count -= 1
            else:
                self.idle.append(session)
            self.free.notify()
        if broken:
            session.close()


POOLS = {}
POOLS_LOCK = threading.Lock()


def pool(client):
    with POOLS_LOCK:
        if client not in POOLS:
            POOLS[client] = Pool()
        return POOLS[client]


def fetch(request):
    url = request.get("url") or ""
    if not url_allowed(url):
        raise ValueError("host not allowed")
    client = request.get("client") or "default"
    if not isinstance(client, str) or not CLIENT_NAME.fullmatch(client):
        raise ValueError("bad client name")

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

    clients = pool(client)
    session = clients.take()
    broken = True
    try:
        # The session's options apply to its next request; it carries one
        # at a time.
        session.curl_options = {CurlOpt.HTTPHEADER_ORDER: ",".join(order)}
        response = session.request(
            request.get("method") or "GET",
            url,
            headers=headers,
            data=body or None,
            accept_encoding=accept_encoding,
            allow_redirects=False,  # Pinata reads Pinterest's redirects itself.
            timeout=TIMEOUT,
            discard_cookies=True,  # cookies are Pinata's: the session keeps none
        )
        broken = False
    finally:
        clients.give(session, broken)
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
