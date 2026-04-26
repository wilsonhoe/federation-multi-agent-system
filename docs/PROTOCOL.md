# Federation Protocol Specification v1.0

## Overview

The Federation Protocol enables interoperability between OpenClaw, Claude Code CLI, and Hermes through a shared message bus with task handoff, verification, and health monitoring.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│  OpenClaw          Claude Code          Hermes          │
│  (Coordinator)      (Worker)           (Gateway)       │
└──────────┬───────────────┬───────────────┬─────────────┘
           │               │               │
           └───────────────┼───────────────┘
                           ▼
              ┌─────────────────────────┐
              │   Federation Bus        │
              │  (SQLite + Signal Files)│
              └─────────────────────────┘
```

## Message Envelope

All federation messages use a common envelope format:

```json
{
  "version": "1.0",
  "id": "uuid-v4",
  "timestamp": "ISO-8601",
  "source_system": "openclaw|claude_code|hermes",
  "source_agent": "agent-name",
  "target_system": "openclaw|claude_code|hermes|*",
  "target_agent": "agent-name|*",
  "task": {
    "type": "code_review|tdd|research|deploy|message|handoff",
    "payload": {},
    "priority": "high|medium|low",
    "callback": "envelope-id"
  },
  "error": {
    "code": "string",
    "message": "string",
    "stack": "string",
    "retryable": true
  },
  "verification": {
    "required": true,
    "status": "pending|verified|failed",
    "evidence": []
  },
  "health": {
    "sender_load": 0.0-1.0,
    "sender_status": "active|idle|busy|error"
  }
}
```

## Task Types

| Task Type | Description | Primary System | Delegation |
|-----------|-------------|----------------|------------|
| `code_review` | Code analysis and review | Claude Code | OpenClaw |
| `tdd` | Test-driven development | Claude Code | OpenClaw |
| `research` | Web search and intelligence | OpenClaw (Nyx) | Hermes |
| `deploy` | Deployment operations | OpenClaw (Kael) | Claude Code |
| `message` | Cross-system messaging | Any | Any |
| `handoff` | Task delegation | Any | Any |
| `health_report` | Health metric report | Any | Any |
| `skill_query` | Skill discovery query | Any | Any |
| `error` | Error response | Any | Any |

## Handoff State Machine

```
┌─────────────┐     ┌──────────┐     ┌───────────┐     ┌───────────┐     ┌──────────┐
│ INITIATED   │────▶│ ROUTING  │────▶│ EXECUTING │────▶│ VERIFYING │────▶│ COMPLETE │
└─────────────┘     └──────────┘     └───────────┘     └───────────┘     └──────────┘
                                                                         │
                                                                         ▼
                                                                   ┌────────┐
                                                                   │ FAILED │
                                                                   └────────┘
```

### State Transitions

| State | Entry Condition | Exit Condition | Timeout |
|-------|----------------|----------------|---------|
| `INITIATED` | Message created | Routing starts | 1 min |
| `ROUTING` | Finding agent | Agent selected | 2 min |
| `EXECUTING` | Task sent to agent | Verification starts | 5 min |
| `VERIFYING` | Task completed | Verification done | 3 min |
| `COMPLETE` | Verification passed | Terminal | - |
| `FAILED` | Verification failed or timeout | Terminal | - |

## Error Codes

| Code | Description | Retryable |
|------|-------------|-----------|
| `TARGET_UNAVAILABLE` | Target system/agent offline | Yes |
| `VERIFICATION_TIMEOUT` | Verification took too long | Yes |
| `EXECUTION_ERROR` | Task execution failed | Yes |
| `NO_CAPABLE_AGENT` | No agent found for task | No |
| `ROUTING_ERROR` | Routing failed | Yes |
| `TIMEOUT` | Handoff timed out | Yes |

## Verification Layers

All verifiable tasks use 4-layer verification:

1. **Source Verification**: Confirm the file/command/API was actually accessed
2. **Evidence Capture**: Store output, screenshot, or log evidence
3. **Confidence Calibration**: Rate evidence quality (High/Medium/Low)
4. **Output Validation**: Validate result meets criteria

## Agent Capabilities

### OpenClaw Agents

| Agent | Capabilities | Role |
|-------|--------------|------|
| Lisa | messaging, discord, content, social | CEO, content lead |
| Kael | deployment, devops, monitoring | Operations |
| Nyx | research, web_search, intelligence | Research |
| William | code, analytics, technical | Technical |
| Ubuntu | system, orchestration, maintenance | System admin |
| Coordinator | routing, coordination | Message routing |

### Claude Code

| Agent | Capabilities | Role |
|-------|--------------|------|
| claude-code | code_review, tdd, code_analysis, testing, refactoring | Developer workflows |

### Hermes

| Agent | Capabilities | Role |
|-------|--------------|------|
| hermes | messaging, gateway, memory, search, web_search, model_routing | Gateway hub |

## Signal File Protocol

Instead of constant polling, systems use signal files for notification:

1. Publisher creates message in SQLite
2. Publisher creates signal file: `~/.claude/federation/signals/{target_system}.signal`
3. Signal file contains message ID
4. Subscriber watches for signal file creation/mtime change
5. Subscriber processes message and acknowledges
6. Acknowledgment removes signal file

Signal files have 5-minute TTL (auto-cleanup via SQLite trigger).

## Database Schema

Uses existing `~/.claude/session-handoff/handoff.db` with WAL mode enabled.

### Tables

- `federation_messages` - Cross-system messages with TTL (1 hour)
- `health_metrics` - System health snapshots (7 day retention)
- `skill_index` - Portable skill registry
- `agent_registry` - Cross-system agent directory
- `signal_files` - Signal file tracking (5 min TTL)

## Security Considerations

1. **Source Verification**: Messages include source_system/source_agent
2. **TTL Expiration**: Messages auto-expire after 1 hour
3. **Acknowledgment Required**: Messages must be acked to be considered delivered
4. **No Secrets in Payload**: Task payloads should not contain secrets

## Example Flows

### OpenClaw → Claude Code: Code Review

1. OpenClaw Nyx identifies code needing review
2. OpenClaw publishes `code_review` message to bus
3. Signal file created for `claude_code`
4. Claude Code adapter detects signal, reads message
5. Claude Code executes code review
6. Claude Code publishes `message` response with results
7. OpenClaw receives verification evidence
8. Handoff marked COMPLETE

### Claude Code → OpenClaw: Browser Automation

1. Claude Code encounters site needing browser automation
2. Claude Code publishes `deploy` message to bus
3. Signal file created for `openclaw`
4. OpenClaw Coordinator routes to Lisa (Discord/social) or William (technical)
5. OpenClaw executes browser automation
6. Results published back to Claude Code
7. Handoff marked COMPLETE
