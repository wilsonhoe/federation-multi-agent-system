"""
Skill Router
Routes tasks to appropriate skills and handles cross-system skill execution.
"""

from typing import List, Dict, Any, Optional, Tuple
import uuid
from datetime import datetime

from federation.skills import FederationSkill, SkillMatcher
from federation.skills.parser import parse_skill_from_file
from federation.base import System, Envelope
from federation.bus import FederationBus
from federation.agents import AgentDirectory, Agent


class SkillRouter:
    """Routes tasks to appropriate skills and handles execution."""

    def __init__(self, bus: FederationBus, agent_dir: AgentDirectory,
                 skill_registry_path: str = "~/.claude/federation/skills/"):
        self.bus = bus
        self.agent_dir = agent_dir
        self.skill_registry_path = os.path.expanduser(skill_registry_path)
        self._matcher = SkillMatcher()
        self._skill_cache: Dict[str, FederationSkill] = {}
        self._cache_timeout = 300  # 5 minutes
        self._last_cache_cleanup = datetime.now()

    def route_task(self, task_type: str, payload: Dict[str, Any],
                   required_capabilities: List[str] = None,
                   priority: str = "medium") -> Tuple[System, FederationSkill]:
        """
        Route a task to the most appropriate system and skill.

        Args:
            task_type: The type of task to route
            payload: The task payload/data
            required_capabilities: List of capabilities required for the task
            priority: Task priority (high/medium/low)

        Returns:
            Tuple of (target_system, best_skill)
        """
        if required_capabilities is None:
            required_capabilities = []

        # Discover available skills
        available_skills = self._discover_available_skills()

        # Find matching skills
        matching_skills = self._matcher.match(
            task_type, required_capabilities, available_skills
        )

        if not matching_skills:
            # No exact match - try to find any skill that could handle the task
            matching_skills = self._find_fallback_skills(
                task_type, required_capabilities, available_skills
            )

        if not matching_skills:
            # Still no match - default to Claude Code for code-like tasks
            # or raise an error
            if task_type in ['code_review', 'tdd', 'code_analysis', 'testing']:
                # Try to find a generic Claude Code skill
                claude_skill = self._get_generic_claude_skill()
                if claude_skill:
                    return System.CLAUDE_CODE, claude_skill
            # Default to first available skill or raise error
            if available_skills:
                return available_skills[0].system, available_skills[0]
            else:
                raise ValueError(f"No skills available to handle task type: {task_type}")

        # Select the best skill (first in the sorted list)
        best_skill = matching_skills[0]

        # Determine the best system to execute this skill
        target_system = self._determine_execution_system(best_skill)

        return target_system, best_skill

    def _discover_available_skills(self) -> List[FederationSkill]:
        """Discover all available skills from the registry."""
        # Check cache first
        if self._is_cache_valid():
            return list(self._skill_cache.values())

        # Refresh cache
        self._refresh_skill_cache()
        return list(self._skill_cache.values())

    def _is_cache_valid(self) -> bool:
        """Check if skill cache is still valid."""
        if not self._skill_cache:
            return False

        elapsed = (datetime.now() - self._last_cache_cleanup).total_seconds()
        return elapsed < self._cache_timeout

    def _refresh_skill_cache(self):
        """Refresh the skill cache from the registry."""
        self._skill_cache.clear()
        self._last_cache_cleanup = datetime.now()

        # In a full implementation, this would query the skill registry database
        # For now, we'll scan the file system for skill files
        self._scan_skill_files()

    def _scan_skill_files(self):
        """Scan the file system for skill files and parse them."""
        skill_extensions = ['.md', '.markdown', '.yaml', '.yml']
        skill_dirs = [
            self.skill_registry_path,
            "~/.claude/skills/",
            "~/.openclaw/skills/",
            "~/.hermes/skills/"
        ]

        for skill_dir in skill_dirs:
            expanded_dir = os.path.expanduser(skill_dir)
            if os.path.isdir(expanded_dir):
                for ext in skill_extensions:
                    for skill_file in Path(expanded_dir).rglob(f"*{ext}"):
                        try:
                            skill = parse_skill_from_file(str(skill_file))
                            if skill and skill.id not in self._skill_cache:
                                self._skill_cache[skill.id] = skill
                        except Exception as e:
                            # Silently skip files that can't be parsed
                            pass

    def _find_fallback_skills(self, task_type: str,
                              required_capabilities: List[str],
                              skills: List[FederationSkill]) -> List[FederationSkill]:
        """Find fallback skills when no exact matches are found."""
        fallback_skills = []

        # Define fallback mappings
        fallback_map = {
            'code_review': ['tdd', 'code_analysis', 'refactoring'],
            'tdd': ['code_review', 'testing'],
            'research': ['web_search', 'intelligence', 'gateway'],
            'deployment': ['devops', 'monitoring', 'automation'],
            'messaging': ['gateway', 'automation'],
            'memory': ['gateway', 'automation'],
            'automation': ['deployment', 'devops', 'monitoring']
        }

        fallbacks = fallback_map.get(task_type, [])

        for skill in skills:
            if skill.category in fallbacks:
                fallback_skills.append(skill)

        return fallback_skills

    def _determine_execution_system(self, skill: FederationSkill) -> System:
        """Determine which system should execute a given skill."""
        # Check if skill specifies preferred platforms
        if skill.platforms:
            # Normalize platforms to lowercase
            platforms = [p.lower() for p in skill.platforms]
            if 'all' in platforms:
                # Can run on any system - choose based on capabilities
                return self._choose_system_by_capabilities(skill)
            elif 'claude_code' in platforms:
                return System.CLAUDE_CODE
            elif 'hermes' in platforms:
                return System.HERMES
            elif 'openclaw' in platforms:
                return System.OPENCLAW

        # Check required capabilities to determine best system
        return self._choose_system_by_capabilities(skill)

    def _choose_system_by_capabilities(self, skill: FederationSkill) -> System:
        """Choose the best system based on skill's required capabilities."""
        required_caps = set(skill.required_capabilities)

        # Define system capabilities
        system_capabilities = {
            System.CLAUDE_CODE: {
                'code_analysis', 'testing', 'code_review', 'refactoring',
                'debugging', 'documentation', 'tdd'
            },
            System.HERMES: {
                'messaging', 'gateway', 'memory', 'search', 'web_search',
                'model_routing'
            },
            System.OPENCLAW: {
                'deployment', 'devops', 'monitoring', 'browser_automation',
                'orchestration', 'coordination'
            }
        }

        # Score each system by how many required capabilities it has
        scores = {}
        for system, caps in system_capabilities.items():
            intersection = required_caps.intersection(caps)
            scores[system] = len(intersection)

        # Return system with highest score
        if scores:
            best_system = max(scores, key=scores.get)
            if scores[best_system] > 0:
                return best_system

        # Default to Claude Code for unknown skills
        return System.CLAUDE_CODE

    def execute_remote_skill(self, skill: FederationSkill, task_type: str,
                             payload: Dict[str, Any], target_system: System) -> Dict[str, Any]:
        """
        Execute a skill on a remote system via the federation bus.

        Args:
            skill: The skill to execute
            task_type: The type of task
            payload: The task payload
            target_system: The system to execute the skill on

        Returns:
            Execution result dictionary
        """
        # Create a task envelope
        task_id = str(uuid.uuid4())
        envelope = Envelope(
            version="1.0",
            id=task_id,
            timestamp=datetime.now().isoformat(),
            source_system="federation_router",  # This system
            source_agent="skill_router",
            target_system=target_system.value,
            target_agent="*",  # Let the target system determine the agent
            task_type=task_type,
            task_payload=payload,
            task_priority="medium"
        )

        # Publish to federation bus
        message_id = self.bus.publish(envelope)

        # In a real implementation, we would wait for a response
        # For now, we'll return a placeholder indicating the task was sent
        return {
            "status": "sent",
            "message_id": message_id,
            "task_id": task_id,
            "target_system": target_system.value,
            "skill_id": skill.id,
            "note": "Skill execution requested via federation bus"
        }

    def register_skill_from_file(self, file_path: str,
                                 source_system: Optional[str] = None) -> bool:
        """
        Register a skill from a file in the federation skill registry.

        Args:
            file_path: Path to the skill file
            source_system: Optional hint about source system

        Returns:
            True if skill was successfully registered, False otherwise
        """
        try:
            skill = parse_skill_from_file(file_path, source_system)
            if not skill:
                return False

            # In a full implementation, we would save to the skill registry database
            # For now, we'll just cache it
            self._skill_cache[skill.id] = skill
            self._last_cache_cleanup = datetime.now()

            # TODO: Save to persistent skill registry database
            print(f"Skill {skill.name} ({skill.id}) cached for registry")
            return True

        except Exception as e:
            print(f"Error registering skill from {file_path}: {e}")
            return False

    def get_skill(self, skill_id: str) -> Optional[FederationSkill]:
        """Get a skill by ID from the cache."""
        return self._skill_cache.get(skill_id)

    def list_skills(self) -> List[FederationSkill]:
        """List all available skills."""
        return self._discover_available_skills()


# Convenience functions
def route_task_to_skill(bus: FederationBus, agent_dir: AgentDirectory,
                        task_type: str, payload: Dict[str, Any],
                        required_capabilities: List[str] = None,
                        priority: str = "medium") -> Tuple[System, FederationSkill]:
    """
    Convenience function to route a task to a skill.

    Args:
        bus: The federation bus instance
        agent_dir: The agent directory instance
        task_type: The type of task to route
        payload: The task payload/data
        required_capabilities: List of capabilities required for the task
        priority: Task priority (high/medium/low)

    Returns:
        Tuple of (target_system, best_skill)
    """
    router = SkillRouter(bus, agent_dir)
    return router.route_task(task_type, payload, required_capabilities, priority)