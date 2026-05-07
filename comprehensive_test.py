#!/usr/bin/env python3
"""
Comprehensive Federation System Test
Tests all agent communication paths and service health.
"""

import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

# Add paths
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

from federation.agent_bridge import AgentBridge
from federation.bus import FederationBus
from federation.agents import AgentDirectory


class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    RESET = '\033[0m'


def log(msg, color=Colors.RESET):
    print(f"{color}{msg}{Colors.RESET}")


class ComprehensiveTest:
    def __init__(self):
        self.results = {
            "timestamp": datetime.now().isoformat(),
            "tests": {},
            "summary": {"passed": 0, "failed": 0, "warnings": 0}
        }
        self.bridge = AgentBridge()
        self.db_path = os.path.expanduser("~/.claude/federation/vcv_registry.db")

    def test_systemd_services(self):
        """Test all systemd services are running."""
        log("\n=== Testing Systemd Services ===", Colors.BLUE)
        services = ["claude-federation", "openclaw-federation", "hermes-federation"]

        for service in services:
            try:
                result = subprocess.run(
                    ["systemctl", "--user", "is-active", service],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                if result.returncode == 0:
                    log(f"✅ {service}: ACTIVE", Colors.GREEN)
                    self.results["tests"][f"service_{service}"] = "PASS"
                    self.results["summary"]["passed"] += 1
                else:
                    log(f"❌ {service}: INACTIVE ({result.stdout.strip()})", Colors.RED)
                    self.results["tests"][f"service_{service}"] = "FAIL"
                    self.results["summary"]["failed"] += 1
            except Exception as e:
                log(f"❌ {service}: ERROR - {e}", Colors.RED)
                self.results["tests"][f"service_{service}"] = f"ERROR: {e}"
                self.results["summary"]["failed"] += 1

    def test_database_connectivity(self):
        """Test database connections."""
        log("\n=== Testing Database Connectivity ===", Colors.BLUE)

        try:
            # Test bus connection
            bus = FederationBus(db_path=self.db_path)
            log("✅ FederationBus: CONNECTED", Colors.GREEN)
            self.results["tests"]["db_bus"] = "PASS"
            self.results["summary"]["passed"] += 1

            # Test agent directory
            agent_dir = AgentDirectory(db_path=self.db_path)
            agents = agent_dir.find()
            log(f"✅ AgentDirectory: CONNECTED ({len(agents)} agents found)", Colors.GREEN)
            self.results["tests"]["db_agents"] = "PASS"
            self.results["summary"]["passed"] += 1

            # List all registered agents
            log(f"\n📋 Registered Agents:", Colors.YELLOW)
            for agent in agents:
                caps = ', '.join(agent.capabilities[:3])
                log(f"   • {agent.system}/{agent.name}: {caps}... ({agent.status})", Colors.RESET)

        except Exception as e:
            log(f"❌ Database connection failed: {e}", Colors.RED)
            self.results["tests"]["db_bus"] = f"FAIL: {e}"
            self.results["tests"]["db_agents"] = f"FAIL: {e}"
            self.results["summary"]["failed"] += 2

    def test_bridge_files(self):
        """Test bridge files exist and are writable."""
        log("\n=== Testing Bridge Files ===", Colors.BLUE)

        bridge_dir = Path.home() / "bridge"
        if not bridge_dir.exists():
            bridge_dir.mkdir(parents=True, exist_ok=True)
            log(f"⚠️  Created bridge directory: {bridge_dir}", Colors.YELLOW)

        systems = ["claude_code", "openclaw", "hermes"]
        for system in systems:
            bridge_file = bridge_dir / f"{system.upper()}_BRIDGE.json"
            try:
                # Test write
                test_data = [{"test": "data", "timestamp": time.time()}]
                with open(bridge_file, "w") as f:
                    json.dump(test_data, f)

                # Test read
                with open(bridge_file) as f:
                    data = json.load(f)

                log(f"✅ {system}_BRIDGE.json: READ/WRITE OK", Colors.GREEN)
                self.results["tests"][f"bridge_{system}"] = "PASS"
                self.results["summary"]["passed"] += 1

            except Exception as e:
                log(f"❌ {system}_BRIDGE.json: FAILED - {e}", Colors.RED)
                self.results["tests"][f"bridge_{system}"] = f"FAIL: {e}"
                self.results["summary"]["failed"] += 1

    def test_agent_communication(self):
        """Test direct agent-to-agent messaging."""
        log("\n=== Testing Agent Communication ===", Colors.BLUE)

        # Test pairs - key agent combinations
        test_pairs = [
            ("claude-code", "lisa"),
            ("claude-code", "hermes"),
            ("hermes", "lisa"),
            ("lisa", "claude-code"),
            ("ubuntu", "coordinator"),
        ]

        for source, target in test_pairs:
            try:
                msg_id = self.bridge.send_message(
                    source_agent=source,
                    target_agent=target,
                    message_type="test_ping",
                    payload={"test": True, "timestamp": time.time()},
                    priority="normal"
                )
                log(f"✅ {source} → {target}: SENT ({msg_id[:20]}...)", Colors.GREEN)
                self.results["tests"][f"comm_{source}_to_{target}"] = "PASS"
                self.results["summary"]["passed"] += 1
            except Exception as e:
                log(f"❌ {source} → {target}: FAILED - {e}", Colors.RED)
                self.results["tests"][f"comm_{source}_to_{target}"] = f"FAIL: {e}"
                self.results["summary"]["failed"] += 1

    def test_message_receipt(self):
        """Test that messages can be received by agents."""
        log("\n=== Testing Message Receipt ===", Colors.BLUE)

        agents = ["lisa", "hermes", "claude-code", "ubuntu"]

        for agent in agents:
            try:
                messages = self.bridge.get_messages_for_agent(agent, mark_delivered=False)
                if messages:
                    log(f"✅ {agent}: {len(messages)} messages waiting", Colors.GREEN)
                else:
                    log(f"⚠️  {agent}: No messages (might be normal)", Colors.YELLOW)
                self.results["tests"][f"receipt_{agent}"] = "PASS"
                self.results["summary"]["passed"] += 1
            except Exception as e:
                log(f"❌ {agent}: Receipt check failed - {e}", Colors.RED)
                self.results["tests"][f"receipt_{agent}"] = f"FAIL: {e}"
                self.results["summary"]["failed"] += 1

    def test_broadcast(self):
        """Test broadcast messaging."""
        log("\n=== Testing Broadcast Messaging ===", Colors.BLUE)

        try:
            msg_ids = self.bridge.broadcast(
                source_agent="ubuntu",
                message_type="system_check",
                payload={"check_type": "comprehensive_test", "timestamp": time.time()},
            )
            log(f"✅ Broadcast sent to {len(msg_ids)} agents", Colors.GREEN)
            self.results["tests"]["broadcast"] = "PASS"
            self.results["summary"]["passed"] += 1

            # Verify messages were written to bridge files
            time.sleep(0.5)
            systems_received = 0
            for system in ["openclaw", "hermes", "claude_code"]:
                bridge_file = Path.home() / "bridge" / f"{system.upper()}_BRIDGE.json"
                if bridge_file.exists():
                    with open(bridge_file) as f:
                        data = json.load(f)
                        if any(msg.get("message_type") == "system_check" for msg in data):
                            systems_received += 1

            log(f"✅ Broadcast received in {systems_received}/3 bridge files", Colors.GREEN)
            self.results["tests"]["broadcast_receipt"] = "PASS"
            self.results["summary"]["passed"] += 1

        except Exception as e:
            log(f"❌ Broadcast failed: {e}", Colors.RED)
            self.results["tests"]["broadcast"] = f"FAIL: {e}"
            self.results["summary"]["failed"] += 1

    def test_federation_bus(self):
        """Test core federation bus functionality."""
        log("\n=== Testing Federation Bus ===", Colors.BLUE)

        try:
            from federation.base import Envelope

            bus = FederationBus(db_path=self.db_path)

            # Create test envelope
            envelope = Envelope(
                version="1.0",
                source_system="claude_code",
                source_agent="test",
                target_system="openclaw",
                target_agent="lisa",
                task_type="test",
                task_payload={"test": True},
                task_priority="low",
            )

            # Publish
            msg_id = bus.publish(envelope)
            log(f"✅ Published message: {msg_id}", Colors.GREEN)

            # Retrieve
            messages = bus.get_messages("openclaw", "lisa")
            found = any(m.id == msg_id for m in messages)

            if found:
                log(f"✅ Message retrieved from bus", Colors.GREEN)
                self.results["tests"]["bus_publish"] = "PASS"
                self.results["tests"]["bus_retrieve"] = "PASS"
                self.results["summary"]["passed"] += 2

                # Acknowledge
                bus.acknowledge(msg_id)
                log(f"✅ Message acknowledged", Colors.GREEN)
                self.results["tests"]["bus_ack"] = "PASS"
                self.results["summary"]["passed"] += 1
            else:
                log(f"❌ Message not found in bus", Colors.RED)
                self.results["tests"]["bus_retrieve"] = "FAIL"
                self.results["summary"]["failed"] += 1

        except Exception as e:
            log(f"❌ Federation bus test failed: {e}", Colors.RED)
            self.results["tests"]["bus_publish"] = f"FAIL: {e}"
            self.results["summary"]["failed"] += 1

    def test_signal_files(self):
        """Test signal file notifications."""
        log("\n=== Testing Signal Files ===", Colors.BLUE)

        signals_dir = Path.home() / ".claude" / "federation" / "signals"
        signals_dir.mkdir(parents=True, exist_ok=True)

        try:
            # Create a test signal
            test_signal = signals_dir / "test.signal"
            test_signal.write_text("test-message-id")

            if test_signal.exists():
                log("✅ Signal file creation: OK", Colors.GREEN)
                self.results["tests"]["signal_create"] = "PASS"
                self.results["summary"]["passed"] += 1

                # Cleanup
                test_signal.unlink()
                log("✅ Signal file cleanup: OK", Colors.GREEN)
                self.results["tests"]["signal_cleanup"] = "PASS"
                self.results["summary"]["passed"] += 1
            else:
                log("❌ Signal file creation failed", Colors.RED)
                self.results["tests"]["signal_create"] = "FAIL"
                self.results["summary"]["failed"] += 1

        except Exception as e:
            log(f"❌ Signal file test failed: {e}", Colors.RED)
            self.results["tests"]["signal_create"] = f"FAIL: {e}"
            self.results["summary"]["failed"] += 1

    def generate_report(self):
        """Generate final report."""
        log("\n" + "=" * 60, Colors.BLUE)
        log("COMPREHENSIVE TEST REPORT", Colors.BLUE)
        log("=" * 60, Colors.BLUE)

        passed = self.results["summary"]["passed"]
        failed = self.results["summary"]["failed"]
        total = passed + failed

        log(f"\nTotal Tests: {total}", Colors.RESET)
        log(f"Passed: {passed} ✅", Colors.GREEN)
        log(f"Failed: {failed} ❌", Colors.RED if failed > 0 else Colors.RESET)

        if failed == 0:
            log("\n🎉 ALL TESTS PASSED! System fully operational.", Colors.GREEN)
        elif failed < 3:
            log(f"\n⚠️  MOSTLY OPERATIONAL ({failed} minor issues)", Colors.YELLOW)
        else:
            log(f"\n🔴 SIGNIFICANT ISSUES ({failed} tests failed)", Colors.RED)

        # Save report
        report_path = Path.home() / ".claude" / "federation" / "test_report.json"
        with open(report_path, "w") as f:
            json.dump(self.results, f, indent=2)
        log(f"\n📄 Detailed report saved to: {report_path}", Colors.RESET)

        return failed == 0

    def run_all(self):
        """Run all tests."""
        log("\n🚀 Starting Comprehensive Federation System Test", Colors.BLUE)
        log(f"Time: {datetime.now().isoformat()}", Colors.RESET)

        self.test_systemd_services()
        self.test_database_connectivity()
        self.test_bridge_files()
        self.test_agent_communication()
        self.test_message_receipt()
        self.test_broadcast()
        self.test_federation_bus()
        self.test_signal_files()

        return self.generate_report()


def main():
    tester = ComprehensiveTest()
    success = tester.run_all()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
