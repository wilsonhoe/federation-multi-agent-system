#!/usr/bin/env python3
"""
Federation CLI - Command-line interface for the federation bus.
"""

import argparse
import json
import sys
import os

# Add federation to path
sys.path.insert(0, os.path.expanduser("~/.claude"))

from federation import (
    FederationBus,
    HealthReporter,
    SkillRegistry,
    AgentDirectory,
    Envelope,
    Agent,
)


def cmd_publish(args):
    """Publish a message to the federation bus."""
    bus = FederationBus()
    envelope = Envelope(
        version="1.0",
        id=args.message_id or None,
        timestamp=None,
        source_system=args.source,
        source_agent=args.agent,
        target_system=args.target,
        target_agent=args.target_agent or "*",
        task_type=args.type,
        task_payload=json.loads(args.payload) if args.payload else {},
        task_priority=args.priority,
    )
    message_id = bus.publish(envelope)
    print(f"Published message: {message_id}")
    return 0


def cmd_subscribe(args):
    """Subscribe to messages for a system."""
    bus = FederationBus()
    messages = bus.get_messages(args.target, args.agent or "*")
    print(f"Found {len(messages)} messages for {args.target}/{args.agent or '*'}:")
    for msg in messages:
        print(f"  [{msg.id}] {msg.task_type} from {msg.source_system}/{msg.source_agent}")
        print(f"       payload: {json.dumps(msg.task_payload)[:100]}...")
    return 0


def cmd_acknowledge(args):
    """Acknowledge a message."""
    bus = FederationBus()
    bus.acknowledge(args.message_id)
    print(f"Acknowledged: {args.message_id}")
    return 0


def cmd_health(args):
    """Get health status."""
    # Match the vcv_registry.db path used by daemon_runner adapters
    db_path = os.path.expanduser("~/.claude/federation/vcv_registry.db")
    reporter = HealthReporter(db_path)
    if args.system:
        health = reporter.get_health(args.system)
        print(f"Health for {args.system}:")
        for snapshot in health:
            print(f"  {snapshot.agent}: {snapshot.status} (load: {snapshot.load})")
    else:
        health = reporter.get_all_health()
        print("Health for all systems:")
        for snapshot in health:
            print(f"  {snapshot.system}/{snapshot.agent}: {snapshot.status} (load: {snapshot.load})")
    return 0


def cmd_register_agent(args):
    """Register an agent."""
    agent_dir = AgentDirectory()
    agent = Agent(
        system=args.system,
        name=args.name,
        capabilities=args.capabilities.split(",") if args.capabilities else [],
        status=args.status or "active",
    )
    agent_dir.register(agent)
    print(f"Registered agent: {args.system}/{args.name}")
    return 0


def cmd_find_agent(args):
    """Find agents."""
    agent_dir = AgentDirectory()
    agents = agent_dir.find(task_type=args.task_type, capability=args.capability, system=args.system)
    print(f"Found {len(agents)} agents:")
    for agent in agents:
        print(f"  {agent.system}/{agent.name}: {agent.capabilities}")
    return 0


def cmd_skill_register(args):
    """Register a skill."""
    registry = SkillRegistry()
    from federation.skills import FederationSkill

    with open(args.file) as f:
        content = f.read()

    # Try to detect format and parse
    if content.startswith("---"):
        skill = FederationSkill.from_yaml(content)
    else:
        print("Error: Unknown skill format")
        return 1

    skill_id = registry.register(skill)
    print(f"Registered skill: {skill.name} (ID: {skill_id})")
    return 0


def cmd_skill_list(args):
    """List skills."""
    registry = SkillRegistry()
    skills = registry.discover(category=args.category, platform=args.platform)
    print(f"Found {len(skills)} skills:")
    for skill in skills:
        print(f"  {skill.name} v{skill.version} [{skill.category}] - {skill.platforms}")
    return 0


def cmd_skill_search(args):
    """Search skills."""
    registry = SkillRegistry()
    skills = registry.search(args.query)
    print(f"Found {len(skills)} skills for '{args.query}':")
    for skill in skills:
        print(f"  {skill.name} v{skill.version}: {skill.description[:60]}...")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Federation CLI")
    subparsers = parser.add_subparsers(dest="command", help="Command")

    # publish
    p = subparsers.add_parser("publish", help="Publish a message")
    p.add_argument("--source", default="claude_code", help="Source system")
    p.add_argument("--agent", default="cli", help="Source agent")
    p.add_argument("--target", required=True, help="Target system")
    p.add_argument("--target-agent", help="Target agent")
    p.add_argument("--type", required=True, help="Task type")
    p.add_argument("--payload", help="Task payload (JSON)")
    p.add_argument("--priority", default="medium", choices=["high", "medium", "low"])
    p.add_argument("--message-id", help="Message ID (auto-generated if not provided)")
    p.set_defaults(func=cmd_publish)

    # subscribe
    p = subparsers.add_parser("subscribe", help="Subscribe to messages")
    p.add_argument("--target", default="claude_code", help="Target system")
    p.add_argument("--agent", help="Target agent")
    p.set_defaults(func=cmd_subscribe)

    # acknowledge
    p = subparsers.add_parser("acknowledge", help="Acknowledge a message")
    p.add_argument("message_id", help="Message ID")
    p.set_defaults(func=cmd_acknowledge)

    # health
    p = subparsers.add_parser("health", help="Get health status")
    p.add_argument("--system", help="System to check")
    p.set_defaults(func=cmd_health)

    # register-agent
    p = subparsers.add_parser("register-agent", help="Register an agent")
    p.add_argument("--system", required=True, help="System name")
    p.add_argument("--name", required=True, help="Agent name")
    p.add_argument("--capabilities", help="Comma-separated capabilities")
    p.add_argument("--status", default="active", help="Agent status")
    p.set_defaults(func=cmd_register_agent)

    # find-agent
    p = subparsers.add_parser("find-agent", help="Find agents")
    p.add_argument("--task-type", help="Task type")
    p.add_argument("--capability", help="Capability")
    p.add_argument("--system", help="System")
    p.set_defaults(func=cmd_find_agent)

    # skill-register
    p = subparsers.add_parser("skill-register", help="Register a skill")
    p.add_argument("file", help="Skill file (YAML)")
    p.set_defaults(func=cmd_skill_register)

    # skill-list
    p = subparsers.add_parser("skill-list", help="List skills")
    p.add_argument("--category", help="Category filter")
    p.add_argument("--platform", help="Platform filter")
    p.set_defaults(func=cmd_skill_list)

    # skill-search
    p = subparsers.add_parser("skill-search", help="Search skills")
    p.add_argument("query", help="Search query")
    p.set_defaults(func=cmd_skill_search)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
