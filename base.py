"""
Base Adapter Abstract Class
Defines the interface all federation adapters must implement.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import List, Dict, Any, Optional


class System(Enum):
    OPENCLAW = "openclaw"
    CLAUDE_CODE = "claude_code"
    HERMES = "hermes"


@dataclass
class Envelope:
    """Federation message envelope"""
    version: str
    id: str
    timestamp: str
    source_system: str
    source_agent: str
    target_system: str
    target_agent: str
    task_type: str
    task_payload: Dict[str, Any]
    task_priority: str = "medium"
    callback_id: Optional[str] = None
    error: Optional[Dict[str, Any]] = None
    verification: Optional[Dict[str, Any]] = None
    health: Optional[Dict[str, Any]] = None
    acked: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "id": self.id,
            "timestamp": self.timestamp,
            "source_system": self.source_system,
            "source_agent": self.source_agent,
            "target_system": self.target_system,
            "target_agent": self.target_agent,
            "task_type": self.task_type,
            "task_payload": self.task_payload,
            "task_priority": self.task_priority,
            "callback_id": self.callback_id,
            "error": self.error,
            "verification": self.verification,
            "health": self.health,
            "acked": self.acked,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Envelope":
        return cls(
            version=data.get("version", "1.0"),
            id=data["id"],
            timestamp=data["timestamp"],
            source_system=data["source_system"],
            source_agent=data["source_agent"],
            target_system=data["target_system"],
            target_agent=data["target_agent"],
            task_type=data["task_type"],
            task_payload=data["task_payload"],
            task_priority=data.get("task_priority", "medium"),
            callback_id=data.get("callback_id"),
            error=data.get("error"),
            verification=data.get("verification"),
            health=data.get("health"),
            acked=data.get("acked", False),
        )


class BaseAdapter(ABC):
    """
    Abstract base class for all federation adapters.

    Each system (OpenClaw, Claude Code, Hermes) implements this interface
    to connect to the federation bus.
    """

    @abstractmethod
    def publish(self, envelope: Envelope) -> str:
        """
        Publish a message to the federation bus.

        Args:
            envelope: The message envelope to publish

        Returns:
            The message ID
        """
        pass

    @abstractmethod
    def get_messages(self, target_system: str, target_agent: str = "*") -> List[Envelope]:
        """
        Get messages for a specific system/agent.

        Args:
            target_system: The target system ('openclaw', 'claude_code', 'hermes', '*')
            target_agent: The target agent name or '*' for all

        Returns:
            List of envelopes addressed to the target
        """
        pass

    @abstractmethod
    def acknowledge(self, message_id: str) -> None:
        """
        Acknowledge receipt of a message.

        Args:
            message_id: The ID of the message to acknowledge
        """
        pass

    @abstractmethod
    def register_agent(self, agent: "Agent") -> None:
        """
        Register an agent in the federation directory.

        Args:
            agent: The agent to register
        """
        pass

    @abstractmethod
    def get_health(self) -> "HealthSnapshot":
        """
        Get the health status of this adapter's system.

        Returns:
            Health snapshot for this system
        """
        pass
