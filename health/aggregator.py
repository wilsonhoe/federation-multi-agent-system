"""
Health Aggregator
Aggregates health metrics from all federation systems.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import statistics

from federation.health import HealthSnapshot, FederationHealth
from federation.health.collectors import get_collector, BaseHealthCollector
from federation.base import System


class HealthAggregator:
    """Aggregates health metrics from all federation systems."""

    def __init__(self):
        self.collectors = {
            System.OPENCLAW: None,  # Lazy initialization
            System.CLAUDE_CODE: None,
            System.HERMES: None,
        }
        self._history: List[FederationHealth] = []
        self._max_history = 1000  # Keep last 1000 readings

    def _get_collector(self, system: System) -> BaseHealthCollector:
        """Get or initialize collector for a system."""
        if self.collectors[system] is None:
            self.collectors[system] = get_collector(system)
        return self.collectors[system]

    def collect_all(self) -> FederationHealth:
        """Collect health metrics from all systems."""
        snapshots = []

        for system in System:
            try:
                collector = self._get_collector(system)
                snapshot = collector.collect()
                snapshots.append(snapshot)
            except Exception as e:
                # If collection fails, create an error snapshot
                snapshots.append(HealthSnapshot(
                    system=system,
                    timestamp=datetime.now().isoformat(),
                    status="error",
                    load=0.0,
                    details={"error": str(e)}
                ))

        # Create federation health summary
        federation_health = FederationHealth(
            timestamp=datetime.now().isoformat(),
            systems=snapshots,
            overall_status=self._calculate_overall_status(snapshots),
            overall_load=self._calculate_overall_load(snapshots)
        )

        # Add to history
        self._add_to_history(federation_health)

        return federation_health

    def _calculate_overall_status(self, snapshots: List[HealthSnapshot]) -> str:
        """Calculate overall federation status."""
        statuses = [s.status for s in snapshots]

        # If any system is error, overall is error
        if "error" in statuses:
            return "error"

        # If any system is idle, overall is idle (degraded)
        if "idle" in statuses:
            return "idle"

        # If all are active, overall is active
        if all(s == "active" for s in statuses):
            return "active"

        # Default to error if we can't determine
        return "error"

    def _calculate_overall_load(self, snapshots: List[HealthSnapshot]) -> float:
        """Calculate overall federation load as average of system loads."""
        if not snapshots:
            return 0.0

        loads = [s.load for s in snapshots if s.load is not None]
        if not loads:
            return 0.0

        return statistics.mean(loads)

    def _add_to_history(self, health: FederationHealth):
        """Add health reading to history, maintaining size limit."""
        self._history.append(health)
        if len(self._history) > self._max_history:
            self._history.pop(0)

    def get_trends(self, system: System, metric: str, duration: timedelta) -> List[Dict[str, Any]]:
        """
        Get health trends for a specific system and metric over a duration.

        Args:
            system: The system to get trends for
            metric: The metric to track (e.g., 'load', 'status')
            duration: How far back to look

        Returns:
            List of data points with timestamp and value
        """
        cutoff_time = datetime.now() - duration
        trends = []

        for health in self._history:
            if health.timestamp >= cutoff_time.isoformat():
                # Find the system snapshot
                for system_snapshot in health.systems:
                    if system_snapshot.system == system:
                        value = None
                        if metric == 'load':
                            value = system_snapshot.load
                        elif metric == 'status':
                            # Convert status to numeric value for trending
                            status_map = {"error": 0, "idle": 0.5, "active": 1.0}
                            value = status_map.get(system_snapshot.status, 0)
                        elif metric in system_snapshot.details:
                            value = system_snapshot.details.get(metric)

                        if value is not None:
                            trends.append({
                                "timestamp": health.timestamp,
                                "value": value
                            })
                        break

        return trends

    def get_history(self, limit: Optional[int] = None) -> List[FederationHealth]:
        """
        Get health history.

        Args:
            limit: Maximum number of readings to return (None for all)

        Returns:
            List of FederationHealth readings
        """
        if limit is None:
            return self._history.copy()
        return self._history[-limit:] if limit > 0 else []

    def get_latest(self) -> Optional[FederationHealth]:
        """Get the most recent health reading."""
        return self._history[-1] if self._history else None

    def is_system_healthy(self, system: System) -> bool:
        """Check if a specific system is currently healthy."""
        latest = self.get_latest()
        if not latest:
            return False

        for system_snapshot in latest.systems:
            if system_snapshot.system == system:
                return system_snapshot.status == "active"
        return False

    def get_system_load(self, system: System) -> Optional[float]:
        """Get the current load for a specific system."""
        latest = self.get_latest()
        if not latest:
            return None

        for system_snapshot in latest.systems:
            if system_snapshot.system == system:
                return system_snapshot.load
        return None