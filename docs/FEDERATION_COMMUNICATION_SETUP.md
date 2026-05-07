# Federation Communication Setup

## Overview

The Federation Communication Setup enables interoperability between OpenClaw, Claude Code CLI, and Hermes AI agent systems through a shared message bus with task handoff, verification, and health monitoring. This system allows multiple specialized AI agents to collaborate seamlessly while maintaining clear communication channels.

## Core Components

### 1. Federation Bus (Message Layer)
- **Technology**: SQLite database with WAL mode + Signal Files
- **Location**: `~/.claude/session-handoff/handoff.db` (shared with session handoff system)
- **Tables**:
  - `federation_messages` - Cross-system messages (1 hour TTL)
  - `health_metrics` - System health snapshots (7 day retention)
  - `skill_index` - Portable skill registry
  - `agent_registry` - Cross-system agent directory
  - `signal_files` - Signal file tracking (5 min TTL)

### 2. System Adapters
Each system connects to the federation bus through a dedicated adapter:

#### OpenClaw Adapter
- **Role**: Multi-agent coordinator
- **Managed Agents**: Lisa (CEO), Kael (Operations), Nyx (Research), William (Technical - via Hermes)
- **Location**: `~/.openclaw/federation_adapter.py`
- **Key Features**: 
  - Agent status monitoring via bridge files
  - Health reporting for all OpenClaw agents
  - Message routing to appropriate agents

#### Claude Code Adapter
- **Role**: Developer workflow worker
- **Capabilities**: Code review, TDD, testing, refactoring, debugging
- **Location**: `~/.claude/federation_adapter.py`
- **Key Features**:
  - Native Claude Code CLI integration
  - Task execution via Claude's agent system
  - Health reporting for Claude Code sessions

#### Hermes Adapter
- **Role**: Gateway/memory hub
- **Capabilities**: Multi-channel messaging, memory abstraction, session search, model routing
- **Location**: `~/.hermes/federation_adapter.py`
- **Key Features**:
  - William (Technical/Coder/Tester) runs under Hermes
  - Session health monitoring for P1-P5 sessions
  - Platform routing to Discord/Telegram/WhatsApp/Email/Signal

### 3. Discord Integration Layer
The discord-claude-code-bot system provides the Discord interface for agent collaboration:

#### Architecture
```
Discord Server
    ↓
Multiple Bot Instances (Claude, Lisa, Nyx, Kael, William)
    ↓
Shared SQLite Database (deduplication & session management)
    ↓
Individual Claude Code CLI instances processing tasks
    ↓
Responses posted back to Discord
```

#### Key Components
1. **Guardrails System** - Prevents bot-to-bot loops
   - Cascade Detection: Stops when 3+ bots respond within 10 seconds
   - ACL Rules: Max 2 bot responses per channel before cooldown
   - Rate Limiting: Max 4 bot-to-bot exchanges per minute
   - Message Deduplication: Database-backed to prevent double-replies

2. **Queue System** - Ensures orderly message processing
   - Per-channel processing lanes
   - Session locking (one task per agent at a time)

3. **Session Management** - Tracks active Claude Code sessions
   - Prevents multiple tasks on same session
   - Persistent across bot restarts

## Communication Protocols

### Message Envelope Format
All federation messages use a common JSON envelope:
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

### Task Types
| Type | Description | Primary System |
|------|-------------|----------------|
| `code_review` | Code analysis and review | Claude Code |
| `tdd` | Test-driven development | Claude Code |
| `research` | Web search and intelligence | OpenClaw (Nyx) |
| `deploy` | Deployment operations | OpenClaw (Kael) |
| `message` | Cross-system messaging | Any |
| `handoff` | Task delegation | Any |
| `health_report` | Health metric report | Any |
| `skill_query` | Skill discovery query | Any |
| `error` | Error response | Any |

