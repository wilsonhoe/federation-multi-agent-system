"""
Skill Parser
Parses skills from various native formats into FederationSkill format.
"""

from typing import Dict, Any, Optional, List
import yaml
import re
from pathlib import Path

from federation.skills import FederationSkill
from federation.skills.extractors.claude_code import extract_claude_code_skill
from federation.skills.extractors.hermes import extract_hermes_skill


def parse_skill_from_file(file_path: str, source_system: Optional[str] = None) -> Optional[FederationSkill]:
    """
    Parse a skill from a file into FederationSkill format.

    Args:
        file_path: Path to the skill file
        source_system: Optional hint about the source system
                      ('openclaw', 'claude_code', 'hermes')
                       If not provided, will be inferred from file extension/path

    Returns:
        FederationSkill object or None if parsing fails
    """
    path = Path(file_path)

    # Infer source system if not provided
    if not source_system:
        source_system = _infer_source_system(path)

    # Parse based on source system
    if source_system == "claude_code":
        return extract_claude_code_skill(str(path))
    elif source_system == "hermes":
        return extract_hermes_skill(str(path))
    elif source_system == "openclaw":
        # OpenClaw skills require manual port - return None to indicate this
        return None
    else:
        # Try to infer from file content/extension
        return _parse_generic_skill(str(path), source_system)


def _infer_source_system(path: Path) -> Optional[str]:
    """Infer source system from file path or name."""
    path_str = str(path).lower()

    # Check path indicators
    if 'claude_code' in path_str or '.claude' in path_str:
        return "claude_code"
    elif 'hermes' in path_str:
        return "hermes"
    elif 'openclaw' in path_str:
        return "openclaw"

    # Check file extension/name
    if path.suffix in ['.md', '.markdown']:
        # Could be either Claude Code or Hermes
        # Check parent directory names
        parent_names = [p.lower() for p in path.parents]
        if any('claude' in name for name in parent_names):
            return "claude_code"
        elif any('hermes' in name for name in parent_names):
            return "hermes"
        elif any('openclaw' in name for name in parent_names):
            return "openclaw"

    # Default to claude_code for .md files in skills directories
    if 'skill' in path.name.lower() and '.md' in path.suffix:
        return "claude_code"

    return None


def _parse_generic_skill(file_path: str, source_system: Optional[str]) -> Optional[FederationSkill]:
    """Try to parse skill generically based on file content."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Try to extract YAML frontmatter (common in both Claude Code and Hermes)
        yaml_match = re.search(r'^---\n(.*?)\n---\n', content, re.DOTALL)
        if yaml_match:
            yaml_content = yaml_match.group(1)
            skill_data = yaml.safe_load(yaml_content)

            if skill_data and isinstance(skill_data, dict):
                # Try to determine source system from content
                inferred_system = _infer_system_from_content(skill_data, path.name)
                target_system = source_system or inferred_system or "claude_code"

                if target_system == "claude_code":
                    return extract_claude_code_skill(file_path)
                elif target_system == "hermes":
                    return extract_hermes_skill(file_path)
                # For openclaw, we return None as it requires manual port

        # Try to parse as plain YAML (Hermes style)
        if content.strip().startswith('{') or content.strip().startswith('['):
            # Probably JSON, not YAML skill
            pass
        else:
            skill_data = yaml.safe_load(content)
            if skill_data and isinstance(skill_data, dict):
                inferred_system = _infer_system_from_content(skill_data, Path(file_path).name)
                target_system = source_system or inferred_system or "claude_code"

                if target_system == "claude_code":
                    return extract_claude_code_skill(file_path)
                elif target_system == "hermes":
                    return extract_hermes_skill(file_path)

    except Exception as e:
        print(f"Error parsing skill from {file_path}: {e}")

    return None


def _infer_system_from_content(skill_data: Dict[str, Any], filename: str) -> Optional[str]:
    """Infer source system from skill content."""
    # Check for system-specific fields
    if 'claude_code' in str(skill_data).lower():
        return "claude_code"
    elif 'hermes' in str(skill_data).lower():
        return "hermes"
    elif 'openclaw' in str(skill_data).lower():
        return "openclaw"

    # Check category hints
    category = skill_data.get('category', '').lower()
    if category in ['tdd', 'code_review', 'testing', 'refactoring']:
        return "claude_code"
    elif category in ['gateway', 'memory', 'model_routing', 'web_search']:
        return "hermes"
    elif category in ['deployment', 'devops', 'monitoring', 'browser']:
        return "openclaw"

    # Check platforms field
    platforms = skill_data.get('platforms', [])
    if isinstance(platforms, list):
        platforms_str = ' '.join(str(p).lower() for p in platforms)
        if 'claude_code' in platforms_str:
            return "claude_code"
        elif 'hermes' in platforms_str:
            return "hermes"
        elif 'openclaw' in platforms_str:
            return "openclaw"

    return None


def parse_multiple_skills(file_paths: List[str]) -> List[FederationSkill]:
    """
    Parse multiple skill files into FederationSkill objects.

    Args:
        file_paths: List of paths to skill files

    Returns:
        List of successfully parsed FederationSkill objects
    """
    skills = []
    for file_path in file_paths:
        skill = parse_skill_from_file(file_path)
        if skill:
            skills.append(skill)
    return skills