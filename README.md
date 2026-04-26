# Federation Multi-Agent System

A federation layer enabling OpenClaw, Claude Code CLI, and Hermes AI agent systems to work interoperatively and collaborate.

## Overview

The Federation System provides:
- **Message Bus**: Cross-system communication via SQLite WAL mode + signal files
- **Task Handoffs**: Delegation with 4-layer verification
- **Health Monitoring**: Real-time metrics from all connected systems
- **Skill Registry**: Unified skill format portable across systems
- **Autothrashing Fix**: Task-aware compaction gating for Claude Code

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│  OpenClaw          Claude Code          Hermes           │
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

## Quick Start

### 1. Verify Installation

```bash
# Test connection
python3 ~/.claude/federation_adapter.py --test-connection

# Check health
python3 ~/.claude/federation/cli.py health
```

### 2. Register Agents

```bash
# Register OpenClaw agents
python3 ~/.claude/federation/cli.py register-agent \
  --system openclaw --name lisa --capabilities messaging,discord

python3 ~/.claude/federation/cli.py register-agent \
  --system openclaw --name kael --capabilities deployment,devops

python3 ~/.claude/federation/cli.py register-agent \
  --system openclaw --name nyx --capabilities research,web_search

# Register Claude Code
python3 ~/.claude/federation/cli.py register-agent \
  --system claude_code --name claude-code --capabilities code_review,tdd,testing

# Register Hermes
python3 ~/.claude/federation/cli.py register-agent \
  --system hermes --name hermes --capabilities messaging,gateway,memory
```

### 3. Send a Message

```bash
# Claude Code → OpenClaw (code review request)
python3 ~/.claude/federation/cli.py publish \
  --source claude_code --agent claude-code --target openclaw \
  --type code_review --priority high \
  --payload '{"file": "src/app.py", "reason": "pre-commit review"}'

# Check for messages
python3 ~/.claude/federation/cli.py subscribe --target openclaw
```

### 4. Skill Discovery

```bash
# List all skills
python3 ~/.claude/federation/cli.py skill-list

# Search skills
python3 ~/.claude/federation/cli.py skill-search code_review
```

## File Structure

```
~/.claude/federation/
├── __init__.py              # Package exports
├── base.py                  # BaseAdapter, Envelope
├── bus.py                   # FederationBus (message routing)
├── health.py                # HealthReporter, HealthAggregator
├── agents.py               # AgentDirectory
├── handoff.py               # HandoffProtocol (task delegation)
├── skills.py                # SkillRegistry, FederationSkill
├── cli.py                   # CLI interface
├── adapters/
│   ├── openclaw.py         # OpenClaw adapter
│   ├── claude_code.py      # Claude Code adapter
│   └── hermes.py           # Hermes adapter
├── health/
│   └── verification.py      # 4-layer verification
├── docs/
│   └── PROTOCOL.md          # Full protocol specification
├── migrations/
│   └── 001_extend_schema.sql # Database schema
└── tests/
    └── test_federation.py   # Unit tests (6 passing)
```

## System Adapters

### OpenClaw Adapter
**Location**: `~/.openclaw/federation_adapter.py`

OpenClaw acts as the multi-agent coordinator:
- Lisa: messaging, content, social
- Kael: deployment, operations
- Nyx: research, intelligence
- William: technical, coding

### Claude Code Adapter
**Location**: `~/.claude/federation_adapter.py`

Claude Code acts as the developer workflow worker:
- Code review
- TDD workflow
- Testing
- Refactoring

### Hermes Adapter
**Location**: `~/.hermes/federation_adapter.py`

Hermes acts as the gateway/memory hub:
- Multi-channel messaging
- Memory abstraction
- Session search (FTS5)
- Model routing

## Task Types

| Type | Description | Primary System |
|------|-------------|----------------|
| `code_review` | Code analysis and review | Claude Code |
| `tdd` | Test-driven development | Claude Code |
| `research` | Web search and intelligence | OpenClaw (Nyx) |
| `deploy` | Deployment operations | OpenClaw (Kael) |
| `message` | Cross-system messaging | Any |
| `handoff` | Task delegation | Any |

## Database

Uses existing `~/.claude/session-handoff/handoff.db` with WAL mode.

### Tables Added

- `federation_messages` - Cross-system messages (1 hour TTL)
- `health_metrics` - System health snapshots (7 day retention)
- `skill_index` - Portable skill registry
- `agent_registry` - Cross-system agent directory
- `signal_files` - Signal file tracking (5 min TTL)

## Handoff State Machine

```
INITIATED → ROUTING → EXECUTING → VERIFYING → COMPLETE
                                              ↓
                                           FAILED
```

## Verification (4-Layer)

1. **Source Verification**: Confirm file/command/API accessed
2. **Evidence Capture**: Store output, screenshot, log evidence
3. **Confidence Calibration**: Rate evidence quality (High/Medium/Low)
4. **Output Validation**: Validate result meets criteria

## Autothrashing Fix

Claude Code's aggressive context compaction has been fixed:

- Compaction threshold: 50% → 70%
- `aggressiveCompaction`: disabled
- New hooks:
  - `pre-compaction-gate.js` - blocks compaction during critical tasks
  - `post-bash-task-tracker.js` - tracks active tasks

**Critical patterns that block compaction**:
- Build processes (`npm build`, `cargo build`, etc.)
- Test runs (`pytest`, `jest`, etc.)
- File searches (`ripgrep -r`, etc.)
- Federation handoffs in progress

## Testing

```bash
# Run all tests
python3 -m pytest ~/.claude/federation/tests/test_federation.py -v

# Output: 6 passed
```

## Troubleshooting

### Messages not being received
```bash
# Check signal files
ls -la ~/.claude/federation/signals/

# Check database
sqlite3 ~/.claude/session-handoff/handoff.db "SELECT * FROM federation_messages;"
```

### Health not reporting
```bash
# Check health
python3 ~/.claude/federation/cli.py health

# Test adapter
python3 ~/.claude/federation_adapter.py --test-connection
```

## License

MIT

## Authors

Federation Multi-Agent System v1.0.0
Built as part of the OpenClaw/Claude Code/Hermes interoperability project.