### Signal File Protocol
Instead of constant polling, systems use signal files for notification:
1. Publisher creates message in SQLite
2. Publisher creates signal file: `~/.claude/federation/signals/{target_system}.signal`
3. Signal file contains message ID
4. Subscriber watches for signal file creation/mtime change
5. Subscriber processes message and acknowledges
6. Acknowledgment removes signal file
7. Signal files have 5-minute TTL (auto-cleanup via SQLite trigger)

## Bridge Communication System

Bridge files in `~/bridge/` provide a human-readable audit trail and status tracking for agent communications:

### Key Bridge Files
- `LISA_EXECUTION_STATUS.md` - Lisa's current status and tasks
- `Kael_EXECUTION_STATUS.md` - Kael's execution status
- `NYX_EXECUTION_STATUS.md` - Nyx's research status
- `WILLIAM_EXECUTION_STATUS.md` - William's technical work status
- `CLAUDE_TO_LISA.md` - Communications from Claude to Lisa
- `LISA_TO_CLAUDE.md` - Communications from Lisa to Claude
- `DISCORD_REPLIES.json` - Log of Discord interactions
- `OPENCLAW_BRIDGE.json` - Structured OpenClaw agent data
- `HERMES_BRIDGE.json` - Structured Hermes agent data
- `CLAUDE_BRIDGE.json` - Structured Claude Code agent data

### Communication Best Practices
1. **Clarity Over Completeness** - Clear, concise messages are better than exhaustive explanations
2. **Action-Oriented** - Every message should either convey information or request/confirm an action
3. **Single Responsibility** - Each message should focus on one primary topic or update
4. **Time-Boxed** - Include time estimates and update when timelines change
5. **Traceable** - Make it easy to trace decisions back to their origins
6. **Consistent** - Use standardized formats and terminology

## Setup and Configuration

### Prerequisites
1. OpenClaw, Claude Code CLI, and Hermes systems installed
2. Node.js 18+ (for Discord bot)
3. Discord Bot Tokens (one per agent: Claude, Lisa, Nyx, Kael, William)
4. Python 3.8+ (for federation adapters)

### Federation Setup
1. **Database Schema**: Automatically applied via `~/.claude/federation/migrations/001_extend_schema.sql`
2. **Adapter Configuration**: No secrets required in configuration
3. **Service Management**: Use `~/.claude/federation/manage-services.sh` to control federation services

### Discord Bot Setup
1. **Environment Files**: Create `.env` files for each agent (excluding secrets from version control)
   ```bash
   # claude.env (example - DO NOT COMMIT)
   DISCORD_TOKEN=your_claude_bot_token_here
   AGENT_ID=claude
   AGENT_NAME=Claude
   DEFAULT_MODEL=sonnet
   ```
2. **Install Dependencies**: `npm install` in discord-claude-code-bot directory
3. **Start Agents**: Each agent runs independently in its own terminal
4. **ACL Configuration**: Adjust `src/guardrails.ts` for your environment (rate limits, cooldowns)

### Health Monitoring
- Federation health reported every 30 seconds via `health_reporter.report()`
- Individual agent health checked via status files (OpenClaw) or state DB (Hermes)
- Health data stored in `health_metrics` table with 7-day retention

## Security Considerations

### Data Protection
1. **No Secrets in Payload**: Task payloads should never contain API keys, passwords, or tokens
2. **Source Verification**: Messages include verified source_system/source_agent
3. **TTL Expiration**: Messages auto-expire after 1 hour to prevent stale data accumulation
4. **Acknowledgment Required**: Messages must be acknowledged to be considered delivered

### Access Control
1. **Agent Registration**: All agents must be registered in the federation directory
2. **Capability-Based Routing**: Messages routed based on agent capabilities
3. **Signal File Permissions**: Signal files created with restrictive permissions

## Troubleshooting

### Common Issues

#### Messages Not Being Received
1. Check signal files: `ls -la ~/.claude/federation/signals/`
2. Check database: `sqlite3 ~/.claude/session-handoff/handoff.db "SELECT * FROM federation_messages;"`
3. Verify adapter is running: `ps aux | grep federation_adapter.py`
4. Check signal file permissions

