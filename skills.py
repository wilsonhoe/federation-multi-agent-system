"""
Skills - Unified skill format and registry for federation.

Provides portable skill definition format and migration from native formats.
"""

import json
import os
import re
import uuid
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any, Tuple

import sqlite3
import yaml


@dataclass
class FederationSkill:
    """Unified skill format for the federation."""
    name: str
    version: str
    description: str
    category: str  # code_review, tdd, research, deployment, messaging, memory, automation, other
    platforms: List[str]  # openclaw, claude_code, hermes, all
    required_capabilities: List[str]  # browser, terminal, memory, gateway
    trigger_type: str = "explicit"  # event, pattern, explicit
    trigger_pattern: Optional[str] = None
    trigger_event: Optional[str] = None
    actions: List[Dict[str, str]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "category": self.category,
            "platforms": self.platforms,
            "required_capabilities": self.required_capabilities,
            "trigger_type": self.trigger_type,
            "trigger_pattern": self.trigger_pattern,
            "trigger_event": self.trigger_event,
            "actions": self.actions,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FederationSkill":
        return cls(
            name=data["name"],
            version=data.get("version", "1.0.0"),
            description=data["description"],
            category=data.get("category", "other"),
            platforms=data.get("platforms", ["all"]),
            required_capabilities=data.get("required_capabilities", []),
            trigger_type=data.get("trigger_type", "explicit"),
            trigger_pattern=data.get("trigger_pattern"),
            trigger_event=data.get("trigger_event"),
            actions=data.get("actions", []),
            metadata=data.get("metadata", {}),
        )

    def to_yaml(self) -> str:
        """Serialize to YAML format."""
        data = self.to_dict()
        return yaml.dump(data, default_flow_style=False, sort_keys=False)

    @classmethod
    def from_yaml(cls, yaml_str: str) -> "FederationSkill":
        """Deserialize from YAML format."""
        data = yaml.safe_load(yaml_str)
        return cls.from_dict(data)


class SkillRegistry:
    """Registry for federation skills."""

    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = os.path.expanduser("~/.claude/session-handoff/handoff.db")
        self.db_path = db_path

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def register(self, skill: FederationSkill) -> str:
        """Register a skill in the federation."""
        skill_id = str(uuid.uuid4())

        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO skill_index
                (id, name, version, description, category, platforms, required_capabilities,
                 trigger_type, trigger_pattern, trigger_event, actions, author, tags, confidence,
                 source_system, source_path)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                skill_id,
                skill.name,
                skill.version,
                skill.description,
                skill.category,
                json.dumps(skill.platforms),
                json.dumps(skill.required_capabilities),
                skill.trigger_type,
                skill.trigger_pattern,
                skill.trigger_event,
                json.dumps(skill.actions),
                skill.metadata.get("author"),
                json.dumps(skill.metadata.get("tags", [])),
                skill.metadata.get("confidence", 0.5),
                skill.metadata.get("source_system"),
                skill.metadata.get("source_path"),
            ))
            conn.commit()
        finally:
            conn.close()

        return skill_id

    def discover(
        self,
        category: Optional[str] = None,
        platform: Optional[str] = None,
    ) -> List[FederationSkill]:
        """Discover skills by category or platform."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            query = "SELECT * FROM skill_index WHERE 1=1"
            params = []

            if category:
                query += " AND category = ?"
                params.append(category)

            if platform:
                query += " AND (platforms LIKE ? OR platforms LIKE ?)"
                params.append(f'%"{platform}"%', '%"all"%')

            cursor.execute(query, params)
            rows = cursor.fetchall()

            skills = []
            for row in rows:
                skills.append(FederationSkill(
                    name=row["name"],
                    version=row["version"],
                    description=row["description"],
                    category=row["category"],
                    platforms=json.loads(row["platforms"]),
                    required_capabilities=json.loads(row["required_capabilities"]),
                    trigger_type=row["trigger_type"],
                    trigger_pattern=row["trigger_pattern"],
                    trigger_event=row["trigger_event"],
                    actions=json.loads(row["actions"]) if row["actions"] else [],
                    metadata={
                        "author": row["author"],
                        "tags": json.loads(row["tags"]) if row["tags"] else [],
                        "confidence": row["confidence"],
                        "source_system": row["source_system"],
                        "source_path": row["source_path"],
                    },
                ))

            return skills
        finally:
            conn.close()

    def search(self, query: str) -> List[FederationSkill]:
        """Search skills by name, description, or tags."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            search_pattern = f"%{query}%"
            cursor.execute("""
                SELECT * FROM skill_index
                WHERE name LIKE ?
                OR description LIKE ?
                OR tags LIKE ?
                ORDER BY confidence DESC
            """, (search_pattern, search_pattern, search_pattern))

            rows = cursor.fetchall()
            skills = []
            for row in rows:
                skills.append(FederationSkill(
                    name=row["name"],
                    version=row["version"],
                    description=row["description"],
                    category=row["category"],
                    platforms=json.loads(row["platforms"]),
                    required_capabilities=json.loads(row["required_capabilities"]),
                    trigger_type=row["trigger_type"],
                    trigger_pattern=row["trigger_pattern"],
                    trigger_event=row["trigger_event"],
                    actions=json.loads(row["actions"]) if row["actions"] else [],
                    metadata={
                        "author": row["author"],
                        "tags": json.loads(row["tags"]) if row["tags"] else [],
                        "confidence": row["confidence"],
                    },
                ))
            return skills
        finally:
            conn.close()

    def get(self, name: str) -> Optional[FederationSkill]:
        """Get a skill by name."""
        skills = self.discover()
        for skill in skills:
            if skill.name == name:
                return skill
        return None

    def list_installed(self) -> List[FederationSkill]:
        """List all installed skills."""
        return self.discover()


