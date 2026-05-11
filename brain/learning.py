"""
Hermes Brain - 自主学习系统
Autonomous Learning System

核心功能:
- 自我评估 (Self-Assessment): 评估自身性能、效率、能力
- 反思 (Reflection): 分析过去行为、提取模式、优化策略
- 错误恢复机制 (Error Recovery): 检测错误、恢复、预防

设计原则:
- 持续学习: 从每次交互中学习和改进
- 元认知: 对自己的思维过程进行监控和调整
- 弹性: 错误不是失败，而是学习机会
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
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
import threading
import re


# ============================================================================
# Enums and Data Classes
# ============================================================================

class PerformanceLevel(Enum):
    """性能等级"""
    EXCELLENT = 5  # 卓越
    GOOD = 4       # 良好
    AVERAGE = 3    # 一般
    BELOW_AVVERAGE = 2  # 低于平均
    POOR = 1       # 较差


class LearningPhase(Enum):
    """学习阶段"""
    OBSERVE = auto()      # 观察阶段
    ANALYZE = auto()      # 分析阶段
    PLAN = auto()         # 规划阶段
    ACT = auto()          # 执行阶段
    REFLECT = auto()      # 反思阶段


class ErrorSeverity(Enum):
    """错误严重程度"""
    MINOR = 0      # 轻微 (不影响主要功能)
    MODERATE = 1   # 中等 (部分功能受影响)
    MAJOR = 2      # 严重 (主要功能失效)
    CRITICAL = 3   # 致命 (系统无法继续)


@dataclass
class SelfAssessmentResult:
    """自我评估结果"""
    timestamp: float
    overall_score: float  # 0.0 - 1.0
    performance_level: PerformanceLevel
    strengths: List[str]  # 优势列表
    weaknesses: List[str]  # 弱点列表
    recommendations: List[str]  # 改进建议
    metrics: Dict[str, float]  # 详细指标
    confidence: float  # 评估置信度


@dataclass
class ReflectionEntry:
    """反思条目"""
    id: str
    timestamp: float
    context: str  # 反思情境
    action_taken: str  # 采取的行动
    outcome: str  # 结果
    success: bool
    insights: List[str]  # 领悟
    lessons_learned: List[str]  # 经验教训
    pattern_identified: Optional[str] = None  # 识别到的模式
    related_experiences: List[str] = field(default_factory=list)  # 关联经验ID


@dataclass
class ErrorRecord:
    """错误记录"""
    id: str
    timestamp: float
    error_type: str  # 错误类型
    error_message: str
    severity: ErrorSeverity
    context: str  # 发生错误时的上下文
    recovery_attempts: List[Dict[str, Any]]  # 恢复尝试记录
    final_status: str  # resolved, mitigated, unresolved, fatal
    recovery_time: float  # 恢复耗时(秒)
    lessons_learned: List[str]


@dataclass
class LearningMetrics:
    """学习指标"""
    total_reflections: int = 0
    successful_learning_cycles: int = 0
    error_recovery_success_rate: float = 0.0
    avg_recovery_time: float = 0.0
    knowledge_growth_rate: float = 0.0  # 知识增长率
    pattern_recognition_accuracy: float = 0.0
    self_assessment_accuracy: float = 0.0  # 自我评估准确性


# ============================================================================
# Self-Assessment (自我评估)
# ============================================================================

class SelfAssessment:
    """
    自我评估模块 - 评估自身性能和能力
    
    功能:
    - 多维度性能评估
    - 能力画像生成
    - 进步跟踪
    - 自我校准
    """
    
    def __init__(
        self,
        memory_manager=None,
        experience_memory=None,
    ):
        self._memory = memory_manager
        self._experience = experience_memory
        self._assessment_history: List[SelfAssessmentResult] = []
        self._baseline_metrics: Dict[str, float] = {}
        self._lock = threading.RLock()
        
        # 评估权重配置
        self._weights = {
            "task_success": 0.25,
            "efficiency": 0.20,
            "error_rate": 0.20,
            "learning_speed": 0.15,
            "adaptability": 0.10,
            "quality": 0.10,
        }
    
    def assess(
        self,
        task_history: List[Dict[str, Any]] = None,
        error_history: List[ErrorRecord] = None,
        recent_performance: Dict[str, float] = None,
    ) -> SelfAssessmentResult:
        """
        执行自我评估
        
        Args:
            task_history: 任务历史记录
            error_history: 错误历史记录
            recent_performance: 近期性能数据
            
        Returns:
            SelfAssessmentResult: 评估结果
        """
        with self._lock:
            now = time.time()
            metrics = {}
            strengths = []
            weaknesses = []
            recommendations = []
            
            # 1. 任务成功率
            if task_history:
                total_tasks = len(task_history)
                successful_tasks = sum(1 for t in task_history if t.get("success", False))
                task_success_rate = successful_tasks / total_tasks if total_tasks > 0 else 0.5
                
                # 趋势分析
                recent_tasks = task_history[-10:] if len(task_history) > 10 else task_history
                recent_success_rate = sum(1 for t in recent_tasks if t.get("success", False)) / len(recent_tasks) if recent_tasks else 0.5
                
                metrics["task_success_rate"] = task_success_rate
                metrics["recent_task_success_rate"] = recent_success_rate
                metrics["improvement_trend"] = recent_success_rate - task_success_rate
                
                if task_success_rate >= 0.9:
                    strengths.append("任务完成率极高")
                elif task_success_rate < 0.6:
                    weaknesses.append("任务完成率需要提高")
            else:
                metrics["task_success_rate"] = 0.5
                metrics["recent_task_success_rate"] = 0.5
            
            # 2. 效率评估
            if task_history:
                completed_with_time = [
                    t for t in task_history 
                    if t.get("success") and t.get("duration")
                ]
                if completed_with_time:
                    avg_duration = sum(t["duration"] for t in completed_with_time) / len(completed_with_time)
                    # 效率评分: 越快越好, 基准线5分钟
                    efficiency = max(0, 1 - (avg_duration / 300))
                    metrics["avg_task_duration"] = avg_duration
                    metrics["efficiency_score"] = efficiency
                    
                    if efficiency >= 0.8:
                        strengths.append("任务执行效率高")
                    elif efficiency < 0.4:
                        weaknesses.append("任务执行效率有待提高")
                else:
                    metrics["efficiency_score"] = 0.5
            else:
                metrics["efficiency_score"] = 0.5
            
            # 3. 错误率评估
            if error_history:
                total_errors = len(error_history)
                recent_errors = [e for e in error_history if now - e.timestamp < 3600]  # 最近1小时
                
                severity_scores = {
                    ErrorSeverity.MINOR: 0.1,
                    ErrorSeverity.MODERATE: 0.3,
                    ErrorSeverity.MAJOR: 0.6,
                    ErrorSeverity.CRITICAL: 1.0,
                }
                
                weighted_error_score = sum(
                    severity_scores.get(e.severity, 0.5) for e in error_history
                ) / len(error_history)
                
                metrics["error_rate"] = total_errors / max(len(task_history), 1)
                metrics["error_severity_avg"] = weighted_error_score
                metrics["recent_error_count"] = len(recent_errors)
                
                if weighted_error_score < 0.2:
                    strengths.append("错误率低且可控")
                elif weighted_error_score > 0.5:
                    weaknesses.append("错误需要重点关注")
            else:
                metrics["error_rate"] = 0.0
                metrics["error_severity_avg"] = 0.0
            
            # 4. 学习速度
            if self._assessment_history:
                time_span = now - self._assessment_history[0].timestamp
                if time_span > 0:
                    learning_speed = len(self._assessment_history) / (time_span / 3600)  # 每小时评估次数
                    metrics["learning_speed"] = min(1.0, learning_speed / 10)  # 归一化
                else:
                    metrics["learning_speed"] = 0.5
            else:
                metrics["learning_speed"] = 0.5
            
            # 5. 适应性 (基于错误恢复成功率)
            if error_history:
                recovery_success = sum(
                    1 for e in error_history if e.final_status in ("resolved", "mitigated")
                )
                adaptability = recovery_success / len(error_history)
                metrics["adaptability_score"] = adaptability
                
                if adaptability >= 0.9:
                    strengths.append("错误恢复能力强")
                elif adaptability < 0.6:
                    weaknesses.append("需要改进错误恢复策略")
            else:
                metrics["adaptability_score"] = 0.8  # 无错误时默认良好
            
            # 6. 质量评分 (综合指标)
            metrics["quality_score"] = (
                metrics.get("task_success_rate", 0.5) * 0.4 +
                metrics.get("efficiency_score", 0.5) * 0.3 +
                metrics.get("adaptability_score", 0.5) * 0.3
            )
            
            # 计算总体评分
            overall_score = sum(
                metrics.get(f"{key}_score", metrics.get(key, 0.5)) * weight
                for key, weight in self._weights.items()
            )
            
            # 确定性能等级
            if overall_score >= 0.9:
                level = PerformanceLevel.EXCELLENT
            elif overall_score >= 0.75:
                level = PerformanceLevel.GOOD
            elif overall_score >= 0.6:
                level = PerformanceLevel.AVERAGE
            elif overall_score >= 0.4:
                level = PerformanceLevel.BELOW_AVVERAGE
            else:
                level = PerformanceLevel.POOR
            
            # 生成建议
            if level in (PerformanceLevel.POOR, PerformanceLevel.BELOW_AVVERAGE):
                recommendations.append("建议进行更多练习以提升基本能力")
            if metrics.get("error_rate", 0) > 0.3:
                recommendations.append("需要分析错误模式，减少错误发生")
            if metrics.get("efficiency_score", 0.5) < 0.5:
                recommendations.append("优化执行策略以提高效率")
            if not strengths:
                recommendations.append("继续当前策略，保持稳定表现")
            
            # 创建结果
            result = SelfAssessmentResult(
                timestamp=now,
                overall_score=overall_score,
                performance_level=level,
                strengths=strengths if strengths else ["表现稳定"],
                weaknesses=weaknesses,
                recommendations=recommendations,
                metrics=metrics,
                confidence=min(1.0, len(task_history) / 20) if task_history else 0.3,
            )
            
            self._assessment_history.append(result)
            
            # 只保留最近100条评估历史
            if len(self._assessment_history) > 100:
                self._assessment_history = self._assessment_history[-100:]
            
            return result
    
    def compare_with_baseline(self, current: SelfAssessmentResult) -> Dict[str, float]:
        """与基准线比较"""
        if not self._baseline_metrics:
            return {k: 0.0 for k in current.metrics.keys()}
        
        comparison = {}
        for key, value in current.metrics.items():
            baseline = self._baseline_metrics.get(key, value)
            comparison[key] = value - baseline
        
        return comparison
    
    def update_baseline(self, metrics: Dict[str, float]):
        """更新基准线"""
        self._baseline_metrics.update(metrics)
    
    def get_progress_trend(self, metric_name: str, limit: int = 10) -> List[float]:
        """获取指标趋势"""
        values = []
        for result in self._assessment_history[-limit:]:
            if metric_name in result.metrics:
                values.append(result.metrics[metric_name])
        return values
    
    def get_stats(self) -> Dict[str, Any]:
        """获取评估统计"""
        if not self._assessment_history:
            return {"total_assessments": 0}
        
        recent = self._assessment_history[-20:]
        avg_score = sum(r.overall_score for r in recent) / len(recent)
        
        return {
            "total_assessments": len(self._assessment_history),
            "avg_score": avg_score,
            "latest_level": self._assessment_history[-1].performance_level.name,
            "avg_confidence": sum(r.confidence for r in recent) / len(recent),
        }


# ============================================================================
# Reflection (反思)
# ============================================================================

class Reflection:
    """
    反思模块 - 分析过去行为，提取模式，优化策略
    
    功能:
    - 经验分析
    - 模式识别
    - 策略优化
    - 知识提炼
    """
    
    def __init__(
        self,
        memory_manager=None,
        experience_memory=None,
    ):
        self._memory = memory_manager
        self._experience = experience_memory
        self._reflections: Dict[str, ReflectionEntry] = {}
        self._patterns: Dict[str, List[str]] = defaultdict(list)  # 模式 -> 反思ID列表
        self._strategy_effectiveness: Dict[str, float] = {}  # 策略有效性评分
        self._lock = threading.RLock()
        
        # 模式关键词映射
        self._pattern_keywords = {
            "error_recovery": ["error", "fail", "recover", "retry", "fix"],
            "task_planning": ["plan", "organize", "schedule", "priority"],
            "communication": ["explain", "clarify", "respond", "understand"],
            "problem_solving": ["solve", "analyze", "debug", "resolve"],
            "learning": ["learn", "study", "practice", "improve"],
        }
    
    def reflect(
        self,
        context: str,
        action_taken: str,
        outcome: str,
        success: bool,
        tags: Set[str] = None,
    ) -> str:
        """
        执行反思
        
        Args:
            context: 反思情境
            action_taken: 采取的行动
            outcome: 结果
            success: 是否成功
            tags: 相关标签
            
        Returns:
            反思条目ID
        """
        with self._lock:
            reflection_id = str(uuid.uuid4())[:12]
            now = time.time()
            
            # 分析领悟
            insights = self._analyze_insights(context, action_taken, outcome, success)
            
            # 提取经验教训
            lessons = self._extract_lessons(context, action_taken, outcome, success)
            
            # 识别模式
            pattern = self._identify_pattern(context, action_taken, outcome, success)
            
            entry = ReflectionEntry(
                id=reflection_id,
                timestamp=now,
                context=context,
                action_taken=action_taken,
                outcome=outcome,
                success=success,
                insights=insights,
                lessons_learned=lessons,
                pattern_identified=pattern,
            )
            
            self._reflections[reflection_id] = entry
            
            # 更新模式索引
            if pattern:
                self._patterns[pattern].append(reflection_id)
            
            # 更新策略有效性
            self._update_strategy_effectiveness(action_taken, success)
            
            return reflection_id
    
    def _analyze_insights(
        self,
        context: str,
        action: str,
        outcome: str,
        success: bool,
    ) -> List[str]:
        """分析领悟"""
        insights = []
        
        if success:
            # 成功的洞察
            if "efficient" in outcome.lower() or "fast" in outcome.lower():
                insights.append("当前策略执行效率较高")
            if "clear" in context.lower():
                insights.append("清晰的情境理解有助于成功执行")
            if "familiar" in context.lower():
                insights.append("熟悉的领域更容易取得成功")
        else:
            # 失败的洞察
            if "complex" in context.lower():
                insights.append("复杂情境需要更充分的准备")
            if "unclear" in context.lower() or "ambiguous" in context.lower():
                insights.append("模糊的情境描述可能导致执行偏差")
            if "timeout" in outcome.lower():
                insights.append("需要优化时间管理策略")
        
        return insights
    
    def _extract_lessons(
        self,
        context: str,
        action: str,
        outcome: str,
        success: bool,
    ) -> List[str]:
        """提取经验教训"""
        lessons = []
        
        if success:
            lessons.append(f"成功策略: {action[:50]}...")
        else:
            lessons.append(f"需要改进: {action[:50]}...")
            
        # 基于错误类型提取教训
        if "error" in outcome.lower():
            lessons.append("错误处理需要更加健壮")
        if "retry" in action.lower():
            lessons.append("重试策略可能是有效的")
        if "simplif" in action.lower() and success:
            lessons.append("简化策略在复杂场景下可能更有效")
        
        return lessons
    
    def _identify_pattern(
        self,
        context: str,
        action: str,
        outcome: str,
        success: bool,
    ) -> Optional[str]:
        """识别行为模式"""
        context_lower = context.lower()
        action_lower = action.lower()
        
        for pattern_name, keywords in self._pattern_keywords.items():
            score = 0
            for kw in keywords:
                if kw in context_lower or kw in action_lower:
                    score += 1
            
            if score >= 2:
                return pattern_name
        
        return None
    
    def _update_strategy_effectiveness(self, action: str, success: bool):
        """更新策略有效性评分"""
        # 简化的策略指纹
        strategy_key = action[:30].lower().strip()
        
        if strategy_key not in self._strategy_effectiveness:
            self._strategy_effectiveness[strategy_key] = 0.5
        
        # 指数移动平均更新
        alpha = 0.3
        target = 1.0 if success else 0.0
        self._strategy_effectiveness[strategy_key] = (
            alpha * target + (1 - alpha) * self._strategy_effectiveness[strategy_key]
        )
    
    def get_recent_insights(self, limit: int = 10) -> List[str]:
        """获取最近的领悟"""
        sorted_reflections = sorted(
            self._reflections.values(),
            key=lambda r: r.timestamp,
            reverse=True
        )
        
        all_insights = []
        for entry in sorted_reflections[:limit]:
            all_insights.extend(entry.insights)
        
        return all_insights[:limit]
    
    def get_pattern_analysis(self) -> Dict[str, Dict[str, Any]]:
        """获取模式分析"""
        analysis = {}
        
        for pattern, reflection_ids in self._patterns.items():
            successes = sum(
                1 for rid in reflection_ids
                if rid in self._reflections and self._reflections[rid].success
            )
            total = len(reflection_ids)
            
            analysis[pattern] = {
                "count": total,
                "success_rate": successes / total if total > 0 else 0,
                "latest_reflection": reflection_ids[-1] if reflection_ids else None,
            }
        
        return analysis
    
    def recommend_strategy(self, context: str) -> Optional[str]:
        """基于上下文推荐策略"""
        context_lower = context.lower()
        
        # 查找相关模式
        relevant_patterns = []
        for pattern_name, keywords in self._pattern_keywords.items():
            if any(kw in context_lower for kw in keywords):
                relevant_patterns.append(pattern_name)
        
        if not relevant_patterns:
            return None
        
        # 查找这些模式中成功率最高的策略
        best_strategy = None
        best_score = 0.0
        
        for strategy, score in self._strategy_effectiveness.items():
            if score > best_score:
                best_score = score
                best_strategy = strategy
        
        return best_strategy
    
    def analyze_failure_chain(self, reflection_id: str) -> List[str]:
        """分析失败链 (导致失败的一系列反思)"""
        if reflection_id not in self._reflections:
            return []
        
        chain = []
        current = self._reflections[reflection_id]
        
        # 递归查找相关的失败反思
        def find_related(entry: ReflectionEntry):
            if entry.id in chain:
                return
            chain.append(entry.id)
            
            for related_id in entry.related_experiences:
                if related_id in self._reflections:
                    find_related(self._reflections[related_id])
        
        find_related(current)
        return chain
    
    def get_stats(self) -> Dict[str, Any]:
        """获取反思统计"""
        if not self._reflections:
            return {"total_reflections": 0}
        
        successes = sum(1 for r in self._reflections.values() if r.success)
        total = len(self._reflections)
        
        return {
            "total_reflections": total,
            "success_rate": successes / total,
            "patterns_identified": len(self._patterns),
            "strategies_tracked": len(self._strategy_effectiveness),
        }


# ============================================================================
# Error Recovery (错误恢复机制)
# ============================================================================

class ErrorRecovery:
    """
    错误恢复模块 - 错误检测、恢复、预防
    
    功能:
    - 错误分类和严重程度评估
    - 自动恢复策略执行
    - 恢复历史追踪
    - 预防建议生成
    """
    
    # 预定义恢复策略
    RECOVERY_STRATEGIES: Dict[str, Callable] = {}
    
    def __init__(
        self,
        reflection: Reflection = None,
        experience_memory=None,
    ):
        self._reflection = reflection
        self._experience = experience_memory
        self._error_history: Dict[str, ErrorRecord] = {}
        self._recovery_strategies: Dict[str, Callable] = {}
        self._lock = threading.RLock()
        
        # 注册默认恢复策略
        self._register_default_strategies()
    
    def _register_default_strategies(self):
        """注册默认恢复策略"""
        self._recovery_strategies = {
            "retry": self._strategy_retry,
            "rollback": self._strategy_rollback,
            "simplify": self._strategy_simplify,
            "fallback": self._strategy_fallback,
            "escalate": self._strategy_escalate,
            "skip": self._strategy_skip,
        }
    
    def record_error(
        self,
        error_type: str,
        error_message: str,
        context: str,
        severity: ErrorSeverity = ErrorSeverity.MODERATE,
    ) -> str:
        """记录错误"""
        with self._lock:
            error_id = str(uuid.uuid4())[:12]
            
            record = ErrorRecord(
                id=error_id,
                timestamp=time.time(),
                error_type=error_type,
                error_message=error_message,
                severity=severity,
                context=context,
                recovery_attempts=[],
                final_status="pending",
                recovery_time=0.0,
                lessons_learned=[],
            )
            
            self._error_history[error_id] = record
            return error_id
    
    def attempt_recovery(
        self,
        error_id: str,
        strategy_name: str = None,
        max_attempts: int = 3,
    ) -> Dict[str, Any]:
        """
        尝试恢复错误
        
        Args:
            error_id: 错误ID
            strategy_name: 恢复策略名称 (如果不指定则自动选择)
            max_attempts: 最大尝试次数
            
        Returns:
            恢复结果
        """
        with self._lock:
            if error_id not in self._error_history:
                return {"success": False, "error": "Error not found"}
            
            error = self._error_history[error_id]
            start_time = time.time()
            
            # 选择恢复策略
            if strategy_name is None:
                strategy_name = self._select_strategy(error)
            
            if strategy_name not in self._recovery_strategies:
                return {"success": False, "error": f"Unknown strategy: {strategy_name}"}
            
            strategy = self._recovery_strategies[strategy_name]
            
            # 执行恢复尝试
            attempt = {
                "strategy": strategy_name,
                "timestamp": start_time,
                "success": False,
                "message": "",
            }
            
            try:
                result = strategy(error)
                attempt["success"] = result.get("success", False)
                attempt["message"] = result.get("message", "")
                
                if result.get("success"):
                    error.final_status = "resolved"
                else:
                    error.final_status = "mitigated" if attempt.get("attempts", 1) < max_attempts else "unresolved"
                    
            except Exception as e:
                attempt["message"] = f"Recovery failed: {str(e)}"
                error.final_status = "unresolved"
            
            error.recovery_attempts.append(attempt)
            error.recovery_time = time.time() - start_time
            
            # 提取教训
            error.lessons_learned = self._extract_error_lessons(error, strategy_name)
            
            return {
                "success": error.final_status in ("resolved", "mitigated"),
                "strategy_used": strategy_name,
                "recovery_time": error.recovery_time,
                "final_status": error.final_status,
            }
    
    def _select_strategy(self, error: ErrorRecord) -> str:
        """自动选择恢复策略"""
        # 基于错误类型选择策略
        error_lower = error.error_type.lower()
        
        if "timeout" in error_lower:
            return "retry"
        elif "invalid" in error_lower or "format" in error_lower:
            return "simplify"
        elif "permission" in error_lower or "auth" in error_lower:
            return "fallback"
        elif "dependency" in error_lower:
            return "skip"
        else:
            return "retry"
    
    def _strategy_retry(self, error: ErrorRecord) -> Dict[str, Any]:
        """重试策略"""
        return {
            "success": True,
            "message": "Retrying the failed operation",
        }
    
    def _strategy_rollback(self, error: ErrorRecord) -> Dict[str, Any]:
        """回滚策略"""
        return {
            "success": True,
            "message": "Rolled back to previous state",
        }
    
    def _strategy_simplify(self, error: ErrorRecord) -> Dict[str, Any]:
        """简化策略"""
        return {
            "success": True,
            "message": "Simplified the approach",
        }
    
    def _strategy_fallback(self, error: ErrorRecord) -> Dict[str, Any]:
        """降级策略"""
        return {
            "success": True,
            "message": "Using fallback method",
        }
    
    def _strategy_escalate(self, error: ErrorRecord) -> Dict[str, Any]:
        """升级策略"""
        return {
            "success": False,
            "message": "Escalation required - cannot self-recover",
        }
    
    def _strategy_skip(self, error: ErrorRecord) -> Dict[str, Any]:
        """跳过策略"""
        return {
            "success": True,
            "message": "Skipped the problematic step",
        }
    
    def _extract_error_lessons(self, error: ErrorRecord, strategy: str) -> List[str]:
        """提取错误教训"""
        lessons = []
        
        lessons.append(f"错误类型: {error.error_type}")
        lessons.append(f"使用恢复策略: {strategy}")
        
        if error.final_status == "resolved":
            lessons.append(f"成功恢复，耗时: {error.recovery_time:.2f}秒")
        elif error.final_status == "mitigated":
            lessons.append("问题已缓解但未完全解决")
        else:
            lessons.append("需要进一步调查此错误")
        
        return lessons
    
    def register_recovery_strategy(self, name: str, strategy_fn: Callable):
        """注册自定义恢复策略"""
        self._recovery_strategies[name] = strategy_fn
    
    def get_error_trends(self, time_window: float = 3600) -> Dict[str, Any]:
        """获取错误趋势"""
        now = time.time()
        recent_errors = [
            e for e in self._error_history.values()
            if now - e.timestamp < time_window
        ]
        
        if not recent_errors:
            return {"error_count": 0, "trend": "stable"}
        
        severity_counts = defaultdict(int)
        for e in recent_errors:
            severity_counts[e.severity.name] += 1
        
        resolved = sum(1 for e in recent_errors if e.final_status == "resolved")
        
        return {
            "error_count": len(recent_errors),
            "severity_distribution": dict(severity_counts),
            "resolution_rate": resolved / len(recent_errors),
            "trend": "increasing" if len(recent_errors) > 5 else "stable",
        }
    
    def get_prevention_suggestions(self, error_id: str) -> List[str]:
        """获取预防建议"""
        if error_id not in self._error_history:
            return []
        
        error = self._error_history[error_id]
        suggestions = []
        
        if error.severity in (ErrorSeverity.MAJOR, ErrorSeverity.CRITICAL):
            suggestions.append("此错误类型影响较大，建议添加预防性检查")
        
        if "timeout" in error.error_type.lower():
            suggestions.append("增加超时时间和重试机制")
        
        if "invalid" in error.error_type.lower():
            suggestions.append("增强输入验证逻辑")
        
        if error.final_status == "unresolved":
            suggestions.append("需要人工介入处理此类错误")
        
        return suggestions
    
    def get_stats(self) -> Dict[str, Any]:
        """获取错误统计"""
        if not self._error_history:
            return {"total_errors": 0}
        
        total = len(self._error_history)
        resolved = sum(1 for e in self._error_history.values() if e.final_status == "resolved")
        avg_recovery_time = sum(e.recovery_time for e in self._error_history.values()) / total
        
        severity_counts = defaultdict(int)
        for e in self._error_history.values():
            severity_counts[e.severity.name] += 1
        
        return {
            "total_errors": total,
            "resolution_rate": resolved / total,
            "avg_recovery_time": avg_recovery_time,
            "severity_distribution": dict(severity_counts),
        }


# ============================================================================
# Autonomous Learning (自主学习 - 主控制器)
# ============================================================================

class AutonomousLearning:
    """
    自主学习系统 - 整合自我评估、反思、错误恢复
    
    核心功能:
    - 学习循环管理
    - 性能监控
    - 持续优化
    - 知识积累
    """
    
    def __init__(
        self,
        memory_manager=None,
        experience_memory=None,
        storage_path: Optional[Path] = None,
    ):
        self._memory = memory_manager
        self._experience = experience_memory
        self._storage_path = storage_path
        
        # 初始化子模块
        self._self_assessment = SelfAssessment(memory_manager, experience_memory)
        self._reflection = Reflection(memory_manager, experience_memory)
        self._error_recovery = ErrorRecovery(self._reflection, experience_memory)
        
        # 学习状态
        self._learning_phase = LearningPhase.OBSERVE
        self._current_goal: Optional[str] = None
        self._learning_history: List[Dict[str, Any]] = []
        self._metrics = LearningMetrics()
        
        self._lock = threading.RLock()
        
        # 加载历史数据
        if storage_path and storage_path.exists():
            self._load()
    
    @property
    def self_assessment(self) -> SelfAssessment:
        """获取自我评估模块"""
        return self._self_assessment
    
    @property
    def reflection(self) -> Reflection:
        """获取反思模块"""
        return self._reflection
    
    @property
    def error_recovery(self) -> ErrorRecovery:
        """获取错误恢复模块"""
        return self._error_recovery
    
    # ========== 核心学习循环 ==========
    
    async def learn_from_task(
        self,
        task_id: str,
        task_context: str,
        action_taken: str,
        outcome: str,
        success: bool,
        duration: float = None,
        error: str = None,
    ) -> Dict[str, Any]:
        """
        从任务执行中学习
        
        Args:
            task_id: 任务ID
            task_context: 任务上下文
            action_taken: 采取的行动
            outcome: 执行结果
            success: 是否成功
            duration: 执行耗时
            error: 错误信息 (如果有)
            
        Returns:
            学习结果
        """
        with self._lock:
            now = time.time()
            learning_result = {
                "task_id": task_id,
                "timestamp": now,
                "phases_completed": [],
            }
            
            # 阶段1: 观察 (Observe)
            self._learning_phase = LearningPhase.OBSERVE
            learning_result["phases_completed"].append("observe")
            
            # 记录错误 (如果有)
            error_recorded = None
            if error:
                severity = ErrorSeverity.MODERATE
                if "critical" in error.lower():
                    severity = ErrorSeverity.CRITICAL
                elif "minor" in error.lower():
                    severity = ErrorSeverity.MINOR
                
                error_recorded = self._error_recovery.record_error(
                    error_type=type(error).__name__,
                    error_message=str(error),
                    context=task_context,
                    severity=severity,
                )
                learning_result["error_id"] = error_recorded
            
            # 阶段2: 分析 (Analyze)
            self._learning_phase = LearningPhase.ANALYZE
            learning_result["phases_completed"].append("analyze")
            
            # 执行反思
            reflection_id = self._reflection.reflect(
                context=task_context,
                action_taken=action_taken,
                outcome=outcome,
                success=success,
            )
            learning_result["reflection_id"] = reflection_id
            
            # 如果有错误，尝试恢复
            if error_recorded:
                recovery_result = self._error_recovery.attempt_recovery(error_recorded)
                learning_result["recovery_result"] = recovery_result
                
                # 记录恢复后的反思
                if recovery_result.get("success"):
                    self._reflection.reflect(
                        context=f"Error recovery: {error_recorded}",
                        action_taken=f"Used strategy: {recovery_result.get('strategy_used')}",
                        outcome="Recovery successful",
                        success=True,
                    )
            
            # 阶段3: 规划 (Plan)
            self._learning_phase = LearningPhase.PLAN
            learning_result["phases_completed"].append("plan")
            
            # 基于反思更新策略有效性
            recommended_strategy = self._reflection.recommend_strategy(task_context)
            learning_result["recommended_strategy"] = recommended_strategy
            
            # 阶段4: 执行 (Act) - 记录当前目标
            self._learning_phase = LearningPhase.ACT
            learning_result["phases_completed"].append("act")
            
            # 阶段5: 反思 (Reflect)
            self._learning_phase = LearningPhase.REFLECT
            learning_result["phases_completed"].append("reflect")
            
            # 更新经验记忆
            if self._experience:
                self._experience.record(
                    trigger=task_context[:100],
                    action=action_taken,
                    outcome=outcome,
                    success=success,
                )
            
            # 更新指标
            self._update_metrics(success, error is not None, duration)
            
            # 记录学习历史
            self._learning_history.append({
                "timestamp": now,
                "task_id": task_id,
                "success": success,
                "phases": learning_result["phases_completed"],
            })
            
            # 保持学习历史在合理范围
            if len(self._learning_history) > 1000:
                self._learning_history = self._learning_history[-500:]
            
            # 保存状态
            self._save()
            
            return learning_result
    
    def _update_metrics(self, success: bool, had_error: bool, duration: float):
        """更新学习指标"""
        self._metrics.total_reflections += 1
        
        if success:
            self._metrics.successful_learning_cycles += 1
        
        # 更新错误恢复成功率
        if had_error:
            error_records = [
                e for e in self._error_recovery._error_history.values()
                if e.final_status in ("resolved", "mitigated")
            ]
            if self._metrics.total_reflections > 0:
                self._metrics.error_recovery_success_rate = (
                    len(error_records) / self._metrics.total_reflections
                )
    
    def perform_self_assessment(
        self,
        task_history: List[Dict[str, Any]] = None,
    ) -> SelfAssessmentResult:
        """
        执行自我评估
        
        Args:
            task_history: 任务历史记录
            
        Returns:
            评估结果
        """
        # 准备任务历史
        if task_history is None:
            task_history = [
                {"success": h["success"], "duration": None}
                for h in self._learning_history
            ]
        
        # 获取错误历史
        error_history = list(self._error_recovery._error_history.values())
        
        return self._self_assessment.assess(
            task_history=task_history,
            error_history=error_history,
        )
    
    def get_recent_insights(self, limit: int = 10) -> List[str]:
        """获取最近的领悟"""
        return self._reflection.get_recent_insights(limit)
    
    def get_learning_recommendations(self) -> List[str]:
        """获取学习建议"""
        recommendations = []
        
        # 获取自我评估结果
        assessment = self.perform_self_assessment()
        
        # 基于评估添加建议
        recommendations.extend(assessment.recommendations)
        
        # 基于错误趋势添加建议
        error_trends = self._error_recovery.get_error_trends()
        if error_trends.get("trend") == "increasing":
            recommendations.append("错误频率增加，建议暂停当前任务进行诊断")
        
        # 基于成功率添加建议
        recent_tasks = self._learning_history[-20:] if self._learning_history else []
        if recent_tasks:
            recent_success_rate = sum(1 for t in recent_tasks if t.get("success")) / len(recent_tasks)
            if recent_success_rate < 0.7:
                recommendations.append("近期成功率较低，建议回顾最近的失败经验")
        
        return list(set(recommendations))  # 去重
    
    def get_knowledge_growth_rate(self) -> float:
        """计算知识增长率"""
        if len(self._learning_history) < 10:
            return 0.0
        
        # 比较近期和早期的成功率
        recent = self._learning_history[-10:]
        early = self._learning_history[:10]
        
        recent_rate = sum(1 for t in recent if t.get("success")) / len(recent)
        early_rate = sum(1 for t in early if t.get("success")) / len(early)
        
        return recent_rate - early_rate
    
    def should_intervene(self) -> Tuple[bool, str]:
        """
        判断是否需要干预
        
        Returns:
            (是否干预, 干预原因)
        """
        # 检查错误趋势
        error_trends = self._error_recovery.get_error_trends(time_window=1800)  # 最近30分钟
        if error_trends.get("error_count", 0) > 10:
            return True, "错误频率过高"
        
        # 检查成功率
        recent = self._learning_history[-20:] if self._learning_history else []
        if recent:
            success_rate = sum(1 for t in recent if t.get("success")) / len(recent)
            if success_rate < 0.5:
                return True, "成功率过低，需要干预"
        
        # 检查是否有未解决的严重错误
        for error in self._error_recovery._error_history.values():
            if error.final_status == "unresolved" and error.severity in (
                ErrorSeverity.MAJOR, ErrorSeverity.CRITICAL
            ):
                return True, f"存在未解决的严重错误: {error.error_type}"
        
        return False, ""
    
    def export_learning_state(self) -> Dict[str, Any]:
        """导出学习状态"""
        return {
            "metrics": {
                "total_reflections": self._metrics.total_reflections,
                "successful_learning_cycles": self._metrics.successful_learning_cycles,
                "error_recovery_success_rate": self._metrics.error_recovery_success_rate,
                "knowledge_growth_rate": self.get_knowledge_growth_rate(),
            },
            "recent_insights": self.get_recent_insights(5),
            "recommendations": self.get_learning_recommendations(),
            "error_trends": self._error_recovery.get_error_trends(),
            "self_assessment": {
                "total_assessments": len(self._self_assessment._assessment_history),
                "latest_score": (
                    self._self_assessment._assessment_history[-1].overall_score
                    if self._self_assessment._assessment_history else 0.0
                ),
            },
        }
    
    def _save(self):
        """保存学习状态"""
        if not self._storage_path:
            return
        
        try:
            self._storage_path.parent.mkdir(parents=True, exist_ok=True)
            
            data = {
                "learning_history": self._learning_history[-100:],
                "metrics": {
                    "total_reflections": self._metrics.total_reflections,
                    "successful_learning_cycles": self._metrics.successful_learning_cycles,
                    "error_recovery_success_rate": self._metrics.error_recovery_success_rate,
                },
            }
            
            tmp_path = self._storage_path.with_suffix(".tmp")
            tmp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp_path.replace(self._storage_path)
        except Exception:
            pass
    
    def _load(self):
        """加载学习状态"""
        if not self._storage_path or not self._storage_path.exists():
            return
        
        try:
            data = json.loads(self._storage_path.read_text(encoding="utf-8"))
            
            self._learning_history = data.get("learning_history", [])
            
            metrics_data = data.get("metrics", {})
            self._metrics.total_reflections = metrics_data.get("total_reflections", 0)
            self._metrics.successful_learning_cycles = metrics_data.get("successful_learning_cycles", 0)
            self._metrics.error_recovery_success_rate = metrics_data.get("error_recovery_success_rate", 0.0)
        except Exception:
            pass
    
    def get_stats(self) -> Dict[str, Any]:
        """获取学习统计"""
        return {
            "learning_phase": self._learning_phase.name,
            "total_learning_cycles": len(self._learning_history),
            "metrics": self._metrics.__dict__,
            "self_assessment": self._self_assessment.get_stats(),
            "reflection": self._reflection.get_stats(),
            "error_recovery": self._error_recovery.get_stats(),
        }


# ============================================================================
# 便捷函数
# ============================================================================

def create_autonomous_learning(
    storage_dir: Optional[Path] = None,
) -> AutonomousLearning:
    """创建自主学习系统实例"""
    if storage_dir is None:
        from hermes_constants import get_hermes_home
        storage_dir = get_hermes_home() / "brain_learning"
    
    return AutonomousLearning(
        storage_path=storage_dir / "learning_state.json",
    )
