"""
Hermes Brain - 目标分解与规划系统
Goal Decomposition and Planning System

核心功能:
- 目标分解 (Goal Decomposition): 将高层目标拆解为可执行的子目标
- 执行策略优化 (Strategic Optimization): 选择最优执行路径和策略
- 计划管理 (Plan Management): 创建、跟踪、调整执行计划
- 状态追踪 (State Tracking): 监控目标完成进度和状态变化

设计原则:
- 层次化: 目标 -> 子目标 -> 任务 -> 动作
- 自适应: 根据上下文动态调整计划
- 可追溯: 记录决策过程和执行结果
- 最优化: 追求执行效率和成功率的最大化
"""

from __future__ import annotations

import json
import time
import uuid
import heapq
from abc import ABC, abstractmethod
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
import threading
import re


# ============================================================================
# Enums and Data Classes
# ============================================================================

class GoalStatus(Enum):
    """目标状态枚举"""
    PENDING = auto()      # 待处理
    DECOMPOSING = auto()  # 分解中
    PLANNING = auto()     # 规划中
    READY = auto()        # 就绪
    IN_PROGRESS = auto()  # 执行中
    COMPLETED = auto()    # 已完成
    BLOCKED = auto()      # 被阻塞
    FAILED = auto()       # 失败
    CANCELLED = auto()    # 已取消


class GoalPriority(Enum):
    """目标优先级 (数字越小优先级越高)"""
    CRITICAL = 0   # 关键目标
    HIGH = 1       # 高优先级
    NORMAL = 2     # 普通优先级
    LOW = 3        # 低优先级
    BACKGROUND = 4 # 后台目标


class PlanStatus(Enum):
    """计划状态"""
    DRAFT = auto()         # 草稿
    VALIDATED = auto()     # 已验证
    EXECUTING = auto()     # 执行中
    PAUSED = auto()        # 暂停
    COMPLETED = auto()      # 已完成
    FAILED = auto()         # 失败
    OBSOLETE = auto()       # 已过时


class StrategyType(Enum):
    """策略类型"""
    SEQUENTIAL = auto()    # 顺序执行
    PARALLEL = auto()       # 并行执行
    CONDITIONAL = auto()    # 条件执行
    ITERATIVE = auto()      # 迭代执行
    PIPELINE = auto()       # 流水线执行
    ADAPTIVE = auto()       # 自适应执行


@dataclass
class GoalMetrics:
    """目标执行指标"""
    estimated_duration: float = 0.0  # 预估时长(秒)
    actual_duration: float = 0.0     # 实际时长(秒)
    progress: float = 0.0            # 进度 0.0-1.0
    success_probability: float = 0.0  # 成功概率 0.0-1.0
    resource_cost: float = 0.0        # 资源消耗
    complexity: float = 0.0           # 复杂度评分


@dataclass
class Goal:
    """目标数据类"""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:12])
    name: str = ""
    description: str = ""
    priority: GoalPriority = GoalPriority.NORMAL
    status: GoalStatus = GoalStatus.PENDING
    
    # 层次结构
    parent_id: Optional[str] = None  # 父目标ID
    sub_goals: List[str] = field(default_factory=list)  # 子目标ID列表
    task_ids: List[str] = field(default_factory=list)  # 关联的任务ID列表
    
    # 执行信息
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    deadline: Optional[float] = None  # 截止时间
    
    # 约束条件
    constraints: Dict[str, Any] = field(default_factory=dict)  # 约束条件
    prerequisites: List[str] = field(default_factory=list)  # 前置条件
    
    # 指标
    metrics: GoalMetrics = field(default_factory=GoalMetrics)
    success_criteria: str = ""  # 成功标准描述
    tags: Set[str] = field(default_factory=set)
    
    # 元数据
    metadata: Dict[str, Any] = field(default_factory=dict)
    context: Dict[str, Any] = field(default_factory=dict)  # 上下文信息
    
    def __lt__(self, other: 'Goal') -> bool:
        """用于堆排序比较"""
        return self.priority.value < other.priority.value
    
    @property
    def is_leaf(self) -> bool:
        """是否为叶子目标(无可继续分解的子目标)"""
        return len(self.sub_goals) == 0
    
    @property
    def is_atomic(self) -> bool:
        """是否为原子目标(不可再分)"""
        return self.is_leaf and len(self.task_ids) == 0
    
    @property
    def depth(self) -> int:
        """目标层次深度(计算属性,需外部维护)"""
        return self.metadata.get("depth", 0)


@dataclass
class PlanStep:
    """计划步骤"""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    goal_id: str = ""  # 关联的目标ID
    name: str = ""
    description: str = ""
    order: int = 0  # 执行顺序
    strategy: StrategyType = StrategyType.SEQUENTIAL
    
    # 依赖关系
    depends_on: List[str] = field(default_factory=list)  # 依赖的步骤ID
    provides_to: List[str] = field(default_factory=list)  # 为哪些步骤提供输入
    
    # 条件
    condition: Optional[str] = None  # 执行条件描述
    retry_policy: Dict[str, Any] = field(default_factory=dict)  # 重试策略
    
    # 预估
    estimated_duration: float = 0.0
    estimated_cost: float = 0.0
    success_probability: float = 0.5
    
    # 实际执行
    actual_duration: float = 0.0
    status: str = "pending"  # pending, running, completed, failed, skipped
    result: Any = None
    
    def __lt__(self, other: 'PlanStep') -> bool:
        return self.order < other.order


