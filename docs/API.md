# Federation API Reference

## Federation Bus

The core federation bus provides message passing between systems.

### FederationBus Class

```python
from federation.bus import FederationBus

# Initialize
bus = FederationBus(
    db_path="~/.claude/session-handoff/handoff.db",
    signals_dir="~/.claude/federation/signals"
)

# Publish a message
message_id = bus.publish(envelope)

# Get messages for a system/agent
messages = bus.get_messages(target_system="openclaw", target_agent="*")

# Acknowledge a message
bus.acknowledge(message_id)
```

### Envelope Format

All messages use the standard federation envelope:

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

## Health Reporting

### HealthReporter Class

```python
from federation.health import HealthReporter

# Initialize
reporter = HealthReporter(db_path="~/.claude/session-handoff/handoff.db")

# Report health
reporter.report(
    system="openclaw",
    agent="kael",
    load=0.7,
    status="active"
)

# Get health
health = reporter.get_health(system="openclaw")
```

## Agent Registration

### AgentDirectory Class

```python
from federation.agents import AgentDirectory, Agent

# Initialize
directory = AgentDirectory(db_path="~/.claude/session-handoff/handoff.db")

# Register an agent
agent = Agent(
    system="openclaw",
    name="kael",
    capabilities=["deployment", "devops", "monitoring"],
    status="active"
)
directory.register(agent)

# Find agent for task type
agent = directory.find(task_type="deploy")
```

## Skill Registry

### SkillRegistry Class

```python
from federation.skills import SkillRegistry

# Initialize
registry = SkillRegistry(db_path="~/.claude/session-handoff/handoff.db")

# Register a skill
skill_id = registry.register({
    "name": "code-review-expert",
    "version": "1.0.0",
    "description": "Expert code review skill",
    "category": "code_review",
    "platforms": ["claude_code"],
    "required_capabilities": ["code_analysis", "testing"],
    "trigger": {
        "type": "pattern",
        "pattern": "code_review.*"
    },
    "actions": [
        {
            "name": "review_code",
            "implementation": "claude_code_skills.code_review.expert_review"
        }
    ],
    "metadata": {
        "author": "system",
        "tags": ["code_review", "expert"],
        "confidence": 0.95
    }
})

# Discover skills
skills = registry.discover(system="claude_code", category="code_review")
```

## Adapters

Each system implements a federation adapter that extends `BaseAdapter`:

### OpenClaw Adapter
```python
from federation.adapters.openclaw import OpenClawAdapter

adapter = OpenClawAdapter(
    db_path="~/.claude/session-handoff/handoff.db",
    signals_dir="~/.claude/federation/signals"
)
adapter.register_all_agents()
adapter.start_polling()
```

### Claude Code Adapter
```python
from federation.adapters.claude_code import ClaudeCodeAdapter

adapter = ClaudeCodeAdapter(
    db_path="~/.claude/session-handoff/handoff.db",
    signals_dir="~/.claude/federation/signals"
)
adapter.register_all_agents()
adapter.start_polling()
```

### Hermes Adapter
```python
from federation.adapters.hermes import HermesAdapter

adapter = HermesAdapter(
    db_path="~/.claude/session-handoff/handoff.db",
    signals_dir="~/.claude/federation/signals"
)
adapter.register_all_agents()
adapter.start_polling()
```

## Health Monitoring

### Health Dashboard

```python
from federation.health.dashboard import HealthDashboard

dashboard = HealthDashboard()
dashboard.display()  # Shows real-time status of all systems
```

## Verification System

### Verification Tracker

```python
from federation.health.verification import VerificationTracker

tracker = VerificationTracker()

# Request verification
tracker.request_verification(
    task_id="task-123",
    criteria=[
        "file_exists:/tmp/output.txt",
        "command_output:success"
    ]
)

# Submit evidence
tracker.submit_evidence(
    task_id="task-123",
    evidence_type="file_exists",
    description="Output file created",
    data={"path": "/tmp/output.txt"}
)

# Check status
result = tracker.verify(task_id="task-123")
```

## Error Handling

All federation methods return appropriate error codes or raise exceptions. Common error patterns:

- Connection failures: Check federation bus connectivity
- Message publishing failures: Check database availability and permissions
- Health reporting failures: Check agent status and database locks
- Verification failures: Check evidence submission and criteria matching

For detailed error codes, see [PROTOCOL.md](PROTOCOL.md) section on Error Codes.