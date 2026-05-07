"""
Skill Matcher
Matches tasks to appropriate skills based on requirements and context.
"""

from typing import List, Dict, Any, Optional, Tuple
import statistics

from federation.skills import FederationSkill


class SkillMatcher:
    """Matches tasks to appropriate skills."""

    def __init__(self):
        self._skill_cache: Dict[str, FederationSkill] = {}
        self._cache_timeout = 300  # 5 minutes

    def match(self, task_type: str, required_capabilities: List[str],
              skills: List[FederationSkill]) -> List[FederationSkill]:
        """
        Match skills to a task based on type and required capabilities.

        Args:
            task_type: The type of task (e.g., 'code_review', 'tdd')
            required_capabilities: List of capabilities required for the task
            skills: List of available skills to match against

        Returns:
            List of matching skills, sorted by suitability
        """
        if not skills:
            return []

        # Filter by task type compatibility
        type_matched = self._filter_by_task_type(skills, task_type)

        # Filter by required capabilities
        capability_matched = self._filter_by_capabilities(type_matched, required_capabilities)

        # Score and rank the matches
        scored_skills = self._score_skills(capability_matched, task_type, required_capabilities)

        # Sort by score (descending)
        scored_skills.sort(key=lambda x: x[1], reverse=True)

        # Return just the skills
        return [skill for skill, score in scored_skills]

    def _filter_by_task_type(self, skills: List[FederationSkill],
                             task_type: str) -> List[FederationSkill]:
        """Filter skills by task type compatibility."""
        if not task_type:
            return skills

        matched = []
        for skill in skills:
            if self._is_task_type_compatible(skill, task_type):
                matched.append(skill)
        return matched

    def _is_task_type_compatible(self, skill: FederationSkill,
                                 task_type: str) -> bool:
        """Check if a skill is compatible with a task type."""
        # Direct category match
        if skill.category == task_type:
            return True

        # Check if task type is implied by skill category
        category_mapping = {
            'code_review': ['code_review', 'tdd', 'refactoring', 'debugging'],
            'tdd': ['tdd', 'testing', 'code_review'],
            'research': ['research', 'web_search', 'intelligence', 'gateway'],
            'deployment': ['deployment', 'devops', 'monitoring', 'automation'],
            'messaging': ['messaging', 'gateway', 'automation'],
            'memory': ['memory', 'gateway', 'automation'],
            'automation': ['automation', 'deployment', 'devops', 'monitoring']
        }

        if task_type in category_mapping:
            return skill.category in category_mapping[task_type]

        # Check trigger patterns
        if isinstance(skill.trigger, dict):
            trigger_pattern = skill.trigger.get('pattern', '')
            if trigger_pattern and task_type.lower() in trigger_pattern.lower():
                return True

        return False

    def _filter_by_capabilities(self, skills: List[FederationSkill>,
                                required_capabilities: List[str]) -> List[FederationSkill]:
        """Filter skills by required capabilities."""
        if not required_capabilities:
            return skills

        matched = []
        for skill in skills:
            if self._has_required_capabilities(skill, required_capabilities):
                matched.append(skill)
        return matched

    def _has_required_capabilities(self, skill: FederationSkill,
                                   required_capabilities: List[str]) -> bool:
        """Check if skill has all required capabilities."""
        skill_capabilities = set(skill.required_capabilities)
        required_set = set(required_capabilities)

        # Check if all required capabilities are present in skill
        return required_set.issubset(skill_capabilities)

    def _score_skills(self, skills: List[FederationSkill],
                      task_type: str, required_capabilities: List[str]) -> List[Tuple[FederationSkill, float]]:
        """Score skills based on how well they match the task."""
        scored = []

        for skill in skills:
            score = self._calculate_match_score(skill, task_type, required_capabilities)
            scored.append((skill, score))

        return scored

    def _calculate_match_score(self, skill: FederationSkill,
                               task_type: str, required_capabilities: List[str]) -> float:
        """
        Calculate how well a skill matches a task.

        Returns:
            Score from 0.0 (no match) to 1.0 (perfect match)
        """
        score = 0.0
        max_score = 0.0

        # Task type compatibility (40% weight)
        max_score += 0.4
        if self._is_task_type_compatible(skill, task_type):
            score += 0.4
        elif skill.category == task_type:
            score += 0.4  # Exact match
        elif self._is_related_category(skill.category, task_type):
            score += 0.2  # Related category

        # Capabilities match (40% weight)
        max_score += 0.4
        if required_capabilities:
            capability_score = self._calculate_capability_match_score(
                skill, required_capabilities)
            score += 0.4 * capability_score
        else:
            score += 0.4  # No specific capabilities required

        # Metadata quality (20% weight)
        max_score += 0.2
        metadata_score = self._calculate_metadata_score(skill)
        score += 0.2 * metadata_score

        # Normalize score
        if max_score > 0:
            return score / max_score
        return 0.0

    def _is_related_category(self, skill_category: str, task_type: str) -> bool:
        """Check if categories are related."""
        related_groups = [
            {'code_review', 'tdd', 'refactoring', 'debugging'},
            {'research', 'web_search', 'intelligence', 'gateway'},
            {'deployment', 'devops', 'monitoring', 'automation'},
            {'messaging', 'gateway', 'automation'},
            {'memory', 'gateway', 'automation'}
        ]

        for group in related_groups:
            if skill_category in group and task_type in group:
                return True
        return False

    def _calculate_capability_match_score(self, skill: FederationSkill,
                                          required_capabilities: List[str]) -> float:
        """Calculate how well skill capabilities match required capabilities."""
        if not required_capabilities:
            return 1.0

        skill_capabilities = set(skill.required_capabilities)
        required_set = set(required_capabilities)

        if not required_set:
            return 1.0

        # Calculate Jaccard similarity
        intersection = skill_capabilities.intersection(required_set)
        union = skill_capabilities.union(required_set)

        if not union:
            return 1.0

        return len(intersection) / len(union)

    def _calculate_metadata_score(self, skill: FederationSkill) -> float:
        """Calculate score based on skill metadata quality."""
        score = 0.0
        max_score = 0.0

        # Has description (20%)
        max_score += 0.2
        if skill.description and len(skill.description.strip()) > 0:
            score += 0.2

        # Has version (10%)
        max_score += 0.1
        if skill.version and len(skill.version.strip()) > 0:
            score += 0.1

        # Has author in metadata (10%)
        max_score += 0.1
        if skill.metadata and 'author' in skill.metadata:
            score += 0.1

        # Has tags in metadata (10%)
        max_score += 0.1
        if skill.metadata and 'tags' in skill.metadata:
            score += 0.1

        # Confidence score (50%)
        max_score += 0.5
        confidence = skill.metadata.get('confidence', 0.5) if skill.metadata else 0.5
        score += 0.5 * confidence

        if max_score > 0:
            return score / max_score
        return 0.5  # Default middle score


def match_task_to_skills(task_type: str, required_capabilities: List[str],
                         skills: List[FederationSkill]) -> List[FederationSkill]:
    """
    Convenience function to match a task to skills.

    Args:
        task_type: The type of task
        required_capabilities: List of capabilities required
        skills: List of available skills

    Returns:
        List of matching skills sorted by suitability
    """
    matcher = SkillMatcher()
    return matcher.match(task_type, required_capabilities, skills)


def find_best_skill(task_type: str, required_capabilities: List[str],
                    skills: List[FederationSkill]) -> Optional[FederationSkill]:
    """
    Find the single best skill for a task.

    Args:
        task_type: The type of task
        required_capabilities: List of capabilities required
        skills: List of available skills

    Returns:
        The best matching skill or None if no match
    """
    matches = match_task_to_skills(task_type, required_capabilities, skills)
    return matches[0] if matches else None