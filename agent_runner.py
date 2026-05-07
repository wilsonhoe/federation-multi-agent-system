#!/usr/bin/env python3
"""
Agent Message Runner
Makes agents actively poll their mailboxes and respond to messages.
"""

import json
import os
import time
import signal
import threading
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional

from agent_bridge import AgentBridge, BridgeMessage


class AgentRunner:
    """Runs an agent that actively checks mailbox and responds."""

    # Agent personas for responses
    PERSONAS = {
        "lisa": {
            "responses": ["Lisa here. Acknowledged.", "Received and noted.", "Copy that. Processing.",
                         "Routing this to the appropriate agent.", "OpenClaw systems fully operational."],
            "style": "professional_coordinator"
        },
        "kael": {
            "responses": ["Kael online.", "Ops ready.", "Standing by.",
                         "Deploying now.", "Infrastructure ready.", "All systems green."],
            "style": "concise_ops"
        },
        "nyx": {
            "responses": ["Nyx here. Research mode active.", "Analyzing...", "Intelligence gathering.",
                         "Found relevant data.", "Research complete.", "Databases synced."],
            "style": "analytical"
        },
        "william": {
            "responses": ["William here.", "Technical ready.", "Code review standing by.",
                          "Analyzing codebase...", "Test coverage looks good.", "Build passing."],
            "style": "technical"
        },
        "hermes": {
            "responses": ["Hermes active.", "Gateway open.", "Memory systems ready.",
                          "Routing message...", "Stored in memory.", "Federation connected."],
            "style": "gateway"
        },
        "claude-code": {
            "responses": ["Claude here.", "Ready to assist.", "Development mode active.",
                          "Implementing feature...", "Running tests...", "Code review complete."],
            "style": "assistant"
        },
        "ubuntu": {
            "responses": ["Ubuntu system online.", "Host agent ready.", "System operational.",
                          "Executing command...", "Process started.", "Task complete."],
            "style": "system"
        },
    }

    def __init__(self, agent_name: str, polling_interval: float = 2.0):
        self.agent_name = agent_name.lower()
        self.polling_interval = polling_interval
        self.bridge = AgentBridge()
        self.running = False
        self._stop_event = threading.Event()
        self.message_count = 0
        self.last_check = 0

        # Get agent's system
        self.system = self.bridge.resolve_route(agent_name)

        # Signal file for notifications
        self.signal_file = Path.home() / ".claude" / "federation" / "signals" / f"{self.system}.signal"

        # Setup signal handlers
        signal.signal(signal.SIGTERM, self._signal_handler)
        signal.signal(signal.SIGINT, self._signal_handler)

    def _signal_handler(self, signum, frame):
        """Handle shutdown gracefully."""
        print(f"\n[{self.agent_name}] Received signal {signum}, shutting down...")
        self.stop()

    def _generate_response(self, message_type: str, payload: dict) -> str:
        """Generate contextual response."""
        import random

        persona = self.PERSONAS.get(self.agent_name, self.PERSONAS["lisa"])

        # Choose response based on message type
        if "ping" in message_type.lower():
            responses = [r for r in persona["responses"] if "here" in r.lower() or "ready" in r.lower()]
        elif "task" in message_type.lower():
            responses = [r for r in persona["responses"] if "process" in r.lower() or "execut" in r.lower()]
        elif "alert" in message_type.lower():
            responses = [r for r in persona["responses"] if "acknowledged" in r.lower() or "received" in r.lower()]
        else:
            responses = persona["responses"]

        return random.choice(responses) if responses else "Message received."

    def _check_mailbox(self) -> int:
        """Check mailbox and process messages. Returns count processed."""
        try:
            messages = self.bridge.get_messages_for_agent(self.agent_name, mark_delivered=False)

            if not messages:
                return 0

            processed = 0
            for msg in messages:
                # Mark as delivered
                self.bridge.get_messages_for_agent(self.agent_name, mark_delivered=True)

                # DON'T respond to response messages — prevents recursive loops
                if msg.message_type.startswith("response_to_"):
                    # Only acknowledge, don't respond
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] {self.agent_name} ack'd response from {msg.source_agent} (no re-response)")
                    processed += 1
                    self.message_count += 1
                    continue

                # Generate and send response
                response_text = self._generate_response(msg.message_type, msg.payload)

                response_payload = {
                    "response_to": msg.id,
                    "original_type": msg.message_type,
                    "text": response_text,
                    "timestamp": time.time(),
                    "responded_by": self.agent_name
                }

                self.bridge.send_message(
                    source_agent=self.agent_name,
                    target_agent=msg.source_agent,
                    message_type=f"response_to_{msg.message_type}",
                    payload=response_payload
                )

                print(f"[{datetime.now().strftime('%H:%M:%S')}] {self.agent_name} → {msg.source_agent}: '{response_text}'")

                processed += 1
                self.message_count += 1

            return processed

        except Exception as e:
            print(f"[{self.agent_name}] Error checking mailbox: {e}")
            return 0

    def run(self):
        """Main agent loop - actively checks mailbox."""
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {self.agent_name} agent started")
        print(f"  System: {self.system}")
        print(f"  Polling interval: {self.polling_interval}s")
        print(f"  Waiting for messages...")
        print()

        self.running = True
        self._stop_event.clear()

        while not self._stop_event.is_set():
            # Check for new messages
            processed = self._check_mailbox()

            if processed > 0:
                print(f"  Processed {processed} messages (total: {self.message_count})")

            # Wait for next check
            self._stop_event.wait(timeout=self.polling_interval)

        print(f"\n[{self.agent_name}] Stopped. Processed {self.message_count} total messages.")

    def stop(self):
        """Stop the agent."""
        self.running = False
        self._stop_event.set()