class SkillParser:
    """Parse skills from various native formats."""

    @staticmethod
    def parse_claude_code(skill_content: str, source_path: str = "") -> FederationSkill:
        """
        Parse a Claude Code skill (Markdown YAML frontmatter format).

        Claude Code skills have YAML frontmatter with name, description, etc.
        """
        # Extract YAML frontmatter
        match = re.match(r'^---\n(.*?)\n---\n', skill_content, re.DOTALL)
        if not match:
            raise ValueError("Invalid Claude Code skill format: no YAML frontmatter")

        frontmatter = yaml.safe_load(match.group(1))
        content_after = skill_content[match.end():]

        return FederationSkill(
            name=frontmatter.get("name", "unnamed"),
            version=frontmatter.get("version", "1.0.0"),
            description=frontmatter.get("description", ""),
            category=frontmatter.get("category", "other"),
            platforms=frontmatter.get("platforms", ["claude_code"]),
            required_capabilities=frontmatter.get("required_capabilities", []),
            trigger_type=frontmatter.get("trigger", {}).get("type", "explicit"),
            trigger_pattern=frontmatter.get("trigger", {}).get("pattern"),
            trigger_event=frontmatter.get("trigger", {}).get("event"),
            actions=[{"name": "execute", "implementation": content_after[:500]}],
            metadata={
                "author": frontmatter.get("author"),
                "tags": frontmatter.get("tags", []),
                "source_system": "claude_code",
                "source_path": source_path,
            },
        )

    @staticmethod
    def parse_hermes(skill_content: str, source_path: str = "") -> FederationSkill:
        """
        Parse a Hermes skill (SKILL.md YAML format).

        Hermes skills have YAML frontmatter with name, description, version, platforms, etc.
        """
        match = re.match(r'^---\n(.*?)\n---\n', skill_content, re.DOTALL)
        if not match:
            raise ValueError("Invalid Hermes skill format: no YAML frontmatter")

        frontmatter = yaml.safe_load(match.group(1))

        return FederationSkill(
            name=frontmatter.get("name", "unnamed"),
            version=frontmatter.get("version", "1.0.0"),
            description=frontmatter.get("description", ""),
            category=frontmatter.get("category", "other"),
            platforms=frontmatter.get("platforms", ["hermes"]),
            required_capabilities=frontmatter.get("required_capabilities", []),
            trigger_type=frontmatter.get("trigger", {}).get("type", "explicit") if isinstance(frontmatter.get("trigger"), dict) else "explicit",
            trigger_pattern=frontmatter.get("trigger", {}).get("pattern") if isinstance(frontmatter.get("trigger"), dict) else None,
            trigger_event=frontmatter.get("trigger", {}).get("event") if isinstance(frontmatter.get("trigger"), dict) else None,
            actions=[],
            metadata={
                "author": frontmatter.get("author"),
                "tags": frontmatter.get("metadata", {}).get("tags", []) if isinstance(frontmatter.get("metadata"), dict) else [],
                "source_system": "hermes",
                "source_path": source_path,
            },
        )

    @staticmethod
    def parse_native(skill_content: str, source_system: str, source_path: str = "") -> FederationSkill:
        """Parse a skill from any native format."""
        parsers = {
            "claude_code": SkillParser.parse_claude_code,
            "hermes": SkillParser.parse_hermes,
        }

        parser = parsers.get(source_system)
        if not parser:
            raise ValueError(f"Unknown source system: {source_system}")

        return parser(skill_content, source_path)
