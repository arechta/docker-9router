#!/usr/bin/env python3
"""Connect a Cursor account to 9router through a browser login.

Cursor's own CLI login: open a link, approve it in the browser, then this script
collects the session and hands it to 9router. The token is never printed or
written to a file here; 9router stores it in its database.

Usage: python3 -I cursor-login.py [--env PATH_TO_9ROUTER_ENV]
"""

import argparse
import base64
import getpass
import hashlib
import http.cookiejar
import json
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path

LOGIN_URL = "https://cursor.com/loginDeepControl"
POLL_URL = "https://api2.cursor.sh/auth/poll"
DEFAULT_ENV = str(Path(__file__).resolve().parent.parent / "quadlet" / "9router.env")
WAIT_SECONDS = 15 * 60


def b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def read_env(path: str) -> dict[str, str]:
    values = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            key, sep, value = line.strip().partition("=")
            if sep and not key.startswith("#"):
                values[key] = value
    return values


class Router:
    def __init__(self, base: str) -> None:
        self.base = base
        jar = urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        self.opener = urllib.request.build_opener(jar)

    def call(self, path: str, body: dict | None = None) -> tuple[int, dict]:
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(
            self.base + path, data=data, headers={"Content-Type": "application/json"}
        )
        try:
            with self.opener.open(request, timeout=20) as reply:
                return reply.status, json.loads(reply.read() or b"{}")
        except urllib.error.HTTPError as error:
            try:
                return error.code, json.loads(error.read() or b"{}")
            except ValueError:
                return error.code, {}


def wait_for_session(poll_url: str, login_id: str, verifier: str) -> dict | None:
    query = urllib.parse.urlencode({"uuid": login_id, "verifier": verifier})
    deadline = time.monotonic() + WAIT_SECONDS
    delay, failures = 1.0, 0
    while time.monotonic() < deadline:
        time.sleep(delay)
        try:
            with urllib.request.urlopen(f"{poll_url}?{query}", timeout=20) as reply:
                return json.loads(reply.read())
        except urllib.error.HTTPError as error:
            if error.code != 404:  # 404 = not approved yet
                print(f"Cursor menolak permintaan login (HTTP {error.code}).")
                return None
            failures = 0
        except (OSError, ValueError):
            failures += 1
            if failures >= 5:
                print("Tidak bisa menghubungi server Cursor.")
                return None
        delay = min(delay * 1.2, 5.0)
    print("Waktu habis (15 menit). Jalankan ulang script ini.")
    return None


def expiry(token: str) -> str:
    try:
        part = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        return datetime.fromtimestamp(claims["exp"]).strftime("%Y-%m-%d %H:%M")
    except (IndexError, KeyError, ValueError, TypeError):
        return "tidak diketahui"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", default=DEFAULT_ENV, help="9router settings file")
    parser.add_argument("--poll-url", default=POLL_URL, help=argparse.SUPPRESS)
    options = parser.parse_args()

    env = read_env(options.env)
    router = Router(f"http://127.0.0.1:{env.get('PORT', '9090')}")
    password = env.get("INITIAL_PASSWORD") or getpass.getpass("Password dashboard 9router: ")
    status, _ = router.call("/api/auth/login", {"password": password})
    if status != 200:
        print(f"Login ke dashboard 9router gagal (HTTP {status}).")
        return 1

    verifier = b64url(secrets.token_bytes(32))
    login_id = str(uuid.uuid4())
    query = urllib.parse.urlencode(
        {
            "challenge": b64url(hashlib.sha256(verifier.encode()).digest()),
            "uuid": login_id,
            "mode": "login",
            "redirectTarget": "cli",
        }
    )
    print("Buka link ini di browser yang sudah login ke Cursor, lalu setujui:\n")
    print(f"{LOGIN_URL}?{query}\n")
    print("Menunggu persetujuan (maksimal 15 menit)...", flush=True)

    session = wait_for_session(options.poll_url, login_id, verifier)
    if not session:
        return 1
    token = session.get("accessToken") or ""
    if not token:
        print("Cursor tidak mengirim token.")
        return 1

    status, reply = router.call(
        "/api/oauth/cursor/import",
        {
            "accessToken": token,
            "refreshToken": session.get("refreshToken"),
            "machineId": str(uuid.uuid4()),
        },
    )
    if status != 200 or not reply.get("success"):
        print(f"9router menolak token (HTTP {status}).")
        return 1
    print(f"Berhasil: Cursor terhubung ke 9router. Token berlaku sampai {expiry(token)}.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nDibatalkan.")
        sys.exit(130)
