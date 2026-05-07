#!/usr/bin/env python3
"""
Federation Adapter Daemon Runner
Keeps adapters running persistently with proper signal handling.
"""

import sys
import os
import signal
import time
import argparse
from pathlib import Path

# Add federation to path
script_dir = Path(__file__).parent
sys.path.insert(0, str(script_dir))
sys.path.insert(0, str(script_dir.parent))

# Direct imports - avoid federation module namespace
sys.path.insert(0, str(script_dir))
from adapters.claude_code import ClaudeCodeAdapter
from adapters.openclaw import OpenClawAdapter
from adapters.hermes import HermesAdapter


class DaemonRunner:
    """Runs a federation adapter as a persistent daemon."""

    def __init__(self, adapter_name: str, polling_interval: int = 30):
        self.adapter_name = adapter_name
        self.polling_interval = polling_interval
        self.adapter = None
        self._shutdown = False

        # Map adapter names to classes
        self.adapters = {
            "claude_code": ClaudeCodeAdapter,
            "openclaw": OpenClawAdapter,
            "hermes": HermesAdapter,
        }

        # Setup signal handlers
        signal.signal(signal.SIGTERM, self._signal_handler)
        signal.signal(signal.SIGINT, self._signal_handler)

    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully."""
        print(f"[{self.adapter_name}] Received signal {signum}, shutting down...")
        self._shutdown = True
        if self.adapter:
            self.adapter.stop_polling()

    def run(self):
        """Main daemon loop."""
        adapter_class = self.adapters.get(self.adapter_name)
        if not adapter_class:
            print(f"Unknown adapter: {self.adapter_name}")
            print(f"Available: {', '.join(self.adapters.keys())}")
            return 1

        print(f"[{self.adapter_name}] Starting federation adapter daemon...")

        # Initialize adapter with default paths
        db_path = os.path.expanduser("~/.claude/federation/vcv_registry.db")
        signals_dir = os.path.expanduser("~/.claude/federation/signals")

        self.adapter = adapter_class(
            db_path=db_path,
            signals_dir=signals_dir,
            polling_interval=self.polling_interval
        )

        # Test connection
        if not self.adapter.test_connection():
            print(f"[{self.adapter_name}] Connection test failed, exiting")
            return 1

        print(f"[{self.adapter_name}] Connection test passed")

        # Register agents
        self.adapter.register_all_agents()
        print(f"[{self.adapter_name}] Agents registered")

        # Start polling
        self.adapter.start_polling()
        print(f"[{self.adapter_name}] Polling started (interval: {self.polling_interval}s)")

        # Keep daemon alive
        try:
            while not self._shutdown:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
            print(f"[{self.adapter_name}] Stopping...")
            self.adapter.stop_polling()
            print(f"[{self.adapter_name}] Stopped")

        return 0


def main():
    parser = argparse.ArgumentParser(description="Federation Adapter Daemon")
    parser.add_argument("adapter", choices=["claude_code", "openclaw", "hermes"],
                       help="Adapter to run")
    parser.add_argument("--interval", "-i", type=int, default=30,
                       help="Polling interval in seconds (default: 30)")
    parser.add_argument("--daemon", "-d", action="store_true",
                       help="Run as background daemon (fork)")
    parser.add_argument("--test-connection", action="store_true",
                       help="Test connection and exit")

    args = parser.parse_args()

    if args.test_connection:
        # Just test connection and exit
        adapter_class = {
            "claude_code": ClaudeCodeAdapter,
            "openclaw": OpenClawAdapter,
            "hermes": HermesAdapter,
        }.get(args.adapter)

        if not adapter_class:
            print(f"Unknown adapter: {args.adapter}")
            return 1

        db_path = os.path.expanduser("~/.claude/federation/vcv_registry.db")
        signals_dir = os.path.expanduser("~/.claude/federation/signals")
        adapter = adapter_class(db_path=db_path, signals_dir=signals_dir)
        success = adapter.test_connection()
        print(f"Connection test: {'PASSED' if success else 'FAILED'}")
        return 0 if success else 1

    if args.daemon:
        # Fork to background
        pid = os.fork()
        if pid > 0:
            print(f"Daemon started with PID {pid}")
            sys.exit(0)

    runner = DaemonRunner(args.adapter, args.interval)
    sys.exit(runner.run())


if __name__ == "__main__":
    main()
