#!/usr/bin/env python3
"""
Alert OpenClaw Agent: Lisa
Notifies Lisa of pending messages and processes her responses.
"""

import json
import time
from datetime import datetime
from pathlib import Path
from agent_bridge import AgentBridge, BridgeMessage


def alert_lisa():
    """Alert Lisa to read her messages and generate responses."""

    print("=" * 60)
    print("🔔 ALERT: OpenClaw Agent Lisa")
    print("=" * 60)
    print()

    bridge = AgentBridge()

    # Check for messages
    messages = bridge.get_messages_for_agent('lisa', mark_delivered=False)

    if not messages:
        print("📭 No new messages for Lisa.")
        return

    print(f"📬 You have {len(messages)} new message(s)!")
    print()

    # Lisa's response templates
    responses = {
        "greeting": [
            "Lisa here. Acknowledged.",
            "Received and noted.",
            "Copy that. Processing.",
        ],
        "task": [
            "Routing this to the appropriate agent.",
            "Will coordinate with the team.",
            "Assigning task now.",
        ],
        "status": [
            "OpenClaw systems fully operational.",
            "All agents reporting ready status.",
            "Systems nominal. Standing by.",
        ],
        "default": [
            "Message received.",
            "Processing your request.",
            "Will follow up shortly.",
        ]
    }

    import random

    processed = 0
    for msg in messages:
        # Display message
        print(f"📨 NEW MESSAGE:")
        print(f"   From: {msg.source_agent} ({msg.source_system})")
        print(f"   Type: {msg.message_type}")
        print(f"   Content: {msg.payload}")
        print(f"   Time: {datetime.fromtimestamp(msg.timestamp).strftime('%H:%M:%S')}")
        print()

        # Generate Lisa's response
        if "ping" in msg.message_type.lower():
            response_text = random.choice(responses["greeting"])
        elif "task" in msg.message_type.lower():
            response_text = random.choice(responses["task"])
        elif "status" in msg.message_type.lower():
            response_text = random.choice(responses["status"])
        else:
            response_text = random.choice(responses["default"])

        # Mark original message as delivered
        # (we already retrieved with mark_delivered=False, so we manually acknowledge via bridge file)

        # Send Lisa's response
        response_payload = {
            "response_to": msg.id,
            "original_type": msg.message_type,
            "text": response_text,
            "timestamp": time.time(),
            "responded_by": "lisa"
        }

        response_id = bridge.send_message(
            source_agent="lisa",
            target_agent=msg.source_agent,
            message_type=f"response_to_{msg.message_type}",
            payload=response_payload,
            priority="normal"
        )

        print(f"💬 LISA REPLIES:")
        print(f"   To: {msg.source_agent}")
        print(f"   Message: '{response_text}'")
        print(f"   Response ID: {response_id[:30]}...")
        print()

        # Mark original as delivered in bridge file
        system = bridge.resolve_route('lisa')
        bridge_file = Path.home() / "bridge" / f"{system.upper()}_BRIDGE.json"

        if bridge_file.exists():
            with open(bridge_file) as f:
                data = json.load(f)

            for m in data:
                if m.get("id") == msg.id:
                    m["status"] = "delivered"
                    m["delivered_at"] = time.time()
                    m["response_id"] = response_id

            with open(bridge_file, 'w') as f:
                json.dump(data, f, indent=2)

        processed += 1
        time.sleep(0.3)

    print("=" * 60)
    print(f"✅ Lisa processed {processed} messages")
    print("=" * 60)
    print()

    # Show Lisa's outbox
    print("📤 Lisa's sent messages (in target systems' bridges):")
    for system in ['claude_code', 'openclaw', 'hermes']:
        try:
            with open(f'/home/wls/bridge/{system.upper()}_BRIDGE.json') as f:
                data = json.load(f)

            lisa_sent = [m for m in data if m.get('source_agent') == 'lisa']
            if lisa_sent:
                print(f"   {system}: {len(lisa_sent)} responses sent")
        except:
            pass

    return processed


def show_lisa_dashboard():
    """Show Lisa's complete message dashboard."""
    print()
    print("╔════════════════════════════════════════════════════════════╗")
    print("║              LISA MESSAGE DASHBOARD                        ║")
    print("╚════════════════════════════════════════════════════════════╝")
    print()

    bridge = AgentBridge()

    # Check inbox
    inbox = bridge.get_messages_for_agent('lisa', mark_delivered=False)
    print(f"📬 Inbox: {len(inbox)} unread messages")

    # Check outbox (messages Lisa sent)
    outbox = 0
    for system in ['claude_code', 'openclaw', 'hermes']:
        try:
            with open(f'/home/wls/bridge/{system.upper()}_BRIDGE.json') as f:
                data = json.load(f)
                outbox += len([m for m in data if m.get('source_agent') == 'lisa'])
        except:
            pass

    print(f"📤 Sent: {outbox} messages")
    print()

    # Recent activity
    print("Recent Activity:")
    if inbox:
        for msg in inbox[-3:]:
            print(f"  • {msg.source_agent}: {msg.message_type}")
    else:
        print("  No recent messages")


if __name__ == "__main__":
    import sys

    if "--dashboard" in sys.argv:
        show_lisa_dashboard()
    else:
        count = alert_lisa()
        if count > 0:
            show_lisa_dashboard()
