"""
Hermes Brain - 自我驱动的任务队列系统
Self-Driven Task Queue System

核心特性:
- 优先级队列管理
- 任务依赖解析
- 自动任务生成
- 任务状态追踪
- 失败重试机制
- 并发执行控制
"""

import asyncio
import heapq
import uuid
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, Dict, List, Optional, Set
from collections import defaultdict


class TaskStatus(Enum):
    """任务状态枚举"""
    PENDING = auto()      # 等待中
    READY = auto()       # 就绪(依赖已满足)
    RUNNING = auto()     # 执行中
    COMPLETED = auto()    # 已完成
    FAILED = auto()       # 失败
    CANCELLED = auto()    # 已取消
    RETRYING = auto()     # 重试中


class TaskPriority(Enum):
    """任务优先级 (数字越小优先级越高)"""
    CRITICAL = 0   # 关键任务
    HIGH = 1       # 高优先级
    NORMAL = 2     # 普通优先级
    LOW = 3        # 低优先级
    IDLE = 4       # 空闲任务


@dataclass
class Task:
    """任务数据类"""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    description: str = ""
    priority: TaskPriority = TaskPriority.NORMAL
    status: TaskStatus = TaskStatus.PENDING
    dependencies: Set[str] = field(default_factory=set)  # 依赖的任务ID集合
    dependent_tasks: Set[str] = field(default_factory=set)  # 依赖此任务的任务ID集合
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    result: Any = None
    error: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 3
    execute_fn: Optional[Callable] = None
    context: Dict[str, Any] = field(default_factory=dict)
    tags: Set[str] = field(default_factory=set)
    
    def __lt__(self, other: 'Task') -> bool:
        """用于堆排序比较"""
        return self.priority.value < other.priority.value
    
    @property
    def is_ready(self) -> bool:
        """检查任务是否就绪(无待完成的依赖)"""
        return self.status == TaskStatus.PENDING and not self.dependencies


@dataclass
class TaskEvent:
    """任务事件"""
    task_id: str
    event_type: str  # created, started, completed, failed, retried, cancelled
    timestamp: float = field(default_factory=time.time)
    data: Dict[str, Any] = field(default_factory=dict)


class TaskEventCallback(ABC):
    """任务事件回调抽象类"""
    
    @abstractmethod
    def on_task_event(self, event: TaskEvent):
        """处理任务事件"""
        pass


