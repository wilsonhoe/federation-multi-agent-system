"""
Claude Code Skill Extractor
Extracts skills from Claude Code skill format (Markdown with YAML frontmatter).
"""

import re
import yaml
from typing import Dict, Any, Optional
from pathlib import Path

from federation.skills import FederationSkill


def extract_claude_code_skill(file_path: str) -> Optional[FederationSkill]:
    """
    Extract a FederationSkill from a Claude Code skill file.

    Claude Code skills are Markdown files with YAML frontmatter:
    ```
    ---
    name: skill-name
    description: Skill description
    # ... other fields
    ---

    # Skill content
    ```
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Extract YAML frontmatter
        match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
        if not match:
            return None

        yaml_content = match.group(1)
        skill_data = yaml.safe_load(yaml_content)

        if not skill_data:
            return None

        # Map Claude Code skill format to FederationSkill format
        federation_skill = FederationSkill(
            name=skill_data.get('name', ''),
            version=skill_data.get('version', '1.0.0'),
            description=skill_data.get('description', ''),
            category=map_category(skill_data.get('category', '')),
            platforms=skill_data.get('platforms', ['claude_code']),
            required_capabilities=skill_data.get('required_capabilities', []),
            trigger=skill_data.get('trigger', {'type': 'explicit'}),
            actions=skill_data.get('actions', []),
            metadata=skill_data.get('metadata', {})
        )

        return federation_skill

    except Exception as e:
        print(f"Error extracting Claude Code skill from {file_path}: {e}")
        return None


def map_category(claude_category: str) -> str:
    """Map Claude Code skill category to federation category."""
    category_map = {
        'code_review': 'code_review',
        'tdd': 'tdd',
        'research': 'research',
        'deployment': 'deployment',
        'messaging': 'messaging',
        'memory': 'memory',
        'automation': 'automation',
        'testing': 'tdd',  # Testing maps to TDD in federation
        'documentation': 'automation',  # Documentation maps to automation
        'debugging': 'automation',  # Debugging maps to automation
        'refactoring': 'automation',  # Refactoring maps to automation
    }
    return category_map.get(claude_code.lower(), 'automation')


def install_skill_from_source(skill: FederationSkill, target_path: str) -> bool:
    """
    Install a FederationSkill as a Claude Code skill.

    Claude Code skills are Markdown files with YAML frontmatter.
    """
    try:
        # Build YAML frontmatter
        skill_data = {
            'name': skill.name,
            'version': skill.version,
            'description': skill.description,
            'category': reverse_map_category(skill.category),
            'platforms': skill.platforms,
            'required_capabilities': skill.required_capabilities,
            'trigger': skill.trigger,
            'actions': skill.actions,
            'metadata': skill.metadata
        }

        yaml_content = yaml.dump(skill_data, default_flow_style=False, sort_keys=False)

        # Create Markdown content
        markdown_content = f"---\n{yaml_content}---\n\n# {skill.name}\n\n{skill.description}\n\n"

        # Add action descriptions if available
        if skill.actions:
            markdown_content += "## Actions\n"
            for action in skill.actions:
                if isinstance(action, dict) and 'name' in action:
                    markdown_content += f"- {action['name']}: {action.get('description', 'No description')}\n"
            markdown_content += "\n"

        # Write to file
        with open(target_path, 'w', encoding='utf-8') as f:
            f.write(markdown_content)

        return True

    except Exception as e:
        print(f"Error installing Claude Code skill {skill.name}: {e}")
        return False


def reverse_map_category(federation_category: str) -> str:
    """Map federation category back to Claude Code skill category."""
    reverse_map = {
        'code_review': 'code_review',
        'tdd': 'tdd',
        'research': 'research',
        'deployment': 'deployment',
        'messaging': 'messaging',
        'memory': 'memory',
        'automation': 'automation',
    }
    return reverse_map.get(federation_category, 'automation')