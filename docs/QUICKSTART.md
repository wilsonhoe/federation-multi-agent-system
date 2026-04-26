# Quick Start Guide

Get the Federation Multi-Agent System running in 5 minutes.

## Prerequisites

- Python 3.8+
- sqlite3 CLI
- Node.js (for Claude Code hooks)

## Step 1: Verify Installation

```bash
# Test Claude Code adapter
python3 ~/.claude/federation_adapter.py --test-connection
# Expected: Connection test: PASSED

# Check federation health
python3 ~/.claude/federation/cli.py health
# Expected: Health for all systems:
```

## Step 2: Register Your Agents

Register all agents that will participate in the federation:

```bash
# OpenClaw Agents
python3 ~/.claude/federation/cli.py register-agent \
  --system openclaw --name lisa --capabilities messaging,discord --status active

python3 ~/.claude/federation/cli.py register-agent \
  --system openclaw --name kael --capabilities deployment,devops --status active

python3 ~/.claude/federation/cli.py register-agent \
  --system openclaw --name nyx --capabilities research,web_search --status active

python3 ~/.claude/federation/cli.py register-agent \
  --system openclaw --name william --capabilities code,technical --status active

# Claude Code
python3 ~/.claude/federation/cli.py register-agent \
  --system claude_code --name claude-code --capabilities code_review,tdd,testing --status active

# Hermes
python3 ~/.claude/federation/cli.py register-agent \
  --system hermes --name hermes --capabilities messaging,gateway,memory --status active
```

## Step 3: Send Your First Message

### 3.1: Claude Code → OpenClaw

```bash
# Request a code review from OpenClaw
python3 ~/.claude/federation/cli.py publish \
  --source claude_code \
  --agent claude-code \
  --target openclaw \
  --type code_review \
  --priority high \
  --payload '{"file": "src/main.py", "reason": "pre-commit review"}'
```

### 3.2: Check OpenClaw Inbox

```bash
python3 ~/.claude/federation/cli.py subscribe --target openclaw
```

### 3.3: OpenClaw → Claude Code

```bash
# OpenClaw requests browser automation from Claude Code
python3 ~/.claude/federation/cli.py publish \
  --source openclaw \
  --agent william \
  --target claude_code \
  --type deploy \
  --priority medium \
  --payload '{"task": "setup_ci_cd", "repo": "my-project"}'
```

## Step 4: Monitor Health

```bash
# Check all systems
python3 ~/.claude/federation/cli.py health

# Check specific system
python3 ~/.claude/federation/cli.py health --system openclaw
```

## Step 5: Start Background Polling (Optional)

For continuous message receiving, start adapters as background processes:

```bash
# Start OpenClaw polling
nohup python3 ~/.openclaw/federation_adapter.py > ~/.openclaw/federation.log 2>&1 &

# Start Hermes polling
nohup python3 ~/.hermes/federation_adapter.py > ~/.hermes/federation.log 2>&1 &

# Check they're running
ps aux | grep federation
```

## Common Workflows

### Workflow 1: Delegating a Code Review

1. Claude Code finishes writing code
2. Claude Code publishes `code_review` task to OpenClaw
3. OpenClaw routes to William (technical agent)
4. William reviews code, publishes results
5. Claude Code receives results, continues development

```bash
# Step 1: Claude Code publishes
python3 ~/.claude/federation/cli.py publish \
  --source claude_code --target openclaw --type code_review \
  --payload '{"file": "api/users.py", "lines": 150}'

# Step 2: William processes and responds (via OpenClaw bridge file)
# ...

# Step 3: Claude Code checks for response
python3 ~/.claude/federation/cli.py subscribe --target claude_code
```

### Workflow 2: Research Request

1. OpenClaw Lisa needs market research
2. Lisa publishes `research` task to OpenClaw Nyx
3. Nyx conducts research, publishes findings
4. Lisa receives findings, proceeds with content

### Workflow 3: Deployment Pipeline

1. Claude Code completes feature
2. Claude Code publishes `deploy` task to OpenClaw Kael
3. Kael runs deployment scripts
4. Kael publishes deployment result
5. Claude Code receives confirmation

## Skill Discovery

### List All Skills

```bash
python3 ~/.claude/federation/cli.py skill-list
```

### Search Skills

```bash
# Search for code review skills
python3 ~/.claude/federation/cli.py skill-search code_review

# Search for deployment skills
python3 ~/.claude/federation/cli.py skill-search deployment
```

### Filter by Category

```bash
python3 ~/.claude/federation/cli.py skill-list --category code_review
python3 ~/.claude/federation/cli.py skill-list --platform hermes
```

## Troubleshooting

### "Connection test: FAILED"

```bash
# Check Python path
python3 -c "from federation import FederationBus; print('OK')"

# Check database
sqlite3 ~/.claude/session-handoff/handoff.db ".tables"

# Check permissions
ls -la ~/.claude/session-handoff/handoff.db
```

### "No messages received"

```bash
# Check signal files
ls -la ~/.claude/federation/signals/

# Check messages in database
sqlite3 ~/.claude/session-handoff/handoff.db \
  "SELECT id, source_system, target_system, task_type, acked \
   FROM federation_messages ORDER BY timestamp DESC LIMIT 5;"

# Clear stuck messages
sqlite3 ~/.claude/session-handoff/handoff.db \
  "DELETE FROM federation_messages WHERE acked = 0;"
```

### "Health not reporting"

```bash
# Check if adapter is registered
python3 ~/.claude/federation/cli.py health

# Force health report
python3 -c "from federation.health import HealthReporter; \
  HealthReporter().report('claude_code', 'claude-code', 'active', 0.3)"
```

## Next Steps

1. **Read the Protocol**: See `~/.claude/federation/docs/PROTOCOL.md`
2. **Customize Adapters**: Modify `~/.openclaw/federation_adapter.py` for your needs
3. **Add Skills**: Register custom skills with `python3 ~/.claude/federation/cli.py skill-register <file>`
4. **Set Up Alerts**: Configure alert rules in `~/.claude/federation/health/alerts.py`

## Getting Help

```bash
# Show CLI help
python3 ~/.claude/federation/cli.py --help

# Show subcommand help
python3 ~/.claude/federation/cli.py publish --help
python3 ~/.claude/federation/cli.py health --help
```