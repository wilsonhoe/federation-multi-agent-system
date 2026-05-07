"""
Health Reporting - Federation health metrics collection and aggregation.
"""

import json
import os
import uuid
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import List, Optional, Dict, Any

import sqlite3


@dataclass
class HealthSnapshot:
    """A snapshot of system health at a point in time."""
    system: str
    agent: str
    status: str  # active, idle, busy, error
    load: float  # 0.0 to 1.0
    last_seen: str
    metrics: Optional[Dict[str, Any]] = None


class HealthReporter:
    """Report health metrics from a system to the federation bus."""

    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = os.path.expanduser("~/.claude/session-handoff/handoff.db")
        self.db_path = db_path

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def report(
        self,
        system: str,
        agent: str,
        status: str = "active",
        load: float = 0.0,
        metrics: Optional[Dict[str, float]] = None,
    ) -> None:
        """Report health metrics for a system/agent."""
        # Normalize status to valid constraint values
        valid_statuses = {"active", "idle", "busy", "error"}
        if status not in valid_statuses:
            status = "error"

        conn = self._get_connection()
        try:
            cursor = conn.cursor()

            # Record main metric
            cursor.execute("""
                INSERT INTO health_metrics
                (system, agent, metric_name, metric_value, metric_unit, status, load, recorded_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                system,
                agent,
                "health_status",
                1.0 if status == "active" else 0.0,
                "bool",
                status,
                load,
                datetime.utcnow().isoformat(),
            ))

            # Record additional metrics
            if metrics:
                for name, value in metrics.items():
                    cursor.execute("""
                        INSERT INTO health_metrics
                        (system, agent, metric_name, metric_value, metric_unit, status, load, recorded_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        system,
                        agent,
                        name,
                        value,
                        "value",
                        status,
                        load,
                        datetime.utcnow().isoformat(),
                    ))

            conn.commit()
        finally:
            conn.close()

    def get_health(self, system: str) -> List[HealthSnapshot]:
        """Get latest health snapshot for a system."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT system, agent, status, load, MAX(recorded_at) as last_seen
                FROM health_metrics
                WHERE system = ?
                AND recorded_at > datetime('now', '-5 minutes')
                GROUP BY system, agent
            """, (system,))

            rows = cursor.fetchall()
            return [
                HealthSnapshot(
                    system=row["system"],
                    agent=row["agent"],
                    status=row["status"],
                    load=row["load"],
                    last_seen=row["last_seen"],
                )
                for row in rows
            ]
        finally:
            conn.close()

    def get_all_health(self) -> List[HealthSnapshot]:
        """Get latest health snapshots for all systems."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT system, agent, status, load, MAX(recorded_at) as last_seen
                FROM health_metrics
                WHERE recorded_at > datetime('now', '-5 minutes')
                GROUP BY system, agent
                ORDER BY system, agent
            """)

            rows = cursor.fetchall()
            return [
                HealthSnapshot(
                    system=row["system"],
                    agent=row["agent"],
                    status=row["status"],
                    load=row["load"],
                    last_seen=row["last_seen"],
                )
                for row in rows
            ]
        finally:
            conn.close()


class HealthAggregator:
    """Aggregate and trend health metrics across the federation."""

    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = os.path.expanduser("~/.claude/session-handoff/handoff.db")
        self.db_path = db_path

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def collect_all(self) -> Dict[str, Any]:
        """Collect health data from all federation members."""
        reporter = HealthReporter(self.db_path)
        snapshots = reporter.get_all_health()

        result = {
            "timestamp": datetime.utcnow().isoformat(),
            "systems": {},
        }

        for snapshot in snapshots:
            if snapshot.system not in result["systems"]:
                result["systems"][snapshot.system] = {
                    "agents": [],
                    "summary": {"active": 0, "idle": 0, "busy": 0, "error": 0},
                }

            result["systems"][snapshot.system]["agents"].append(asdict(snapshot))
            result["systems"][snapshot.system]["summary"][snapshot.status] += 1

        return result

    def get_trends(
        self,
        system: str,
        metric: str,
        duration_minutes: int = 60,
    ) -> List[Dict[str, Any]]:
        """Get trend data for a specific metric."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT recorded_at, metric_value
                FROM health_metrics
                WHERE system = ?
                AND metric_name = ?
                AND recorded_at > datetime('now', ?)
                ORDER BY recorded_at ASC
            """, (system, metric, f"-{duration_minutes} minutes"))

            rows = cursor.fetchall()
            return [
                {"timestamp": row["recorded_at"], "value": row["metric_value"]}
                for row in rows
            ]
        finally:
            conn.close()


class AlertCondition:
    """Condition for triggering an alert."""

    def __init__(
        self,
        metric: str,
        operator: str,  # gt, lt, eq, gte, lte
        threshold: float,
    ):
        self.metric = metric
        self.operator = operator
        self.threshold = threshold

    def evaluate(self, value: float) -> bool:
        if self.operator == "gt":
            return value > self.threshold
        elif self.operator == "lt":
            return value < self.threshold
        elif self.operator == "eq":
            return value == self.threshold
        elif self.operator == "gte":
            return value >= self.threshold
        elif self.operator == "lte":
            return value <= self.threshold
        return False


class Alert:
    """Represents a triggered alert."""

    def __init__(
        self,
        name: str,
        system: str,
        agent: str,
        condition: AlertCondition,
        current_value: float,
        message: str,
    ):
        self.name = name
        self.system = system
        self.agent = agent
        self.condition = condition
        self.current_value = current_value
        self.message = message
        self.timestamp = datetime.utcnow().isoformat()


class AlertManager:
    """Manage and evaluate alert rules."""

    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = os.path.expanduser("~/.claude/session-handoff/handoff.db")
        self.db_path = db_path
        self.rules: Dict[str, AlertCondition] = {}

    def add_rule(self, name: str, condition: AlertCondition) -> None:
        """Add an alert rule."""
        self.rules[name] = condition

    def evaluate(self, health_data: Dict[str, Any]) -> List[Alert]:
        """Evaluate health data against all rules."""
        alerts = []
        for name, condition in self.rules.items():
            for system_name, system_data in health_data.get("systems", {}).items():
                for agent in system_data.get("agents", []):
                    if condition.metric in agent:
                        value = agent[condition.metric]
                        if condition.evaluate(value):
                            alerts.append(Alert(
                                name=name,
                                system=system_name,
                                agent=agent["agent"],
                                condition=condition,
                                current_value=value,
                                message=f"{name}: {system_name}/{agent['agent']} {condition.metric}={value} ({condition.operator} {condition.threshold})",
                            ))
        return alerts
