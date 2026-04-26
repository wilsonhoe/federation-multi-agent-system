"""
Agent Registry - Cross-system agent directory for the federation.
"""

import json
import os
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any

import sqlite3


@dataclass
class Agent:
    """Represents an agent in the federation directory."""
    system: str
    name: str
    capabilities: List[str]
    status: str = "active"  # active, idle, busy, error, offline
    metadata: Optional[Dict[str, Any]] = None


class AgentDirectory:
    """Directory of agents across all federation systems."""

    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = os.path.expanduser("~/.claude/session-handoff/handoff.db")
        self.db_path = db_path

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def register(self, agent: Agent) -> None:
        """Register an agent in the directory."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO agent_registry
                (system, agent_name, capabilities, status, metadata, last_seen)
                VALUES (?, ?, ?, ?, ?, datetime('now'))
            """, (
                agent.system,
                agent.name,
                json.dumps(agent.capabilities),
                agent.status,
                json.dumps(agent.metadata) if agent.metadata else None,
            ))
            conn.commit()
        finally:
            conn.close()

    def find(
        self,
        task_type: Optional[str] = None,
        capability: Optional[str] = None,
        system: Optional[str] = None,
        status: str = "active",
    ) -> List[Agent]:
        """Find agents matching criteria."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            query = "SELECT * FROM agent_registry WHERE 1=1"
            params = []

            if system:
                query += " AND system = ?"
                params.append(system)

            if status:
                query += " AND status = ?"
                params.append(status)

            cursor.execute(query, params)
            rows = cursor.fetchall()

            agents = []
            for row in rows:
                agent = Agent(
                    system=row["system"],
                    name=row["agent_name"],
                    capabilities=json.loads(row["capabilities"]) if row["capabilities"] else [],
                    status=row["status"],
                    metadata=json.loads(row["metadata"]) if row["metadata"] else None,
                )

                # Filter by capability if specified
                if capability:
                    if capability not in agent.capabilities:
                        continue

                # Filter by task_type mapping to capability
                if task_type:
                    task_capability_map = {
                        "code_review": ["code_review", "code-analysis"],
                        "tdd": ["tdd", "test_driven_development"],
                        "research": ["research", "web_search"],
                        "deploy": ["deployment", "devops"],
                        "messaging": ["messaging", "discord", "telegram"],
                        "memory": ["memory", "search"],
                        "browser": ["browser", "automation"],
                    }
                    required = task_capability_map.get(task_type, [task_type])
                    if not any(c in agent.capabilities for c in required):
                        continue

                agents.append(agent)

            return agents
        finally:
            conn.close()

    def get_capabilities(self, system: str, agent_name: str) -> List[str]:
        """Get capabilities for a specific agent."""
        agents = self.find(system=system)
        for agent in agents:
            if agent.name == agent_name:
                return agent.capabilities
        return []

    def update_status(self, system: str, agent_name: str, status: str) -> None:
        """Update agent status."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE agent_registry
                SET status = ?, last_seen = datetime('now')
                WHERE system = ? AND agent_name = ?
            """, (status, system, agent_name))
            conn.commit()
        finally:
            conn.close()
