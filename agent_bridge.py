#!/usr/bin/env python3
"""
Agent Communication Bridge
Enables bidirectional messaging between all federation agents.
"""

import json
import os
import time
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, asdict


@dataclass
class BridgeMessage:
    """Standard message format for agent communication."""
    id: str
    source_agent: str
    target_agent: str
    source_system: str
    target_system: str
    message_type: str
    payload: dict
    timestamp: float
    priority: str = "normal"
    status: str = "pending"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "BridgeMessage":
        return cls(**data)


class AgentBridge:
    """
    Central communication bridge for all agents.
    Routes messages between Claude Code, OpenClaw, and Hermes systems.
    """

    def __init__(self, bridge_dir: str = None):
        self.bridge_dir = Path(bridge_dir or os.path.expanduser("~/bridge"))
        self.bridge_dir.mkdir(parents=True, exist_ok=True)

        # Message queues for each system
        self.queues = {
            "claude_code": [],
            "openclaw": [],
            "hermes": [],
        }

        # Bridge files for each system
        self.bridge_files = {
            "claude_code": self.bridge_dir / "CLAUDE_BRIDGE.json",
            "openclaw": self.bridge_dir / "OPENCLAW_BRIDGE.json",
            "hermes": self.bridge_dir / "HERMES_BRIDGE.json",
        }

        # Agent routing table
        self.agent_routes = {
            # OpenClaw agents
            "lisa": "openclaw",
            "kael": "openclaw",
            "nyx": "openclaw",
            "coordinator": "openclaw",
            # Hermes agents (William runs on Hermes, not OpenClaw)
            "william": "hermes",
            # Hermes agents
            "hermes": "hermes",
            # Claude Code agents
            "claude-code": "claude_code",
            "ubuntu": "claude_code",
        }

        # Message handlers
        self.handlers: Dict[str, Callable] = {}

        # Stats
        self.messages_sent = 0
        self.messages_received = 0
        self._stop_event = threading.Event()
        self._lock = threading.Lock()

    def register_handler(self, message_type: str, handler: Callable):
        """Register a handler for a specific message type."""
        self.handlers[message_type] = handler

    def resolve_route(self, agent_name: str) -> Optional[str]:
        """Resolve agent name to target system."""
        return self.agent_routes.get(agent_name.lower())

    def send_message(
        self,
        source_agent: str,
        target_agent: str,
        message_type: str,
        payload: dict,
        priority: str = "normal",
    ) -> str:
        """Send a message from one agent to another."""

        source_system = self.resolve_route(source_agent) or "unknown"
        target_system = self.resolve_route(target_agent) or "unknown"

        msg = BridgeMessage(
            id=f"msg_{int(time.time() * 1000)}_{os.urandom(4).hex()}",
            source_agent=source_agent,
            target_agent=target_agent,
            source_system=source_system,
            target_system=target_system,
            message_type=message_type,
            payload=payload,
            timestamp=time.time(),
            priority=priority,
        )

        with self._lock:
            if target_system in self.queues:
                self.queues[target_system].append(msg.to_dict())
                self.messages_sent += 1

        # Write to bridge file for external systems
        self._write_to_bridge(target_system, msg)

        return msg.id

    def _write_to_bridge(self, target_system: str, msg: BridgeMessage):
        """Write message to bridge file for external system pickup."""
        bridge_file = self.bridge_files.get(target_system)
        if not bridge_file:
            return

        messages = []
        if bridge_file.exists():
            try:
                with open(bridge_file) as f:
                    messages = json.load(f)
            except (json.JSONDecodeError, IOError):
                messages = []

        messages.append(msg.to_dict())

        # Keep only last 100 messages
        messages = messages[-100:]

        try:
            with open(bridge_file, "w") as f:
                json.dump(messages, f, indent=2)
        except IOError as e:
            print(f"[Bridge] Failed to write to {bridge_file}: {e}")

    def read_from_bridge(self, system: str) -> List[BridgeMessage]:
        """Read messages from a system's bridge file."""
        bridge_file = self.bridge_files.get(system)
        if not bridge_file or not bridge_file.exists():
            return []

        try:
            with open(bridge_file) as f:
                data = json.load(f)
                return [BridgeMessage.from_dict(m) for m in data if isinstance(m, dict)]
        except (json.JSONDecodeError, IOError, TypeError):
            return []

    def get_messages_for_agent(self, agent_name: str, mark_delivered: bool = True) -> List[BridgeMessage]:
        """Get pending messages for a specific agent."""
        system = self.resolve_route(agent_name)
        if not system:
            return []

        all_messages = self.read_from_bridge(system)
        agent_messages = [
            m for m in all_messages
            if m.target_agent.lower() == agent_name.lower() and m.status != "delivered"
        ]

        if mark_delivered and agent_messages:
            self._mark_messages_delivered(system, [m.id for m in agent_messages])

        return agent_messages

    def _mark_messages_delivered(self, system: str, message_ids: List[str]):
        """Mark messages as delivered in bridge file."""
        bridge_file = self.bridge_files.get(system)
        if not bridge_file or not bridge_file.exists():
            return

        try:
            with open(bridge_file) as f:
                messages = json.load(f)

            for msg in messages:
                if msg.get("id") in message_ids:
                    msg["status"] = "delivered"

            with open(bridge_file, "w") as f:
                json.dump(messages, f, indent=2)
        except (json.JSONDecodeError, IOError) as e:
            print(f"[Bridge] Failed to mark delivered: {e}")

    def broadcast(
        self,
        source_agent: str,
        message_type: str,
        payload: dict,
        exclude_systems: List[str] = None,
    ) -> List[str]:
        """Broadcast a message to all agents except excluded systems."""
        exclude_systems = exclude_systems or []
        message_ids = []

        for agent, system in self.agent_routes.items():
            if system not in exclude_systems and agent != source_agent.lower():
                msg_id = self.send_message(
                    source_agent=source_agent,
                    target_agent=agent,
                    message_type=message_type,
                    payload=payload,
                )
                message_ids.append(msg_id)

        return message_ids

    def get_stats(self) -> dict:
        """Get bridge statistics."""
        return {
            "messages_sent": self.messages_sent,
            "messages_received": self.messages_received,
            "queue_sizes": {k: len(v) for k, v in self.queues.items()},
            "registered_agents": len(self.agent_routes),
        }

    def start_bridge_monitor(self, interval: int = 10):
        """Start background bridge monitoring."""
        def monitor():
            while not self._stop_event.is_set():
                self._process_pending_messages()
                self._stop_event.wait(timeout=interval)

        thread = threading.Thread(target=monitor, daemon=True)
        thread.start()
        print(f"[Bridge] Monitor started (interval: {interval}s)")

    def stop_bridge_monitor(self):
        """Stop the bridge monitor."""
        self._stop_event.set()

    def _process_pending_messages(self):
        """Process any pending messages in queues."""
        with self._lock:
            for system, messages in self.queues.items():
                for msg_dict in messages[:]:
                    msg = BridgeMessage.from_dict(msg_dict)

                    # Call handler if registered
                    handler = self.handlers.get(msg.message_type)
                    if handler:
                        try:
                            handler(msg)
                            msg.status = "processed"
                        except Exception as e:
                            print(f"[Bridge] Handler error: {e}")
                            msg.status = "failed"

                    messages.remove(msg_dict)
                    self.messages_received += 1


