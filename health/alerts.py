"""
Alert Management System
Manages health alerts and notifications for the federation.
"""

from typing import List, Dict, Any, Optional, Callable
from datetime import datetime, timedelta
from enum import Enum
import json
import os

from federation.health import FederationHealth, HealthSnapshot
from federation.base import System


class AlertLevel(Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class AlertType(Enum):
    """Types of alerts."""
    SYSTEM_DOWN = "system_down"
    HIGH_LOAD = "high_load"
    SYSTEM_ERROR = "system_error"
    HEALTH_DEGRADATION = "health_degradation"
    MISSING_HEARTBEAT = "missing_heartbeat"
    VERIFICATION_FAILURE = "verification_failure"
    TASK_BACKLOG = "task_backlog"


@dataclass
class AlertCondition:
    """Defines when an alert should be triggered."""
    alert_type: AlertType
    level: AlertLevel
    system: Optional[System] = None  # None means all systems
    condition: str  # Python expression to evaluate
    message_template: str
    cooldown_minutes: int = 5  # Minimum time between similar alerts
    enabled: bool = True


@dataclass
class Alert:
    """An active alert."""
    id: str
    alert_type: AlertType
    level: AlertLevel
    system: Optional[System]
    message: str
    triggered_at: str
    condition: str
    metadata: Dict[str, Any] = None


class AlertManager:
    """Manages alert rules and triggering."""

    def __init__(self, storage_path: Optional[str] = None):
        self.storage_path = os.path.expanduser(storage_path or "~/.claude/federation/alerts")
        os.makedirs(self.storage_path, exist_ok=True)
        self._alerts_file = os.path.join(self.storage_path, "active_alerts.json")
        self._history_file = os.path.join(self.storage_path, "alert_history.json")
        self._rules: List[AlertCondition] = []
        self._last_alert_times: Dict[str, datetime] = {}  # alert_key -> last_time
        self._load_rules()
        self._load_active_alerts()

    def _load_rules(self):
        """Load alert rules from configuration."""
        # Default alert rules
        self._rules = [
            AlertCondition(
                alert_type=AlertType.SYSTEM_DOWN,
                level=AlertLevel.CRITICAL,
                condition="system.status == 'error'",
                message_template="System {system.system} {system.agent} is in error state",
                cooldown_minutes=1
            ),
            AlertCondition(
                alert_type=AlertType.HIGH_LOAD,
                level=AlertLevel.WARNING,
                condition="system.load > 0.8",
                message_template="System {system.system} {system.agent} has high load: {system.load:.2f}",
                cooldown_minutes=10
            ),
            AlertCondition(
                alert_type=AlertType.SYSTEM_ERROR,
                level=AlertLevel.CRITICAL,
                condition="system.status == 'error'",
                message_template="System {system.system} {system.agent} reported error: {system.details.get('error', 'Unknown')}",
                cooldown_minutes=5
            ),
            AlertCondition(
                alert_type=AlertType.VERIFICATION_FAILURE,
                level=AlertLevel.WARNING,
                condition="system.details.get('verification_failed', False)",
                message_template="Verification failures detected in {system.system}",
                cooldown_minutes=5
            )
        ]
        self._save_rules()

    def _save_rules(self):
        """Save alert rules to storage."""
        try:
            rules_data = []
            for rule in self._rules:
                rules_data.append({
                    "alert_type": rule.alert_type.value,
                    "level": rule.level.value,
                    "system": rule.system.value if rule.system else None,
                    "condition": rule.condition,
                    "message_template": rule.message_template,
                    "cooldown_minutes": rule.cooldown_minutes,
                    "enabled": rule.enabled
                })
            with open(self._alerts_file.replace("active_alerts.json", "rules.json"), 'w') as f:
                json.dump(rules_data, f, indent=2)
        except Exception as e:
            print(f"Warning: Could not save alert rules: {e}")

    def _load_active_alerts(self):
        """Load currently active alerts from storage."""
        try:
            if os.path.exists(self._alerts_file):
                with open(self._alerts_file, 'r') as f:
                    data = json.load(f)
                    self._active_alerts = {alert_id: Alert(**alert_data) for alert_id, alert_data in data.items()}
            else:
                self._active_alerts = {}
        except Exception:
            self._active_alerts = {}

    def _save_active_alerts(self):
        """Save currently active alerts to storage."""
        try:
            data = {alert_id: alert.__dict__ for alert_id, alert in self._active_alerts.items()}
            with open(self._alerts_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Warning: Could not save active alerts: {e}")

    def evaluate_health(self, health: FederationHealth) -> List[Alert]:
        """
        Evaluate federation health and trigger alerts as needed.

        Args:
            health: Current federation health snapshot

        Returns:
            List of newly triggered alerts
        """
        new_alerts = []

        for system_snapshot in health.systems:
            for rule in self._rules:
                if not rule.enabled:
                    continue

                # Check if rule applies to this system
                if rule.system and rule.system != system_snapshot.system:
                    continue

                # Evaluate condition
                try:
                    # Create evaluation context
                    context = {
                        "system": system_snapshot,
                        "health": health,
                        "timestamp": health.timestamp
                    }

                    # Simple condition evaluation (in practice, use a safe expression evaluator)
                    if self._evaluate_condition(rule.condition, context):
                        alert_key = f"{rule.alert_type.value}_{rule.system.value if rule.system else 'all'}_{system_snapshot.system.value}_{system_snapshot.agent}"

                        # Check cooldown
                        last_alert = self._last_alert_times.get(alert_key)
                        if last_alert:
                            time_since = (datetime.now() - last_alert).total_seconds() / 60
                            if time_since < rule.cooldown_minutes:
                                continue  # Still in cooldown

                        # Create alert
                        alert = Alert(
                            id=f"{alert_key}_{int(datetime.now().timestamp())}",
                            alert_type=rule.alert_type,
                            level=rule.level,
                            system=system_snapshot.system,
                            message=rule.message_template.format(
                                system=system_snapshot,
                                health=health
                            ),
                            triggered_at=health.timestamp,
                            condition=rule.condition,
                            metadata={}
                        )

                        self._active_alerts[alert.id] = alert
                        self._last_alert_times[alert_key] = datetime.now()
                        new_alerts.append(alert)

                except Exception as e:
                    print(f"Warning: Error evaluating alert condition '{rule.condition}': {e}")

        # Save updated alerts
        self._save_active_alerts()
        return new_alerts

    def _evaluate_condition(self, condition: str, context: Dict[str, Any]) -> bool:
        """
        Safely evaluate an alert condition.
        In a production system, this would use a proper expression evaluator like
        Python's ast.literal_eval or a dedicated library.
        """
        # For simplicity, we'll handle a few basic cases
        # In practice, this should be replaced with a safe expression evaluator

        # Handle simple status checks
        if "system.status == 'error'" in condition:
            system = context.get("system")
            if system and hasattr(system, 'status'):
                return system.status == "error"
            return False

        if "system.status == 'active'" in condition:
            system = context.get("system")
            if system and hasattr(system, 'status'):
                return system.status == "active"
            return False

        if "system.load >" in condition:
            try:
                threshold = float(condition.split(">")[1].strip())
                system = context.get("system")
                if system and hasattr(system, 'load'):
                    return system.load > threshold
            except (ValueError, IndexError):
                pass
            return False

        if "system.load <" in condition:
            try:
                threshold = float(condition.split("<")[1].strip())
                system = context.get("system")
                if system and hasattr(system, 'load'):
                    return system.load < threshold
            except (ValueError, IndexError):
                pass
            return False

        # Handle details checks
        if "system.details.get('verification_failed', False)" in condition:
            system = context.get("system")
            if system and hasattr(system, 'details'):
                return system.details.get('verification_failed', False)
            return False

        # Default to False for unrecognized conditions (safe default)
        return False

    def get_active_alerts(self) -> List[Alert]:
        """Get currently active alerts."""
        return list(self._active_alerts.values())

    def clear_alert(self, alert_id: str) -> bool:
        """Manually clear an alert."""
        if alert_id in self._active_alerts:
            del self._active_alerts[alert_id]
            self._save_active_alerts()
            return True
        return False

    def clear_all_alerts(self):
        """Clear all active alerts."""
        self._active_alerts.clear()
        self._save_active_alerts()

    def get_alert_history(self, limit: Optional[int] = None) -> List[Alert]:
        """Get alert history."""
        # In a full implementation, this would load from history file
        # For now, we'll return an empty list as history is not fully implemented
        return []


# Global alert manager instance
_alert_manager = None


def get_alert_manager() -> AlertManager:
    """Get or create the global alert manager."""
    global _alert_manager
    if _alert_manager is None:
        _alert_manager = AlertManager()
    return _alert_manager