class TaskQueue:
    """
    自我驱动的任务队列系统
    
    特性:
    - 基于优先级的堆队列
    - 依赖关系管理
    - 自动任务就绪检测
    - 失败重试机制
    - 事件订阅系统
    - 并发控制
    """
    
    def __init__(self, max_workers: int = 4, max_retries: int = 3):
        self._task_heap: List[Task] = []  # 优先级堆
        self._tasks: Dict[str, Task] = {}  # 任务存储
        self._dependency_graph: Dict[str, Set[str]] = defaultdict(set)  # 依赖图: task_id -> 依赖它的任务
        self._event_listeners: List[TaskEventCallback] = []
        self._events: List[TaskEvent] = []  # 事件历史
        
        self._max_workers = max_workers
        self._max_retries = max_retries
        self._running_tasks: Set[str] = set()
        self._lock = asyncio.Lock()
        self._shutdown = False
        
    # ========== 任务管理 ==========
    
    def add_task(
        self,
        name: str,
        execute_fn: Callable,
        description: str = "",
        priority: TaskPriority = TaskPriority.NORMAL,
        dependencies: Optional[List[str]] = None,
        max_retries: Optional[int] = None,
        context: Optional[Dict[str, Any]] = None,
        tags: Optional[Set[str]] = None,
    ) -> str:
        """
        添加新任务到队列
        
        Args:
            name: 任务名称
            execute_fn: 执行函数(可以是async函数)
            description: 任务描述
            priority: 优先级
            dependencies: 依赖的任务ID列表
            max_retries: 最大重试次数
            context: 上下文数据
            tags: 任务标签
            
        Returns:
            任务ID
        """
        task_id = str(uuid.uuid4())[:8]
        
        task = Task(
            id=task_id,
            name=name,
            description=description,
            priority=priority,
            execute_fn=execute_fn,
            max_retries=max_retries or self._max_retries,
            context=context or {},
            tags=tags or set(),
        )
        
        # 设置依赖关系
        if dependencies:
            for dep_id in dependencies:
                task.dependencies.add(dep_id)
                self._dependency_graph[dep_id].add(task_id)
        
        self._tasks[task_id] = task
        heapq.heappush(self._task_heap, task)
        
        self._emit_event(TaskEvent(task_id, "created", data={"name": name, "priority": priority.name}))
        
        # 检查是否有新任务就绪
        self._check_dependencies()
        
        return task_id
    
    def get_task(self, task_id: str) -> Optional[Task]:
        """获取任务"""
        return self._tasks.get(task_id)
    
    def get_all_tasks(self) -> List[Task]:
        """获取所有任务"""
        return list(self._tasks.values())
    
    def get_tasks_by_status(self, status: TaskStatus) -> List[Task]:
        """按状态获取任务"""
        return [t for t in self._tasks.values() if t.status == status]
    
    def get_tasks_by_tag(self, tag: str) -> List[Task]:
        """按标签获取任务"""
        return [t for t in self._tasks.values() if tag in t.tags]
    
    def cancel_task(self, task_id: str) -> bool:
        """取消任务"""
        task = self._tasks.get(task_id)
        if not task:
            return False
        
        if task.status in (TaskStatus.COMPLETED, TaskStatus.RUNNING):
            return False
        
        task.status = TaskStatus.CANCELLED
        self._emit_event(TaskEvent(task_id, "cancelled"))
        
        # 通知依赖此任务的任务
        self._notify_dependent_tasks(task_id)
        
        return True
    
    def retry_task(self, task_id: str) -> bool:
        """重试失败任务"""
        task = self._tasks.get(task_id)
        if not task or task.status != TaskStatus.FAILED:
            return False
        
        if task.retry_count >= task.max_retries:
            return False
        
        task.status = TaskStatus.RETRYING
        task.retry_count += 1
        task.error = None
        task.execute_fn = None  # 需要重新设置
        heapq.heappush(self._task_heap, task)
        
        self._emit_event(TaskEvent(task_id, "retried", data={"retry_count": task.retry_count}))
        return True
    
    # ========== 执行控制 ==========
    
    async def run(self, task_id: str) -> Any:
        """执行单个任务"""
        task = self._tasks.get(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")
        
        if task.status == TaskStatus.RUNNING:
            raise ValueError(f"Task {task_id} is already running")
        
        if task.status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED):
            raise ValueError(f"Task {task_id} cannot run (status: {task.status})")
        
        # 检查依赖
        if task.dependencies:
            unmet = self._get_unmet_dependencies(task_id)
            if unmet:
                raise ValueError(f"Task {task_id} has unmet dependencies: {unmet}")
        
        task.status = TaskStatus.RUNNING
        task.started_at = time.time()
        self._running_tasks.add(task_id)
        
        self._emit_event(TaskEvent(task_id, "started"))
        
        try:
            result = task.execute_fn(task.context) if task.execute_fn else None
            
            # 支持async函数
            if asyncio.iscoroutine(result):
                result = await result
            
            task.result = result
            task.status = TaskStatus.COMPLETED
            task.completed_at = time.time()
            
            self._emit_event(TaskEvent(task_id, "completed", data={"result": str(result)[:100]}))
            
            # 通知依赖此任务的任务
            self._notify_dependent_tasks(task_id)
            
            return result
            
        except Exception as e:
            task.error = str(e)
            task.status = TaskStatus.FAILED
            task.completed_at = time.time()
            
            self._emit_event(TaskEvent(task_id, "failed", data={"error": str(e)}))
            
            raise
            
        finally:
            self._running_tasks.discard(task_id)
    
    async def run_until_complete(self, timeout: Optional[float] = None) -> Dict[str, Any]:
        """
        运行队列直到所有任务完成
        
        Args:
            timeout: 超时时间(秒)
            
        Returns:
            执行结果统计
        """
        start_time = time.time()
        completed_count = 0
        failed_count = 0
        
        while True:
            if self._shutdown:
                break
            
            # 检查超时
            if timeout and (time.time() - start_time) > timeout:
                break
            
            # 获取就绪任务
            ready_task = self._get_next_ready_task()
            if not ready_task:
                # 检查是否还有运行中的任务
                if not self._running_tasks:
                    break
                await asyncio.sleep(0.1)
                continue
            
            try:
                await self.run(ready_task.id)
                completed_count += 1
            except Exception as e:
                failed_count += 1
            
            # 控制并发
            while len(self._running_tasks) >= self._max_workers:
                await asyncio.sleep(0.1)
        
        return {
            "completed": completed_count,
            "failed": failed_count,
            "total": len(self._tasks),
            "elapsed": time.time() - start_time,
        }
    
    def shutdown(self):
        """关闭队列"""
        self._shutdown = True
    
    # ========== 依赖管理 ==========
    
    def add_dependency(self, task_id: str, depends_on: str) -> bool:
        """添加任务依赖"""
        task = self._tasks.get(task_id)
        dep_task = self._tasks.get(depends_on)
        
        if not task or not dep_task:
            return False
        
        if task_id == depends_on:
            return False
        
        task.dependencies.add(depends_on)
        self._dependency_graph[depends_on].add(task_id)
        
        self._check_dependencies()
        return True
    
    def remove_dependency(self, task_id: str, depends_on: str) -> bool:
        """移除任务依赖"""
        task = self._tasks.get(task_id)
        if not task:
            return False
        
        if depends_on in task.dependencies:
            task.dependencies.discard(depends_on)
            self._dependency_graph[depends_on].discard(task_id)
            
            self._check_dependencies()
            return True
        return False
    
    def _get_unmet_dependencies(self, task_id: str) -> Set[str]:
        """获取未满足的依赖"""
        task = self._tasks.get(task_id)
        if not task:
            return set()
        
        unmet = set()
        for dep_id in task.dependencies:
            dep_task = self._tasks.get(dep_id)
            if not dep_task or dep_task.status != TaskStatus.COMPLETED:
                unmet.add(dep_id)
        return unmet
    
    def _notify_dependent_tasks(self, completed_task_id: str):
        """通知依赖完成的任务"""
        dependent_ids = self._dependency_graph.get(completed_task_id, set())
        for task_id in dependent_ids:
            task = self._tasks.get(task_id)
            if task and task.status == TaskStatus.PENDING:
                # 移除已完成的依赖
                task.dependencies.discard(completed_task_id)
                
                # 检查是否所有依赖都已满足
                if not task.dependencies:
                    self._emit_event(TaskEvent(task_id, "ready"))
    
    def _check_dependencies(self):
        """检查并更新所有任务的依赖状态"""
        for task in self._tasks.values():
            if task.status == TaskStatus.PENDING and not task.dependencies:
                self._emit_event(TaskEvent(task.id, "ready"))
    
    # ========== 队列操作 ==========
    
    def _get_next_ready_task(self) -> Optional[Task]:
        """获取下一个就绪任务(优先级最高)"""
        while self._task_heap:
            task = heapq.heappop(self._task_heap)
            if task.status == TaskStatus.PENDING and not task.dependencies:
                return task
        return None
    
    def get_ready_tasks(self) -> List[Task]:
        """获取所有就绪任务"""
        return [t for t in self._tasks.values() if t.is_ready]
    
    def get_queue_stats(self) -> Dict[str, Any]:
        """获取队列统计信息"""
        status_counts = defaultdict(int)
        for task in self._tasks.values():
            status_counts[task.status.name] += 1
        
        return {
            "total": len(self._tasks),
            "running": len(self._running_tasks),
            "status_counts": dict(status_counts),
            "ready": len(self.get_ready_tasks()),
            "max_workers": self._max_workers,
        }
    
    # ========== 事件系统 ==========
    
    def subscribe(self, listener: TaskEventCallback):
        """订阅任务事件"""
        self._event_listeners.append(listener)
    
    def unsubscribe(self, listener: TaskEventCallback):
        """取消订阅"""
        if listener in self._event_listeners:
            self._event_listeners.remove(listener)
    
    def _emit_event(self, event: TaskEvent):
        """发送事件"""
        self._events.append(event)
        for listener in self._event_listeners:
            try:
                listener.on_task_event(event)
            except Exception:
                pass
    
    def get_events(self, task_id: Optional[str] = None) -> List[TaskEvent]:
        """获取事件历史"""
        if task_id:
            return [e for e in self._events if e.task_id == task_id]
        return self._events.copy()
    
    def clear_completed(self) -> int:
        """清理已完成任务"""
        completed = [
            tid for tid, t in self._tasks.items()
            if t.status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED)
        ]
        for tid in completed:
            del self._tasks[tid]
        return len(completed)


# ========== 便捷函数 ==========

def create_task_queue(max_workers: int = 4, max_retries: int = 3) -> TaskQueue:
    """创建任务队列实例"""
    return TaskQueue(max_workers=max_workers, max_retries=max_retries)