@dataclass
class Plan:
    """执行计划"""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:12])
    name: str = ""
    description: str = ""
    goal_id: str = ""  # 关联的目标ID
    
    status: PlanStatus = PlanStatus.DRAFT
    strategy: StrategyType = StrategyType.SEQUENTIAL
    
    steps: List[PlanStep] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    
    # 评估指标
    total_estimated_duration: float = 0.0
    total_estimated_cost: float = 0.0
    overall_success_probability: float = 0.0
    
    # 执行追踪
    current_step_index: int = 0
    completed_steps: List[str] = field(default_factory=list)
    failed_steps: List[str] = field(default_factory=list)
    
    # 回滚计划
    rollback_plan: Optional['Plan'] = None
    
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def get_step(self, step_id: str) -> Optional[PlanStep]:
        """获取步骤"""
        for step in self.steps:
            if step.id == step_id:
                return step
        return None
    
    def get_ready_steps(self) -> List[PlanStep]:
        """获取就绪步骤(依赖已满足)"""
        completed_ids = set(self.completed_steps)
        ready = []
        for step in self.steps:
            if step.status != "pending":
                continue
            deps_satisfied = all(dep in completed_ids for dep in step.depends_on)
            if deps_satisfied:
                ready.append(step)
        return sorted(ready)
    
    def recalculate_metrics(self):
        """重新计算计划指标"""
        self.total_estimated_duration = sum(s.estimated_duration for s in self.steps)
        self.total_estimated_cost = sum(s.estimated_cost for s in self.steps)
        
        # 整体成功概率(贝叶斯估计)
        if self.steps:
            probs = [s.success_probability for s in self.steps if s.success_probability > 0]
            if probs:
                self.overall_success_probability = sum(probs) / len(probs)
        
        self.updated_at = time.time()


@dataclass
class StrategyOptimizationResult:
    """策略优化结果"""
    recommended_strategy: StrategyType
    expected_duration: float
    expected_cost: float
    expected_success_rate: float
    alternative_strategies: List[Tuple[StrategyType, float]]  # (策略, 评分)
    reasoning: List[str]
    warnings: List[str]


@dataclass
class DecompositionResult:
    """分解结果"""
    root_goal_id: str
    sub_goals: List[Goal]
    task_count: int
    depth: int
    complexity_score: float
    estimated_duration: float
    confidence: float  # 分解置信度
    alternative_plans: List[Plan]  # 备选计划
    warnings: List[str]


# ============================================================================
# Goal Decomposer (目标分解器)
# ============================================================================

