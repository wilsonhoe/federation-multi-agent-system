# Federation Documentation

This directory contains documentation for the OpenClaw/Hermes/Claude Code Federation system.

## Documentation Files

- [PROTOCOL.md](PROTOCOL.md) - Detailed federation protocol specification
- [QUICKSTART.md](QUICKSTART.md) - Getting started guide
- [API.md](API.md) - API reference (to be created)
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md) - Troubleshooting guide (to be created)

## Statement of Work

The detailed implementation plan for the federation system can be found in:
- [`/plans/federation-multi-agent-system-v2.md`](/plans/federation-multi-agent-system-v2.md) - Comprehensive SOW with phased implementation plan

## Overview

The federation layer enables interoperability between three systems:
- **OpenClaw** — Multi-agent coordination, grounding, Discord/Telegram bots, browser automation
- **Claude Code CLI** — Developer workflows, code review, TDD, hooks, 181+ skills
- **Hermes** — Gateway/multi-channel messaging, memory abstraction, universal model support, session FTS5 search

The federation preserves each system's identity while enabling cross-system task delegation, shared health metrics, unified skill portability, and coordinated agent handoffs.