"""
Federation Bus - Core message routing and pub/sub for the federation layer.

Uses SQLite WAL mode for concurrency with signal files for notification.
"""

import json
import os
import random
import time
import uuid
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import List, Optional, Callable

import sqlite3

from federation.base import BaseAdapter, Envelope, System


class FederationBus(BaseAdapter):
    """
    Main federation bus implementation.

    Uses SQLite WAL mode for concurrent reads with exclusive write locking.
    Signal files provide notification without constant polling.
    """

    def __init__(self, db_path: str = None, signals_dir: str = None):
        if db_path is None:
            db_path = os.path.expanduser("~/.claude/session-handoff/handoff.db")
        if signals_dir is None:
            signals_dir = os.path.expanduser("~/.claude/federation/signals")

        self.db_path = db_path
        self.signals_dir = Path(signals_dir)
        self.signals_dir.mkdir(parents=True, exist_ok=True)
        self._write_lock = Lock()
        self._max_retries = 15
        self._retry_base_delay = 0.020  # 20ms
        self._retry_max_delay = 0.150  # 150ms

    def _get_connection(self) -> sqlite3.Connection:
        """Get a database connection with WAL mode."""
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=30000")
        return conn

    def _with_retry(self, func: Callable):
        """Execute a function with retry logic for write contention."""
        for attempt in range(self._max_retries):
            try:
                return func()
            except sqlite3.OperationalError as e:
                if "database is locked" in str(e) and attempt < self._max_retries - 1:
                    delay = random.uniform(self._retry_base_delay, self._retry_max_delay)
                    time.sleep(delay)
                else:
                    raise
        raise RuntimeError("Max retries exceeded for database operation")

    def _create_signal_file(self, target_system: str, message_id: str) -> None:
        """Create a signal file to notify the target system."""
        signal_path = self.signals_dir / f"{target_system}.signal"
        signal_path.write_text(message_id)

    def publish(self, envelope: Envelope) -> str:
        """Publish a message to the federation bus."""
        if not envelope.id:
            envelope.id = str(uuid.uuid4())
        if not envelope.timestamp:
            envelope.timestamp = datetime.utcnow().isoformat()

        def _do_publish():
            conn = self._get_connection()
            try:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO federation_messages
                    (id, version, timestamp, source_system, source_agent, target_system,
                     target_agent, task_type, task_payload, task_priority, callback_id,
                     error_code, error_message, error_stack, error_retryable,
                     verification_required, verification_status, verification_evidence,
                     sender_load, sender_status, acked)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    envelope.id,
                    envelope.version,
                    envelope.timestamp,
                    envelope.source_system,
                    envelope.source_agent,
                    envelope.target_system,
                    envelope.target_agent,
                    envelope.task_type,
                    json.dumps(envelope.task_payload),
                    envelope.task_priority,
                    envelope.callback_id,
                    envelope.error.get("code") if envelope.error else None,
                    envelope.error.get("message") if envelope.error else None,
                    envelope.error.get("stack") if envelope.error else None,
                    1 if envelope.error and envelope.error.get("retryable") else 0,
                    1 if envelope.verification and envelope.verification.get("required") else 0,
                    envelope.verification.get("status", "pending") if envelope.verification else "pending",
                    json.dumps(envelope.verification.get("evidence", [])) if envelope.verification else None,
                    envelope.health.get("sender_load", 0.0) if envelope.health else 0.0,
                    envelope.health.get("sender_status", "active") if envelope.health else "active",
                    0,
                ))
                conn.commit()
            finally:
                conn.close()

        with self._write_lock:
            self._with_retry(_do_publish)

        self._create_signal_file(envelope.target_system, envelope.id)
        return envelope.id

    def get_messages(self, target_system: str, target_agent: str = "*") -> List[Envelope]:
        """Get messages for a specific system/agent."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            if target_agent == "*":
                cursor.execute("""
                    SELECT * FROM federation_messages
                    WHERE target_system IN (?, '*')
                    AND acked = 0
                    ORDER BY timestamp ASC
                """, (target_system,))
            else:
                cursor.execute("""
                    SELECT * FROM federation_messages
                    WHERE target_system = ?
                    AND target_agent IN (?, '*')
                    AND acked = 0
                    ORDER BY timestamp ASC
                """, (target_system, target_agent))

            rows = cursor.fetchall()
            envelopes = []
            for row in rows:
                data = dict(row)
                envelope = Envelope(
                    version=data["version"],
                    id=data["id"],
                    timestamp=data["timestamp"],
                    source_system=data["source_system"],
                    source_agent=data["source_agent"],
                    target_system=data["target_system"],
                    target_agent=data["target_agent"],
                    task_type=data["task_type"],
                    task_payload=json.loads(data["task_payload"]),
                    task_priority=data["task_priority"],
                    callback_id=data["callback_id"],
                    error={
                        "code": data["error_code"],
                        "message": data["error_message"],
                        "stack": data["error_stack"],
                        "retryable": bool(data["error_retryable"]),
                    } if data["error_code"] else None,
                    verification={
                        "required": bool(data["verification_required"]),
                        "status": data["verification_status"],
                        "evidence": json.loads(data["verification_evidence"]) if data["verification_evidence"] else [],
                    } if data["verification_required"] else None,
                    health={
                        "sender_load": data["sender_load"],
                        "sender_status": data["sender_status"],
                    },
                    acked=bool(data["acked"]),
                )
                envelopes.append(envelope)
            return envelopes
        finally:
            conn.close()

    def acknowledge(self, message_id: str) -> None:
        """Acknowledge receipt of a message."""
        def _do_ack():
            conn = self._get_connection()
            try:
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE federation_messages
                    SET acked = 1
                    WHERE id = ?
                """, (message_id,))
                conn.commit()

                cursor.execute("SELECT target_system FROM federation_messages WHERE id = ?", (message_id,))
                row = cursor.fetchone()
                if row:
                    signal_path = self.signals_dir / f"{row['target_system']}.signal"
                    if signal_path.exists():
                        signal_path.unlink()
            finally:
                conn.close()

        with self._write_lock:
            self._with_retry(_do_ack)

    def register_agent(self, agent: "Agent") -> None:
        """Register an agent in the federation directory."""
        def _do_register():
            conn = self._get_connection()
            try:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO agent_registry
                    (system, agent_name, capabilities, status, metadata)
                    VALUES (?, ?, ?, ?, ?)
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

        with self._write_lock:
            self._with_retry(_do_register)

    def get_health(self) -> "HealthSnapshot":
        """Get aggregated health status of all connected systems."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT system, agent, status, load, MAX(recorded_at) as last_seen
                FROM health_metrics
                WHERE recorded_at > datetime('now', '-5 minutes')
                GROUP BY system, agent
            """)
            rows = cursor.fetchall()
            snapshots = []
            for row in rows:
                snapshots.append({
                    "system": row["system"],
                    "agent": row["agent"],
                    "status": row["status"],
                    "load": row["load"],
                    "last_seen": row["last_seen"],
                })
            return snapshots
        finally:
            conn.close()

    def wait_for_signal(self, target_system: str, timeout: int = 30) -> Optional[str]:
        """
        Wait for a signal file to appear (notification-based waiting).

        Returns the message ID when signal appears, or None on timeout.
        """
        signal_path = self.signals_dir / f"{target_system}.signal"
        start_time = time.time()

        while time.time() - start_time < timeout:
            if signal_path.exists():
                message_id = signal_path.read_text().strip()
                return message_id
            time.sleep(0.1)

        return None
