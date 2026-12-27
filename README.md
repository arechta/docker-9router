# 9router on rootless Podman

[9router](https://github.com/decolua/9router) (one endpoint for several AI providers), built from patched upstream source and run as a
Quadlet unit of an ordinary service user, without Docker and without root.

| Language | Guide |
| --- | --- |
| English | [README.en-US.md](./README.en-US.md) |
| Bahasa Indonesia | [README.id-ID.md](./README.id-ID.md) |

```text
9router/
├── quadlet/      # 9router.container, 9router.network, seccomp.json, 9router.env (settings, not in git)
├── build/        # Containerfile, lockfiles, dashboard font, repository/ (upstream source, not in git)
├── patches/      # local fixes on top of upstream, see patches/README.md
├── scripts/      # sync, build, lockfiles, add a provider, connect Cursor
├── host/         # egress filter for the user manager (installed under /etc/systemd/system)
├── archive/      # retired versions
└── data/         # database and logins (not in git)
```

The last version for Docker Compose is commit `97a9775`.
