---
name: accoreconsole-from-bash
description: AutoCAD accoreconsole hangs when launched from Git-Bash unless path conversion is disabled
metadata:
  node_type: memory
  type: feedback
  originSessionId: 77dc7af7-170b-4478-949d-c06433a8fd8c
  modified: 2026-12-10T02:57:14.100Z
---

When launched from the Bash tool, AutoCAD 2023 accoreconsole sits at "Command:" until it times out. MSYS rewrites the `/i` and `/s` switches into paths.

**Why:** two 10-minute hung runs on 2026-12-10.
**How to apply:**
- Launch it from Python `subprocess` with a list of arguments (see `ENGINE/house_style/dwg_convert.py`), or prefix the command with `MSYS_NO_PATHCONV=1`.
- Close stdin.
- Use a CRLF script that ends with `_.QUIT` / `_Y`.

Related: [[house-style-reference]].
