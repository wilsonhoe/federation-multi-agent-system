#!/usr/bin/env python3
"""
Simple Metacognitive Logging System for OpenClaw Agents
Enables agents to log performance metrics for self-improvement evaluation loops.
"""

import json
import os
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

METRICS_DIR = Path(os.path.expanduser("~/.claude/federation/metrics"))
METRICS_DIR.mkdir(parents=True, exist_ok=True)

class AgentLogger:
    """Logger for agent performance metrics to enable metacognitive self-improvement."""
    
    def __init__(self, agent_name: str, system: str = "openclaw"):
        self.agent_name = agent_name
        self.system = system
        self.metrics_file = METRICS_DIR / f"{system}_{agent_name}_metrics.jsonl"
        self.session_id = str(uuid.uuid4())
        self.session_start = time.time()
        
        # Initialize session log
        self.log_event("session_start", {
            "session_id": self.session_id,
            "timestamp": self.session_start,
            "agent": self.agent_name,
            "system": self.system
        })
    
    def log_event(self, event_type: str, data: Dict[str, Any]):
        """Log a performance event."""
        log_entry = {
            "timestamp": time.time(),
            "datetime": datetime.now().isoformat(),
            "event_type": event_type,
            "agent": self.agent_name,
            "system": self.system,
            "session_id": self.session_id,
            "data": data
        }
        
        with open(self.metrics_file, "a") as f:
            f.write(json.dumps(log_entry) + "\n")
    
    def log_task_start(self, task_id: str, task_description: str, 
                      expected_duration: Optional[float] = None,
                      complexity_estimate: Optional[str] = None):
        """Log the start of a task."""
        self.log_event("task_start", {
            "task_id": task_id,
            "task_description": task_description,
            "expected_duration": expected_duration,
            "complexity_estimate": complexity_estimate
        })
    
    def log_task_end(self, task_id: str, success: bool, 
                     actual_duration: float, 
                     resources_used: Optional[Dict[str, Any]] = None,
                     error_details: Optional[str] = None,
                     quality_score: Optional[float] = None):
        """Log the end of a task with performance metrics."""
        self.log_event("task_end", {
            "task_id": task_id,
            "success": success,
            "actual_duration": actual_duration,
            "resources_used": resources_used or {},
            "error_details": error_details,
            "quality_score": quality_score
        })
    
    def log_self_evaluation(self, evaluation_type: str, 
                          metrics: Dict[str, Any],
                          insights: Optional[str] = None,
                          improvement_actions: Optional[list] = None):
        """Log self-evaluation results for metacognitive improvement."""
        self.log_event("self_evaluation", {
            "evaluation_type": evaluation_type,
            "metrics": metrics,
            "insights": insights,
            "improvement_actions": improvement_actions or []
        })
    
    def get_recent_metrics(self, hours: int = 24) -> list:
        """Get metrics from the last N hours."""
        cutoff_time = time.time() - (hours * 3600)
        metrics = []
        
        if not self.metrics_file.exists():
            return metrics
            
        with open(self.metrics_file, "r") as f:
            for line in f:
                try:
                    entry = json.loads(line.strip())
                    if entry["timestamp"] >= cutoff_time:
                        metrics.append(entry)
                except json.JSONDecodeError:
                    continue
                    
        return metrics
    
    def get_task_success_rate(self, hours: int = 24) -> float:
        """Calculate task success rate over the last N hours."""
        metrics = self.get_recent_metrics(hours)
        task_ends = [m for m in metrics if m.get("event_type") == "task_end"]
        
        if not task_ends:
            return 0.0
            
        successful = sum(1 for m in task_ends if m.get("data", {}).get("success", False))
        return successful / len(task_ends)
    
    def get_average_duration(self, hours: int = 24) -> float:
        """Get average task duration over the last N hours."""
        metrics = self.get_recent_metrics(hours)
        task_ends = [m for m in metrics if m.get("event_type") == "task_end"]
        
        if not task_ends:
            return 0.0
            
        durations = [m.get("data", {}).get("actual_duration", 0) 
                    for m in task_ends if m.get("data", {}).get("actual_duration") is not None]
        
        return sum(durations) / len(durations) if durations else 0.0

def main():
    """Command line interface for testing the logger."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Agent Metacognitive Logger")
    parser.add_argument("--agent", required=True, help="Agent name")
    parser.add_argument("--system", default="openclaw", help="System name")
    parser.add_argument("--action", choices=["start", "end", "eval"], 
                       required=True, help="Action to perform")
    parser.add_argument("--task-id", help="Task ID")
    parser.add_argument("--description", help="Task description")
    parser.add_argument("--success", action="store_true", help="Task success")
    parser.add_argument("--duration", type=float, help="Task duration")
    
    args = parser.parse_args()
    
    logger = AgentLogger(args.agent, args.system)
    
    if args.action == "start":
        logger.log_task_start(
            args.task_id or "unknown",
            args.description or "No description",
            complexity_estimate="medium"
        )
        print(f"Logged task start for {args.agent}")
    elif args.action == "end":
        logger.log_task_end(
            args.task_id or "unknown",
            args.success or False,
            args.duration or 0.0
        )
        print(f"Logged task end for {args.agent}")
    elif args.action == "eval":
        logger.log_self_evaluation(
            "manual_review",
            {"reviewed_by": "human"},
            insights="Manual evaluation",
            improvement_actions=["Review needed"]
        )
        print(f"Logged self-evaluation for {args.agent}")

if __name__ == "__main__":
    main()
