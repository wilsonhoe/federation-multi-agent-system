"""
Health Collectors
Collect health metrics from individual federation systems.
"""

import abc
import psutil
import time
from typing import Dict, Any, Optional
from datetime import datetime
import os
import sqlite3

from federation.base import System
from federation.health import HealthSnapshot


class BaseHealthCollector(abc.ABC):
    """Base class for health collectors."""

    @abc.abstractmethod
    def collect(self) -> HealthSnapshot:
        """Collect health metrics for the system."""
        pass


class OpenClawHealthCollector(BaseHealthCollector):
    """Collects health metrics for OpenClaw system."""

    def __init__(self, bridge_dir: str = "~/bridge"):
        self.bridge_dir = os.path.expanduser(bridge_dir)

    def collect(self) -> HealthSnapshot:
        """Collect OpenClaw health metrics from bridge files and process status."""
        # Check if OpenClaw processes are running
        openclaw_running = self._check_openclaw_processes()

        # Check bridge files for recent activity
        bridge_activity = self._check_bridge_activity()

        # Determine status
        if openclaw_running and bridge_activity:
            status = "active"
            load = 0.7  # Arbitrary load when active
        elif openclaw_running:
            status = "idle"
            load = 0.3
        else:
            status = "error"
            load = 0.0

        return HealthSnapshot(
            system=System.OPENCLAW,
            timestamp=datetime.now().isoformat(),
            status=status,
            load=load,
            details={
                "processes_running": openclaw_running,
                "bridge_activity": bridge_activity,
                "bridge_dir": self.bridge_dir
            }
        )

    def _check_openclaw_processes(self) -> bool:
        """Check if OpenClaw processes are running."""
        try:
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                cmdline = proc.info['cmdline']
                if cmdline and any('openclaw' in str(arg).lower() for arg in cmdline):
                    return True
            return False
        except Exception:
            return False

    def _check_bridge_activity(self) -> bool:
        """Check if bridge files have been updated recently."""
        try:
            bridge_path = Path(self.bridge_dir)
            if not bridge_path.exists():
                return False

            # Check if any bridge files have been modified in the last 5 minutes
            cutoff_time = time.time() - (5 * 60)  # 5 minutes ago

            for file_path in bridge_path.glob("*.md"):
                if file_path.stat().st_mtime > cutoff_time:
                    return True

            return False
        except Exception:
            return False


class ClaudeCodeHealthCollector(BaseHealthCollector):
    """Collects health metrics for Claude Code system."""

    def __init__(self, hooks_dir: str = "~/.claude/scripts/hooks"):
        self.hooks_dir = os.path.expanduser(hooks_dir)

    def collect(self) -> HealthSnapshot:
        """Collect Claude Code health metrics from hook statistics and process status."""
        # Check if Claude Code processes are running
        claude_code_running = self._check_claude_code_processes()

        # Check hook usage statistics
        hook_activity = self._check_hook_activity()

        # Determine status
        if claude_code_running and hook_activity:
            status = "active"
            load = 0.6
        elif claude_code_running:
            status = "idle"
            load = 0.2
        else:
            status = "error"
            load = 0.0

        return HealthSnapshot(
            system=System.CLAUDE_CODE,
            timestamp=datetime.now().isoformat(),
            status=status,
            load=load,
            details={
                "processes_running": claude_code_running,
                "hook_activity": hook_activity,
                "hooks_dir": self.hooks_dir
            }
        )

    def _check_claude_code_processes(self) -> bool:
        """Check if Claude Code processes are running."""
        try:
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                cmdline = proc.info['cmdline']
                if cmdline and any('claude' in str(arg).lower() for arg in cmdline):
                    # Filter out grep/ps itself
                    if not any(x in str(cmdline).lower() for x in ['grep', 'ps', 'sh']):
                        return True
            return False
        except Exception:
            return False

    def _check_hook_activity(self) -> bool:
        """Check if federation hooks have been used recently."""
        try:
            hooks_path = Path(self.hooks_dir)
            if not hooks_path.exists():
                return False

            # Look for federation-related hooks
            federation_hooks = list(hooks_path.glob("*federation*"))
            if federation_hooks:
                # Check if any have been modified recently
                cutoff_time = time.time() - (10 * 60)  # 10 minutes ago
                for hook in federation_hooks:
                    if hook.stat().st_mtime > cutoff_time:
                        return True

            return False
        except Exception:
            return False


class HermesHealthCollector(BaseHealthCollector):
    """Collects health metrics for Hermes system."""

    def __init__(self, hermes_dir: str = "~/.hermes"):
        self.hermes_dir = os.path.expanduser(hermes_dir)

    def collect(self) -> HealthSnapshot:
        """Collect Hermes health metrics from gateway state and process status."""
        # Check if Hermes processes are running
        hermes_running = self._check_hermes_processes()

        # Check Hermes state database
        state_healthy = self._check_hermes_state()

        # Determine status
        if hermes_running and state_healthy:
            status = "active"
            load = 0.5
        elif hermes_running:
            status = "idle"
            load = 0.2
        else:
            status = "error"
            load = 0.0

        return HealthSnapshot(
            system=System.HERMES,
            timestamp=datetime.now().isoformat(),
            status=status,
            load=load,
            details={
                "processes_running": hermes_running,
                "state_healthy": state_healthy,
                "hermes_dir": self.hermes_dir
            }
        )

    def _check_hermes_processes(self) -> bool:
        """Check if Hermes processes are running."""
        try:
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                cmdline = proc.info['cmdline']
                if cmdline and any('hermes' in str(arg).lower() for arg in cmdline):
                    return True
            return False
        except Exception:
            return False

    def _check_hermes_state(self) -> bool:
        """Check if Hermes state database exists and is healthy."""
        try:
            state_db = Path(self.hermes_dir) / "state.db"
            if not state_db.exists():
                return False

            # Check if database is readable and not locked
            conn = sqlite3.connect(str(state_db), timeout=5.0)
            conn.execute("SELECT 1").fetchone()
            conn.close()
            return True
        except Exception:
            return False


def get_collector(system: System) -> BaseHealthCollector:
    """Get the appropriate health collector for a system."""
    collectors = {
        System.OPENCLAW: OpenClawHealthCollector(),
        System.CLAUDE_CODE: ClaudeCodeHealthCollector(),
        System.HERMES: HermesHealthCollector(),
    }
    return collectors.get(system, BaseHealthCollector())