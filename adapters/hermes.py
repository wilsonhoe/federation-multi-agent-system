"""
Hermes Federation Adapter
Integrates Hermes Agent with the federation bus.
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


class HermesAdapter(BaseAdapter):
    """
    Hermes federation adapter.

    Hermes is the gateway/memory hub in the federation.
    It handles multi-channel messaging, provides memory abstraction, session search.
    William (Technical/Coder/Tester) runs under Hermes.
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

        # Hermes agent capabilities mapping
        self.agent_capabilities = {
            "hermes": ["messaging", "gateway", "memory", "search", "web_search", "model_routing"],
            "william": ["code", "testing", "analytics", "technical", "code_review", "quality_assurance"],
        }

    def publish(self, envelope: Envelope) -> str:
        """Publish a message to the federation bus."""
        return self.bus.publish(envelope)

    def get_messages(self, target_system: str = "hermes", target_agent: str = "*") -> List[Envelope]:
        """Get messages for Hermes."""
        return self.bus.get_messages("hermes", target_agent)

    def acknowledge(self, message_id: str) -> None:
        """Acknowledge receipt of a message."""
        self.bus.acknowledge(message_id)

    def register_agent(self, agent: Agent) -> None:
        """Register an agent in the federation directory."""
        self.agent_dir.register(agent)

    def register_all_agents(self) -> None:
        """Register Hermes agents in the federation directory."""
        for agent_name, capabilities in self.agent_capabilities.items():
            agent = Agent(
                system="hermes",
                name=agent_name,
                capabilities=capabilities,
                status="active",
            )
            self.agent_dir.register(agent)

    def get_health(self) -> dict:
        """Get Hermes health status (returns hermes gateway agent)."""
        return self.get_health_for_agent("hermes")

    def get_health_for_agent(self, agent_name: str) -> dict:
        """Get health status for a specific Hermes agent."""
        # Check if Hermes state DB exists and is recent
        state_db_path = os.path.expanduser("~/.hermes/state.db")
        if os.path.exists(state_db_path):
            mtime = os.path.getmtime(state_db_path)
            age_minutes = (time.time() - mtime) / 60
            status = "active" if age_minutes < 5 else "idle"
        else:
            status = "error"

        return {
            "system": "hermes",
            "agent": agent_name,
            "status": status,
            "timestamp": time.time(),
        }

    def report_health(self) -> None:
        """Report Hermes health metrics for all agents."""
        for agent_name in self.agent_capabilities.keys():
            health = self.get_health_for_agent(agent_name)
            self.health_reporter.report(
                system="hermes",
                agent=agent_name,
                status=health["status"],
                load=0.2,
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
                print(f"Error in Hermes polling loop: {e}")

            self._stop_event.wait(timeout=self.polling_interval)

    def _handle_message(self, envelope: Envelope) -> None:
        """Handle an incoming federation message."""
        print(f"Hermes received: {envelope.task_type} from {envelope.source_system}/{envelope.source_agent}")

        # Log the task for Hermes to process
        task_log_path = os.path.expanduser("~/.hermes/federation_task_log.json")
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
                system="hermes",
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

    adapter = HermesAdapter()

    if "--test-connection" in sys.argv:
        success = adapter.test_connection()
        print(f"Connection test: {'PASSED' if success else 'FAILED'}")
        sys.exit(0 if success else 1)
