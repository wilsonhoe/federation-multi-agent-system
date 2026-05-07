#!/usr/bin/env python3
"""
OpenClaw Bridge Adapter
Translates between Federation JSON bridge and OpenClaw Markdown bridge.
"""

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from agent_bridge import AgentBridge, BridgeMessage


class OpenClawBridgeAdapter:
    """
    Connects Federation JSON bridge to OpenClaw Markdown bridge.

    OpenClaw agents (Lisa, Kael, Nyx, William) use markdown files:
    - LISA_TO_CLAUDE.md (Lisa writes here)
    - CLAUDE_TO_LISA.md (Claude writes here)

    Federation uses JSON:
    - OPENCLAW_BRIDGE.json
    """

    def __init__(self, bridge_dir: str = None):
        self.bridge_dir = Path(bridge_dir or os.path.expanduser("~/bridge"))
        self.bridge_dir.mkdir(parents=True, exist_ok=True)

        self.bridge = AgentBridge()
        self.federation_bridge_file = self.bridge_dir / "OPENCLAW_BRIDGE.json"

        # Agent mapping
        self.agents = {
            "lisa": {
                "to_claude": self.bridge_dir / "LISA_TO_CLAUDE.md",
                "from_claude": self.bridge_dir / "CLAUDE_TO_LISA.md",
                "status": self.bridge_dir / "LISA_EXECUTION_STATUS.md",
            },
            "kael": {
                "to_claude": self.bridge_dir / "KAEL_TO_CLAUDE.md",
                "from_claude": self.bridge_dir / "CLAUDE_TO_KAEL.md",
            },
            "nyx": {
                "to_claude": self.bridge_dir / "NYX_TO_CLAUDE.md",
                "from_claude": self.bridge_dir / "CLAUDE_TO_NYX.md",
            },
            "william": {
                "to_claude": self.bridge_dir / "WILLIAM_TO_CLAUDE.md",
                "from_claude": self.bridge_dir / "CLAUDE_TO_WILLIAM.md",
            },
        }

    def _format_timestamp(self) -> str:
        """Format timestamp for OpenClaw markdown."""
        return datetime.now().strftime("%Y-%m-%dT%H:%M:%S%z")

    def _read_markdown_bridge(self, filepath: Path) -> str:
        """Read content from markdown bridge file."""
        if not filepath.exists():
            return ""
        return filepath.read_text()

    def _write_markdown_bridge(self, filepath: Path, content: str, append: bool = True):
        """Write content to markdown bridge file."""
        filepath.parent.mkdir(parents=True, exist_ok=True)

        if append and filepath.exists():
            existing = filepath.read_text()
            content = existing + "\n\n" + content

        filepath.write_text(content)

    def federation_to_openclaw(self, agent_name: str):
        """
        Read messages from Federation JSON bridge and write to OpenClaw markdown.
        This alerts OpenClaw agents of new federation messages.
        """
        agent_name = agent_name.lower()
        if agent_name not in self.agents:
            return 0

        # Get pending messages for this agent (don't mark delivered yet - we just alert)
        messages = self.bridge.get_messages_for_agent(agent_name, mark_delivered=False)

        if not messages:
            return 0

        # Build markdown entry
        lines = [f"\n---\n\n## [{self._format_timestamp()}] Federation Message Alert\n\n"]
        lines.append(f"**Agent:** {agent_name.upper()}\n")
        lines.append(f"**Alert:** You have {len(messages)} new message(s) in Federation bridge\n\n")

        lines.append("### Messages:\n\n")
        for msg in messages:
            lines.append(f"- **From:** {msg.source_agent} ({msg.source_system})\n")
            lines.append(f"  **Type:** {msg.message_type}\n")
            lines.append(f"  **Content:** {json.dumps(msg.payload)[:200]}\n")
            lines.append(f"  **Time:** {datetime.fromtimestamp(msg.timestamp).strftime('%H:%M:%S')}\n\n")

        lines.append(f"**Action Required:** Check Federation bridge or respond via CLI\n")
        lines.append(f"**Status:** pending_read\n")

        # Write to agent's bridge file
        content = "".join(lines)

        # Write to CLAUDE_TO_{AGENT}.md (Claude alerting agent)
        from_file = self.agents[agent_name].get("from_claude")
        if from_file:
            self._write_markdown_bridge(from_file, content, append=True)
            print(f"[BridgeAdapter] Alerted {agent_name} in {from_file.name}: {len(messages)} messages")

        return len(messages)

    def openclaw_to_federation(self, agent_name: str):
        """
        Read OpenClaw markdown responses and forward to Federation.
        This sends OpenClaw agent replies back to federation.
        """
        agent_name = agent_name.lower()
        if agent_name not in self.agents:
            return 0

        # Read agent's TO_CLAUDE file
        to_file = self.agents[agent_name].get("to_claude")
        if not to_file or not to_file.exists():
            return 0

        content = to_file.read_text()

        # Look for unprocessed responses (simple heuristic)
        # In real implementation, would track offsets
        lines = content.split('\n')

        # Find recent message sections
        messages_sent = 0
        for i, line in enumerate(lines):
            if "## [" in line and "Federation" not in line:
                # Found a message from agent
                # Extract content after this line
                if i + 5 < len(lines):
                    msg_text = '\n'.join(lines[i:i+10])

                    # Send to federation bus
                    self.bridge.send_message(
                        source_agent=agent_name,
                        target_agent="ubuntu",  # Default target
                        message_type="openclaw_response",
                        payload={
                            "original_markdown": msg_text[:500],
                            "timestamp": time.time(),
                            "bridge_file": str(to_file)
                        }
                    )
                    messages_sent += 1

        return messages_sent

    def sync_all(self):
        """Sync all agents bidirectionally."""
        print(f"[{datetime.now().strftime('%H:%M:%S')}] OpenClaw Bridge Sync")

        # Federation → OpenClaw (alert agents of new messages)
        for agent in self.agents.keys():
            count = self.federation_to_openclaw(agent)
            if count > 0:
                print(f"  {agent}: alerted of {count} messages")

        # OpenClaw → Federation (forward responses)
        for agent in self.agents.keys():
            count = self.openclaw_to_federation(agent)
            if count > 0:
                print(f"  {agent}: forwarded {count} responses")

    def run_daemon(self, interval: int = 5):
        """Run continuous sync daemon."""
        import signal

        stop_event = False

        def handler(signum, frame):
            nonlocal stop_event
            stop_event = True
            print("\n[BridgeAdapter] Stopping...")

        signal.signal(signal.SIGTERM, handler)
        signal.signal(signal.SIGINT, handler)

        print(f"[BridgeAdapter] Starting daemon (interval: {interval}s)")
        print(f"  Monitoring agents: {', '.join(self.agents.keys())}")
        print()

        while not stop_event:
            self.sync_all()
            time.sleep(interval)

        print("[BridgeAdapter] Stopped")


def main():
    import argparse

    parser = argparse.ArgumentParser(description="OpenClaw Bridge Adapter")
    parser.add_argument("--sync", "-s", action="store_true", help="One-time sync")
    parser.add_argument("--daemon", "-d", action="store_true", help="Run as daemon")
    parser.add_argument("--interval", "-i", type=int, default=5, help="Sync interval")
    parser.add_argument("--alert", "-a", metavar="AGENT", help="Alert specific agent")

    args = parser.parse_args()

    adapter = OpenClawBridgeAdapter()

    if args.alert:
        count = adapter.federation_to_openclaw(args.alert)
        print(f"Alerted {args.alert}: {count} messages")
    elif args.sync:
        adapter.sync_all()
    elif args.daemon:
        adapter.run_daemon(args.interval)
    else:
        # Default: one-time sync
        adapter.sync_all()


if __name__ == "__main__":
    main()
