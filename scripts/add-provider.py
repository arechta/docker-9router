#!/usr/bin/env python3
"""Add an AI platform and its API key to 9router. The key is typed hidden.

  add-provider.py                      ask for everything
  add-provider.py inferway             use a preset from providers.json
  add-provider.py --builtin openrouter platform that 9router already knows
  add-provider.py --name Foo --prefix foo --base-url https://api.foo.com/v1

Options: --type openai|anthropic, --api chat|responses, --save (keep as preset),
--test-model ID (send one tiny request; may cost a little), --list.
"""

import argparse
import getpass
import http.cookiejar
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRESETS = HERE / "providers.json"


class Failed(Exception):
    pass


def read_env(path: Path) -> dict[str, str]:
    pairs = (line.strip().partition("=") for line in path.read_text(encoding="utf-8").splitlines())
    return {key: value for key, sep, value in pairs if sep and not key.startswith("#")}


class Router:
    def __init__(self, base: str) -> None:
        self.base = base
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def call(self, path: str, body: dict | None = None, method: str | None = None, headers: dict | None = None):
        request = urllib.request.Request(
            self.base + path,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Content-Type": "application/json", **(headers or {})},
            method=method,
        )
        try:
            with self.opener.open(request, timeout=90) as reply:
                return reply.status, json.loads(reply.read() or b"{}")
        except urllib.error.HTTPError as error:
            try:
                return error.code, json.loads(error.read() or b"{}")
            except ValueError:
                return error.code, {}
        except OSError as error:
            raise Failed(f"9router tidak bisa dihubungi di {self.base}: {error}") from error


def message(reply: dict) -> str:
    error = reply.get("error") or reply
    return str(error.get("message") if isinstance(error, dict) else error)[:300]


def login(router: Router, env: dict[str, str]) -> None:
    password = env.get("INITIAL_PASSWORD", "")
    status, _ = router.call("/api/auth/login", {"password": password}) if password else (401, {})
    if status != 200:
        status, reply = router.call(
            "/api/auth/login", {"password": getpass.getpass("Password dashboard 9router: ")}
        )
        if status != 200:
            raise Failed(f"login dashboard gagal (HTTP {status}): {message(reply)}")


def ask(label: str, default: str = "") -> str:
    return input(f"{label}{f' [{default}]' if default else ''}: ").strip() or default


def platform_from(options: argparse.Namespace, presets: dict) -> dict:
    if options.preset:
        if options.preset not in presets:
            raise Failed(f"preset '{options.preset}' tidak ada. Tersedia: {', '.join(sorted(presets)) or '-'}")
        return presets[options.preset]
    platform = {
        "name": options.name or ask("Nama platform"),
        "baseUrl": options.base_url or ask("Base URL (biasanya berakhiran /v1)"),
    }
    guess = re.sub(r"[^a-z0-9]+", "-", platform["name"].lower()).strip("-")
    platform["prefix"] = options.prefix or ask("Prefix nama model", guess)
    platform["type"] = options.type
    platform["api"] = options.api
    return platform


def check(platform: dict) -> None:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}", platform["prefix"]):
        raise Failed("prefix hanya boleh huruf kecil, angka, dan tanda minus")
    if not re.match(r"https?://[^\s/]+", platform["baseUrl"]):
        raise Failed("base URL harus diawali https:// atau http://")
    if platform["baseUrl"].startswith("http://") and not re.match(
        r"http://(localhost|127\.|10\.|192\.168\.|[\w-]+(:|/|$))", platform["baseUrl"]
    ):
        raise Failed("base URL di internet harus memakai https, supaya API key tidak terkirim polos")


def ensure_node(router: Router, platform: dict) -> tuple[str, bool]:
    nodes = router.call("/api/provider-nodes")[1].get("nodes", [])
    wanted = platform["baseUrl"].rstrip("/")
    for node in nodes:
        if node.get("prefix") == platform["prefix"]:
            if str(node.get("baseUrl", "")).rstrip("/") != wanted:
                raise Failed(f"prefix '{platform['prefix']}' sudah dipakai untuk {node.get('baseUrl')}")
            return node["id"], False
    status, reply = router.call(
        "/api/provider-nodes",
        {
            "name": platform["name"],
            "prefix": platform["prefix"],
            "baseUrl": wanted,
            "type": f"{platform.get('type', 'openai')}-compatible",
            "apiType": platform.get("api", "chat"),
        },
    )
    if status != 201:
        raise Failed(f"gagal membuat provider (HTTP {status}): {message(reply)}")
    return reply["node"]["id"], True


