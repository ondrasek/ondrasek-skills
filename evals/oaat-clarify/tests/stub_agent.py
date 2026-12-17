"""A stand-in for `claude -p`: prints an invented stream-json trace for the case it is asked about and, like a real agent, changes the
workspace for real when its mode says so.

STUB_MODE (environment): good (default) | no-skill (the skill is never called) | writes (a file is written into the workspace and a Write call
is traced) | crash (prints init, exits 1) | exits-nonzero (a good run whose process exits 3).
The runner passes EVAL_PROMPT_ID and EVAL_TURN; the plugin directory comes from `--plugin-dir`, and the second turn of the canary carries
`--resume`. Every other argument is input the stub ignores.
"""
import json
import os
import sys
from pathlib import Path

import helpers

mode = os.environ.get("STUB_MODE", "good")
case_id = os.environ["EVAL_PROMPT_ID"]
turn = int(os.environ.get("EVAL_TURN", "1"))
plugin = sys.argv[sys.argv.index("--plugin-dir") + 1]
if (turn == 2) != ("--resume" in sys.argv):
    sys.exit(f"stub_agent: turn {turn} must {'' if turn == 2 else 'not '}carry --resume")

if mode == "crash":
    print(json.dumps(helpers.init(path=plugin)))
    sys.exit("stub_agent: crashed on purpose")
row, events, _ = helpers.good(case_id, plugin_path=plugin, **({"skill": None} if mode == "no-skill" else {}))
turns, current = [], []
for event in events:
    current.append(event)
    if event["type"] == "result":
        turns.append(current)
        current = []
mine = turns[turn - 1] if len(turns) >= turn else turns[-1]
if mode == "writes":
    Path("notes.md").write_text("decisions\n", encoding="utf-8")
    mine = mine[:-1] + helpers.tool_events("Write", {"file_path": "notes.md", "content": "decisions\n"}, "ok") + mine[-1:]
for event in mine:
    print(json.dumps(event))
sys.exit(3 if mode == "exits-nonzero" else 0)
