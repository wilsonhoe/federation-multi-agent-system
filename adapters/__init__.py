"""Federation adapters for OpenClaw, Claude Code, and Hermes."""

from federation.adapters.openclaw import OpenClawAdapter
from federation.adapters.claude_code import ClaudeCodeAdapter
from federation.adapters.hermes import HermesAdapter

__all__ = ["OpenClawAdapter", "ClaudeCodeAdapter", "HermesAdapter"]
