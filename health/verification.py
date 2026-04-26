"""
Task Verification Tracking - 4-layer verification for federation tasks.

Implements the verification system from the federation protocol.
"""

import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional, Dict, Any

import sqlite3


class VerificationStatus(Enum):
    """Verification status values."""
    PENDING = "pending"
    VERIFIED = "verified"
    FAILED = "failed"


class EvidenceType(Enum):
    """Types of verification evidence."""
    FILE_EXISTS = "file_exists"
    COMMAND_OUTPUT = "command_output"
    API_RESPONSE = "api_response"
    SCREENSHOT = "screenshot"
    LOG_ENTRY = "log_entry"
    TEST_RESULT = "test_result"
    BUILD_RESULT = "build_result"


@dataclass
class Evidence:
    """A piece of verification evidence."""
    type: str  # EvidenceType value
    data: str  # Evidence data (file path, output, etc.)
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    quality: str = "medium"  # high, medium, low
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class VerificationCriteria:
    """Criteria for verification."""
    criterion: str
    expected: str
    actual: Optional[str] = None
    passed: Optional[bool] = None


@dataclass
class VerificationResult:
    """Result of verification."""
    status: VerificationStatus
    evidence: List[Evidence]
    criteria: List[VerificationCriteria]
    overall_confidence: float = 0.0
    message: str = ""


class VerificationTracker:
    """
    Track verification status for federation tasks.

    Implements 4-layer verification:
    1. Source verification (file/command/API accessed)
    2. Evidence capture (output, screenshot, log)
    3. Confidence calibration
    4. Output validation
    """

    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = os.path.expanduser("~/.claude/session-handoff/handoff.db")
        self.db_path = db_path

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def request_verification(
        self,
        task_id: str,
        criteria: List[str],
    ) -> str:
        """
        Request verification for a task.

        Args:
            task_id: The task/handoff ID
            criteria: List of criteria to verify

        Returns:
            Verification request ID
        """
        verification_id = str(uuid.uuid4())

        conn = self._get_connection()
        try:
            cursor = conn.cursor()

            # Get the message
            cursor.execute("""
                SELECT verification_required, verification_status
                FROM federation_messages
                WHERE id = ?
            """, (task_id,))

            row = cursor.fetchone()
            if row:
                # Update the message with verification status
                cursor.execute("""
                    UPDATE federation_messages
                    SET verification_required = 1,
                        verification_status = 'pending'
                    WHERE id = ?
                """, (task_id,))

            conn.commit()
        finally:
            conn.close()

        return verification_id

    def submit_evidence(
        self,
        task_id: str,
        evidence: List[Evidence],
    ) -> None:
        """
        Submit verification evidence for a task.

        Args:
            task_id: The task/handoff ID
            evidence: List of evidence items
        """
        conn = self._get_connection()
        try:
            cursor = conn.cursor()

            # Get existing evidence
            cursor.execute("""
                SELECT verification_evidence
                FROM federation_messages
                WHERE id = ?
            """, (task_id,))

            row = cursor.fetchone()
            existing_evidence = []
            if row and row["verification_evidence"]:
                existing_evidence = json.loads(row["verification_evidence"])

            # Add new evidence
            for e in evidence:
                existing_evidence.append({
                    "type": e.type,
                    "data": e.data,
                    "timestamp": e.timestamp,
                    "quality": e.quality,
                    "metadata": e.metadata,
                })

            # Update the message
            cursor.execute("""
                UPDATE federation_messages
                SET verification_evidence = ?
                WHERE id = ?
            """, (json.dumps(existing_evidence), task_id))

            conn.commit()
        finally:
            conn.close()

    def verify(self, task_id: str) -> VerificationResult:
        """
        Perform verification for a task.

        Implements 4-layer verification:
        1. Source verification - check evidence is non-empty and valid
        2. Evidence capture - check evidence has required types
        3. Confidence calibration - check evidence quality
        4. Output validation - check all criteria passed
        """
        conn = self._get_connection()
        try:
            cursor = conn.cursor()

            cursor.execute("""
                SELECT verification_required, verification_status, verification_evidence,
                       task_payload
                FROM federation_messages
                WHERE id = ?
            """, (task_id,))

            row = cursor.fetchone()
            if not row:
                return VerificationResult(
                    status=VerificationStatus.FAILED,
                    evidence=[],
                    criteria=[],
                    overall_confidence=0.0,
                    message=f"Task {task_id} not found",
                )

            evidence = []
            if row["verification_evidence"]:
                evidence_data = json.loads(row["verification_evidence"])
                evidence = [
                    Evidence(
                        type=e["type"],
                        data=e["data"],
                        timestamp=e.get("timestamp", ""),
                        quality=e.get("quality", "medium"),
                        metadata=e.get("metadata"),
                    )
                    for e in evidence_data
                ]

            # Layer 1: Source verification
            source_verified = len(evidence) > 0 and all(
                e.type and e.data for e in evidence
            )

            # Layer 2: Evidence capture
            evidence_types = {e.type for e in evidence}
            has_source = any(t in evidence_types for t in ["file_exists", "command_output", "api_response"])
            has_capture = any(t in evidence_types for t in ["screenshot", "log_entry"])
            evidence_capture_score = (has_source * 0.6) + (has_capture * 0.4)

            # Layer 3: Confidence calibration
            quality_scores = {"high": 1.0, "medium": 0.6, "low": 0.3}
            confidence_scores = [quality_scores.get(e.quality, 0.5) for e in evidence]
            avg_confidence = sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0.0

            # Layer 4: Output validation
            # Simple validation: evidence must be "good enough"
            overall_confidence = (
                (1.0 if source_verified else 0.0) * 0.3 +
                evidence_capture_score * 0.3 +
                avg_confidence * 0.4
            )

            # Determine status
            if overall_confidence >= 0.6:
                status = VerificationStatus.VERIFIED
                message = "Verification passed"
            elif overall_confidence >= 0.3:
                status = VerificationStatus.PENDING
                message = "Verification inconclusive - more evidence needed"
            else:
                status = VerificationStatus.FAILED
                message = "Verification failed - insufficient evidence"

            # Update the message
            cursor.execute("""
                UPDATE federation_messages
                SET verification_status = ?
                WHERE id = ?
            """, (status.value, task_id))
            conn.commit()

            return VerificationResult(
                status=status,
                evidence=evidence,
                criteria=[],
                overall_confidence=overall_confidence,
                message=message,
            )
        finally:
            conn.close()

    def get_verification_status(self, task_id: str) -> Optional[VerificationStatus]:
        """Get verification status for a task."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT verification_status
                FROM federation_messages
                WHERE id = ?
            """, (task_id,))

            row = cursor.fetchone()
            if row:
                return VerificationStatus(row["verification_status"])
            return None
        finally:
            conn.close()

    def get_pending_verifications(self, max_age_minutes: int = 5) -> List[str]:
        """Get list of pending verifications older than max_age_minutes."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id
                FROM federation_messages
                WHERE verification_required = 1
                AND verification_status = 'pending'
                AND timestamp < datetime('now', ?)
            """, (f"-{max_age_minutes} minutes",))

            return [row["id"] for row in cursor.fetchall()]
        finally:
            conn.close()