class GoalDecomposer:
    """
    目标分解器 - 将高层目标拆解为可执行的子目标
    
    分解策略:
    - 层次分解: 按复杂度/范围分层次
    - 时间分解: 按时间段拆分
    - 功能分解: 按功能模块拆分
    - 条件分解: 按条件分支拆分
    """
    
    def __init__(self, memory_manager=None):
        self._memory = memory_manager
        self._decomposition_rules: Dict[str, Callable] = {}
        self._lock = threading.RLock()
        
        # 注册默认分解规则
        self._register_default_rules()
    
    def _register_default_rules(self):
        """注册默认分解规则"""
        
        def decompose_by_time(goal: Goal, context: Dict) -> List[Goal]:
            """按时间分解"""
            duration = context.get("duration", 3600)  # 默认1小时
            time_slices = context.get("time_slices", 4)
            slice_duration = duration / time_slices
            
            sub_goals = []
            for i in range(time_slices):
                sub_goal = Goal(
                    name=f"{goal.name} (阶段{i+1})",
                    description=f"完成目标第{i+1}阶段, 时长约{slice_duration/60:.0f}分钟",
                    priority=goal.priority,
                    parent_id=goal.id,
                    metadata={"depth": goal.depth + 1, "phase": i + 1},
                    context={"slice_index": i, "total_slices": time_slices},
                )
                sub_goal.metrics.estimated_duration = slice_duration
                sub_goals.append(sub_goal)
            
            return sub_goals
        
        def decompose_by_scope(goal: Goal, context: Dict) -> List[Goal]:
            """按范围分解"""
            scopes = context.get("scopes", [])
            if not scopes:
                return []
            
            sub_goals = []
            for i, scope in enumerate(scopes):
                sub_goal = Goal(
                    name=f"{goal.name} - {scope.get('name', f'模块{i+1}')}",
                    description=scope.get("description", ""),
                    priority=goal.priority,
                    parent_id=goal.id,
                    metadata={"depth": goal.depth + 1, "scope": scope},
                    context=scope,
                )
                sub_goals.append(sub_goal)
            
            return sub_goals
        
        def decompose_by_approach(goal: Goal, context: Dict) -> List[Goal]:
            """按方法/路径分解"""
            approaches = context.get("approaches", [])
            if not approaches:
                return []
            
            sub_goals = []
            for i, approach in enumerate(approaches):
                sub_goal = Goal(
                    name=f"{goal.name} - {approach.get('name', f'方案{i+1}')}",
                    description=approach.get("description", ""),
                    priority=goal.priority,
                    parent_id=goal.id,
                    metadata={"depth": goal.depth + 1, "approach": approach},
                    context=approach,
                )
                sub_goals.append(sub_goal)
            
            return sub_goals
        
        def decompose_by_milestone(goal: Goal, context: Dict) -> List[Goal]:
            """按里程碑分解"""
            milestones = context.get("milestones", [])
            if not milestones:
                return []
            
            sub_goals = []
            for i, milestone in enumerate(milestones):
                sub_goal = Goal(
                    name=f"{goal.name} - {milestone.get('name', f'里程碑{i+1}')}",
                    description=milestone.get("description", ""),
                    priority=goal.priority,
                    parent_id=goal.id,
                    deadline=milestone.get("deadline"),
                    metadata={"depth": goal.depth + 1, "milestone": milestone},
                    context=milestone,
                )
                sub_goals.append(sub_goal)
            
            return sub_goals
        
        self._decomposition_rules["by_time"] = decompose_by_time
        self._decomposition_rules["by_scope"] = decompose_by_scope
        self._decomposition_rules["by_approach"] = decompose_by_approach
        self._decomposition_rules["by_milestone"] = decompose_by_milestone
    
    def register_rule(self, rule_name: str, rule_fn: Callable):
        """注册自定义分解规则"""
        self._decomposition_rules[rule_name] = rule_fn
    
    def decompose(
        self,
        goal: Goal,
        max_depth: int = 5,
        min_task_size: float = 300.0,  # 最小任务粒度(秒)
        context: Dict[str, Any] = None,
    ) -> DecompositionResult:
        """
        分解目标
        
        Args:
            goal: 待分解的目标
            max_depth: 最大分解深度
            min_task_size: 最小任务粒度(秒)
            context: 分解上下文
            
        Returns:
            DecompositionResult: 分解结果
        """
        with self._lock:
            context = context or {}
            all_sub_goals = []
            current_goals = [goal]
            current_depth = 0
            warnings = []
            
            # 广度优先分解
            while current_goals and current_depth < max_depth:
                next_goals = []
                
                for g in current_goals:
                    # 判断是否需要继续分解
                    if self._should_decompose(g, min_task_size):
                        sub_goals = self._decompose_single(g, context)
                        if not sub_goals:
                            warnings.append(f"目标 '{g.name}' 无法继续分解")
                            continue
                        
                        for sub in sub_goals:
                            sub.metadata["depth"] = current_depth + 1
                            all_sub_goals.append(sub)
                            next_goals.append(sub)
                            g.sub_goals.append(sub.id)
                    else:
                        # 标记为叶子目标
                        g.metadata["is_leaf"] = True
                
                current_goals = next_goals
                current_depth += 1
            
            # 计算复杂度
            complexity = self._calculate_complexity(goal, all_sub_goals)
            
            # 预估时长
            total_duration = sum(
                g.metrics.estimated_duration for g in all_sub_goals
            ) if all_sub_goals else goal.metrics.estimated_duration
            
            # 生成备选计划
            alternative_plans = self._generate_alternative_plans(goal, all_sub_goals)
            
            return DecompositionResult(
                root_goal_id=goal.id,
                sub_goals=all_sub_goals,
                task_count=len(all_sub_goals),
                depth=current_depth,
                complexity_score=complexity,
                estimated_duration=total_duration,
                confidence=self._calculate_confidence(goal, all_sub_goals),
                alternative_plans=alternative_plans,
                warnings=warnings,
            )
    
    def _should_decompose(self, goal: Goal, min_task_size: float) -> bool:
        """判断目标是否需要继续分解"""
        # 叶子标记
        if goal.metadata.get("is_atomic") or goal.metadata.get("is_leaf"):
            return False
        
        # 按时长判断
        estimated = goal.metrics.estimated_duration
        if estimated > 0 and estimated <= min_task_size:
            return False
        
        # 无分解规则
        if not self._decomposition_rules:
            return False
        
        return True
    
    def _decompose_single(self, goal: Goal, context: Dict) -> List[Goal]:
        """分解单个目标"""
        # 优先使用上下文指定的策略
        strategy = context.get("decomposition_strategy", "auto")
        
        if strategy == "auto":
            # 自动选择分解策略
            strategy = self._select_decomposition_strategy(goal, context)
        
        rule = self._decomposition_rules.get(strategy)
        if not rule:
            # 默认按范围分解
            if not goal.context.get("scopes"):
                goal.context["scopes"] = [
                    {"name": "主流程", "description": goal.description}
                ]
            rule = self._decomposition_rules.get("by_scope")
        
        if rule:
            return rule(goal, context)
        
        return []
    
    def _select_decomposition_strategy(self, goal: Goal, context: Dict) -> str:
        """选择分解策略"""
        # 基于目标特征选择
        if goal.deadline and goal.metrics.estimated_duration > 0:
            return "by_milestone"
        
        if goal.context.get("scopes"):
            return "by_scope"
        
        if goal.context.get("approaches"):
            return "by_approach"
        
        if goal.context.get("duration", 0) > 0:
            return "by_time"
        
        return "by_scope"  # 默认
    
    def _calculate_complexity(self, root: Goal, sub_goals: List[Goal]) -> float:
        """计算复杂度评分"""
        if not sub_goals:
            return 0.0
        
        # 基于子目标数量
        num_factor = min(1.0, len(sub_goals) / 10.0)
        
        # 基于层次深度
        max_depth = max((g.metadata.get("depth", 1) for g in sub_goals), default=1)
        depth_factor = min(1.0, max_depth / 5.0)
        
        # 基于依赖复杂度
        total_dependencies = sum(len(g.prerequisites) for g in sub_goals)
        dep_factor = min(1.0, total_dependencies / (len(sub_goals) * 2))
        
        return (num_factor * 0.4 + depth_factor * 0.3 + dep_factor * 0.3)
    
    def _calculate_confidence(self, goal: Goal, sub_goals: List[Goal]) -> float:
        """计算分解置信度"""
        if not sub_goals:
            return 0.0
        
        # 基于子目标数量合理性
        if len(sub_goals) < 2:
            return 0.3
        if len(sub_goals) > 20:
            return 0.5
        
        # 基于描述完整性
        described_count = sum(1 for g in sub_goals if g.description)
        description_ratio = described_count / len(sub_goals)
        
        return min(0.95, 0.5 + description_ratio * 0.3)
    
    def _generate_alternative_plans(self, root: Goal, sub_goals: List[Goal]) -> List[Plan]:
        """生成备选计划"""
        plans = []
        
        # 顺序执行计划
        sequential_plan = self._create_sequential_plan(root, sub_goals)
        plans.append(sequential_plan)
        
        # 如果有并行可能,生成并行计划
        parallel_plan = self._create_parallel_plan(root, sub_goals)
        if parallel_plan:
            plans.append(parallel_plan)
        
        return plans
    
    def _create_sequential_plan(self, root: Goal, sub_goals: List[Goal]) -> Plan:
        """创建顺序执行计划"""
        plan = Plan(
            name=f"{root.name} - 顺序执行",
            description="按顺序依次执行各子目标",
            goal_id=root.id,
            strategy=StrategyType.SEQUENTIAL,
        )
        
        for i, goal in enumerate(sorted(sub_goals, key=lambda g: g.priority.value)):
            step = PlanStep(
                goal_id=goal.id,
                name=goal.name,
                description=goal.description,
                order=i,
                strategy=StrategyType.SEQUENTIAL,
                estimated_duration=goal.metrics.estimated_duration,
                success_probability=goal.metrics.success_probability or 0.5,
            )
            if i > 0:
                step.depends_on = [plan.steps[i-1].id]
            plan.steps.append(step)
        
        plan.recalculate_metrics()
        return plan
    
    def _create_parallel_plan(self, root: Goal, sub_goals: List[Goal]) -> Optional[Plan]:
        """创建并行执行计划"""
        # 检查是否有可以并行的子目标
        # 简化版:按优先级分组,同一优先级的可以并行
        
        plan = Plan(
            name=f"{root.name} - 并行执行",
            description="可并行的子目标同时执行",
            goal_id=root.id,
            strategy=StrategyType.PARALLEL,
        )
        
        # 按优先级分组
        priority_groups: Dict[int, List[Goal]] = defaultdict(list)
        for g in sub_goals:
            priority_groups[g.priority.value].append(g)
        
        order = 0
        for priority in sorted(priority_groups.keys()):
            group = priority_groups[priority]
            for g in group:
                step = PlanStep(
                    goal_id=g.id,
                    name=g.name,
                    description=g.description,
                    order=order,
                    strategy=StrategyType.PARALLEL,
                    estimated_duration=g.metrics.estimated_duration,
                    success_probability=g.metrics.success_probability or 0.5,
                )
                plan.steps.append(step)
            order += 1
        
        plan.recalculate_metrics()
        return plan if plan.steps else None