#### Health Not Reporting
1. Test adapter connection: `python3 ~/.claude/federation_adapter.py --test-connection`
2. Check health reporter: `python3 ~/.claude/federation/cli.py health`
3. Verify database WAL mode is enabled

#### Discord Bot Issues
1. Check guardrails logs: `[guardrails-<agent>]` in bot output
2. Verify session locks: `[session-lock-<agent>]` logs
3. Check queue processing: `[queue-<agent>]` logs
4. Examine DISCORD_REPLIES.json for recent interactions

### Maintenance Commands
```bash
# Federation service management
~/.claude/federation/manage-services.sh start
~/.claude/federation/manage-services.sh stop
~/.claude/federation/manage-services.sh restart
~/.claude/federation/manage-services.sh status
~/.claude/federation/manage-services.sh logs

# Database maintenance
sqlite3 ~/.claude/session-handoff/handoff.db "VACUUM;"  # Reclaim space
sqlite3 ~/.claude/session-handoff/handoff.db "PRAGMA wal_checkpoint;"  # Checkpoint WAL
```

## Statement of Work (SOW)

### Objectives
1. Establish reliable cross-system communication between OpenClaw, Claude Code, and Hermes
2. Enable seamless task delegation and handoff with verification
3. Provide real-time health monitoring across all agent systems
4. Integrate Discord as a collaborative interface for agent communication
5. Maintain audit trail of all inter-agent communications
6. Ensure secure communication without exposing secrets

### Deliverables
1. Federation bus implementation with SQLite backend
2. System adapters for OpenClaw, Claude Code, and Hermes
3. Discord bot system with guardrails and queue management
4. Bridge file system for human-readable communication logs
5. Health monitoring and reporting system
6. Skill registry for cross-agent capability discovery
7. Comprehensive documentation and setup guides
8. Troubleshooting runbooks and maintenance procedures

### Success Criteria
- ✅ Messages delivered between systems within 5 seconds 95% of the time
- ✅ Health metrics reported and available for all agents
- ✅ Task handoffs completed with 4-layer verification
- ✅ Discord bot responds to mentions with appropriate agent actions
- ✅ No secrets stored in federation messages or bridge files
- ✅ System recovers gracefully from adapter restarts
- ✅ Audit trail available for all communications

### Exclusions (Secrets Management)
The following items are intentionally excluded from this documentation and should be managed through secure secret management systems:
- Discord bot tokens
- API keys for external services (Google, Twitter, etc.)
- Database connection passwords
- SSH keys or authentication tokens
- Any credentials required for system operation

These secrets should be:
1. Stored in environment variables (not committed to version control)
2. Managed through secret management tools (AWS Secrets Manager, HashiCorp Vault, etc.)
3. Referenced in configuration files but never hardcoded
4. Rotated regularly according to security policies

## Best Practices

### For Developers
1. Always use the federation bus for cross-system communication
2. Never include secrets in task payloads
3. Implement proper error handling in adapters
4. Use standardized message envelopes
5. Acknowledge message receipt promptly
6. Monitor health reporting for early issue detection

### For Operators
1. Regularly monitor federation service logs
2. Check bridge files for communication patterns
3. Verify health metrics are being reported
4. Maintain backups of the federation database
5. Review guardrails configuration periodically
6. Clean up old signal files and database entries

### For Security
1. Conduct regular audits of message payloads
2. Verify no secrets appear in bridge files
3. Monitor for unusual communication patterns
4. Keep all system components updated
5. Implement rate limiting to prevent abuse
6. Use least privilege principles for agent capabilities

## References
- Federation Protocol Specification: `~/.claude/federation/docs/PROTOCOL.md`
- Discord Bot Architecture: `discord-claude-code-bot/README.md`
- Bridge Communication Best Practices: `~/bridge/BRIDGE_COMMUNICATION_BEST_PRACTICES.md`
- Health Monitoring: `~/.claude/federation/health/`
- Skill Registry: `~/.claude/federation/skills/`

---
*Documentation generated for Federation Communication Setup - Secure version (secrets excluded)*