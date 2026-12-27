# 9Router source patches

`scripts/sync-repository.sh` applies every `*.patch` file in this folder, in name order, on top of upstream **v0.6.5**
(`e6214d74f5830fb8f2301cdf449d471031f0e154`). All of them concern the Cursor provider (`cu/*`).

| Patch | Solves | Origin |
| --- | --- | --- |
| 0001 | Earlier messages and the system prompt never reached the model | Upstream PR #4867 at `61bfc9c6` (open) |
| 0002 | A turn failed when Cursor asked for an IDE tool | Upstream PR #4550 at `b069cd4b` (open), rebased |
| 0003 | Wrong refusal for some tools; no time limit after a refusal | Own |
| 0004 | Cursor refuses the built-in client version (issue #6198) | Own |
| 0005 | Cursor asked permission (web search) and waited forever | Own |
| 0006 | Thinking was dropped, or leaked into the answer | Own |

Settings: `CURSOR_CLIENT_VERSION` and `CURSOR_CLIENT_COMMIT` (0004), `CURSOR_REFUSAL_TIMEOUT_MS` (0003 and 0005, default 60000).
Thinking is only sent to OpenAI chat clients (`/v1/chat/completions`) and only when streaming.

Before moving to a newer upstream version, check whether these PRs and issues are closed and drop the patches they replace.
Retired patches are in [`../archive/`](../archive/).
