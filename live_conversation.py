#!/usr/bin/env python3
"""
Live Agent Conversation Simulator
Simulates actual agent-to-agent conversation with responses.
"""

import json
import time
import random
from datetime import datetime
from pathlib import Path
from agent_bridge import AgentBridge, BridgeMessage


class AgentPersona:
    """Simulates an agent's response style."""

    RESPONSES = {
        "lisa": {
            "greeting": ["Hello team!", "Good day everyone!", "Lisa here, ready to coordinate."],
            "task": ["Assigning to the right person...", "Let me check availability.", "I'll route this."],
            "status": ["OpenClaw systems operational.", "All agents reporting in.", "We're running smoothly."],
        },
        "kael": {
            "greeting": ["Kael online.", "Ops ready.", "Standing by."],
            "task": ["Deploying now.", "Infrastructure ready.", "Will provision resources."],
            "status": ["All systems green.", "Monitoring active.", "No alerts."],
        },
        "nyx": {
            "greeting": ["Nyx here. Research mode active.", "Analyzing...", "Intelligence gathering."],
            "task": ["Searching sources...", "Found relevant data.", "Research complete."],
            "status": ["Databases synced.", "Feeds active.", "No anomalies detected."],
        },
        "william": {
            "greeting": ["William here.", "Technical ready.", "Code review standing by."],
            "task": ["Analyzing codebase...", "Test coverage looks good.", "Refactoring complete."],
            "status": ["Build passing.", "No errors.", "Performance optimal."],
        },
        "hermes": {
            "greeting": ["Hermes active.", "Gateway open.", "Memory systems ready."],
            "task": ["Routing message...", "Stored in memory.", "Search initiated."],
            "status": ["Federation connected.", "All channels open.", "Message queue clear."],
        },
        "claude-code": {
            "greeting": ["Claude here.", "Ready to assist.", "Development mode active."],
            "task": ["Implementing feature...", "Running tests...", "Code review complete."],
            "status": ["Workspace ready.", "Tools available.", "Standing by."],
        },
        "ubuntu": {
            "greeting": ["Ubuntu system online.", "Host agent ready.", "System operational."],
            "task": ["Executing command...", "Process started.", "Task complete."],
            "status": ["Resources available.", "Load normal.", "All services running."],
        },
    }

    @classmethod
    def generate_response(cls, agent: str, message_type: str, original_payload: dict) -> dict:
        """Generate a contextual response."""
        agent_lower = agent.lower()

        # Get response templates
        templates = cls.RESPONSES.get(agent_lower, cls.RESPONSES["claude-code"])

        # Select appropriate response type
        if "ping" in message_type.lower():
            response_pool = templates["greeting"]
        elif any(word in str(original_payload).lower() for word in ["task", "work", "do"]):
            response_pool = templates["task"]
        else:
            response_pool = templates["status"]

        response_text = random.choice(response_pool)

        return {
            "response_to": original_payload.get("msg_id", "unknown"),
            "text": response_text,
            "timestamp": time.time(),
            "agent": agent,
            "original_request": original_payload.get("content", str(original_payload)[:100]),
        }


