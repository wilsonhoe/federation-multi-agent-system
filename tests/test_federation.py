"""Unit tests for the Federation Bus."""

import unittest
import os
import sys
import tempfile
import json
import shutil

sys.path.insert(0, os.path.expanduser("~/.claude"))

from federation.base import Envelope
from federation.bus import FederationBus
from federation.agents import AgentDirectory, Agent
from federation.health import HealthReporter


def apply_schema(db_path):
    """Apply federation schema to a database."""
    import sqlite3
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")

    # Create federation tables
    conn.execute("""
        CREATE TABLE IF NOT EXISTS federation_messages (
            id TEXT PRIMARY KEY,
            version TEXT NOT NULL DEFAULT '1.0',
            timestamp TEXT NOT NULL,
            source_system TEXT NOT NULL,
            source_agent TEXT NOT NULL,
            target_system TEXT NOT NULL,
            target_agent TEXT NOT NULL,
            task_type TEXT NOT NULL,
            task_payload TEXT NOT NULL,
            task_priority TEXT NOT NULL DEFAULT 'medium',
            callback_id TEXT,
            error_code TEXT,
            error_message TEXT,
            error_stack TEXT,
            error_retryable INTEGER DEFAULT 0,
            verification_required INTEGER DEFAULT 0,
            verification_status TEXT DEFAULT 'pending',
            verification_evidence TEXT,
            sender_load REAL DEFAULT 0.0,
            sender_status TEXT DEFAULT 'active',
            acked INTEGER DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS health_metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            system TEXT NOT NULL,
            agent TEXT NOT NULL,
            metric_name TEXT NOT NULL,
            metric_value REAL NOT NULL,
            metric_unit TEXT,
            status TEXT NOT NULL DEFAULT 'active',
            load REAL DEFAULT 0.0,
            recorded_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS agent_registry (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            system TEXT NOT NULL,
            agent_name TEXT NOT NULL,
            capabilities TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            last_seen TEXT NOT NULL DEFAULT (datetime('now')),
            metadata TEXT,
            UNIQUE(system, agent_name)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS skill_index (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            version TEXT NOT NULL,
            description TEXT NOT NULL,
            category TEXT NOT NULL,
            platforms TEXT NOT NULL,
            required_capabilities TEXT NOT NULL,
            trigger_type TEXT DEFAULT 'explicit',
            trigger_pattern TEXT,
            trigger_event TEXT,
            actions TEXT NOT NULL,
            author TEXT,
            tags TEXT,
            confidence REAL DEFAULT 0.5,
            source_system TEXT,
            source_path TEXT,
            installed_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)

    conn.commit()
    conn.close()


class TestFederationBus(unittest.TestCase):
    """Test cases for FederationBus."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_db = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
        self.temp_db.close()
        self.temp_dir = tempfile.mkdtemp()

        # Apply schema to temp DB
        apply_schema(self.temp_db.name)

        self.bus = FederationBus(
            db_path=self.temp_db.name,
            signals_dir=self.temp_dir
        )

    def tearDown(self):
        """Tear down test fixtures."""
        try:
            os.unlink(self.temp_db.name)
        except:
            pass
        try:
            os.unlink(self.temp_db.name + "-wal")
        except:
            pass
        try:
            os.unlink(self.temp_db.name + "-shm")
        except:
            pass
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_publish_and_get_messages(self):
        """Test publishing and retrieving messages."""
        envelope = Envelope(
            version="1.0",
            id="test-123",
            timestamp="2024-01-01T00:00:00",
            source_system="claude_code",
            source_agent="test",
            target_system="openclaw",
            target_agent="lisa",
            task_type="code_review",
            task_payload={"file": "test.py"},
            task_priority="medium",
        )

        msg_id = self.bus.publish(envelope)
        self.assertEqual(msg_id, "test-123")

        messages = self.bus.get_messages("openclaw", "lisa")
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0].id, "test-123")
        self.assertEqual(messages[0].task_type, "code_review")

    def test_acknowledge(self):
        """Test message acknowledgment."""
        envelope = Envelope(
            version="1.0",
            id="test-456",
            timestamp="2024-01-01T00:00:00",
            source_system="claude_code",
            source_agent="test",
            target_system="openclaw",
            target_agent="*",
            task_type="message",
            task_payload={},
            task_priority="low",
        )

        self.bus.publish(envelope)
        messages = self.bus.get_messages("openclaw", "*")
        self.assertEqual(len(messages), 1)

        self.bus.acknowledge("test-456")
        messages = self.bus.get_messages("openclaw", "*")
        self.assertEqual(len(messages), 0)

    def test_signal_file_creation(self):
        """Test that signal files are created on publish."""
        envelope = Envelope(
            version="1.0",
            id="test-789",
            timestamp="2024-01-01T00:00:00",
            source_system="hermes",
            source_agent="test",
            target_system="claude_code",
            target_agent="*",
            task_type="message",
            task_payload={},
            task_priority="medium",
        )

        self.bus.publish(envelope)
        signal_path = os.path.join(self.temp_dir, "claude_code.signal")
        self.assertTrue(os.path.exists(signal_path))


class TestAgentDirectory(unittest.TestCase):
    """Test cases for AgentDirectory."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_db = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
        self.temp_db.close()
        apply_schema(self.temp_db.name)
        self.agent_dir = AgentDirectory(db_path=self.temp_db.name)

    def tearDown(self):
        """Tear down test fixtures."""
        try:
            os.unlink(self.temp_db.name)
        except:
            pass
        try:
            os.unlink(self.temp_db.name + "-wal")
        except:
            pass
        try:
            os.unlink(self.temp_db.name + "-shm")
        except:
            pass

    def test_register_and_find_agent(self):
        """Test agent registration and discovery."""
        agent = Agent(
            system="openclaw",
            name="lisa",
            capabilities=["messaging", "discord"],
            status="active",
        )

        self.agent_dir.register(agent)

        found = self.agent_dir.find(system="openclaw")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].name, "lisa")
        self.assertEqual(found[0].capabilities, ["messaging", "discord"])

    def test_find_by_capability(self):
        """Test finding agents by capability."""
        agent = Agent(
            system="claude_code",
            name="claude",
            capabilities=["code_review", "tdd"],
            status="active",
        )
        self.agent_dir.register(agent)

        found = self.agent_dir.find(capability="code_review")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].system, "claude_code")


class TestHealthReporter(unittest.TestCase):
    """Test cases for HealthReporter."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_db = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
        self.temp_db.close()
        apply_schema(self.temp_db.name)
        self.reporter = HealthReporter(db_path=self.temp_db.name)

    def tearDown(self):
        """Tear down test fixtures."""
        try:
            os.unlink(self.temp_db.name)
        except:
            pass
        try:
            os.unlink(self.temp_db.name + "-wal")
        except:
            pass
        try:
            os.unlink(self.temp_db.name + "-shm")
        except:
            pass

    def test_report_and_get_health(self):
        """Test health reporting and retrieval."""
        self.reporter.report(
            system="openclaw",
            agent="lisa",
            status="active",
            load=0.5,
        )

        health = self.reporter.get_health("openclaw")
        self.assertEqual(len(health), 1)
        self.assertEqual(health[0].agent, "lisa")
        self.assertEqual(health[0].status, "active")


if __name__ == '__main__':
    unittest.main()
