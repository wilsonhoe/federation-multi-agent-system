"""
Federation Layer - Multi-Agent Interoperability System
Enables OpenClaw, Claude Code CLI, and Hermes to work together.
"""

from federation.base import BaseAdapter, Envelope, System
from federation.bus import FederationBus
from federation.health import HealthReporter, HealthSnapshot
from federation.skills import SkillRegistry, FederationSkill
from federation.agents import AgentDirectory, Agent
from federation.handoff import HandoffProtocol, HandoffState

__version__ = "1.0.0"
__all__ = [
    "BaseAdapter",
    "Envelope",
    "System",
    "FederationBus",
    "HealthReporter",
    "HealthSnapshot",
    "SkillRegistry",
    "FederationSkill",
    "AgentDirectory",
    "Agent",
    "HandoffProtocol",
    "HandoffState",
]
