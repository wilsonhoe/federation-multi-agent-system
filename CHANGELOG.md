# Changelog

All notable changes to the Federation Multi-Agent System.

## [1.0.0] - 2026-04-26

### Added

#### Core Infrastructure
- `FederationBus` - SQLite WAL mode message bus with signal file notification
- `BaseAdapter` - Abstract base class for all federation adapters
- `Envelope` - Unified message envelope format (v1.0)
- Retry logic with jitter (20-150ms backoff, 15 retries) for write contention

#### Database Schema
- `federation_messages` table with 1-hour TTL
- `health_metrics` table with 7-day retention
- `skill_index` table for portable skill registry
- `agent_registry` table for cross-system agent directory
- `signal_files` table with 5-minute TTL
- WAL mode enabled on existing handoff.db

#### System Adapters
- `OpenClawAdapter` - Multi-agent coordinator (Lisa, Kael, Nyx, William)
- `ClaudeCodeAdapter` - Developer workflow worker
- `HermesAdapter` - Gateway/memory hub

#### Task Management
- `HandoffProtocol` - State machine for task delegation
- State flow: INITIATED → ROUTING → EXECUTING → VERIFYING → COMPLETE|FAILED
- 5 predefined error codes
- Automatic routing to capable agents

#### Verification System
- `VerificationTracker` - 4-layer verification
  1. Source verification
  2. Evidence capture
  3. Confidence calibration
  4. Output validation
- SLA tracking (warn if not verified within 5 minutes)

#### Skills
- `SkillRegistry` - Unified skill format
- `FederationSkill` - Portable skill data class
- `SkillParser` - Parsers for Claude Code and Hermes formats

#### Health Monitoring
- `HealthReporter` - Per-system health metrics
- `HealthAggregator` - Cross-system health collection
- `AlertManager` - Threshold-based alerting
- Polling interval: 60 seconds

#### CLI
- `cli.py` - Full command-line interface
- Commands: publish, subscribe, acknowledge, health, register-agent, find-agent, skill-*

#### Autothrashing Fix
- `pre-compaction-gate.js` - Task-aware compaction gating
- `post-bash-task-tracker.js` - Active task tracking
- Compaction threshold: 50% → 70%
- `aggressiveCompaction` disabled

#### Documentation
- `PROTOCOL.md` - Full protocol specification
- `README.md` - This file
- `QUICKSTART.md` - Getting started guide

### Tests
- 6 unit tests covering FederationBus, AgentDirectory, HealthReporter
- All tests passing

### Files Created
```
~/.claude/federation/
├── __init__.py
├── base.py
├── bus.py
├── health.py
├── agents.py
├── handoff.py
├── skills.py
├── cli.py
├── adapters/
│   ├── __init__.py
│   ├── openclaw.py
│   ├── claude_code.py
│   └── hermes.py
├── health/
│   └── verification.py
├── docs/
│   └── PROTOCOL.md
├── migrations/
│   └── 001_extend_schema.sql
├── tests/
│   └── test_federation.py
├── README.md
└── task-state.json

~/.openclaw/federation_adapter.py
~/.claude/federation_adapter.py
~/.hermes/federation_adapter.py
~/.claude/scripts/hooks/pre-compaction-gate.js
~/.claude/scripts/hooks/post-bash-task-tracker.js
~/.claude/settings.json (modified)
```

### Configuration Changes
- Added `pre-compaction-gate` hook to PreToolUse
- Added `post-bash-task-tracker` hook to PostToolUse
- Updated `tokenOptimization.compactThreshold`: 0.5 → 0.7
- Updated `tokenOptimization.aggressiveCompaction`: true → false
- Added `tokenOptimization.compactionGate`: true