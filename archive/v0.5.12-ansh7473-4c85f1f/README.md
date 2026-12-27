# Archived patches: 9router v0.5.12 (Ansh7473 fork)

Retired on 2026-12-27. Do not apply these to newer versions.

| Item | Value |
| --- | --- |
| 9router version | 0.5.12 |
| Source | `Ansh7473/9router`, commit `4c85f1f8386c6be35f801f853293723573be60fd` (2026-06-27) |
| Shared base with `decolua/9router` | `cce47dd809b1b01e23ebedeb78ad26e85bad429b` (v0.5.12, 2026-06-26) |
| Wrapper commit | `fc2bde0` (2026-06-28, branch `patch/main`) |

`patches/README.md` describes each patch. `setup/` holds the old Dockerfile, compose file, scripts and guides (no `.env`, no `data/`).
The old image is tagged `9router-local:0.5.12-ansh7473-4c85f1f`.

## Why they were retired

They change the response code for Cursor's `ChatService`. Since 2026-07-20 (`6994cd1f`) upstream uses `AgentService`, so none of the ten
patches applies to v0.6.5. The fork was only needed for its MCP gateway (upstream PR #1938, not merged).

## Known defects

- Blank lines are removed from every `cu/*` answer.
- Tool names found in text can be renamed wrongly (`Bash` to `Shell`, `StrReplace` to `Edit`).

## Rebuild this version

From the folder `/opt/deploy/arechta.dev/container/9router/archive/v0.5.12-ansh7473-4c85f1f`:

`source/` exists only on the host, not in git. Elsewhere, check out the commit above from `https://github.com/Ansh7473/9router`.

```bash
mkdir rebuild && tar -xzf source/9router-ansh7473-4c85f1f.tar.gz -C rebuild --strip-components=1
git -C rebuild init -q
for p in patches/00*.patch; do git -C rebuild apply "$PWD/$p"; done
```
