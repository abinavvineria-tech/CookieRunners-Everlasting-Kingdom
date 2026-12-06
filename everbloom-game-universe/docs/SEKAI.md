# Sekai edition — Everbloom: The Great Run

Built with the Sekai MCP server (`https://mcp.sekai.ai/mcp`, 11 tools verified
live via `hermes mcp test sekai` + direct client `scripts/sekai-client.mjs`).

## Core spec (from the `sekai` workflow)

- **Fantasy:** Pip Lily sprints the Bloomfields at dusk, gathering magical petals.
- **Verbs:** jump brambles, slide under golden arches, collect petals.
- **Loop:** endless escalating run; score = distance + petals; one session = one run.
- **Tension/reward:** speed rises continuously; every 15 petals earns an
  Everlily Blessing shield (absorbs one hit); golden petals worth 150.
- **Phone controls:** big Jump/Slide buttons, tap upper/lower canvas, plus keyboard (Space/↑, ↓/S, P pause).
- **Protected fun:** instant one-thumb play, readable obstacles (shape + colour, not colour alone), music toggle.

## Upload record (private draft — NOT published)

- File: `sekai/everbloom-great-run.html` (13,842 bytes; starts `<!DOCTYPE html>`, ends `</html>`, viewport meta present)
- Contract checks before upload: no `fetch`/XHR/WebSocket/storage/eval/iframes/relative URLs; external assets only on Sekai CDN (`prod-data.sekai.chat`): meadow background image (asset 3362268), "The Enchanted Forest" music loop, electronic-boing jump SFX — all found via `sekai_search_assets`
- Method: `sekai_create_upload` with required `session_file` metadata (SHA-256 + size of the exported Hermes session JSONL), then multipart `PUT` of `html` + `session_file` to the returned `put_url`
- PUT receipt: HTTP 200, `status: creating`, Flash checks ran with **zero findings**; two non-blocking warnings (canvas `touch-action:none` scroll-lock heuristic; advisory to prefer `sekaiAudio` over `<audio>` elements for SFX on iOS)
- Polling: `sekai_job_status` → `state: draft_ready`, `g3_status: done`, 100%
- Game ID: `afb8a3a8-316e-4c40-beb4-c4fff28bcc7f`
- Version ID: `35f093e1-37ea-4bf0-80ba-d211d867052d`
- Draft (phone, in Sekai app): https://sekai.ai/create?draft=afb8a3a8-316e-4c40-beb4-c4fff28bcc7f
- Preview (computer, owner login required): https://sekai.ai/drafts/afb8a3a8-316e-4c40-beb4-c4fff28bcc7f
- Draft title verified via `draft_metadata`: "Everbloom: The Great Run"
- Owner account: the Sekai account connected in Hermes (Abinav vineria)

## Publishing

The draft stays private until explicitly published. Publishing is irreversible
from the MCP side, so it is **not** done automatically. When Captain Abinav
approves, run:

```bash
node scripts/sekai-client.mjs sekai_publish '{"game_id":"afb8a3a8-316e-4c40-beb4-c4fff28bcc7f"}'
node scripts/sekai-client.mjs sekai_job_status '{"game_id":"afb8a3a8-316e-4c40-beb4-c4fff28bcc7f"}'
```

To upload a revision: create a fresh session export, `sekai_create_upload`
with `game_id` + `session_file`, PUT both files, poll to `draft_ready` again.

Session export helper used: `export-sekai-session.mjs` (scratch) — reads the
Hermes state DB read-only, keeps user/assistant turns, drops system/memory
blocks, redacts credential-shaped strings. Token handling: the direct client
reads the on-device OAuth token file and never prints it; if it expires
(~15 min access tokens, 30-day refresh), run `hermes mcp test sekai` to
refresh, then retry.