# ============================================================================
# Strategic Optimizer (策略优化器)
# ============================================================================

class StrategicOptimizer:
    """
    策略优化器 - 优化执行策略和计划
    
    优化维度:
    - 时间效率: 最小化总执行时间
    - 成本效率: 最小化资源消耗
    - 成功率: 最大化成功概率
    - 风险控制: 最小化失败风险
    """
    
    def __init__(self, memory_manager=None):
        self._memory = memory_manager
        self._strategy_cache: Dict[str, StrategyOptimizationResult] = {}
        self._lock = threading.RLock()
        
        # 策略评估权重
        self._weights = {
            "time": 0.35,
            "cost": 0.25,
            "success_rate": 0.30,
            "risk": 0.10,
        }
    
    def set_weights(self, time_w: float = None, cost_w: float = None,
                    success_w: float = None, risk_w: float = None):
        """设置优化权重"""
        if time_w is not None:
            self._weights["time"] = time_w
        if cost_w is not None:
            self._weights["cost"] = cost_w
        if success_w is not None:
            self._weights["success_rate"] = success_w
        if risk_w is not None:
            self._weights["risk"] = risk_w
    
    def optimize_plan(
        self,
        plan: Plan,
        optimization_goal: str = "balanced",
        constraints: Dict[str, Any] = None,
    ) -> StrategyOptimizationResult:
        """
        优化执行计划
        
        Args:
            plan: 待优化的计划
            optimization_goal: 优化目标 (time, cost, success, balanced)
            constraints: 约束条件
            
        Returns:
            StrategyOptimizationResult: 优化结果
        """
        with self._lock:
            constraints = constraints or {}
            reasoning = []
            warnings = []
            
            # 评估所有策略
            strategies_eval = {}
            
            for strategy in StrategyType:
                eval_result = self._evaluate_strategy(plan, strategy, constraints)
                if eval_result:
                    strategies_eval[strategy] = eval_result
            
            # 根据优化目标排序
            if optimization_goal == "time":
                sorted_strategies = sorted(
                    strategies_eval.items(),
                    key=lambda x: x[1]["expected_duration"]
                )
            elif optimization_goal == "cost":
                sorted_strategies = sorted(
                    strategies_eval.items(),
                    key=lambda x: x[1]["expected_cost"]
                )
            elif optimization_goal == "success":
                sorted_strategies = sorted(
                    strategies_eval.items(),
                    key=lambda x: x[1]["expected_success_rate"],
                    reverse=True
                )
            else:  # balanced
                sorted_strategies = sorted(
                    strategies_eval.items(),
                    key=lambda x: self._calculate_overall_score(x[1]),
                    reverse=True
                )
            
            if not sorted_strategies:
                return StrategyOptimizationResult(
                    recommended_strategy=StrategyType.SEQUENTIAL,
                    expected_duration=plan.total_estimated_duration,
                    expected_cost=plan.total_estimated_cost,
                    expected_success_rate=plan.overall_success_probability,
                    alternative_strategies=[],
                    reasoning=["无法确定最优策略,使用默认顺序执行"],
                    warnings=["策略评估失败"],
                )
            
            best_strategy, best_eval = sorted_strategies[0]
            
            # 构建备选策略列表
            alternatives = [
                (s, self._calculate_overall_score(e))
                for s, e in sorted_strategies[:3]
            ]
            
            reasoning.append(f"选择了 '{best_strategy.name}' 策略")
            reasoning.append(f"预估时长: {best_eval['expected_duration']:.1f}秒")
            reasoning.append(f"预估成本: {best_eval['expected_cost']:.1f}")
            reasoning.append(f"预估成功率: {best_eval['expected_success_rate']:.1%}")
            
            # 检查警告
            if best_eval.get("has_parallel_potential") and best_strategy != StrategyType.PARALLEL:
                warnings.append("存在并行执行的可能性,但未选择并行策略")
            
            return StrategyOptimizationResult(
                recommended_strategy=best_strategy,
                expected_duration=best_eval["expected_duration"],
                expected_cost=best_eval["expected_cost"],
                expected_success_rate=best_eval["expected_success_rate"],
                alternative_strategies=alternatives,
                reasoning=reasoning,
                warnings=warnings,
            )
    
    def _evaluate_strategy(
        self,
        plan: Plan,
        strategy: StrategyType,
        constraints: Dict[str, Any],
    ) -> Optional[Dict[str, float]]:
        """评估单个策略"""
        if not plan.steps:
            return None
        
        # 时间约束
        max_duration = constraints.get("max_duration", float("inf"))
        max_cost = constraints.get("max_cost", float("inf"))
        
        # 顺序执行评估
        sequential_duration = sum(s.estimated_duration for s in plan.steps)
        sequential_cost = sum(s.estimated_cost for s in plan.steps)
        
        # 并行执行评估(关键路径)
        parallel_duration = self._calculate_critical_path(plan)
        parallel_cost = sequential_cost * 1.2  # 并行通常成本更高
        parallel_success = self._calculate_parallel_success_rate(plan)
        
        # 条件执行评估
        conditional_duration = sequential_duration * 0.8  # 假设条件执行减少20%
        conditional_success = plan.overall_success_probability * 1.1
        
        evaluations = {
            StrategyType.SEQUENTIAL: {
                "expected_duration": sequential_duration,
                "expected_cost": sequential_cost,
                "expected_success_rate": plan.overall_success_probability,
                "has_parallel_potential": parallel_duration < sequential_duration * 0.7,
            },
            StrategyType.PARALLEL: {
                "expected_duration": parallel_duration,
                "expected_cost": parallel_cost,
                "expected_success_rate": parallel_success,
            },
            StrategyType.CONDITIONAL: {
                "expected_duration": conditional_duration,
                "expected_cost": sequential_cost,
                "expected_success_rate": conditional_success,
            },
            StrategyType.ITERATIVE: {
                "expected_duration": sequential_duration * 1.5,  # 迭代需要额外时间
                "expected_cost": sequential_cost * 1.3,
                "expected_success_rate": plan.overall_success_probability * 1.2,
            },
            StrategyType.PIPELINE: {
                "expected_duration": parallel_duration * 1.1,
                "expected_cost": parallel_cost * 0.9,
                "expected_success_rate": parallel_success * 0.95,
            },
            StrategyType.ADAPTIVE: {
                "expected_duration": sequential_duration * 1.1,
                "expected_cost": sequential_cost * 1.1,
                "expected_success_rate": plan.overall_success_probability * 1.15,
            },
        }
        
        result = evaluations.get(strategy)
        if result:
            # 应用约束
            if result["expected_duration"] > max_duration:
                result["expected_duration"] = max_duration
            if result["expected_cost"] > max_cost:
                result["expected_cost"] = max_cost
        
        return result
    
    def _calculate_critical_path(self, plan: Plan) -> float:
        """计算关键路径时长"""
        if not plan.steps:
            return 0.0
        
        # 构建依赖图
        duration_map: Dict[str, float] = {}
        
        for step in sorted(plan.steps, key=lambda s: s.order):
            if not step.depends_on:
                duration_map[step.id] = step.estimated_duration
            else:
                max_pred_duration = max(
                    (duration_map.get(dep, 0) for dep in step.depends_on),
                    default=0
                )
                duration_map[step.id] = max_pred_duration + step.estimated_duration
        
        return max(duration_map.values()) if duration_map else 0.0
    
    def _calculate_parallel_success_rate(self, plan: Plan) -> float:
        """计算并行执行的成功率"""
        # 并行执行时,任一步骤失败都可能导致整体失败
        # 使用串联可靠性模型
        if not plan.steps:
            return 0.0
        
        total_prob = 1.0
        for step in plan.steps:
            total_prob *= step.success_probability
        
        return max(0.1, total_prob)
    
    def _calculate_overall_score(self, eval_result: Dict[str, float]) -> float:
        """计算综合评分"""
        # 归一化各维度(简化处理)
        time_score = 1.0 - min(1.0, eval_result["expected_duration"] / 10000)
        cost_score = 1.0 - min(1.0, eval_result["expected_cost"] / 1000)
        success_score = eval_result["expected_success_rate"]
        risk_score = 1.0 - eval_result["expected_success_rate"]  # 失败率
        
        return (
            time_score * self._weights["time"] +
            cost_score * self._weights["cost"] +
            success_score * self._weights["success_rate"] +
            risk_score * self._weights["risk"]
        )
    
    def optimize_step_order(self, plan: Plan) -> Plan:
        """优化步骤顺序"""
        if len(plan.steps) <= 1:
            return plan
        
        # 构建依赖图
        in_degree: Dict[str, int] = {s.id: 0 for s in plan.steps}
        adj_list: Dict[str, List[str]] = {s.id: [] for s in plan.steps}
        
        for step in plan.steps:
            for dep in step.depends_on:
                if dep in in_degree:
                    in_degree[step.id] += 1
                    adj_list[dep].append(step.id)
        
        # 拓扑排序(结合优先级)
        sorted_ids = []
        heap = [(0, s.id, s) for s in plan.steps if in_degree[s.id] == 0]
        heapq.heapify(heap)
        
        while heap:
            _, _, step = heapq.heappop(heap)
            sorted_ids.append(step.id)
            
            for next_id in adj_list[step.id]:
                in_degree[next_id] -= 1
                if in_degree[next_id] == 0:
                    next_step = plan.get_step(next_id)
                    if next_step:
                        heapq.heappush(heap, (next_step.order, next_id, next_step))
        
        # 更新顺序
        if len(sorted_ids) == len(plan.steps):
            for i, sid in enumerate(sorted_ids):
                step = plan.get_step(sid)
                if step:
                    step.order = i
        
        plan.recalculate_metrics()
        return plan


