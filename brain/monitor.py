"""
Hermes Brain - 自我监控系统
Self-Monitoring System

核心功能:
- 运行状态监控
- 性能指标追踪
- 健康检查与预警
- 资源使用监控
- 异常行为检测
- 自我调节建议

设计原则:
- 实时性: 持续监控系统状态
- 准确性: 精确反映系统健康状况
- 预防性: 及时发现潜在问题
- 可解释性: 提供清晰的诊断信息
"""

from __future__ import annotations

import json
import time
import uuid
import threading
from collections import defaultdict, deque
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False


# ============================================================================
# Enums and Data Classes
# ============================================================================

class HealthStatus(Enum):
    """健康状态枚举"""
    HEALTHY = auto()       # 健康
    WARNING = auto()       # 警告
    DEGRADED = auto()      # 性能降级
    CRITICAL = auto()       # 严重/临界
    UNKNOWN = auto()        # 未知


class MetricType(Enum):
    """指标类型"""
    COUNTER = auto()       # 计数器
    GAUGE = auto()         # 瞬时值
    HISTOGRAM = auto()     # 直方图
    RATE = auto()          # 速率


class AlertLevel(Enum):
    """告警级别"""
    INFO = auto()          # 信息
    WARNING = auto()        # 警告
    ERROR = auto()         # 错误
    CRITICAL = auto()      # 严重


@dataclass
class MetricPoint:
    """指标数据点"""
    timestamp: float
    value: float
    labels: Dict[str, str] = field(default_factory=dict)


@dataclass
class Alert:
    """告警信息"""
    id: str
    level: AlertLevel
    title: str
    message: str
    timestamp: float
    source: str
    metric_name: str
    metric_value: float
    threshold: float
    acknowledged: bool = False
    resolved: bool = False
    resolved_at: Optional[float] = None


@dataclass
class HealthCheck:
    """健康检查结果"""
    component: str
    status: HealthStatus
    message: str
    details: Dict[str, Any]
    timestamp: float


@dataclass
class MonitorMetrics:
    """监控指标"""
    # 系统资源
    cpu_usage: float = 0.0
    memory_usage: float = 0.0
    memory_available: float = 0.0
    disk_usage: float = 0.0
    
    # 性能指标
    active_tasks: int = 0
    completed_tasks: int = 0
    failed_tasks: int = 0
    avg_task_duration: float = 0.0
    
    # 健康指标
    health_score: float = 1.0  # 0.0-1.0
    uptime: float = 0.0
    
    # 队列指标
    queue_size: int = 0
    queue_wait_time: float = 0.0


@dataclass
class SystemSnapshot:
    """系统快照"""
    timestamp: float
    health_status: HealthStatus
    metrics: MonitorMetrics
    active_alerts: List[Alert]
    recent_health_checks: List[HealthCheck]


# ============================================================================
# Threshold Manager (阈值管理器)
# ============================================================================

class ThresholdManager:
    """管理监控阈值"""
    
    DEFAULT_THRESHOLDS = {
        "cpu_usage": {"warning": 70.0, "critical": 90.0},
        "memory_usage": {"warning": 75.0, "critical": 90.0},
        "disk_usage": {"warning": 80.0, "critical": 95.0},
        "task_failure_rate": {"warning": 0.15, "critical": 0.30},
        "avg_task_duration": {"warning": 60.0, "critical": 120.0},
        "queue_size": {"warning": 50, "critical": 100},
        "health_score": {"warning": 0.6, "critical": 0.3},
    }
    
    def __init__(self, custom_thresholds: Optional[Dict[str, Dict[str, float]]] = None):
        self._thresholds = self.DEFAULT_THRESHOLDS.copy()
        if custom_thresholds:
            self._thresholds.update(custom_thresholds)
    
    def get_threshold(self, metric_name: str) -> Tuple[float, float]:
        """获取阈值 (warning, critical)"""
        thresholds = self._thresholds.get(metric_name, {"warning": 70.0, "critical": 90.0})
        return thresholds["warning"], thresholds["critical"]
    
    def evaluate(self, metric_name: str, value: float) -> HealthStatus:
        """评估指标状态"""
        warning, critical = self.get_threshold(metric_name)
        
        # 特殊处理: health_score 越低越差
        if metric_name == "health_score":
            if value <= critical:
                return HealthStatus.CRITICAL
            elif value <= warning:
                return HealthStatus.WARNING
            return HealthStatus.HEALTHY
        
        # 其他指标: 越高越差
        if value >= critical:
            return HealthStatus.CRITICAL
        elif value >= warning:
            return HealthStatus.WARNING
        return HealthStatus.HEALTHY
    
    def set_threshold(self, metric_name: str, warning: float, critical: float):
        """设置阈值"""
        self._thresholds[metric_name] = {"warning": warning, "critical": critical}


