"""
OpenClaw Federation Adapter
Integrates OpenClaw multi-agent system with the federation bus.
"""

import json
import os
import threading
import time
from pathlib import Path
from typing import List, Optional

from federation.base import BaseAdapter, Envelope, System
from federation.bus import FederationBus
from federation.agents import AgentDirectory, Agent
from federation.health import HealthReporter


class OpenClawAdapter(BaseAdapter):
    """
    OpenClaw federation adapter.

    OpenClaw is the multi-agent coordinator in the federation.
    It manages Lisa (CEO), Kael (Ops), Nyx (Research).
    William (Technical) now runs on Hermes.
    """

    def __init__(
        self,
        db_path: str = None,
        signals_dir: str = None,
        polling_interval: int = 30,
    ):
        self.bus = FederationBus(db_path, signals_dir)
        self.agent_dir = AgentDirectory(db_path)
        self.health_reporter = HealthReporter(db_path)
        self.polling_interval = polling_interval
        self._stop_event = threading.Event()
        self._poll_thread: Optional[threading.Thread] = None

        # OpenClaw agent capabilities mapping
        # NOTE: William now runs on Hermes, not OpenClaw
        self.agent_capabilities = {
            "lisa": ["messaging", "discord", "content", "social"],
            "kael": ["deployment", "devops", "monitoring"],
            "nyx": ["research", "web_search", "intelligence"],
            "ubuntu": ["system", "orchestration", "maintenance"],
            "coordinator": ["routing", "coordination"],
        }

        # Bridge files location
        self.bridge_dir = Path(os.path.expanduser("~/bridge"))
        self.status_files = {
            "lisa": self.bridge_dir / "LISA_EXECUTION_STATUS.md",
            "kael": self.bridge_dir / "KAEL_EXECUTION_STATUS.md",
            "nyx": self.bridge_dir / "NYX_EXECUTION_STATUS.md",
        }

    def publish(self, envelope: Envelope) -> str:
        """Publish a message to the federation bus."""
        return self.bus.publish(envelope)

    def get_messages(self, target_system: str = "openclaw", target_agent: str = "*") -> List[Envelope]:
        """Get messages for OpenClaw agents."""
        return self.bus.get_messages("openclaw", target_agent)

    def acknowledge(self, message_id: str) -> None:
        """Acknowledge receipt of a message."""
        self.bus.acknowledge(message_id)

    def register_agent(self, agent: Agent) -> None:
        """Register an agent in the federation directory."""
        self.agent_dir.register(agent)

    def register_all_agents(self) -> None:
        """Register all OpenClaw agents in the federation directory."""
        for agent_name, capabilities in self.agent_capabilities.items():
            agent = Agent(
                system="openclaw",
                name=agent_name,
                capabilities=capabilities,
                status=self._get_agent_status(agent_name),
            )
            self.agent_dir.register(agent)

    def get_health(self) -> dict:
        """Get OpenClaw health status."""
        # Check agent status from bridge files
        agent_status = {}
        for agent_name, status_file in self.status_files.items():
            if status_file.exists():
                # Check if stale (>1 hour old)
                mtime = status_file.stat().st_mtime
                age_hours = (time.time() - mtime) / 3600
                agent_status[agent_name] = "active" if age_hours < 1 else "error"
            else:
                agent_status[agent_name] = "error"

        return {
            "system": "openclaw",
            "agents": agent_status,
            "timestamp": time.time(),
        }

    def _get_agent_status(self, agent_name: str) -> str:
        """Get status of an agent from bridge files."""
        status_file = self.status_files.get(agent_name)
        if not status_file or not status_file.exists():
            return "error"

        mtime = status_file.stat().st_mtime
        age_hours = (time.time() - mtime) / 3600

        if age_hours < 0.5:
            return "active"
        elif age_hours < 1:
            return "idle"
        else:
            return "error"

    def report_health(self) -> None:
        """Report OpenClaw health metrics to the federation."""
        health = self.get_health()
        for agent_name, status in health["agents"].items():
            load = 0.5 if status == "active" else 0.1 if status == "idle" else 0.0
            self.health_reporter.report(
                system="openclaw",
                agent=agent_name,
                status=status,
                load=load,
            )

    def start_polling(self) -> None:
        """Start polling for federation messages."""
        if self._poll_thread and self._poll_thread.is_alive():
            return

        self._stop_event.clear()
        self._poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._poll_thread.start()

    def stop_polling(self) -> None:
        """Stop polling for federation messages."""
        self._stop_event.set()
        if self._poll_thread:
            self._poll_thread.join(timeout=5)

    def _poll_loop(self) -> None:
        """Poll loop for checking federation messages."""
        while not self._stop_event.is_set():
            try:
                # Get messages for OpenClaw
                messages = self.get_messages()
                for envelope in messages:
                    self._handle_message(envelope)
                    self.acknowledge(envelope.id)

                # Report health
                self.report_health()

            except Exception as e:
                print(f"Error in OpenClaw polling loop: {e}")

            self._stop_event.wait(timeout=self.polling_interval)

    def _handle_message(self, envelope: Envelope) -> None:
        """Handle an incoming federation message."""
        print(f"OpenClaw received: {envelope.task_type} from {envelope.source_system}/{envelope.source_agent}")

        # Route based on task type
        # NOTE: code_review now goes to Hermes (William), not OpenClaw
        if envelope.task_type == "research":
            self._route_to_agent(envelope, "nyx")
        elif envelope.task_type == "deploy":
            self._route_to_agent(envelope, "kael")
        elif envelope.task_type == "messaging":
            self._route_to_agent(envelope, "lisa")
        else:
            self._route_to_agent(envelope, "coordinator")

    def _route_to_agent(self, envelope: Envelope, agent_name: str) -> None:
        """Route a message to a specific agent via bridge file."""
        status_file = self.status_files.get(agent_name)
        if not status_file:
            return

        status_file.parent.mkdir(parents=True, exist_ok=True)

        # Write task event in OpenClaw bridge format
        with open(status_file, "a") as f:
            f.write(f"\n## [{time.strftime('%Y-%m-%dT%H:%M:%S')}] Task Event — {envelope.id}\n")
            f.write(f"**Agent:** {agent_name.upper()}\n")
            f.write(f"**Status:** pending_verification\n")
            f.write(f"**Source:** {envelope.source_system}/{envelope.source_agent}\n")
            f.write(f"**Task:** {envelope.task_type}\n")
            if envelope.task_priority:
                f.write(f"**Priority:** {envelope.task_priority}\n")
            f.write(f"**Payload:** {json.dumps(envelope.task_payload)[:200]}\n")
            # Add evidence placeholder (will be filled during verification)
            f.write(f"**Evidence:**\n")
            f.write(f"- [ ] Task received and queued\n")
            # Add verification section placeholder
            f.write(f"**Evidence:**\n")
            f.write(f"- [ ] Task received and queued\n")

    def test_connection(self) -> bool:
        """Test connection to the federation bus."""
        try:
            # Try to register a test agent
            test_agent = Agent(
                system="openclaw",
                name="test",
                capabilities=["test"],
                status="active",
            )
            self.register_agent(test_agent)

            # Try to get health
            health = self.get_health()
            return "system" in health
        except Exception as e:
            print(f"Connection test failed: {e}")
            return False


if __name__ == "__main__":
    import sys

    adapter = OpenClawAdapter()

    if "--test-connection" in sys.argv:
        success = adapter.test_connection()
        print(f"Connection test: {'PASSED' if success else 'FAILED'}")
        sys.exit(0 if success else 1)