# ============================================================================
# Planner (主规划器)
# ============================================================================

class Planner:
    """
    主规划器 - 协调目标分解和策略优化
    
    功能:
    - 目标管理: 创建、跟踪、更新目标
    - 计划生成: 自动生成执行计划
    - 计划执行: 控制计划执行流程
    - 动态调整: 根据执行反馈调整计划
    """
    
    def __init__(
        self,
        memory_manager=None,
        task_queue=None,
        max_depth: int = 5,
        min_task_size: float = 300.0,
    ):
        self._memory = memory_manager
        self._task_queue = task_queue
        self._max_depth = max_depth
        self._min_task_size = min_task_size
        
        # 目标存储
        self._goals: Dict[str, Goal] = {}
        self._plans: Dict[str, Plan] = {}
        self._goal_heaps: List[Goal] = []  # 优先级堆
        
        # 子系统
        self._decomposer = GoalDecomposer(memory_manager)
        self._optimizer = StrategicOptimizer(memory_manager)
        
        # 事件回调
        self._event_listeners: List[Callable] = []
        
        # 锁
        self._lock = threading.RLock()
        
        # 统计
        self._stats = {
            "total_goals_created": 0,
            "total_plans_created": 0,
            "successful_executions": 0,
            "failed_executions": 0,
        }
    
    # ========== 目标管理 ==========
    
    def create_goal(
        self,
        name: str,
        description: str = "",
        priority: GoalPriority = GoalPriority.NORMAL,
        deadline: float = None,
        success_criteria: str = "",
        context: Dict[str, Any] = None,
        tags: Set[str] = None,
        parent_id: str = None,
    ) -> Goal:
        """
        创建新目标
        
        Args:
            name: 目标名称
            description: 目标描述
            priority: 优先级
            deadline: 截止时间
            success_criteria: 成功标准
            context: 上下文信息
            tags: 标签
            parent_id: 父目标ID
            
        Returns:
            Goal: 创建的目标
        """
        with self._lock:
            goal = Goal(
                name=name,
                description=description,
                priority=priority,
                deadline=deadline,
                success_criteria=success_criteria,
                context=context or {},
                tags=tags or set(),
                parent_id=parent_id,
            )
            
            self._goals[goal.id] = goal
            heapq.heappush(self._goal_heaps, goal)
            
            self._stats["total_goals_created"] += 1
            self._emit_event("goal_created", goal)
            
            return goal
    
    def get_goal(self, goal_id: str) -> Optional[Goal]:
        """获取目标"""
        return self._goals.get(goal_id)
    
    def update_goal(
        self,
        goal_id: str,
        status: GoalStatus = None,
        progress: float = None,
        metrics: GoalMetrics = None,
    ) -> bool:
        """更新目标"""
        with self._lock:
            goal = self._goals.get(goal_id)
            if not goal:
                return False
            
            if status is not None:
                old_status = goal.status
                goal.status = status
                
                if status == GoalStatus.IN_PROGRESS and not goal.started_at:
                    goal.started_at = time.time()
                elif status in (GoalStatus.COMPLETED, GoalStatus.FAILED):
                    goal.completed_at = time.time()
                    if goal.metrics.actual_duration == 0 and goal.started_at:
                        goal.metrics.actual_duration = time.time() - goal.started_at
                
                self._emit_event("goal_status_changed", goal, {
                    "old_status": old_status.name,
                    "new_status": status.name,
                })
            
            if progress is not None:
                goal.metrics.progress = progress
            
            if metrics is not None:
                goal.metrics = metrics
            
            return True
    
    def get_goals_by_status(self, status: GoalStatus) -> List[Goal]:
        """按状态获取目标"""
        return [g for g in self._goals.values() if g.status == status]
    
    def get_goals_by_tag(self, tag: str) -> List[Goal]:
        """按标签获取目标"""
        return [g for g in self._goals.values() if tag in g.tags]
    
    def get_active_goals(self) -> List[Goal]:
        """获取活跃目标"""
        return [
            g for g in self._goals.values()
            if g.status in (GoalStatus.READY, GoalStatus.IN_PROGRESS, GoalStatus.PLANNING)
        ]
    
    # ========== 计划管理 ==========
    
    def create_plan(
        self,
        goal_id: str,
        name: str = None,
        strategy: StrategyType = StrategyType.SEQUENTIAL,
        steps: List[PlanStep] = None,
    ) -> Optional[Plan]:
        """创建执行计划"""
        with self._lock:
            goal = self._goals.get(goal_id)
            if not goal:
                return None
            
            plan = Plan(
                name=name or f"Plan for {goal.name}",
                description=f"执行计划: {goal.description}",
                goal_id=goal_id,
                strategy=strategy,
                steps=steps or [],
            )
            
            if steps:
                plan.recalculate_metrics()
            
            self._plans[plan.id] = plan
            self._stats["total_plans_created"] += 1
            
            self._emit_event("plan_created", plan)
            
            return plan
    
    def get_plan(self, plan_id: str) -> Optional[Plan]:
        """获取计划"""
        return self._plans.get(plan_id)
    
    def update_plan(self, plan_id: str, **kwargs) -> bool:
        """更新计划"""
        with self._lock:
            plan = self._plans.get(plan_id)
            if not plan:
                return False
            
            for key, value in kwargs.items():
                if hasattr(plan, key):
                    setattr(plan, key, value)
            
            plan.updated_at = time.time()
            return True
    
    # ========== 分解与规划 ==========
    
    def decompose_and_plan(
        self,
        goal_id: str,
        optimization_goal: str = "balanced",
        constraints: Dict[str, Any] = None,
    ) -> Tuple[Optional[Plan], DecompositionResult]:
        """
        分解目标并生成计划
        
        Args:
            goal_id: 目标ID
            optimization_goal: 优化目标
            constraints: 约束条件
            
        Returns:
            Tuple[Plan, DecompositionResult]: (最优计划, 分解结果)
        """
        with self._lock:
            goal = self._goals.get(goal_id)
            if not goal:
                return None, None
            
            # 更新状态
            goal.status = GoalStatus.DECOMPOSING
            self._emit_event("decomposition_started", goal)
            
            # 执行分解
            decomposition_result = self._decomposer.decompose(
                goal,
                max_depth=self._max_depth,
                min_task_size=self._min_task_size,
            )
            
            goal.status = GoalStatus.PLANNING
            
            # 添加所有子目标到管理器
            for sub_goal in decomposition_result.sub_goals:
                self._goals[sub_goal.id] = sub_goal
                heapq.heappush(self._goal_heaps, sub_goal)
            
            # 选择并优化计划
            if decomposition_result.alternative_plans:
                best_plan = decomposition_result.alternative_plans[0]
                
                # 优化步骤顺序
                best_plan = self._optimizer.optimize_step_order(best_plan)
                
                # 优化策略
                optimization_result = self._optimizer.optimize_plan(
                    best_plan,
                    optimization_goal=optimization_goal,
                    constraints=constraints,
                )
                
                best_plan.strategy = optimization_result.recommended_strategy
                best_plan.status = PlanStatus.VALIDATED
                
                self._plans[best_plan.id] = best_plan
                
                goal.status = GoalStatus.READY
                self._emit_event("decomposition_completed", goal, {
                    "plan_id": best_plan.id,
                    "optimization": optimization_result.reasoning,
                })
                
                return best_plan, decomposition_result
            
            goal.status = GoalStatus.READY
            return None, decomposition_result
    
    def generate_plan(
        self,
        goal_id: str,
        strategy: StrategyType = StrategyType.SEQUENTIAL,
    ) -> Optional[Plan]:
        """为已有目标生成执行计划"""
        with self._lock:
            goal = self._goals.get(goal_id)
            if not goal:
                return None
            
            # 获取所有叶子子目标
            leaf_goals = self._get_leaf_goals(goal)
            
            if not leaf_goals:
                return None
            
            # 创建计划
            plan = self.create_plan(
                goal_id=goal_id,
                name=f"执行计划: {goal.name}",
                strategy=strategy,
            )
            
            # 添加步骤
            for i, leaf in enumerate(sorted(leaf_goals, key=lambda g: g.priority.value)):
                step = PlanStep(
                    goal_id=leaf.id,
                    name=leaf.name,
                    description=leaf.description,
                    order=i,
                    strategy=strategy,
                    estimated_duration=leaf.metrics.estimated_duration,
                    success_probability=leaf.metrics.success_probability or 0.5,
                )
                if i > 0:
                    step.depends_on = [plan.steps[i-1].id]
                plan.steps.append(step)
            
            plan.recalculate_metrics()
            
            # 优化
            plan = self._optimizer.optimize_step_order(plan)
            
            return plan
    
    def _get_leaf_goals(self, goal: Goal) -> List[Goal]:
        """获取叶子目标"""
        if not goal.sub_goals:
            return [goal]
        
        leaves = []
        for sub_id in goal.sub_goals:
            sub = self._goals.get(sub_id)
            if sub:
                leaves.extend(self._get_leaf_goals(sub))
        return leaves
    
    # ========== 计划执行 ==========
    
    async def execute_plan(
        self,
        plan_id: str,
        task_queue=None,
        step_executor: Callable = None,
    ) -> Dict[str, Any]:
        """
        执行计划
        
        Args:
            plan_id: 计划ID
            task_queue: 任务队列(可选)
            step_executor: 步骤执行器函数
            
        Returns:
            Dict: 执行结果
        """
        with self._lock:
            plan = self._plans.get(plan_id)
            if not plan:
                return {"success": False, "error": "Plan not found"}
        
        task_queue = task_queue or self._task_queue
        plan.status = PlanStatus.EXECUTING
        plan.started_at = time.time()
        
        self._emit_event("plan_execution_started", plan)
        
        results = []
        start_time = time.time()
        
        try:
            while plan.current_step_index < len(plan.steps):
                # 获取就绪步骤
                ready_steps = plan.get_ready_steps()
                
                if not ready_steps:
                    # 检查是否卡住
                    if plan.current_step_index < len(plan.steps):
                        plan.status = PlanStatus.FAILED
                        self._emit_event("plan_execution_failed", plan, {
                            "reason": "No ready steps available",
                        })
                        self._stats["failed_executions"] += 1
                        return {
                            "success": False,
                            "completed_steps": len(plan.completed_steps),
                            "error": "Execution stalled - no ready steps",
                        }
                    break
                
                # 执行就绪步骤(简化:串行执行)
                for step in ready_steps[:1]:  # 一次执行一个
                    step.status = "running"
                    
                    try:
                        if step_executor:
                            result = await step_executor(step)
                        elif task_queue:
                            # 使用任务队列执行
                            task_id = task_queue.add_task(
                                name=step.name,
                                execute_fn=lambda ctx: ctx.get("step_result"),
                                context={"step": step},
                            )
                            result = await task_queue.run(task_id)
                        else:
                            # 空执行
                            result = None
                        
                        step.status = "completed"
                        step.result = result
                        plan.completed_steps.append(step.id)
                        
                        results.append({
                            "step_id": step.id,
                            "success": True,
                            "result": result,
                        })
                        
                    except Exception as e:
                        step.status = "failed"
                        plan.failed_steps.append(step.id)
                        
                        results.append({
                            "step_id": step.id,
                            "success": False,
                            "error": str(e),
                        })
                        
                        # 根据重试策略决定是否继续
                        retry_count = step.retry_policy.get("max_retries", 0)
                        if len([r for r in results if r.get("step_id") == step.id]) < retry_count:
                            step.status = "pending"
                            plan.failed_steps.remove(step.id)
                            continue
                        else:
                            plan.status = PlanStatus.FAILED
                            self._emit_event("plan_execution_failed", plan, {
                                "failed_step": step.id,
                                "error": str(e),
                            })
                            self._stats["failed_executions"] += 1
                            return {
                                "success": False,
                                "completed_steps": len(plan.completed_steps),
                                "failed_steps": len(plan.failed_steps),
                                "results": results,
                            }
                    
                    plan.current_step_index += 1
            
            # 完成
            plan.status = PlanStatus.COMPLETED
            plan.completed_at = time.time()
            
            self._emit_event("plan_execution_completed", plan, {
                "duration": plan.completed_at - plan.started_at,
            })
            self._stats["successful_executions"] += 1
            
            return {
                "success": True,
                "completed_steps": len(plan.completed_steps),
                "failed_steps": len(plan.failed_steps),
                "duration": plan.completed_at - plan.started_at,
                "results": results,
            }
            
        except Exception as e:
            plan.status = PlanStatus.FAILED
            self._emit_event("plan_execution_failed", plan, {"error": str(e)})
            self._stats["failed_executions"] += 1
            
            return {
                "success": False,
                "error": str(e),
                "completed_steps": len(plan.completed_steps),
            }
    
    # ========== 动态调整 ==========
    
    def adjust_plan(
        self,
        plan_id: str,
        adjustments: Dict[str, Any],
    ) -> bool:
        """
        动态调整计划
        
        Args:
            plan_id: 计划ID
            adjustments: 调整内容
                - skip_steps: 要跳过的步骤ID列表
                - reorder_steps: 新的执行顺序
                - add_steps: 额外添加的步骤
                - modify_step: 修改特定步骤
                
        Returns:
            bool: 是否成功
        """
        with self._lock:
            plan = self._plans.get(plan_id)
            if not plan or plan.status == PlanStatus.COMPLETED:
                return False
            
            # 跳过步骤
            skip_steps = adjustments.get("skip_steps", [])
            for step_id in skip_steps:
                step = plan.get_step(step_id)
                if step:
                    step.status = "skipped"
                    plan.completed_steps.append(step_id)
            
            # 重新排序
            new_order = adjustments.get("reorder_steps")
            if new_order:
                step_map = {s.id: s for s in plan.steps}
                plan.steps = [step_map[sid] for sid in new_order if sid in step_map]
                for i, step in enumerate(plan.steps):
                    step.order = i
            
            # 添加步骤
            add_steps = adjustments.get("add_steps", [])
            for step_data in add_steps:
                step = PlanStep(**step_data)
                step.order = len(plan.steps)
                plan.steps.append(step)
            
            plan.recalculate_metrics()
            plan.updated_at = time.time()
            
            self._emit_event("plan_adjusted", plan, adjustments)
            
            return True
    
    def pause_plan(self, plan_id: str) -> bool:
        """暂停计划"""
        with self._lock:
            plan = self._plans.get(plan_id)
            if not plan or plan.status != PlanStatus.EXECUTING:
                return False
            
            plan.status = PlanStatus.PAUSED
            self._emit_event("plan_paused", plan)
            return True
    
    def resume_plan(self, plan_id: str) -> bool:
        """恢复计划"""
        with self._lock:
            plan = self._plans.get(plan_id)
            if not plan or plan.status != PlanStatus.PAUSED:
                return False
            
            plan.status = PlanStatus.EXECUTING
            self._emit_event("plan_resumed", plan)
            return True
    
    # ========== 事件系统 ==========
    
    def subscribe(self, listener: Callable):
        """订阅事件"""
        self._event_listeners.append(listener)
    
    def unsubscribe(self, listener: Callable):
        """取消订阅"""
        if listener in self._event_listeners:
            self._event_listeners.remove(listener)
    
    def _emit_event(self, event_type: str, data: Any, extra: Dict = None):
        """发送事件"""
        event = {
            "type": event_type,
            "timestamp": time.time(),
            "data": data,
            "extra": extra or {},
        }
        for listener in self._event_listeners:
            try:
                listener(event)
            except Exception:
                pass
    
    # ========== 统计与查询 ==========
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            **self._stats,
            "total_goals": len(self._goals),
            "total_plans": len(self._plans),
            "active_goals": len(self.get_active_goals()),
            "active_plans": len([p for p in self._plans.values() 
                               if p.status == PlanStatus.EXECUTING]),
        }
    
    def get_next_goal(self) -> Optional[Goal]:
        """获取下一个待处理目标"""
        while self._goal_heaps:
            goal = heapq.heappop(self._goal_heaps)
            if goal.status in (GoalStatus.PENDING, GoalStatus.READY):
                return goal
        return None
    
    def clear_completed(self) -> int:
        """清理已完成的目标和计划"""
        with self._lock:
            completed_goals = [
                gid for gid, g in self._goals.items()
                if g.status in (GoalStatus.COMPLETED, GoalStatus.FAILED, GoalStatus.CANCELLED)
            ]
            for gid in completed_goals:
                del self._goals[gid]
            
            completed_plans = [
                pid for pid, p in self._plans.items()
                if p.status in (PlanStatus.COMPLETED, PlanStatus.FAILED, PlanStatus.OBSOLETE)
            ]
            for pid in completed_plans:
                del self._plans[pid]
            
            return len(completed_goals) + len(completed_plans)


# ============================================================================
# Factory Functions
# ============================================================================

def create_planner(
    memory_manager=None,
    task_queue=None,
    max_depth: int = 5,
    min_task_size: float = 300.0,
) -> Planner:
    """
    创建规划器实例
    
    Args:
        memory_manager: 记忆管理器
        task_queue: 任务队列
        max_depth: 最大分解深度
        min_task_size: 最小任务粒度(秒)
        
    Returns:
        Planner: 规划器实例
    """
    return Planner(
        memory_manager=memory_manager,
        task_queue=task_queue,
        max_depth=max_depth,
        min_task_size=min_task_size,
    )


def create_goal_decomposer(memory_manager=None) -> GoalDecomposer:
    """创建目标分解器"""
    return GoalDecomposer(memory_manager=memory_manager)


def create_strategic_optimizer(memory_manager=None) -> StrategicOptimizer:
    """创建策略优化器"""
    return StrategicOptimizer(memory_manager=memory_manager)