def run_all_agents(duration: int = 60):
    """Run all agents concurrently for a duration."""
    agents = ["lisa", "kael", "nyx", "william", "hermes", "claude-code", "ubuntu"]

    print("=" * 60)
    print("AGENT MAILBOX RUNNER - All Agents Active")
    print("=" * 60)
    print()

    runners = []
    threads = []

    # Start all agents
    for agent_name in agents:
        runner = AgentRunner(agent_name, polling_interval=1.0)
        runners.append(runner)

        thread = threading.Thread(target=runner.run, daemon=True)
        thread.start()
        threads.append(thread)

        time.sleep(0.2)  # Stagger startups

    print()
    print(f"All {len(agents)} agents are now actively checking their mailboxes!")
    if duration and duration > 0:
        print(f"Running for {duration} seconds...")
    else:
        print(f"Running indefinitely (until signal)...")
    print()

    # Wait for duration (0 or None = run forever until signal)
    try:
        if duration and duration > 0:
            time.sleep(duration)
        else:
            # Run indefinitely until signal
            while True:
                time.sleep(60)
    except KeyboardInterrupt:
        print("\nInterrupted by user")

    # Stop all agents
    print("\nStopping all agents...")
    for runner in runners:
        runner.stop()

    for thread in threads:
        thread.join(timeout=2)

    # Summary
    print()
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    total = sum(r.message_count for r in runners)
    for runner in runners:
        print(f"  {runner.agent_name:12}: {runner.message_count} messages processed")
    print(f"  {'TOTAL':12}: {total} messages")


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Agent Mailbox Runner")
    parser.add_argument("agent", nargs="?", help="Agent to run (or 'all' for all agents)")
    parser.add_argument("--duration", "-d", type=int, default=60, help="Duration in seconds")
    parser.add_argument("--interval", "-i", type=float, default=2.0, help="Polling interval")

    args = parser.parse_args()

    if args.agent == "all":
        run_all_agents(args.duration)
    elif args.agent:
        runner = AgentRunner(args.agent, polling_interval=args.interval)
        try:
            runner.run()
        except KeyboardInterrupt:
            runner.stop()
    else:
        # Default: run all agents
        run_all_agents(args.duration)


if __name__ == "__main__":
    main()
