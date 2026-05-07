"""
Hermes Skill Extractor
Extracts skills from Hermes skill format (SKILL.md YAML).
"""

import yaml
from typing import Dict, Any, Optional
from pathlib import Path

from federation.skills import FederationSkill


def extract_hermes_skill(file_path: str) -> Optional[FederationSkill]:
    """
    Extract a FederationSkill from a Hermes skill file.

    Hermes skills are stored in SKILL.md files with YAML content.
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            skill_data = yaml.safe_load(f)

        if not skill_data:
            return None

        # Map Hermes skill format to FederationSkill format
        federation_skill = FederationSkill(
            name=skill_data.get('name', ''),
            version=skill_data.get('version', '1.0.0'),
            description=skill_data.get('description', ''),
            category=map_category(skill_data.get('category', '')),
            platforms=skill_data.get('platforms', ['hermes']),
            required_capabilities=skill_data.get('required_capabilities', []),
            trigger=skill_data.get('trigger', {'type': 'explicit'}),
            actions=skill_data.get('actions', []),
            metadata=skill_data.get('metadata', {})
        )

        return federation_skill

    except Exception as e:
        print(f"Error extracting Hermes skill from {file_path}: {e}")
        return None


def map_category(hermes_category: str) -> str:
    """Map Hermes skill category to federation category."""
    category_map = {
        'code_review': 'code_review',
        'tdd': 'tdd',
        'research': 'research',
        'deployment': 'deployment',
        'messaging': 'messaging',
        'memory': 'memory',
        'automation': 'automation',
        'gateway': 'messaging',  # Gateway maps to messaging
        'model_routing': 'automation',  # Model routing maps to automation
        'search': 'research',  # Search maps to research
        'web_search': 'research',  # Web search maps to research
    }
    return category_map.get(hermes_category.lower(), 'automation')


def install_skill_from_source(skill: FederationSkill, target_path: str) -> bool:
    """
    Install a FederationSkill as a Hermes skill.

    Hermes skills are stored as YAML in SKILL.md files.
    """
    try:
        # Build skill data in Hermes format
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

        # Write to file
        with open(target_path, 'w', encoding='utf-8') as f:
            yaml.dump(skill_data, f, default_flow_style=False)

        return True

    except Exception as e:
        print(f"Error installing Hermes skill {skill.name}: {e}")
        return False


def reverse_map_category(federation_category: str) -> str:
    """Map federation category back to Hermes skill category."""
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