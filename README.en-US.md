# 9router on rootless Podman: guide

> [Index](./README.md) · [Bahasa Indonesia](./README.id-ID.md)

The paths and ids below are those of the host this was made for: folder `/opt/deploy/arechta.dev/container/9router`, service user
`deploy-arechta` (uid 960). For another host, change them in `quadlet/`, `host/` and `scripts/build-image.sh`.

All commands use this helper:

```bash
svc() { sudo -u deploy-arechta env -C / XDG_RUNTIME_DIR=/run/user/960 "$@"; }
```

## Daily use

| Task | Command |
| --- | --- |
| Status | `svc systemctl --user status 9router` |
| Logs | `journalctl CONTAINER_NAME=9router -f` |
| Stop, start, restart | `svc systemctl --user stop 9router` (or `start`, `restart`) |
| Add a platform and its key | `python3 scripts/add-provider.py` |
| Connect Cursor in the browser | `python3 scripts/cursor-login.py` |

9router listens on `127.0.0.1:9090`; a reverse proxy makes it reachable from elsewhere. Callers always need an API key, also on this host.

## Settings and secrets

- Settings: edit `quadlet/9router.env` (explained in `9router.env.example`), then restart. No build is needed, for example when Cursor
  asks for a newer client version.
- Secrets are Podman secrets: `9router-jwt-secret`, `9router-initial-password` (dashboard password), `9router-api-key-secret`,
  `9router-machine-id-salt`. A changed secret counts after a restart.

```bash
openssl rand -hex 32 | tr -d '\n' | svc podman secret create --replace 9router-jwt-secret -
svc podman secret inspect --showsecret 9router-initial-password   # shows the password on the screen
```

Never change `9router-api-key-secret` or `9router-machine-id-salt` on a running installation: existing API keys depend on them.

## Update and rollback

1. In a clone: set the new version and commit in `scripts/sync-repository.sh`, drop patches that upstream has taken over.
2. `bash scripts/sync-repository.sh && bash scripts/make-locks.sh`, then read the lockfile diff. Packages younger than 14 days are refused.
3. Bring the commit to the host folder and run `svc bash <folder>/scripts/sync-repository.sh`.
4. Build under a new tag (the full command is at the top of `scripts/build-image.sh`).
5. Put the tag in `quadlet/9router.container`, then `svc systemctl --user daemon-reload` and restart.

Rollback: put the old tag back and restart. Keep the current `data/`: logins are renewed all the time, an older copy may have to log in again.
Never run two copies of the same `data/`.

## How it is closed off

| Wall | Where |
| --- | --- |
| The service user does not exist inside the container (own id range) | `UIDMap=`, `/etc/subuid` |
| No capabilities, read-only root, fewer system calls | `9router.container`, `seccomp.json` |
| LAN, VPN and host are unreachable, internet stays open | blackhole routes in `9router.network` |
| The same once more, from outside the container | `host/50-egress.conf` |
| No install scripts, no network while package code runs in the build | `build/Containerfile` |

A provider in the LAN or VPN therefore does not work without changing both network walls. The network is not changed in place:
stop 9router, `svc podman network rm 9router`, start.

These walls do not protect 9router's own keys from 9router itself. Use keys with a spending limit.

## New host

1. Id range for the user, not used by anyone else: `usermod --add-subuids 1879048192-1880096767 --add-subgids 1879048192-1880096767 <user>`.
2. Copy `host/50-egress.conf` to `/etc/systemd/system/user@<uid>.service.d/`, `systemctl daemon-reload`, `loginctl enable-linger <user>`.
3. Clone this repository as root; give `build/repository/` to the user and `data/` (mode 0700) to uid 1879049192.
4. Create `quadlet/9router.env` and the four secrets, sync the source, build the image.
5. Link `/etc/containers/systemd/users/<uid>/9router` to `quadlet/`, reload, start.

## Trouble

| Sign | Look at |
| --- | --- |
| The unit does not exist after a reload | `svc /usr/lib/podman/quadlet -dryrun -user`: an unknown key drops the whole unit |
| The start takes minutes | Normal once per new image: Podman rewrites the owner of every file |
| "Missing mocked response for URL" in the build | A new dashboard font: `node build/fetch-fonts.mjs <url>` |
| `status=125` or "Failed" for 9router at shutdown | Harmless: Podman cannot take down its network while everything stops; 9router itself has ended with code 0 |
| `better-sqlite3 unavailable` in the log | Expected: Node's own SQLite is used instead |
