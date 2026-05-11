"""
Hermes Brain - AI自我驱动核心
Self-Driven AI Brain Core

核心模块:
- task_queue: 自我驱动的任务队列系统
- memory: 三层记忆管理系统
- learning: 自主学习系统 (自我评估、反思、错误恢复)
- planner: 目标分解与规划系统 (高层目标拆解、执行策略优化)
"""

from brain.task_queue import (
    TaskQueue,
    Task,
    TaskEvent,
    TaskStatus,
    TaskPriority,
    TaskEventCallback,
    create_task_queue,
)
from brain.memory import (
    ThreeTierMemoryManager as MemoryManager,
    ShortTermMemory,
    LongTermMemory,
    ExperienceMemory,
    MemoryStats,
)
from brain.learning import (
    AutonomousLearning,
    SelfAssessment,
    Reflection,
    ErrorRecovery,
    SelfAssessmentResult,
    ReflectionEntry,
    ErrorRecord,
    PerformanceLevel,
    LearningPhase,
    ErrorSeverity,
    create_autonomous_learning,
)
from brain.planner import (
    Planner,
    GoalDecomposer,
    StrategicOptimizer,
    Goal,
    GoalStatus,
    GoalPriority,
    GoalMetrics,
    Plan,
    PlanStep,
    PlanStatus,
    StrategyType,
    DecompositionResult,
    StrategyOptimizationResult,
    create_planner,
    create_goal_decomposer,
    create_strategic_optimizer,
)
from brain.tool_optimizer import (
    ToolOptimizer,
    ToolCategory,
    OptimizationGoal,
    ToolUsageRecord,
    ToolMetrics,
    ToolRecommendation,
    OptimizationResult,
    create_tool_optimizer,
)
from brain.monitor import (
    SelfMonitor,
    HealthStatus,
    MetricType,
    AlertLevel,
    Alert,
    HealthCheck,
    MonitorMetrics,
    SystemSnapshot,
    ThresholdManager,
    create_self_monitor,
)

__all__ = [
    # Task Queue
    "TaskQueue",
    "Task",
    "TaskEvent",
    "TaskStatus",
    "TaskPriority",
    "TaskEventCallback",
    "create_task_queue",
    # Memory System
    "MemoryManager",
    "ShortTermMemory",
    "LongTermMemory",
    "ExperienceMemory",
    "MemoryStats",
    # Learning System
    "AutonomousLearning",
    "SelfAssessment",
    "Reflection",
    "ErrorRecovery",
    "SelfAssessmentResult",
    "ReflectionEntry",
    "ErrorRecord",
    "PerformanceLevel",
    "LearningPhase",
    "ErrorSeverity",
    "create_autonomous_learning",
    # Planner System
    "Planner",
    "GoalDecomposer",
    "StrategicOptimizer",
    "Goal",
    "GoalStatus",
    "GoalPriority",
    "GoalMetrics",
    "Plan",
    "PlanStep",
    "PlanStatus",
    "StrategyType",
    "DecompositionResult",
    "StrategyOptimizationResult",
    "create_planner",
    "create_goal_decomposer",
    "create_strategic_optimizer",
    # Tool Optimizer
    "ToolOptimizer",
    "ToolCategory",
    "OptimizationGoal",
    "ToolUsageRecord",
    "ToolMetrics",
    "ToolRecommendation",
    "OptimizationResult",
    "create_tool_optimizer",
    # Self Monitor
    "SelfMonitor",
    "HealthStatus",
    "MetricType",
    "AlertLevel",
    "Alert",
    "HealthCheck",
    "MonitorMetrics",
    "SystemSnapshot",
    "ThresholdManager",
    "create_self_monitor",
]

__version__ = "0.2.0"