def main():
    """CLI for testing the bridge."""
    import argparse

    parser = argparse.ArgumentParser(description="Agent Communication Bridge")
    parser.add_argument("command", choices=["send", "receive", "broadcast", "status"],
                       help="Command to run")
    parser.add_argument("--from", "-f", dest="source", help="Source agent")
    parser.add_argument("--to", "-t", help="Target agent")
    parser.add_argument("--type", "-T", default="message", help="Message type")
    parser.add_argument("--payload", "-p", default="{}", help="JSON payload")
    parser.add_argument("--priority", default="normal", choices=["low", "normal", "high", "urgent"])

    args = parser.parse_args()

    bridge = AgentBridge()

    if args.command == "send":
        if not args.source or not args.to:
            print("Error: --from and --to required for send")
            return 1
        msg_id = bridge.send_message(
            source_agent=args.source,
            target_agent=args.to,
            message_type=args.type,
            payload=json.loads(args.payload),
            priority=args.priority,
        )
        print(f"Message sent: {msg_id}")

    elif args.command == "receive":
        if not args.source:
            print("Error: --from required (specifies which agent to check messages for)")
            return 1
        messages = bridge.get_messages_for_agent(args.source)
        print(f"Messages for {args.source}: {len(messages)}")
        for msg in messages:
            print(f"  - From {msg.source_agent}: {msg.message_type} ({msg.payload})")

    elif args.command == "broadcast":
        if not args.source:
            print("Error: --from required")
            return 1
        msg_ids = bridge.broadcast(
            source_agent=args.source,
            message_type=args.type,
            payload=json.loads(args.payload),
        )
        print(f"Broadcast sent: {len(msg_ids)} messages")

    elif args.command == "status":
        stats = bridge.get_stats()
        print(json.dumps(stats, indent=2))

    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