# ============================================================================
# Self Monitor (自我监控器)
# ============================================================================

class SelfMonitor:
    """
    自我监控器 - 监控自身运行状态和性能
    
    功能:
    - 系统资源监控 (CPU, 内存, 磁盘)
    - 任务性能追踪
    - 健康检查与预警
    - 异常检测
    - 自我调节建议
    """
    
    def __init__(
        self,
        memory_manager=None,
        task_queue=None,
        check_interval: float = 30.0,
    ):
        self._memory = memory_manager
        self._task_queue = task_queue
        self._check_interval = check_interval
        
        # 指标存储
        self._metrics_history: Dict[str, deque] = defaultdict(
            lambda: deque(maxlen=100)
        )
        self._health_checks: Dict[str, HealthCheck] = {}
        self._alerts: Dict[str, Alert] = {}
        self._alert_history: List[Alert] = []
        
        # 状态
        self._start_time = time.time()
        self._last_check_time = time.time()
        self._lock = threading.RLock()
        
        # 阈值管理
        self._threshold_manager = ThresholdManager()
        
        # 回调函数
        self._alert_callbacks: List[Callable[[Alert], None]] = []
        
        # 监控的组件
        self._monitored_components: Set[str] = {
            "system",
            "tasks",
            "memory",
            "queue",
            "learning",
        }
    
    # ========== 指标收集 ==========
    
    def record_metric(
        self,
        name: str,
        value: float,
        metric_type: MetricType = MetricType.GAUGE,
        labels: Optional[Dict[str, str]] = None,
    ):
        """记录指标"""
        point = MetricPoint(
            timestamp=time.time(),
            value=value,
            labels=labels or {},
        )
        self._metrics_history[name].append(point)
    
    def record_task_start(self, task_id: str):
        """记录任务开始"""
        self.record_metric(
            f"task_active",
            1.0,
            MetricType.COUNTER,
            {"task_id": task_id, "action": "start"}
        )
    
    def record_task_complete(self, task_id: str, duration: float, success: bool):
        """记录任务完成"""
        self.record_metric(
            f"task_duration",
            duration,
            MetricType.HISTOGRAM,
            {"task_id": task_id, "success": str(success)}
        )
        self.record_metric(
            f"task_completed",
            1.0,
            MetricType.COUNTER,
            {"task_id": task_id, "success": str(success)}
        )
    
    def record_error(self, error_type: str, context: str = ""):
        """记录错误"""
        self.record_metric(
            f"error",
            1.0,
            MetricType.COUNTER,
            {"type": error_type, "context": context}
        )
    
    # ========== 系统指标收集 ==========
    
    def collect_system_metrics(self) -> Dict[str, float]:
        """收集系统指标"""
        metrics = {}
        
        if not HAS_PSUTIL:
            metrics["cpu_usage"] = 0.0
            metrics["memory_usage"] = 0.0
            metrics["memory_available"] = 0.0
            metrics["disk_usage"] = 0.0
            return metrics
        
        try:
            # CPU使用率
            metrics["cpu_usage"] = psutil.cpu_percent(interval=0.1)
            
            # 内存使用
            mem = psutil.virtual_memory()
            metrics["memory_usage"] = mem.percent
            metrics["memory_available"] = mem.available / (1024**3)  # GB
            
            # 磁盘使用
            disk = psutil.disk_usage("/")
            metrics["disk_usage"] = disk.percent
            
        except Exception as e:
            metrics["cpu_usage"] = 0.0
            metrics["memory_usage"] = 0.0
            metrics["memory_available"] = 0.0
            metrics["disk_usage"] = 0.0
        
        return metrics
    
    def collect_task_metrics(self) -> Dict[str, Any]:
        """收集任务相关指标"""
        metrics = {}
        
        if self._task_queue:
            metrics["queue_size"] = len(self._task_queue._task_heap)
            metrics["active_tasks"] = len(self._task_queue._running_tasks)
        else:
            metrics["queue_size"] = 0
            metrics["active_tasks"] = 0
        
        # 从指标历史计算任务统计
        completed = self._metrics_history.get("task_completed", deque())
        if completed:
            recent = [p for p in completed if time.time() - p.timestamp < 3600]
            success_recent = [p for p in recent if p.labels.get("success") == "True"]
            metrics["completed_last_hour"] = len(success_recent)
            metrics["failed_last_hour"] = len(recent) - len(success_recent)
        
        return metrics
    
    def collect_all_metrics(self) -> MonitorMetrics:
        """收集所有监控指标"""
        now = time.time()
        self._last_check_time = now
        
        system_metrics = self.collect_system_metrics()
        task_metrics = self.collect_task_metrics()
        
        # 计算健康分数
        health_score = self._calculate_health_score(system_metrics, task_metrics)
        
        return MonitorMetrics(
            cpu_usage=system_metrics.get("cpu_usage", 0.0),
            memory_usage=system_metrics.get("memory_usage", 0.0),
            memory_available=system_metrics.get("memory_available", 0.0),
            disk_usage=system_metrics.get("disk_usage", 0.0),
            active_tasks=task_metrics.get("active_tasks", 0),
            queue_size=task_metrics.get("queue_size", 0),
            completed_tasks=task_metrics.get("completed_last_hour", 0),
            failed_tasks=task_metrics.get("failed_last_hour", 0),
            health_score=health_score,
            uptime=now - self._start_time,
        )
    
    def _calculate_health_score(
        self,
        system_metrics: Dict[str, float],
        task_metrics: Dict[str, Any],
    ) -> float:
        """计算健康分数"""
        score = 1.0
        
        # CPU影响
        cpu = system_metrics.get("cpu_usage", 0)
        if cpu > 90:
            score -= 0.3
        elif cpu > 70:
            score -= 0.15
        
        # 内存影响
        mem = system_metrics.get("memory_usage", 0)
        if mem > 90:
            score -= 0.3
        elif mem > 75:
            score -= 0.15
        
        # 任务失败率影响
        completed = task_metrics.get("completed_last_hour", 0)
        failed = task_metrics.get("failed_last_hour", 0)
        total = completed + failed
        if total > 0:
            failure_rate = failed / total
            if failure_rate > 0.3:
                score -= 0.3
            elif failure_rate > 0.15:
                score -= 0.15
        
        return max(0.0, min(1.0, score))
    
    # ========== 健康检查 ==========
    
    def check_health(self) -> HealthStatus:
        """执行健康检查"""
        metrics = self.collect_all_metrics()
        
        # 检查各项指标
        worst_status = HealthStatus.HEALTHY
        
        # CPU检查
        cpu_status = self._threshold_manager.evaluate("cpu_usage", metrics.cpu_usage)
        worst_status = self._get_worst_status(worst_status, cpu_status)
        
        # 内存检查
        mem_status = self._threshold_manager.evaluate("memory_usage", metrics.memory_usage)
        worst_status = self._get_worst_status(worst_status, mem_status)
        
        # 健康分数检查
        health_status = self._threshold_manager.evaluate("health_score", metrics.health_score)
        worst_status = self._get_worst_status(worst_status, health_status)
        
        return worst_status
    
    def _get_worst_status(self, s1: HealthStatus, s2: HealthStatus) -> HealthStatus:
        """获取较严重的状态"""
        priority = {
            HealthStatus.HEALTHY: 0,
            HealthStatus.WARNING: 1,
            HealthStatus.DEGRADED: 2,
            HealthStatus.CRITICAL: 3,
            HealthStatus.UNKNOWN: 4,
        }
        return s1 if priority[s1] >= priority[s2] else s2
    
    def run_health_checks(self) -> List[HealthCheck]:
        """运行所有健康检查"""
        checks = []
        metrics = self.collect_all_metrics()
        
        # 系统资源检查
        cpu_status = self._threshold_manager.evaluate("cpu_usage", metrics.cpu_usage)
        checks.append(HealthCheck(
            component="cpu",
            status=cpu_status,
            message=self._get_status_message("CPU", cpu_status, metrics.cpu_usage),
            details={"usage": metrics.cpu_usage},
            timestamp=time.time(),
        ))
        
        # 内存检查
        mem_status = self._threshold_manager.evaluate("memory_usage", metrics.memory_usage)
        checks.append(HealthCheck(
            component="memory",
            status=mem_status,
            message=self._get_status_message("内存", mem_status, metrics.memory_usage),
            details={
                "usage": metrics.memory_usage,
                "available_gb": metrics.memory_available,
            },
            timestamp=time.time(),
        ))
        
        # 磁盘检查
        disk_status = self._threshold_manager.evaluate("disk_usage", metrics.disk_usage)
        checks.append(HealthCheck(
            component="disk",
            status=disk_status,
            message=self._get_status_message("磁盘", disk_status, metrics.disk_usage),
            details={"usage": metrics.disk_usage},
            timestamp=time.time(),
        ))
        
        # 任务队列检查
        queue_status = self._threshold_manager.evaluate("queue_size", metrics.queue_size)
        checks.append(HealthCheck(
            component="task_queue",
            status=queue_status,
            message=f"队列大小: {metrics.queue_size}",
            details={"queue_size": metrics.queue_size, "active": metrics.active_tasks},
            timestamp=time.time(),
        ))
        
        # 健康分数检查
        health_status = self._threshold_manager.evaluate("health_score", metrics.health_score)
        checks.append(HealthCheck(
            component="overall",
            status=health_status,
            message=f"健康分数: {metrics.health_score:.2%}",
            details={"health_score": metrics.health_score},
            timestamp=time.time(),
        ))
        
        # 保存检查结果
        for check in checks:
            self._health_checks[check.component] = check
        
        # 检查是否需要生成告警
        self._evaluate_alerts(checks, metrics)
        
        return checks
    
    def _get_status_message(self, component: str, status: HealthStatus, value: float) -> str:
        """获取状态消息"""
        if status == HealthStatus.HEALTHY:
            return f"{component}使用率: {value:.1f}% - 正常"
        elif status == HealthStatus.WARNING:
            return f"{component}使用率: {value:.1f}% - 警告"
        elif status == HealthStatus.CRITICAL:
            return f"{component}使用率: {value:.1f}% - 严重"
        return f"{component}状态未知"
    
    def _evaluate_alerts(self, checks: List[HealthCheck], metrics: MonitorMetrics):
        """评估是否需要生成告警"""
        for check in checks:
            if check.status in (HealthStatus.WARNING, HealthStatus.CRITICAL):
                # 检查是否已有未解决的同类告警
                existing = self._find_active_alert(check.component)
                
                if not existing:
                    alert = self._create_alert_from_check(check, metrics)
                    self._alerts[alert.id] = alert
                    self._alert_history.append(alert)
                    self._trigger_alert_callbacks(alert)
    
    def _find_active_alert(self, component: str) -> Optional[Alert]:
        """查找组件的活跃告警"""
        for alert in self._alerts.values():
            if alert.source == component and not alert.resolved:
                return alert
        return None
    
    def _create_alert_from_check(self, check: HealthCheck, metrics: MonitorMetrics) -> Alert:
        """从健康检查创建告警"""
        alert_id = str(uuid.uuid4())[:8]
        
        level = AlertLevel.WARNING if check.status == HealthStatus.WARNING else AlertLevel.CRITICAL
        
        threshold_warn, threshold_crit = self._threshold_manager.get_threshold(
            check.component
        )
        
        return Alert(
            id=alert_id,
            level=level,
            title=f"{check.component.upper()} {check.status.name}",
            message=check.message,
            timestamp=time.time(),
            source=check.component,
            metric_name=check.component,
            metric_value=check.details.get("usage", 0),
            threshold=threshold_crit,
        )
    
    # ========== 告警管理 ==========
    
    def get_active_alerts(self) -> List[Alert]:
        """获取活跃告警"""
        return [a for a in self._alerts.values() if not a.resolved]
    
    def acknowledge_alert(self, alert_id: str) -> bool:
        """确认告警"""
        if alert_id in self._alerts:
            self._alerts[alert_id].acknowledged = True
            return True
        return False
    
    def resolve_alert(self, alert_id: str) -> bool:
        """解决告警"""
        if alert_id in self._alerts:
            alert = self._alerts[alert_id]
            alert.resolved = True
            alert.resolved_at = time.time()
            return True
        return False
    
    def register_alert_callback(self, callback: Callable[[Alert], None]):
        """注册告警回调"""
        self._alert_callbacks.append(callback)
    
    def _trigger_alert_callbacks(self, alert: Alert):
        """触发告警回调"""
        for callback in self._alert_callbacks:
            try:
                callback(alert)
            except Exception:
                pass
    
    # ========== 自我调节建议 ==========
    
    def get_self_tuning_suggestions(self) -> List[str]:
        """获取自我调节建议"""
        suggestions = []
        metrics = self.collect_all_metrics()
        
        # CPU建议
        if metrics.cpu_usage > 80:
            suggestions.append("CPU使用率过高，建议减少并发任务数量")
        elif metrics.cpu_usage > 60:
            suggestions.append("CPU使用率偏高，可考虑优化任务调度")
        
        # 内存建议
        if metrics.memory_usage > 85:
            suggestions.append("内存使用率过高，建议清理不必要的缓存")
        elif metrics.memory_usage > 70:
            suggestions.append("内存使用率偏高，可考虑减少任务队列长度")
        
        # 任务建议
        if metrics.failed_tasks > metrics.completed_tasks * 0.2:
            suggestions.append("任务失败率较高，建议检查任务执行逻辑")
        
        # 健康分数建议
        if metrics.health_score < 0.5:
            suggestions.append("系统健康状况不佳，建议进行全面检查")
        elif metrics.health_score < 0.7:
            suggestions.append("系统健康状况一般，建议关注资源使用")
        
        return suggestions if suggestions else ["系统运行正常，无需特别调整"]
    
    # ========== 快照与报告 ==========
    
    def take_snapshot(self) -> SystemSnapshot:
        """获取系统快照"""
        metrics = self.collect_all_metrics()
        health_status = self.check_health()
        active_alerts = self.get_active_alerts()
        
        return SystemSnapshot(
            timestamp=time.time(),
            health_status=health_status,
            metrics=metrics,
            active_alerts=active_alerts,
            recent_health_checks=list(self._health_checks.values())[-10:],
        )
    
    def get_metrics_history(
        self,
        metric_name: str,
        since: float = None,
        limit: int = 100,
    ) -> List[MetricPoint]:
        """获取指标历史"""
        history = self._metrics_history.get(metric_name, deque())
        
        if since:
            history = [p for p in history if p.timestamp >= since]
        
        return list(history)[-limit:]
    
    def get_summary(self) -> Dict[str, Any]:
        """获取监控摘要"""
        metrics = self.collect_all_metrics()
        health_status = self.check_health()
        active_alerts = self.get_active_alerts()
        
        return {
            "status": health_status.name,
            "health_score": f"{metrics.health_score:.1%}",
            "uptime_seconds": int(metrics.uptime),
            "cpu_usage": f"{metrics.cpu_usage:.1f}%",
            "memory_usage": f"{metrics.memory_usage:.1f}%",
            "active_alerts": len(active_alerts),
            "queue_size": metrics.queue_size,
            "suggestions": self.get_self_tuning_suggestions(),
        }


# ============================================================================
# Factory Functions
# ============================================================================

def create_self_monitor(
    memory_manager=None,
    task_queue=None,
    check_interval: float = 30.0,
) -> SelfMonitor:
    """创建自我监控器实例"""
    return SelfMonitor(
        memory_manager=memory_manager,
        task_queue=task_queue,
        check_interval=check_interval,
    )