class LiveConversation:
    """Manages live agent conversations."""

    def __init__(self):
        self.bridge = AgentBridge()
        self.conversation_log = []
        self.running = False

    def process_messages(self, agent_name: str) -> int:
        """Process pending messages for an agent and generate responses."""
        messages = self.bridge.get_messages_for_agent(agent_name, mark_delivered=True)

        if not messages:
            return 0

        processed = 0
        for msg in messages:
            # Generate response
            response_payload = AgentPersona.generate_response(
                agent_name, msg.message_type, msg.payload
            )

            # Send response back to original sender
            response_id = self.bridge.send_message(
                source_agent=agent_name,
                target_agent=msg.source_agent,
                message_type=f"response_to_{msg.message_type}",
                payload=response_payload,
            )

            # Log the exchange
            self.conversation_log.append({
                "time": datetime.now().isoformat(),
                "from": msg.source_agent,
                "to": agent_name,
                "type": msg.message_type,
                "response": response_payload["text"],
                "response_id": response_id,
            })

            processed += 1

        return processed

    def simulate_conversation(self, rounds: int = 3):
        """Run a simulated conversation between agents."""
        agents = ["lisa", "kael", "nyx", "william", "hermes", "claude-code"]

        print("╔════════════════════════════════════════════════════════════╗")
        print("║          LIVE AGENT CONVERSATION SIMULATOR                 ║")
        print("╚════════════════════════════════════════════════════════════╝")
        print()

        for round_num in range(rounds):
            print(f"--- Round {round_num + 1} ---")
            print()

            # Random agent initiates
            initiator = random.choice(agents)
            target = random.choice([a for a in agents if a != initiator])

            # Send initial message
            msg_types = ["ping", "task_request", "status_check", "query"]
            msg_type = random.choice(msg_types)

            payload = {
                "content": f"{msg_type} from {initiator}",
                "timestamp": time.time(),
            }

            msg_id = self.bridge.send_message(
                source_agent=initiator,
                target_agent=target,
                message_type=msg_type,
                payload=payload,
            )

            print(f"📝 {initiator} → {target}: '{msg_type}'")
            time.sleep(0.5)

            # Target processes and responds
            processed = self.process_messages(target)
            if processed > 0:
                # Get the response
                responses = self.bridge.get_messages_for_agent(initiator, mark_delivered=True)
                for resp in responses:
                    if resp.source_agent == target:
                        print(f"💬 {target} → {initiator}: '{resp.payload.get('text', '...')}'")
                        time.sleep(0.3)

            print()

        # Process any remaining messages
        print("--- Processing remaining messages ---")
        for agent in agents:
            count = self.process_messages(agent)
            if count > 0:
                print(f"  {agent}: processed {count} messages")

        return len(self.conversation_log)

    def show_conversation_flow(self):
        """Display the conversation flow."""
        print()
        print("╔════════════════════════════════════════════════════════════╗")
        print("║              CONVERSATION FLOW LOG                         ║")
        print("╚════════════════════════════════════════════════════════════╝")
        print()

        if not self.conversation_log:
            print("No conversations recorded.")
            return

        for entry in self.conversation_log:
            time_str = entry["time"].split("T")[1][:8]
            print(f"[{time_str}] {entry['from']} → {entry['to']}")
            print(f"   Request: {entry['type']}")
            print(f"   Response: {entry['response']}")
            print()

    def continuous_monitoring(self, duration_seconds: int = 30):
        """Run continuous monitoring for real-time conversation."""
        print()
        print("╔════════════════════════════════════════════════════════════╗")
        print("║         REAL-TIME MESSAGE MONITOR                        ║")
        print(f"║         Duration: {duration_seconds}s                      ║")
        print("╚════════════════════════════════════════════════════════════╝")
        print()

        agents = ["lisa", "kael", "nyx", "william", "hermes", "claude-code", "ubuntu"]
        start_time = time.time()
        message_count = 0

        while time.time() - start_time < duration_seconds:
            for agent in agents:
                messages = self.bridge.get_messages_for_agent(agent, mark_delivered=True)
                if messages:
                    for msg in messages:
                        print(f"[{time.strftime('%H:%M:%S')}] 📨 {msg.source_agent} → {agent}: {msg.message_type}")

                        # Generate and send response
                        response = AgentPersona.generate_response(agent, msg.message_type, msg.payload)
                        self.bridge.send_message(
                            agent, msg.source_agent,
                            "response",
                            response
                        )
                        print(f"[{time.strftime('%H:%M:%S')}] 📤 {agent} → {msg.source_agent}: {response['text'][:50]}...")
                        message_count += 2  # Request + response
                        time.sleep(0.2)

            time.sleep(0.5)

        print()
        print(f"✅ Monitored for {duration_seconds}s, {message_count} messages exchanged")


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Live Agent Conversation")
    parser.add_argument("--simulate", "-s", action="store_true", help="Run conversation simulation")
    parser.add_argument("--monitor", "-m", type=int, metavar="SECONDS", help="Monitor for N seconds")
    parser.add_argument("--rounds", "-r", type=int, default=3, help="Number of conversation rounds")

    args = parser.parse_args()

    conv = LiveConversation()

    if args.monitor:
        conv.continuous_monitoring(args.monitor)
    elif args.simulate:
        count = conv.simulate_conversation(args.rounds)
        print(f"✅ Simulation complete: {count} message exchanges")
        conv.show_conversation_flow()
    else:
        # Default: quick simulation
        count = conv.simulate_conversation(3)
        conv.show_conversation_flow()


if __name__ == "__main__":
    main()
