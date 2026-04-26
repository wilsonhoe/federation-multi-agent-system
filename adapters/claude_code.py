"""
Claude Code Federation Adapter
Integrates Claude Code CLI with the federation bus.
"""

import json
import os
import threading
import time
from typing import List, Optional

from federation.base import BaseAdapter, Envelope
from federation.bus import FederationBus
from federation.agents import AgentDirectory, Agent
from federation.health import HealthReporter


class ClaudeCodeAdapter(BaseAdapter):
    """
    Claude Code federation adapter.

    Claude Code is the developer workflow worker in the federation.
    It executes code tasks, reviews PRs, runs tests, provides TDD workflow.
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

        # Claude Code agent capabilities
        self.agent_capabilities = [
            "code_review",
            "tdd",
            "code_analysis",
            "testing",
            "refactoring",
            "documentation",
            "debugging",
        ]

    def publish(self, envelope: Envelope) -> str:
        """Publish a message to the federation bus."""
        return self.bus.publish(envelope)

    def get_messages(self, target_system: str = "claude_code", target_agent: str = "*") -> List[Envelope]:
        """Get messages for Claude Code."""
        return self.bus.get_messages("claude_code", target_agent)

    def acknowledge(self, message_id: str) -> None:
        """Acknowledge receipt of a message."""
        self.bus.acknowledge(message_id)

    def register_agent(self, agent: Agent) -> None:
        """Register an agent in the federation directory."""
        self.agent_dir.register(agent)

    def register_all_agents(self) -> None:
        """Register Claude Code agents in the federation directory."""
        agent = Agent(
            system="claude_code",
            name="claude-code",
            capabilities=self.agent_capabilities,
            status="active",
        )
        self.agent_dir.register(agent)

    def get_health(self) -> dict:
        """Get Claude Code health status."""
        return {
            "system": "claude_code",
            "agent": "claude-code",
            "status": "active",
            "timestamp": time.time(),
        }

    def report_health(self) -> None:
        """Report Claude Code health metrics to the federation."""
        health = self.get_health()
        self.health_reporter.report(
            system="claude_code",
            agent="claude-code",
            status=health["status"],
            load=0.3,  # Claude Code is typically active when running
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
                messages = self.get_messages()
                for envelope in messages:
                    self._handle_message(envelope)
                    self.acknowledge(envelope.id)

                self.report_health()

            except Exception as e:
                print(f"Error in Claude Code polling loop: {e}")

            self._stop_event.wait(timeout=self.polling_interval)

    def _handle_message(self, envelope: Envelope) -> None:
        """Handle an incoming federation message."""
        print(f"Claude Code received: {envelope.task_type} from {envelope.source_system}/{envelope.source_agent}")

        # Log the task for Claude Code to process
        # The actual execution happens via Claude Code's native agent system
        task_log_path = os.path.expanduser("~/.claude/federation/task_log.json")
        task_log = []

        if os.path.exists(task_log_path):
            with open(task_log_path) as f:
                task_log = json.load(f)

        task_log.append({
            "id": envelope.id,
            "type": envelope.task_type,
            "payload": envelope.task_payload,
            "source": f"{envelope.source_system}/{envelope.source_agent}",
            "timestamp": time.time(),
            "status": "pending",
        })

        with open(task_log_path, "w") as f:
            json.dump(task_log[-100:], f)  # Keep last 100 tasks

    def test_connection(self) -> bool:
        """Test connection to the federation bus."""
        try:
            test_agent = Agent(
                system="claude_code",
                name="test",
                capabilities=["test"],
                status="active",
            )
            self.register_agent(test_agent)
            health = self.get_health()
            return "system" in health
        except Exception as e:
            print(f"Connection test failed: {e}")
            return False


if __name__ == "__main__":
    import sys

    adapter = ClaudeCodeAdapter()

    if "--test-connection" in sys.argv:
        success = adapter.test_connection()
        print(f"Connection test: {'PASSED' if success else 'FAILED'}")
        sys.exit(0 if success else 1)