def try_model(router: Router, model: str) -> bool:
    status, made = router.call("/api/keys", {"name": "add-provider-test"})
    if not made.get("key"):
        raise Failed(f"gagal membuat key uji (HTTP {status})")
    try:
        status, reply = router.call(
            "/v1/chat/completions",
            {"model": model, "stream": False, "max_tokens": 200, "messages": [{"role": "user", "content": "Reply with exactly: ok"}]},
            headers={"Authorization": f"Bearer {made['key']}"},
        )
    finally:
        if made.get("id"):
            router.call(f"/api/keys/{made['id']}", method="DELETE")
    if status == 200 and reply.get("choices"):
        print(f"Tes {model}: berhasil.")
        return True
    print(f"Tes {model}: gagal (HTTP {status}): {message(reply)}")
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("preset", nargs="?")
    parser.add_argument("--builtin", metavar="ID")
    parser.add_argument("--name")
    parser.add_argument("--prefix")
    parser.add_argument("--base-url")
    parser.add_argument("--type", choices=["openai", "anthropic"], default="openai")
    parser.add_argument("--api", choices=["chat", "responses"], default="chat")
    parser.add_argument("--label", help="name of this key, for more than one key per platform")
    parser.add_argument("--test-model", metavar="ID")
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--env", type=Path, default=HERE.parent / "quadlet" / "9router.env")
    options = parser.parse_args()

    presets = json.loads(PRESETS.read_text(encoding="utf-8")) if PRESETS.exists() else {}
    env = read_env(options.env)
    router = Router(f"http://127.0.0.1:{env.get('PORT', '9090')}")

    if options.list:
        login(router, env)
        print("Preset     :", ", ".join(sorted(presets)) or "-")
        names = {node["id"]: node["prefix"] for node in router.call("/api/provider-nodes")[1].get("nodes", [])}
        for item in router.call("/api/providers")[1].get("connections", []):
            state = "aktif" if item.get("isActive") else "nonaktif"
            print(f"Tersambung : {names.get(item['provider'], item['provider'])} ({item.get('name') or '-'}, {state})")
        return 0

    platform = None
    if not options.builtin:
        platform = platform_from(options, presets)
        check(platform)
    login(router, env)
    key = getpass.getpass("API key (tidak ditampilkan): ").strip()
    if not key:
        raise Failed("API key kosong")

    created = False
    provider, prefix, label = options.builtin, options.builtin, options.label or options.builtin
    if platform:
        provider, created = ensure_node(router, platform)
        prefix, label = platform["prefix"], options.label or platform["name"]
    status, reply = router.call("/api/providers", {"provider": provider, "apiKey": key, "name": label})
    if status not in (200, 201):
        if created:
            router.call(f"/api/provider-nodes/{provider}", method="DELETE")
        raise Failed(f"gagal menyimpan API key (HTTP {status}): {message(reply)}")
    print(f"Tersimpan: {label}. Nama model diawali '{prefix}/'.")

    status, reply = router.call(f"/api/providers/{reply['connection']['id']}/models")
    models = [item.get("id") for item in reply.get("models") or []] if status == 200 else []
    print(f"Model tersedia: {len(models)}" + (f", contoh {prefix}/{models[0]}" if models else " (daftar tidak terbaca)"))

    if platform and options.save and not options.preset:
        presets[platform["prefix"]] = platform
        PRESETS.write_text(json.dumps(presets, indent=2) + "\n", encoding="utf-8")
        print(f"Preset '{platform['prefix']}' disimpan (tanpa API key).")
    if options.test_model:
        model = options.test_model
        return 0 if try_model(router, model if model.startswith(f"{prefix}/") else f"{prefix}/{model}") else 1
    print("API key belum diuji. Untuk menguji, tambahkan --test-model ID_MODEL.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Failed as problem:
        sys.exit(f"Gagal: {problem}")
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nDibatalkan.")
