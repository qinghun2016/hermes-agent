"""
Hermes Brain - 工具优化系统
Tool Optimization System

核心功能:
- 工具使用模式分析
- 工具效能评估与排名
- 工具配置优化建议
- 工具组合策略优化
- 工具成本效益分析

设计原则:
- 数据驱动: 基于实际使用数据优化
- 持续改进: 随使用积累不断优化
- 上下文感知: 根据任务类型推荐工具
- 资源效率: 平衡效果与成本
"""

from __future__ import annotations

import json
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
import threading


# ============================================================================
# Enums and Data Classes
# ============================================================================

class ToolCategory(Enum):
    """工具类别"""
    WEB = auto()           # 网页/浏览器工具
    FILE = auto()          # 文件操作工具
    TERMINAL = auto()      # 终端命令工具
    MEMORY = auto()        # 记忆管理工具
    COMMUNICATION = auto() # 通信工具
    MEDIA = auto()         # 媒体处理工具
    DATA = auto()          # 数据处理工具
    AI = auto()            # AI模型工具
    SYSTEM = auto()        # 系统工具
    CUSTOM = auto()        # 自定义工具


class OptimizationGoal(Enum):
    """优化目标"""
    EFFECTIVENESS = auto()   # 效果优先
    EFFICIENCY = auto()      # 效率优先
    COST = auto()           # 成本优先
    BALANCED = auto()       # 平衡模式


@dataclass
class ToolUsageRecord:
    """工具使用记录"""
    tool_id: str
    tool_name: str
    category: ToolCategory
    timestamp: float
    duration: float           # 执行时长(秒)
    success: bool
    output_quality: float     # 输出质量评分 0.0-1.0
    error_type: Optional[str] = None
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ToolMetrics:
    """工具性能指标"""
    tool_id: str
    tool_name: str
    category: ToolCategory
    
    # 使用统计
    total_calls: int = 0
    success_count: int = 0
    failure_count: int = 0
    total_duration: float = 0.0
    
    # 质量指标
    avg_quality: float = 0.0
    avg_duration: float = 0.0
    reliability: float = 0.0    # 可靠性 = 成功次数/总调用
    efficiency: float = 0.0      # 效率 = 1 / 平均执行时间
    
    # 成本指标
    estimated_cost: float = 0.0  # 每次调用成本
    total_cost: float = 0.0
    
    # 上下文关联
    best_contexts: List[str] = field(default_factory=list)  # 表现最好的场景
    worst_contexts: List[str] = field(default_factory=list)
    
    # 置信度
    confidence: float = 0.0     # 指标置信度
    sample_size: int = 0         # 样本数量
    
    def calculate_scores(self):
        """计算综合评分"""
        if self.total_calls > 0:
            self.reliability = self.success_count / self.total_calls
            self.avg_duration = self.total_duration / self.total_calls
            if self.avg_duration > 0:
                self.efficiency = 1.0 / self.avg_duration
            self.confidence = min(1.0, self.total_calls / 20)


@dataclass
class ToolRecommendation:
    """工具推荐结果"""
    tool_id: str
    tool_name: str
    category: ToolCategory
    score: float
    reasoning: List[str]
    alternatives: List[Tuple[str, float]]  # (tool_id, score)
    configuration_tips: List[str]


@dataclass
class OptimizationResult:
    """优化结果"""
    timestamp: float
    goal: OptimizationGoal
    improvements: List[str]
    recommended_tools: List[ToolRecommendation]
    tool_rankings: List[Tuple[str, float]]  # (tool_id, overall_score)
    configuration_suggestions: Dict[str, Dict[str, Any]]
    reasoning: List[str]


# ============================================================================
# Tool Optimizer (工具优化器)
# ============================================================================

