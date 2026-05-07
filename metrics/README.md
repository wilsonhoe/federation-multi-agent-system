# OpenClaw Agent Metacognitive Logging System

This system enables agents to implement metacognitive self-improvement loops by logging performance metrics.

## Overview

The metacognitive logging system provides the foundation for agents to:
1. Track task performance (success/failure, duration, resource usage)
2. Perform self-evaluation based on collected metrics
3. Implement improvement actions based on evaluation insights
4. Enable continuous learning through iterative refinement

## Usage

### Basic Logging
```python
from metrics.logger import AgentLogger

# Initialize logger for your agent
logger = AgentLogger("lisa", "openclaw")

# Log task start
logger.log_task_start(
    task_id="create_payhip_account",
    task_description="Create Payhip account for revenue push",
    expected_duration=240.0,  # 4 minutes
    complexity_estimate="low"
)

# ... perform task ...

# Log task end
logger.log_task_end(
    task_id="create_payhip_account",
    success=True,
    actual_duration=210.5,  # 3.5 minutes
    quality_score=0.9
)

# Log self-evaluation
logger.log_self_evaluation(
    evaluation_type="task_review",
    metrics={
        "success_rate": 1.0,
        "avg_duration": 210.5,
        "quality_avg": 0.9
    },
    insights="Task completed successfully and faster than expected",
    improvement_actions=[
        "Reduce time estimate for similar tasks",
        "Document account creation process for reuse"
    ]
)
```

## Metrics Storage

Each agent's metrics are stored in:
- `~/.claude/federation/metrics/{system}_{agent}_metrics.jsonl`

## Analysis Functions

The logger provides built-in analysis:
- `get_recent_metrics(hours)`: Get metrics from last N hours
- `get_task_success_rate(hours)`: Calculate success rate
- `get_average_duration(hours)`: Get average task duration

## Integration with Federation

Metrics can be shared via the federation system for:
- Cross-agent learning
- Collective intelligence building
- Performance benchmarking
- Skill extraction as "stepping stones"

## Next Steps for Enhancement

1. **Automated Self-Improvement Loops**: Agents automatically trigger self-evaluation based on performance thresholds
2. **Pattern Recognition**: Identify high-load times, failure patterns, optimal operation windows
3. **Predictive Optimization**: Suggest pre-emptive optimizations based on historical data
4. **Knowledge Sharing**: Extract successful patterns as reusable skills/stepping stones
5. **Execution Topology Selection**: Dynamically choose optimal execution strategies based on task analysis
