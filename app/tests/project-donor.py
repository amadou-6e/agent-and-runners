"""Produce contract-test output from the pinned projectors, without a provider run.

Receipts here are synthetic internal unit inputs, not UI acceptance evidence.
Print JSON projections for the Node round-trip tests. Requires the staged donor
and its Pydantic dependencies, but neither a Docker daemon nor credentials.
"""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "_runner" / "src"))

from laomedo.agents.activity.models import ActivityProjection
from laomedo.agents.agents.codex.activity.projection import project as codex
from laomedo.agents.agents.claude.activity.projection import project as claude
from laomedo.agents.agents.opencode.activity.projection import project as opencode


def main():
    """Exercise empty, open and unattributed native shapes in the actual projectors."""
    at = "2027-01-01T10:00:00Z"
    events = [
        {"received_at": at, "raw": {"method": "thread/started", "params": {"thread": {"id": "root"}}}},
        {"received_at": at, "raw": {"method": "turn/started", "params": {"threadId": "root", "turnId": "turn-1"}}},
        {"received_at": at, "raw": {"method": "item/started", "params": {"threadId": "root", "item": {"id": "item-1", "type": "agentMessage", "text": "Unit contract text"}}}},
    ]
    native = [{"received_at": at, "raw": {"method": "opencode/messageSnapshot", "params": {
        "sessionID": "root", "messages": [
            {"info": {"id": "user-1", "role": "user", "sessionID": "root", "time": {"created": 1798797600000}}, "parts": [{"type": "text", "text": "Unit input"}]},
            {"info": {"id": "open-1", "parentID": "user-1", "role": "assistant", "sessionID": "root", "time": {"created": 1798797601000}}, "parts": [{"type": "text", "text": "Open response"}]},
            {"info": {"id": "orphan-1", "role": "assistant", "sessionID": "root", "time": {"created": 1798797602000, "completed": 1798797603000}, "tokens": {"input": 4, "output": 2, "reasoning": 0, "cache": {"read": 0, "write": 0}}}, "parts": [{"type": "text", "text": "No native turn ID"}]},
        ],
    }}}]
    print(json.dumps({
        "empty": ActivityProjection.empty().to_payload(),
        "codex": codex(events, root_thread="root").to_payload(),
        "claude": claude(events, root_thread="root").to_payload(),
        "opencode": opencode(native, root_thread="root"),
        "opencode_orphan": opencode([{"received_at": at, "raw": {
            "method": "opencode/messageSnapshot", "params": {
                "sessionID": "root", "messages": [native[0]["raw"]["params"]["messages"][-1]],
            },
        }}], root_thread="root"),
    }))


if __name__ == "__main__":
    main()
