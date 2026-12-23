import json
import os
import re
import secrets
import threading
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests


PASSWORD = os.environ.get("TRADER_PASSWORD")
EXPIRE_DATE = date(2027, 2, 1)
BASE = "https://fapi.binance.com"
TIMEOUT = 10
SESSION_TTL = 12 * 60 * 60
COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "1") != "0"
STATIC_DIR = Path(__file__).parent / "static"
sessions = {}
sessions_lock = threading.Lock()

if not PASSWORD:
    raise RuntimeError("Set the TRADER_PASSWORD environment variable.")


def is_active():
    return datetime.now(timezone.utc).date() <= EXPIRE_DATE


def binance_json(path, params=None):
    response = requests.get(f"{BASE}{path}", params=params, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


class Handler(BaseHTTPRequestHandler):
    def send_body(self, status, body, content_type="application/json; charset=utf-8",
                  extra_headers=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; connect-src 'self'; img-src 'self' data:; "
            "style-src 'self' 'unsafe-inline'; script-src 'self'; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
        )
        for name, value in (extra_headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status, data, extra_headers=None):
        self.send_body(
            status,
            json.dumps(data, ensure_ascii=False),
            extra_headers=extra_headers,
        )

    def read_json(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if length < 1 or length > 2048:
            return None
        try:
            return json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None

    def session_token(self):
        for part in self.headers.get("Cookie", "").split(";"):
            key, separator, value = part.strip().partition("=")
            if separator and key == "jwd_session":
                return value
        return None

    def has_session(self):
        token = self.session_token()
        if not token:
            return False
        now = datetime.now(timezone.utc)
        with sessions_lock:
            expiry = sessions.get(token)
            if expiry is None:
                return False
            if expiry <= now:
                sessions.pop(token, None)
                return False
        return True

    def cookie(self, token, max_age):
        secure = "; Secure" if COOKIE_SECURE else ""
        return (
            f"jwd_session={token}; Path=/; HttpOnly; SameSite=Strict"
            f"; Max-Age={max_age}{secure}"
        )

    def do_GET(self):
        path = urlparse(self.path)
        if path.path == "/":
            try:
                content = (STATIC_DIR / "index.html").read_bytes()
            except OSError:
                self.send_json(500, {"error": "Page unavailable"})
                return
            self.send_body(200, content, "text/html; charset=utf-8")
            return
        if path.path == "/app.js":
            try:
                content = (STATIC_DIR / "app.js").read_bytes()
            except OSError:
                self.send_json(500, {"error": "Page unavailable"})
                return
            self.send_body(200, content, "text/javascript; charset=utf-8")
            return

        if path.path == "/api/status":
            self.send_json(200, {"active": is_active()})
            return

        if path.path.startswith("/api/"):
            if not is_active():
                self.send_json(403, {"error": "EXPIRED"})
                return
            if not self.has_session():
                self.send_json(401, {"error": "Login required"})
                return
            self.handle_api(path.path, parse_qs(path.query))
            return
        self.send_json(404, {"error": "Not found"})

    def handle_api(self, path, query):
        try:
            if path == "/api/funding-info":
                data = binance_json("/fapi/v1/fundingInfo")
            elif path == "/api/premium-index":
                symbol = query.get("symbol", [""])[0].upper()
                if not re.fullmatch(r"[A-Z0-9]{2,30}", symbol):
                    self.send_json(400, {"error": "Invalid symbol"})
                    return
                data = binance_json("/fapi/v1/premiumIndex", {"symbol": symbol})
            elif path == "/api/klines":
                symbol = query.get("symbol", [""])[0].upper()
                interval = query.get("interval", [""])[0]
                limit = query.get("limit", ["30"])[0]
                if not re.fullmatch(r"[A-Z0-9]{2,30}", symbol):
                    self.send_json(400, {"error": "Invalid symbol"})
                    return
                if interval not in {"2h", "4h"} or limit not in {"2", "30"}:
                    self.send_json(400, {"error": "Invalid candle request"})
                    return
                data = binance_json(
                    "/fapi/v1/klines",
                    {"symbol": symbol, "interval": interval, "limit": limit},
                )
            else:
                self.send_json(404, {"error": "Not found"})
                return
        except requests.RequestException:
            self.send_json(502, {"error": "Binance request failed"})
            return
        self.send_json(200, data)

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/login":
            if not is_active():
                self.send_json(403, {"error": "EXPIRED"})
                return
            payload = self.read_json()
            supplied = payload.get("password") if isinstance(payload, dict) else None
            if not isinstance(supplied, str) or not secrets.compare_digest(
                supplied.strip().upper(), PASSWORD.upper()
            ):
                self.send_json(401, {"error": "Wrong password"})
                return
            token = secrets.token_urlsafe(32)
            with sessions_lock:
                sessions[token] = datetime.now(timezone.utc) + timedelta(
                    seconds=SESSION_TTL
                )
            self.send_json(
                200,
                {"ok": True},
                {"Set-Cookie": self.cookie(token, SESSION_TTL)},
            )
            return
        if path == "/api/logout":
            token = self.session_token()
            if token:
                with sessions_lock:
                    sessions.pop(token, None)
            self.send_json(
                200,
                {"ok": True},
                {"Set-Cookie": self.cookie("", 0)},
            )
            return
        self.send_json(404, {"error": "Not found"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"Web app listening on port {port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
