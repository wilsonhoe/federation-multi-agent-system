"""
Health Dashboard
Displays federation health status in various formats.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime
import time
import os

from federation.health import FederationHealth, HealthSnapshot
from federation.health.alerts import AlertManager, Alert
from federation.base import System


class HealthDashboard:
    """Displays federation health status."""

    def __init__(self, refresh_interval: int = 5):
        self.refresh_interval = refresh_interval
        from federation.health.aggregator import HealthAggregator
        from federation.health.alerts import AlertManager
        self._aggregator = HealthAggregator()
        self._alert_manager = AlertManager()

    def display(self) -> str:
        """
        Display health status as formatted text.

        Returns:
            Formatted health status string
        """
        health = self._aggregator.collect_all()
        alerts = self._alert_manager.get_active_alerts()

        lines = []
        lines.append("=" * 60)
        lines.append(f"FEDERATION HEALTH DASHBOARD")
        lines.append(f"Timestamp: {health.timestamp}")
        lines.append(f"Overall Status: {self._format_status(health.overall_status)}")
        lines.append(f"Overall Load: {health.overall_load:.2f}")
        lines.append("-" * 60)
        lines.append("SYSTEM STATUS:")
        lines.append("")

        for system_snapshot in health.systems:
            lines.append(f"  {system_snapshot.system.value.upper()}:")
            lines.append(f"    Status: {self._format_status(system_snapshot.status)}")
            lines.append(f"    Load: {system_snapshot.load:.2f}")
            if system_snapshot.details:
                for key, value in system_snapshot.details.items():
                    if key not in ['error']:  # Don't clutter display with errors
                        lines.append(f"    {key}: {value}")
            lines.append("")

        lines.append("-" * 60)
        lines.append(f"ACTIVE ALERTS: {len(alerts)}")
        lines.append("")

        if alerts:
            for alert in alerts[:10]:  # Show max 10 alerts
                lines.append(f"  [{alert.level.value.upper()}] {alert.message}")
                lines.append(f"    Triggered: {alert.triggered_at}")
                lines.append("")
        else:
            lines.append("  No active alerts")
            lines.append("")

        lines.append("-" * 60)
        lines.append(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("=" * 60)

        return "\n".join(lines)

    def display_json(self) -> str:
        """
        Display health status as JSON.

        Returns:
            JSON formatted health status
        """
        import json

        health = self._aggregator.collect_all()
        alerts = self._alert_manager.get_active_alerts()

        data = {
            "timestamp": health.timestamp,
            "overall_status": health.overall_status,
            "overall_load": health.overall_load,
            "systems": [
                {
                    "system": s.system.value,
                    "agent": s.agent,
                    "status": s.status,
                    "load": s.load,
                    "details": s.details
                }
                for s in health.systems
            ],
            "active_alerts": [
                {
                    "id": a.id,
                    "type": a.alert_type.value,
                    "level": a.level.value,
                    "system": a.system.value if a.system else None,
                    "message": a.message,
                    "triggered_at": a.triggered_at
                }
                for a in alerts
            ]
        }

        return json.dumps(data, indent=2)

    def display_simple(self) -> str:
        """
        Display a simple one-line health status.

        Returns:
            Simple health status string
        """
        health = self._aggregator.collect_all()
        status_emoji = {
            "active": "🟢",
            "idle": "🟡",
            "error": "🔴"
        }.get(health.overall_status, "⚪")

        return f"{status_emoji} Federation: {health.overall_status.upper()} (Load: {health.overall_load:.2f})"

    def _format_status(self, status: str) -> str:
        """Format status with color indicators (for terminal display)."""
        # In a real terminal app, we might use color codes
        # For now, we'll just return the status
        return status

    def get_system_status(self, system: System) -> Optional[HealthSnapshot]:
        """Get the current status of a specific system."""
        health = self._aggregator.collect_all()
        for system_snapshot in health.systems:
            if system_snapshot.system == system:
                return system_snapshot
        return None

    def is_healthy(self) -> bool:
        """Check if the federation is healthy (no error systems)."""
        health = self._aggregator.collect_all()
        return health.overall_status != "error"

    def get_summary(self) -> Dict[str, Any]:
        """Get a summary of federation health."""
        health = self._aggregator.collect_all()
        alerts = self._alert_manager.get_active_alerts()

        return {
            "timestamp": health.timestamp,
            "overall_status": health.overall_status,
            "overall_load": health.overall_load,
            "systems_count": len(health.systems),
            "active_systems": len([s for s in health.systems if s.status == "active"]),
            "alerts_count": len(alerts),
            "critical_alerts": len([a for a in alerts if a.level.value == "critical"]),
            "warning_alerts": len([a for a in alerts if a.level.value == "warning"]),
            "info_alerts": len([a for a in alerts if a.level.value == "info"])
        }


def demo():
    """Demo the health dashboard."""
    dashboard = HealthDashboard()

    print("Federation Health Dashboard Demo")
    print("=" * 40)

    # Display simple status
    print(dashboard.display_simple())
    print()

    # Display full dashboard
    print(dashboard.display())
    print()

    # Display JSON
    print("JSON Output:")
    print(dashboard.display_json())


if __name__ == "__main__":
    demo()