class ToolOptimizer:
    """
    工具优化器 - 分析、优化工具使用策略
    
    功能:
    - 工具性能指标追踪
    - 工具效能评估与排名
    - 任务-工具匹配优化
    - 工具组合策略建议
    - 配置参数优化
    """
    
    def __init__(self, memory_manager=None):
        self._memory = memory_manager
        self._usage_records: List[ToolUsageRecord] = []
        self._tool_metrics: Dict[str, ToolMetrics] = {}
        self._category_metrics: Dict[ToolCategory, Dict[str, ToolMetrics]] = defaultdict(dict)
        self._lock = threading.RLock()
        
        # 配置参数
        self._weights = {
            "reliability": 0.30,
            "efficiency": 0.25,
            "quality": 0.25,
            "cost": 0.20,
        }
        
        # 工具注册表 (可扩展)
        self._tool_registry: Dict[str, Dict[str, Any]] = {}
        self._init_default_registry()
    
    def _init_default_registry(self):
        """初始化默认工具注册表"""
        # 基础工具配置
        default_tools = {
            "web_search": {
                "name": "Web Search",
                "category": ToolCategory.WEB,
                "estimated_cost": 0.01,
                "avg_duration": 2.0,
                "typical_quality": 0.8,
            },
            "file_read": {
                "name": "File Read",
                "category": ToolCategory.FILE,
                "estimated_cost": 0.001,
                "avg_duration": 0.5,
                "typical_quality": 0.95,
            },
            "file_write": {
                "name": "File Write",
                "category": ToolCategory.FILE,
                "estimated_cost": 0.001,
                "avg_duration": 0.3,
                "typical_quality": 0.95,
            },
            "terminal": {
                "name": "Terminal Command",
                "category": ToolCategory.TERMINAL,
                "estimated_cost": 0.002,
                "avg_duration": 1.0,
                "typical_quality": 0.9,
            },
            "memory_search": {
                "name": "Memory Search",
                "category": ToolCategory.MEMORY,
                "estimated_cost": 0.005,
                "avg_duration": 0.8,
                "typical_quality": 0.85,
            },
            "memory_store": {
                "name": "Memory Store",
                "category": ToolCategory.MEMORY,
                "estimated_cost": 0.003,
                "avg_duration": 0.5,
                "typical_quality": 0.9,
            },
            "send_message": {
                "name": "Send Message",
                "category": ToolCategory.COMMUNICATION,
                "estimated_cost": 0.01,
                "avg_duration": 1.5,
                "typical_quality": 0.85,
            },
            "image_generation": {
                "name": "Image Generation",
                "category": ToolCategory.MEDIA,
                "estimated_cost": 0.05,
                "avg_duration": 5.0,
                "typical_quality": 0.8,
            },
            "transcription": {
                "name": "Transcription",
                "category": ToolCategory.MEDIA,
                "estimated_cost": 0.02,
                "avg_duration": 3.0,
                "typical_quality": 0.85,
            },
            "tts": {
                "name": "Text-to-Speech",
                "category": ToolCategory.MEDIA,
                "estimated_cost": 0.015,
                "avg_duration": 2.0,
                "typical_quality": 0.8,
            },
            "code_execute": {
                "name": "Code Execution",
                "category": ToolCategory.AI,
                "estimated_cost": 0.03,
                "avg_duration": 4.0,
                "typical_quality": 0.9,
            },
        }
        
        for tool_id, config in default_tools.items():
            self.register_tool(tool_id, **config)
    
    def register_tool(
        self,
        tool_id: str,
        name: str,
        category: ToolCategory,
        estimated_cost: float = 0.01,
        avg_duration: float = 1.0,
        typical_quality: float = 0.8,
        **kwargs
    ):
        """注册工具到注册表"""
        self._tool_registry[tool_id] = {
            "name": name,
            "category": category,
            "estimated_cost": estimated_cost,
            "avg_duration": avg_duration,
            "typical_quality": typical_quality,
            **kwargs
        }
        
        # 初始化指标
        if tool_id not in self._tool_metrics:
            self._tool_metrics[tool_id] = ToolMetrics(
                tool_id=tool_id,
                tool_name=name,
                category=category,
            )
    
    # ========== 记录与分析 ==========
    
    def record_usage(
        self,
        tool_id: str,
        duration: float,
        success: bool,
        output_quality: float = 0.5,
        error_type: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ):
        """记录工具使用"""
        with self._lock:
            record = ToolUsageRecord(
                tool_id=tool_id,
                tool_name=self._tool_registry.get(tool_id, {}).get("name", tool_id),
                category=self._tool_registry.get(tool_id, {}).get("category", ToolCategory.CUSTOM),
                timestamp=time.time(),
                duration=duration,
                success=success,
                output_quality=output_quality,
                error_type=error_type,
                context=context or {},
            )
            
            self._usage_records.append(record)
            
            # 更新指标
            self._update_metrics(record)
            
            # 只保留最近1000条记录
            if len(self._usage_records) > 1000:
                self._usage_records = self._usage_records[-1000:]
    
    def _update_metrics(self, record: ToolUsageRecord):
        """更新工具指标"""
        tool_id = record.tool_id
        if tool_id not in self._tool_metrics:
            self._tool_metrics[tool_id] = ToolMetrics(
                tool_id=tool_id,
                tool_name=record.tool_name,
                category=record.category,
            )
        
        metrics = self._tool_metrics[tool_id]
        metrics.total_calls += 1
        metrics.total_duration += record.duration
        
        if record.success:
            metrics.success_count += 1
        else:
            metrics.failure_count += 1
        
        # 更新质量平均
        n = metrics.total_calls
        old_avg = metrics.avg_quality
        metrics.avg_quality = old_avg + (record.output_quality - old_avg) / n
        
        metrics.calculate_scores()
        
        # 更新类别统计
        self._category_metrics[record.category][tool_id] = metrics
    
    def get_tool_metrics(self, tool_id: str) -> Optional[ToolMetrics]:
        """获取工具指标"""
        return self._tool_metrics.get(tool_id)
    
    def get_all_metrics(self) -> Dict[str, ToolMetrics]:
        """获取所有工具指标"""
        return self._tool_metrics.copy()
    
    def get_category_metrics(self, category: ToolCategory) -> Dict[str, ToolMetrics]:
        """获取某类别的所有工具指标"""
        return self._category_metrics.get(category, {}).copy()
    
    # ========== 分析与优化 ==========
    
    def analyze_usage_patterns(self, time_window: float = 3600) -> Dict[str, Any]:
        """分析使用模式"""
        with self._lock:
            now = time.time()
            recent_records = [r for r in self._usage_records if now - r.timestamp < time_window]
            
            if not recent_records:
                return {"pattern": "insufficient_data"}
            
            # 类别使用分布
            category_usage = defaultdict(int)
            for r in recent_records:
                category_usage[r.category] += 1
            
            # 工具使用频率
            tool_usage = defaultdict(int)
            for r in recent_records:
                tool_usage[r.tool_id] += 1
            
            # 成功率按类别
            category_success = defaultdict(lambda: {"success": 0, "total": 0})
            for r in recent_records:
                cat = r.category
                category_success[cat]["total"] += 1
                if r.success:
                    category_success[cat]["success"] += 1
            
            # 平均执行时间按类别
            category_duration = defaultdict(list)
            for r in recent_records:
                category_duration[r.category].append(r.duration)
            
            patterns = {
                "pattern": "analyzed",
                "time_window": time_window,
                "total_calls": len(recent_records),
                "unique_tools": len(tool_usage),
                "category_distribution": {
                    cat.name: count for cat, count in category_usage.items()
                },
                "top_tools": sorted(
                    tool_usage.items(),
                    key=lambda x: x[1],
                    reverse=True
                )[:5],
                "category_success_rates": {
                    cat.name: s["success"] / s["total"] if s["total"] > 0 else 0
                    for cat, s in category_success.items()
                },
                "avg_duration_by_category": {
                    cat.name: sum(durations) / len(durations) if durations else 0
                    for cat, durations in category_duration.items()
                },
            }
            
            return patterns
    
    def rank_tools(
        self,
        category: ToolCategory = None,
        goal: OptimizationGoal = OptimizationGoal.BALANCED,
    ) -> List[Tuple[str, float]]:
        """工具排名"""
        tools_to_rank = (
            self._category_metrics.get(category, {}).items()
            if category else self._tool_metrics.items()
        )
        
        ranked = []
        for tool_id, metrics in tools_to_rank:
            score = self._calculate_overall_score(metrics, goal)
            ranked.append((tool_id, score))
        
        ranked.sort(key=lambda x: x[1], reverse=True)
        return ranked
    
    def _calculate_overall_score(
        self,
        metrics: ToolMetrics,
        goal: OptimizationGoal,
    ) -> float:
        """计算综合评分"""
        # 归一化因子
        max_duration = 10.0  # 假设最大时长10秒
        max_cost = 0.1       # 假设最大成本
        
        # 可靠性得分
        reliability_score = metrics.reliability
        
        # 效率得分 (归一化)
        efficiency_score = min(1.0, 1.0 / (metrics.avg_duration + 0.1))
        
        # 质量得分
        quality_score = metrics.avg_quality
        
        # 成本得分 (越低越好)
        cost_score = max(0, 1.0 - metrics.estimated_cost / max_cost)
        
        # 根据目标调整权重
        if goal == OptimizationGoal.EFFECTIVENESS:
            weights = {"reliability": 0.40, "efficiency": 0.20, "quality": 0.30, "cost": 0.10}
        elif goal == OptimizationGoal.EFFICIENCY:
            weights = {"reliability": 0.20, "efficiency": 0.40, "quality": 0.20, "cost": 0.20}
        elif goal == OptimizationGoal.COST:
            weights = {"reliability": 0.20, "efficiency": 0.20, "quality": 0.20, "cost": 0.40}
        else:  # BALANCED
            weights = self._weights
        
        overall = (
            reliability_score * weights["reliability"] +
            efficiency_score * weights["efficiency"] +
            quality_score * weights["quality"] +
            cost_score * weights["cost"]
        )
        
        return overall
    
    def recommend_tools(
        self,
        task_description: str,
        context: Optional[Dict[str, Any]] = None,
        goal: OptimizationGoal = OptimizationGoal.BALANCED,
        max_recommendations: int = 3,
    ) -> List[ToolRecommendation]:
        """为任务推荐最佳工具"""
        context = context or {}
        
        # 分析任务需要的类别
        required_categories = self._infer_categories(task_description)
        
        recommendations = []
        seen_tools = set()
        
        for category in required_categories:
            category_tools = self.rank_tools(category=category, goal=goal)
            
            for tool_id, score in category_tools:
                if tool_id in seen_tools:
                    continue
                seen_tools.add(tool_id)
                
                metrics = self._tool_metrics.get(tool_id)
                if not metrics:
                    continue
                
                reasoning = [
                    f"工具 '{metrics.tool_name}' 在 {category.name} 类别中表现良好",
                    f"可靠性: {metrics.reliability:.1%}",
                    f"平均执行时间: {metrics.avg_duration:.2f}秒",
                ]
                
                if metrics.confidence >= 0.7:
                    reasoning.append(f"基于 {metrics.sample_size} 次使用的置信评估")
                
                config_tips = self._generate_config_tips(tool_id, metrics)
                
                recommendations.append(ToolRecommendation(
                    tool_id=tool_id,
                    tool_name=metrics.tool_name,
                    category=category,
                    score=score,
                    reasoning=reasoning,
                    alternatives=[
                        (tid, s) for tid, s in category_tools[:3] if tid != tool_id
                    ],
                    configuration_tips=config_tips,
                ))
                
                if len(recommendations) >= max_recommendations:
                    break
        
        return recommendations
    
    def _infer_categories(self, task_description: str) -> List[ToolCategory]:
        """从任务描述推断需要的工具类别"""
        task_lower = task_description.lower()
        categories = []
        
        if any(kw in task_lower for kw in ["搜索", "网页", "web", "browser", "navigate"]):
            categories.append(ToolCategory.WEB)
        
        if any(kw in task_lower for kw in ["文件", "file", "read", "write", "folder"]):
            categories.append(ToolCategory.FILE)
        
        if any(kw in task_lower for kw in ["终端", "terminal", "command", "shell", "exec"]):
            categories.append(ToolCategory.TERMINAL)
        
        if any(kw in task_lower for kw in ["记忆", "memory", "store", "search", "recall"]):
            categories.append(ToolCategory.MEMORY)
        
        if any(kw in task_lower for kw in ["消息", "message", "send", "notify", "email"]):
            categories.append(ToolCategory.COMMUNICATION)
        
        if any(kw in task_lower for kw in ["图像", "image", "video", "audio", "media", "生成"]):
            categories.append(ToolCategory.MEDIA)
        
        if any(kw in task_lower for kw in ["数据", "data", "process", "analyze", "统计"]):
            categories.append(ToolCategory.DATA)
        
        if any(kw in task_lower for kw in ["代码", "code", "program", "execute", "run"]):
            categories.append(ToolCategory.AI)
        
        # 默认至少返回常用类别
        if not categories:
            categories = [
                ToolCategory.WEB,
                ToolCategory.FILE,
                ToolCategory.MEMORY,
            ]
        
        return categories
    
    def _generate_config_tips(self, tool_id: str, metrics: ToolMetrics) -> List[str]:
        """生成工具配置建议"""
        tips = []
        
        if metrics.avg_duration > 3.0:
            tips.append("考虑增加超时设置，当前平均执行时间较长")
        
        if metrics.reliability < 0.8:
            tips.append("建议增加错误重试机制以提高可靠性")
        
        if metrics.failure_count > metrics.success_count * 0.2:
            tips.append("失败率较高，建议检查参数配置或更换备选工具")
        
        if metrics.confidence < 0.5:
            tips.append("样本量不足，建议积累更多使用数据后再做优化")
        
        # 基于工具类型的特定建议
        tool_config = self._tool_registry.get(tool_id, {})
        category = tool_config.get("category")
        
        if category == ToolCategory.WEB:
            tips.append("建议设置适当的缓存策略减少重复请求")
        elif category == ToolCategory.MEDIA:
            tips.append("大文件处理建议分段进行以控制内存使用")
        
        return tips if tips else ["当前配置运行良好，继续保持"]
    
    def optimize(
        self,
        goal: OptimizationGoal = OptimizationGoal.BALANCED,
        constraints: Optional[Dict[str, Any]] = None,
    ) -> OptimizationResult:
        """执行完整优化分析"""
        constraints = constraints or {}
        
        improvements = []
        reasoning = []
        
        # 1. 分析使用模式
        patterns = self.analyze_usage_patterns()
        if patterns.get("pattern") == "analyzed":
            reasoning.append(f"分析了最近 {patterns['total_calls']} 次工具调用")
            
            # 检测异常
            for cat_name, rate in patterns.get("category_success_rates", {}).items():
                if rate < 0.7:
                    improvements.append(f"警告: {cat_name} 类别的成功率较低 ({rate:.1%})")
        
        # 2. 找出最佳和最差工具
        all_ranked = self.rank_tools(goal=goal)
        if all_ranked:
            best_tool_id, best_score = all_ranked[0]
            worst_tool_id, worst_score = all_ranked[-1]
            
            best_metrics = self._tool_metrics.get(best_tool_id)
            if best_metrics:
                improvements.append(
                    f"最佳工具: {best_metrics.tool_name} (评分: {best_score:.2f})"
                )
                reasoning.append(
                    f"推荐优先使用 {best_metrics.tool_name} 以获得最佳效果"
                )
            
            if worst_score < 0.5:
                worst_metrics = self._tool_metrics.get(worst_tool_id)
                if worst_metrics:
                    improvements.append(
                        f"注意: {worst_metrics.tool_name} 表现较差 (评分: {worst_score:.2f})，建议使用替代工具"
                    )
        
        # 3. 生成推荐
        recommendations = []
        for tool_id, score in all_ranked[:5]:
            metrics = self._tool_metrics.get(tool_id)
            if metrics:
                recommendations.append(ToolRecommendation(
                    tool_id=tool_id,
                    tool_name=metrics.tool_name,
                    category=metrics.category,
                    score=score,
                    reasoning=self._generate_config_tips(tool_id, metrics),
                    alternatives=[],
                    configuration_tips=[],
                ))
        
        # 4. 生成配置建议
        config_suggestions = {}
        for tool_id, metrics in self._tool_metrics.items():
            if metrics.reliability < 0.8 or metrics.avg_duration > 5.0:
                config_suggestions[tool_id] = {
                    "suggested_timeout": max(10, metrics.avg_duration * 2),
                    "suggested_retries": 3 if metrics.reliability < 0.8 else 1,
                }
        
        return OptimizationResult(
            timestamp=time.time(),
            goal=goal,
            improvements=improvements,
            recommended_tools=recommendations,
            tool_rankings=all_ranked,
            configuration_suggestions=config_suggestions,
            reasoning=reasoning,
        )
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        total_calls = sum(m.total_calls for m in self._tool_metrics.values())
        total_success = sum(m.success_count for m in self._tool_metrics.values())
        total_failure = sum(m.failure_count for m in self._tool_metrics.values())
        
        return {
            "total_registered_tools": len(self._tool_metrics),
            "total_usage_records": len(self._usage_records),
            "total_calls": total_calls,
            "overall_success_rate": total_success / total_calls if total_calls > 0 else 0,
            "overall_failure_rate": total_failure / total_calls if total_calls > 0 else 0,
            "category_count": len(self._category_metrics),
        }


# ============================================================================
# Factory Functions
# ============================================================================

def create_tool_optimizer(memory_manager=None) -> ToolOptimizer:
    """创建工具优化器实例"""
    return ToolOptimizer(memory_manager=memory_manager)
