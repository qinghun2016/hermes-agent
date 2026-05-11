"""
Hermes Brain - 三层记忆管理系统
Three-Tier Memory Management System

短期记忆 (Short-Term): 当前会话上下文，快速过期
长期记忆 (Long-Term): 持久化知识存储，语义检索
经验记忆 (Experience): 成功/失败模式提取，学习进化

核心设计:
- 短期记忆: 基于TTL的滑动窗口，存储当前会话状态
- 长期记忆: 分层索引的持久化存储，支持语义搜索
- 经验记忆: 基于经验池的动态学习，提取成功模式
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

class MemoryPriority(Enum):
    """记忆优先级"""
    CRITICAL = 0  # 关键信息 (绝对不能丢失)
    HIGH = 1     # 高优先级
    NORMAL = 2   # 普通
    LOW = 3      # 低优先级
    DISCARDABLE = 4  # 可丢弃


class ExperienceType(Enum):
    """经验类型"""
    SUCCESS = auto()      # 成功经验
    FAILURE = auto()      # 失败教训
    PATTERN = auto()      # 行为模式
    INSIGHT = auto()      # 领悟洞察


@dataclass
class ShortTermEntry:
    """短期记忆条目"""
    id: str
    content: str
    timestamp: float
    ttl: float  # 生存时间(秒)
    priority: MemoryPriority
    tags: Set[str] = field(default_factory=set)
    access_count: int = 0
    last_access: float = 0.0
    
    def is_expired(self, now: float = None) -> bool:
        if now is None:
            now = time.time()
        return (now - self.timestamp) > self.ttl
    
    def touch(self):
        self.access_count += 1
        self.last_access = time.time()


@dataclass
class LongTermEntry:
    """长期记忆条目"""
    id: str
    content: str
    category: str  # 知识类别: fact, preference, skill, convention, etc.
    importance: float  # 0.0-1.0 重要性评分
    created_at: float
    updated_at: float
    access_count: int = 0
    last_access: float = 0.0
    embedding_hint: str = ""  # 用于语义搜索的关键词提示
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def touch(self):
        self.access_count += 1
        self.last_access = time.time()


@dataclass
class ExperienceEntry:
    """经验记忆条目"""
    id: str
    experience_type: ExperienceType
    trigger: str       # 触发情境描述
    action: str        # 执行的动作
    outcome: str      # 结果描述
    success: bool     # 是否成功
    confidence: float  # 置信度 0.0-1.0
    times_used: int = 0
    times_succeeded: int = 0
    times_failed: int = 0
    created_at: float = field(default_factory=time.time)
    last_used: float = 0.0
    success_rate: float = 0.0
    tags: Set[str] = field(default_factory=set)
    parent_id: Optional[str] = None  # 关联的其他经验ID
    
    def update_success_rate(self):
        total = self.times_succeeded + self.times_failed
        if total > 0:
            self.success_rate = self.times_succeeded / total
    
    def record_outcome(self, success: bool):
        self.times_used += 1
        self.last_used = time.time()
        if success:
            self.times_succeeded += 1
        else:
            self.times_failed += 1
        self.update_success_rate()
        
        # 动态调整置信度
        if self.success_rate >= 0.9 and self.times_used >= 3:
            self.confidence = min(1.0, self.confidence + 0.05)
        elif self.success_rate < 0.5 and self.times_used >= 2:
            self.confidence = max(0.1, self.confidence - 0.1)


@dataclass
class MemoryStats:
    """记忆系统统计"""
    short_term_count: int = 0
    short_term_capacity: int = 0
    long_term_count: int = 0
    experience_count: int = 0
    experience_success_rate: float = 0.0
    total_recall_hits: int = 0
    total_recall_misses: int = 0


# ============================================================================
# Short-Term Memory (短期记忆)
# ============================================================================

class ShortTermMemory:
    """
    短期记忆 - 当前会话上下文管理
    
    特性:
    - TTL-based expiration (生存时间过期)
    - Priority-based retention (优先级保留)
    - Access frequency boost (访问频率提升)
    - Sliding window (滑动窗口)
    """
    
    def __init__(
        self,
        max_entries: int = 50,
        default_ttl: float = 300.0,  # 5分钟默认TTL
        critical_ttl: float = 3600.0,  # 关键信息1小时
    ):
        self._entries: Dict[str, ShortTermEntry] = {}
        self._heap: List[Tuple[float, str]] = []  # (expiry_time, id)
        self._max_entries = max_entries
        self._default_ttl = default_ttl
        self._critical_ttl = critical_ttl
        self._lock = threading.RLock()
        self._access_order: Dict[str, int] = {}  # 用于LRU
        self._access_counter = 0
        
    def add(
        self,
        content: str,
        priority: MemoryPriority = MemoryPriority.NORMAL,
        ttl: float = None,
        tags: Set[str] = None,
    ) -> str:
        """添加短期记忆"""
        with self._lock:
            entry_id = str(uuid.uuid4())[:12]
            now = time.time()
            
            if ttl is None:
                ttl = self._default_ttl if priority != MemoryPriority.CRITICAL else self._critical_ttl
            
            entry = ShortTermEntry(
                id=entry_id,
                content=content,
                timestamp=now,
                ttl=ttl,
                priority=priority,
                tags=tags or set(),
            )
            
            self._entries[entry_id] = entry
            heapq.heappush(self._heap, (now + ttl, entry_id))
            self._access_order[entry_id] = self._access_counter
            self._access_counter += 1
            
            # 容量管理
            self._enforce_capacity()
            
            return entry_id
    
    def get(self, entry_id: str) -> Optional[ShortTermEntry]:
        """获取记忆条目"""
        with self._lock:
            entry = self._entries.get(entry_id)
            if entry:
                now = time.time()
                if entry.is_expired(now):
                    self._remove(entry_id)
                    return None
                entry.touch()
                self._access_order[entry_id] = self._access_counter
                self._access_counter += 1
                return entry
            return None
    
    def search(self, query: str, max_results: int = 5) -> List[ShortTermEntry]:
        """搜索记忆 (基于关键词)"""
        with self._lock:
            self._cleanup_expired()
            
            query_lower = query.lower()
            scored: List[Tuple[float, ShortTermEntry]] = []
            
            for entry in self._entries.values():
                if entry.is_expired():
                    continue
                    
                # 多层评分
                score = 0.0
                
                # 优先级权重
                score += (MemoryPriority.DISCARDABLE.value - entry.priority.value) * 10
                
                # 访问频率
                score += entry.access_count * 2
                
                # 关键词匹配
                content_lower = entry.content.lower()
                if query_lower in content_lower:
                    score += 20
                    # 精确匹配额外加分
                    if content_lower.startswith(query_lower):
                        score += 10
                
                # 标签匹配
                for tag in entry.tags:
                    if query_lower in tag.lower():
                        score += 15
                
                # 时间衰减因子 (越新越好)
                age = time.time() - entry.timestamp
                time_factor = max(0, 1 - age / entry.ttl)
                score += time_factor * 5
                
                scored.append((score, entry))
            
            scored.sort(key=lambda x: x[0], reverse=True)
            return [entry for _, entry in scored[:max_results]]
    
    def get_context(self, max_entries: int = 10) -> str:
        """获取当前会话上下文"""
        with self._lock:
            self._cleanup_expired()
            
            # 按优先级和时间排序
            valid_entries = [
                e for e in self._entries.values()
                if not e.is_expired()
            ]
            
            valid_entries.sort(
                key=lambda e: (e.priority.value, -e.timestamp),
                reverse=False  # 优先级高的在前
            )
            
            context_parts = []
            for entry in valid_entries[:max_entries]:
                age = int(time.time() - entry.timestamp)
                context_parts.append(f"[{entry.priority.name}] ({age}s ago) {entry.content}")
            
            return "\n".join(context_parts) if context_parts else ""
    
    def _remove(self, entry_id: str):
        """移除条目"""
        if entry_id in self._entries:
            del self._entries[entry_id]
        if entry_id in self._access_order:
            del self._access_order[entry_id]
    
    def _cleanup_expired(self):
        """清理过期条目"""
        now = time.time()
        while self._heap:
            expiry, entry_id = self._heap[0]
            if now >= expiry:
                heapq.heappop(self._heap)
                if entry_id in self._entries:
                    del self._entries[entry_id]
            else:
                break
    
    def _enforce_capacity(self):
        """强制容量限制 - 移除最低优先级条目"""
        while len(self._entries) > self._max_entries:
            # 找到最低优先级条目 (LRU)
            lru_id = min(
                self._access_order.keys(),
                key=lambda i: self._access_order[i]
            )
            
            entry = self._entries.get(lru_id)
            if entry and entry.priority == MemoryPriority.CRITICAL:
                # 关键信息不删除，尝试删除其他的
                for eid, e in list(self._entries.items()):
                    if e.priority != MemoryPriority.CRITICAL:
                        lru_id = eid
                        break
            
            self._remove(lru_id)
    
    def clear(self):
        """清空短期记忆"""
        with self._lock:
            self._entries.clear()
            self._heap.clear()
            self._access_order.clear()
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        with self._lock:
            self._cleanup_expired()
            return {
                "count": len(self._entries),
                "capacity": self._max_entries,
                "utilization": f"{len(self._entries)/self._max_entries*100:.1f}%",
            }


# ============================================================================
# Long-Term Memory (长期记忆)
# ============================================================================

class LongTermMemory:
    """
    长期记忆 - 持久化知识存储
    
    特性:
    - 分层索引 (category, importance, recency)
    - 语义搜索 (基于关键词和embedding hint)
    - 重要性衰减 (长期未访问的重要性下降)
    - 持久化存储 (JSON文件)
    """
    
    def __init__(
        self,
        storage_path: Optional[Path] = None,
        max_entries: int = 1000,
    ):
        self._entries: Dict[str, LongTermEntry] = {}
        self._categories: Dict[str, Set[str]] = defaultdict(set)
        self._storage_path = storage_path
        self._max_entries = max_entries
        self._lock = threading.RLock()
        
        if storage_path:
            self._load()
    
    def add(
        self,
        content: str,
        category: str = "general",
        importance: float = 0.5,
        embedding_hint: str = "",
        tags: Set[str] = None,
        metadata: Dict[str, Any] = None,
    ) -> str:
        """添加长期记忆"""
        with self._lock:
            entry_id = str(uuid.uuid4())[:12]
            now = time.time()
            
            entry = LongTermEntry(
                id=entry_id,
                content=content,
                category=category,
                importance=importance,
                created_at=now,
                updated_at=now,
                embedding_hint=embedding_hint or content[:50],
                metadata=metadata or {},
            )
            
            self._entries[entry_id] = entry
            self._categories[category].add(entry_id)
            
            self._save()
            return entry_id
    
    def update(self, entry_id: str, content: str = None, importance: float = None) -> bool:
        """更新记忆"""
        with self._lock:
            entry = self._entries.get(entry_id)
            if not entry:
                return False
            
            if content is not None:
                entry.content = content
            if importance is not None:
                entry.importance = importance
            
            entry.updated_at = time.time()
            self._save()
            return True
    
    def get(self, entry_id: str) -> Optional[LongTermEntry]:
        """获取记忆"""
        with self._lock:
            entry = self._entries.get(entry_id)
            if entry:
                entry.touch()
                self._save()
            return entry
    
    def search(
        self,
        query: str,
        category: str = None,
        max_results: int = 10,
        min_importance: float = 0.0,
    ) -> List[LongTermEntry]:
        """搜索记忆"""
        with self._lock:
            candidates = set()
            
            # 类别过滤
            if category and category in self._categories:
                candidates = self._categories[category].copy()
            else:
                candidates = set(self._entries.keys())
            
            query_lower = query.lower()
            scored: List[Tuple[float, LongTermEntry]] = []
            
            for entry_id in candidates:
                entry = self._entries.get(entry_id)
                if not entry:
                    continue
                
                # 重要性过滤
                if entry.importance < min_importance:
                    continue
                
                score = 0.0
                
                # 重要性权重
                score += entry.importance * 30
                
                # 访问频率
                score += min(entry.access_count, 10) * 2
                
                # 内容匹配
                content_lower = entry.content.lower()
                hint_lower = entry.embedding_hint.lower()
                
                if query_lower in content_lower:
                    score += 30
                if query_lower in hint_lower:
                    score += 20
                
                # 标签匹配
                for tag in entry.metadata.get("tags", []):
                    if query_lower in tag.lower():
                        score += 15
                
                # 类别匹配加分
                if category and entry.category == category:
                    score += 10
                
                if score > 0:
                    scored.append((score, entry))
            
            scored.sort(key=lambda x: x[0], reverse=True)
            return [entry for _, entry in scored[:max_results]]
    
    def get_by_category(self, category: str) -> List[LongTermEntry]:
        """获取某类别的所有记忆"""
        with self._lock:
            entry_ids = self._categories.get(category, set())
            return [
                self._entries[eid]
                for eid in entry_ids
                if eid in self._entries
            ]
    
    def get_all(self, min_importance: float = 0.0) -> List[LongTermEntry]:
        """获取所有记忆 (按重要性排序)"""
        with self._lock:
            entries = [
                e for e in self._entries.values()
                if e.importance >= min_importance
            ]
            entries.sort(key=lambda e: e.importance, reverse=True)
            return entries
    
    def remove(self, entry_id: str) -> bool:
        """删除记忆"""
        with self._lock:
            entry = self._entries.get(entry_id)
            if not entry:
                return False
            
            self._categories[entry.category].discard(entry_id)
            del self._entries[entry_id]
            self._save()
            return True
    
    def _load(self):
        """从文件加载"""
        if not self._storage_path or not self._storage_path.exists():
            return
        
        try:
            data = json.loads(self._storage_path.read_text(encoding="utf-8"))
            
            entries_data = data.get("entries", {})
            for eid, edata in entries_data.items():
                entry = LongTermEntry(
                    id=eid,
                    content=edata["content"],
                    category=edata["category"],
                    importance=edata["importance"],
                    created_at=edata["created_at"],
                    updated_at=edata["updated_at"],
                    access_count=edata.get("access_count", 0),
                    last_access=edata.get("last_access", 0),
                    embedding_hint=edata.get("embedding_hint", ""),
                    metadata=edata.get("metadata", {}),
                )
                self._entries[eid] = entry
                self._categories[entry.category].add(eid)
                
        except (json.JSONDecodeError, KeyError, OSError) as e:
            pass  # 忽略加载错误，使用空状态
    
    def _save(self):
        """保存到文件"""
        if not self._storage_path:
            return
        
        self._storage_path.parent.mkdir(parents=True, exist_ok=True)
        
        entries_data = {}
        for eid, entry in self._entries.items():
            entries_data[eid] = {
                "content": entry.content,
                "category": entry.category,
                "importance": entry.importance,
                "created_at": entry.created_at,
                "updated_at": entry.updated_at,
                "access_count": entry.access_count,
                "last_access": entry.last_access,
                "embedding_hint": entry.embedding_hint,
                "metadata": entry.metadata,
            }
        
        data = {"entries": entries_data}
        
        # 原子写入
        tmp_path = self._storage_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp_path.replace(self._storage_path)
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        with self._lock:
            category_counts = {
                cat: len(ids) 
                for cat, ids in self._categories.items()
            }
            return {
                "total": len(self._entries),
                "capacity": self._max_entries,
                "categories": category_counts,
            }


# ============================================================================
# Experience Memory (经验记忆)
# ============================================================================

class ExperienceMemory:
    """
    经验记忆 - 成功/失败模式提取
    
    特性:
    - 经验池管理
    - 成功率追踪
    - 模式提取
    - 动态置信度调整
    - 经验推荐
    """
    
    def __init__(
        self,
        storage_path: Optional[Path] = None,
        min_confidence: float = 0.3,
        max_experiences: int = 500,
    ):
        self._experiences: Dict[str, ExperienceEntry] = {}
        self._storage_path = storage_path
        self._min_confidence = min_confidence
        self._max_experiences = max_experiences
        self._lock = threading.RLock()
        self._trigger_index: Dict[str, Set[str]] = defaultdict(set)  # 触发词 -> 经验ID
        
        if storage_path:
            self._load()
    
    def add(
        self,
        experience_type: ExperienceType,
        trigger: str,
        action: str,
        outcome: str,
        success: bool,
        confidence: float = 0.5,
        tags: Set[str] = None,
        parent_id: str = None,
    ) -> str:
        """添加经验"""
        with self._lock:
            exp_id = str(uuid.uuid4())[:12]
            
            entry = ExperienceEntry(
                id=exp_id,
                experience_type=experience_type,
                trigger=trigger,
                action=action,
                outcome=outcome,
                success=success,
                confidence=confidence,
                tags=tags or set(),
                parent_id=parent_id,
            )
            
            self._experiences[exp_id] = entry
            self._index_trigger(trigger, exp_id)
            
            self._save()
            return exp_id
    
    def record(
        self,
        trigger: str,
        action: str,
        outcome: str,
        success: bool,
        tags: Set[str] = None,
    ) -> str:
        """记录经验 (便捷方法)"""
        exp_type = ExperienceType.SUCCESS if success else ExperienceType.FAILURE
        return self.add(
            experience_type=exp_type,
            trigger=trigger,
            action=action,
            outcome=outcome,
            success=success,
            tags=tags,
        )
    
    def find_similar(
        self,
        trigger: str,
        max_results: int = 5,
    ) -> List[ExperienceEntry]:
        """查找相似经验"""
        with self._lock:
            trigger_lower = trigger.lower()
            scored: List[Tuple[float, ExperienceEntry]] = []
            
            # 触发词匹配
            for exp_id in self._find_matching_triggers(trigger_lower):
                exp = self._experiences.get(exp_id)
                if not exp or exp.confidence < self._min_confidence:
                    continue
                
                score = exp.confidence * 50
                score += exp.success_rate * 30
                score += exp.times_used * 2
                
                # 精确匹配额外加分
                if trigger_lower in exp.trigger.lower():
                    score += 20
                
                scored.append((score, exp))
            
            # 如果没有触发词匹配，使用内容搜索
            if not scored:
                trigger_words = set(re.findall(r'\w+', trigger_lower))
                for exp in self._experiences.values():
                    if exp.confidence < self._min_confidence:
                        continue
                    
                    exp_words = set(re.findall(r'\w+', exp.trigger.lower()))
                    overlap = trigger_words & exp_words
                    if overlap:
                        score = len(overlap) * 10 + exp.confidence * 20
                        scored.append((score, exp))
            
            scored.sort(key=lambda x: x[0], reverse=True)
            return [exp for _, exp in scored[:max_results]]
    
    def recommend(
        self,
        context: str,
        max_results: int = 3,
    ) -> List[ExperienceEntry]:
        """基于上下文推荐经验"""
        with self._lock:
            similar = self.find_similar(context, max_results=max_results * 2)
            
            # 过滤并排序
            recommendations = []
            for exp in similar:
                if exp.confidence >= self._min_confidence and exp.success_rate >= 0.5:
                    recommendations.append(exp)
            
            # 按综合评分排序
            recommendations.sort(
                key=lambda e: (
                    e.confidence * 0.4 + 
                    e.success_rate * 0.4 + 
                    min(e.times_used / 10, 1.0) * 0.2
                ),
                reverse=True
            )
            
            return recommendations[:max_results]
    
    def update_outcome(self, exp_id: str, success: bool) -> bool:
        """更新经验结果"""
        with self._lock:
            exp = self._experiences.get(exp_id)
            if not exp:
                return False
            
            exp.record_outcome(success)
            self._save()
            return True
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        with self._lock:
            total = len(self._experiences)
            if total == 0:
                return {
                    "total": 0,
                    "avg_confidence": 0.0,
                    "avg_success_rate": 0.0,
                    "by_type": {},
                }
            
            total_confidence = sum(e.confidence for e in self._experiences.values())
            total_success_rate = sum(e.success_rate for e in self._experiences.values())
            
            by_type = defaultdict(lambda: {"count": 0, "success": 0})
            for exp in self._experiences.values():
                by_type[exp.experience_type.name]["count"] += 1
                if exp.success:
                    by_type[exp.experience_type.name]["success"] += 1
            
            return {
                "total": total,
                "avg_confidence": total_confidence / total,
                "avg_success_rate": total_success_rate / total,
                "by_type": dict(by_type),
            }
    
    def _find_matching_triggers(self, trigger: str) -> Set[str]:
        """查找匹配的触发词"""
        words = re.findall(r'\w+', trigger.lower())
        result: Set[str] = set()
        
        for word in words:
            if word in self._trigger_index:
                result.update(self._trigger_index[word])
        
        return result
    
    def _index_trigger(self, trigger: str, exp_id: str):
        """索引触发词"""
        words = re.findall(r'\w+', trigger.lower())
        for word in words:
            if len(word) >= 3:  # 只索引3个字符以上的词
                self._trigger_index[word].add(exp_id)
    
    def _load(self):
        """从文件加载"""
        if not self._storage_path or not self._storage_path.exists():
            return
        
        try:
            data = json.loads(self._storage_path.read_text(encoding="utf-8"))
            
            for eid, edata in data.get("experiences", {}).items():
                exp_type = ExperienceType[edata["experience_type"]]
                entry = ExperienceEntry(
                    id=eid,
                    experience_type=exp_type,
                    trigger=edata["trigger"],
                    action=edata["action"],
                    outcome=edata["outcome"],
                    success=edata["success"],
                    confidence=edata["confidence"],
                    times_used=edata.get("times_used", 0),
                    times_succeeded=edata.get("times_succeeded", 0),
                    times_failed=edata.get("times_failed", 0),
                    created_at=edata.get("created_at", time.time()),
                    last_used=edata.get("last_used", 0),
                    success_rate=edata.get("success_rate", 0.0 if edata["success"] else 1.0),
                    tags=set(edata.get("tags", [])),
                    parent_id=edata.get("parent_id"),
                )
                self._experiences[eid] = entry
                self._index_trigger(entry.trigger, eid)
                
        except (json.JSONDecodeError, KeyError, ValueError, OSError):
            pass
    
    def _save(self):
        """保存到文件"""
        if not self._storage_path:
            return
        
        self._storage_path.parent.mkdir(parents=True, exist_ok=True)
        
        experiences_data = {}
        for eid, exp in self._experiences.items():
            experiences_data[eid] = {
                "experience_type": exp.experience_type.name,
                "trigger": exp.trigger,
                "action": exp.action,
                "outcome": exp.outcome,
                "success": exp.success,
                "confidence": exp.confidence,
                "times_used": exp.times_used,
                "times_succeeded": exp.times_succeeded,
                "times_failed": exp.times_failed,
                "created_at": exp.created_at,
                "last_used": exp.last_used,
                "success_rate": exp.success_rate,
                "tags": list(exp.tags),
                "parent_id": exp.parent_id,
            }
        
        data = {"experiences": experiences_data}
        
        tmp_path = self._storage_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp_path.replace(self._storage_path)


# ============================================================================
# Three-Tier Memory Manager (三层记忆管理器)
# ============================================================================

class ThreeTierMemoryManager:
    """
    三层记忆管理器 - 整合短期/长期/经验记忆
    
    提供统一的接口来管理三层记忆系统，
    处理层间交互和记忆流转。
    """
    
    def __init__(
        self,
        storage_dir: Optional[Path] = None,
        short_term_config: Dict[str, Any] = None,
        long_term_config: Dict[str, Any] = None,
        experience_config: Dict[str, Any] = None,
    ):
        # 存储目录
        if storage_dir is None:
            from hermes_constants import get_hermes_home
            storage_dir = get_hermes_home() / "brain_memory"
        
        self._storage_dir = Path(storage_dir)
        self._storage_dir.mkdir(parents=True, exist_ok=True)
        
        # 短期记忆
        st_config = short_term_config or {}
        self._short_term = ShortTermMemory(
            max_entries=st_config.get("max_entries", 50),
            default_ttl=st_config.get("default_ttl", 300.0),
            critical_ttl=st_config.get("critical_ttl", 3600.0),
        )
        
        # 长期记忆
        lt_config = long_term_config or {}
        self._long_term = LongTermMemory(
            storage_path=self._storage_dir / "long_term.json",
            max_entries=lt_config.get("max_entries", 1000),
        )
        
        # 经验记忆
        exp_config = experience_config or {}
        self._experience = ExperienceMemory(
            storage_path=self._storage_dir / "experience.json",
            min_confidence=exp_config.get("min_confidence", 0.3),
            max_experiences=exp_config.get("max_experiences", 500),
        )
        
        # 统计
        self._stats = MemoryStats()
        self._recall_hits = 0
        self._recall_misses = 0
    
    # -------------------------------------------------------------------------
    # Short-Term Memory API
    # -------------------------------------------------------------------------
    
    def add_short_term(
        self,
        content: str,
        priority: MemoryPriority = MemoryPriority.NORMAL,
        ttl: float = None,
        tags: Set[str] = None,
    ) -> str:
        """添加短期记忆"""
        return self._short_term.add(content, priority, ttl, tags)
    
    def get_short_term(self, entry_id: str) -> Optional[ShortTermEntry]:
        """获取短期记忆"""
        return self._short_term.get(entry_id)
    
    def search_short_term(self, query: str, max_results: int = 5) -> List[ShortTermEntry]:
        """搜索短期记忆"""
        return self._short_term.search(query, max_results)
    
    def get_session_context(self, max_entries: int = 10) -> str:
        """获取会话上下文"""
        return self._short_term.get_context(max_entries)
    
    # -------------------------------------------------------------------------
    # Long-Term Memory API
    # -------------------------------------------------------------------------
    
    def add_long_term(
        self,
        content: str,
        category: str = "general",
        importance: float = 0.5,
        tags: Set[str] = None,
    ) -> str:
        """添加长期记忆"""
        return self._long_term.add(
            content=content,
            category=category,
            importance=importance,
            tags=tags,
        )
    
    def update_long_term(
        self,
        entry_id: str,
        content: str = None,
        importance: float = None,
    ) -> bool:
        """更新长期记忆"""
        return self._long_term.update(entry_id, content, importance)
    
    def search_long_term(
        self,
        query: str,
        category: str = None,
        max_results: int = 10,
    ) -> List[LongTermEntry]:
        """搜索长期记忆"""
        results = self._long_term.search(query, category, max_results)
        
        # 记录命中/未命中
        if results:
            self._recall_hits += 1
        else:
            self._recall_misses += 1
        
        return results
    
    def get_long_term_category(self, category: str) -> List[LongTermEntry]:
        """获取类别的所有记忆"""
        return self._long_term.get_by_category(category)
    
    # -------------------------------------------------------------------------
    # Experience Memory API
    # -------------------------------------------------------------------------
    
    def record_experience(
        self,
        trigger: str,
        action: str,
        outcome: str,
        success: bool,
        tags: Set[str] = None,
    ) -> str:
        """记录经验"""
        return self._experience.record(trigger, action, outcome, success, tags)
    
    def find_experiences(
        self,
        context: str,
        max_results: int = 5,
    ) -> List[ExperienceEntry]:
        """查找相似经验"""
        return self._experience.find_similar(context, max_results)
    
    def recommend_experiences(
        self,
        context: str,
        max_results: int = 3,
    ) -> List[ExperienceEntry]:
        """推荐经验"""
        return self._experience.recommend(context, max_results)
    
    # -------------------------------------------------------------------------
    # Consolidation (记忆整合)
    # -------------------------------------------------------------------------
    
    def promote_to_long_term(
        self,
        short_term_id: str,
        category: str = "general",
        importance: float = 0.5,
    ) -> Optional[str]:
        """将短期记忆提升为长期记忆"""
        entry = self._short_term.get(short_term_id)
        if not entry:
            return None
        
        return self._long_term.add(
            content=entry.content,
            category=category,
            importance=importance,
            tags=entry.tags,
        )
    
    def extract_experience(
        self,
        short_term_ids: List[str],
        outcome: str,
        success: bool,
        tags: Set[str] = None,
    ) -> Optional[str]:
        """从短期记忆中提取经验"""
        if not short_term_ids:
            return None
        
        # 聚合多个短期记忆的内容作为触发
        contents = []
        for eid in short_term_ids:
            entry = self._short_term.get(eid)
            if entry:
                contents.append(entry.content)
        
        if not contents:
            return None
        
        trigger = "; ".join(contents[:3])  # 最多3个
        action = contents[0] if contents else ""
        
        return self._experience.record(
            trigger=trigger,
            action=action,
            outcome=outcome,
            success=success,
            tags=tags,
        )
    
    # -------------------------------------------------------------------------
    # Recall (记忆召回)
    # -------------------------------------------------------------------------
    
    def recall(
        self,
        query: str,
        include_types: Set[str] = None,
        max_results: int = 10,
    ) -> Dict[str, List[Any]]:
        """
        统一召回接口 - 从各层记忆系统中检索
        
        include_types: {"short_term", "long_term", "experience"}
        """
        if include_types is None:
            include_types = {"short_term", "long_term", "experience"}
        
        results: Dict[str, List[Any]] = {}
        
        if "short_term" in include_types:
            results["short_term"] = self._short_term.search(query, max_results)
        
        if "long_term" in include_types:
            results["long_term"] = self._long_term.search(query, max_results=max_results)
        
        if "experience" in include_types:
            results["experience"] = self._experience.find_similar(query, max_results)
        
        return results
    
    # -------------------------------------------------------------------------
    # Stats
    # -------------------------------------------------------------------------
    
    def get_stats(self) -> MemoryStats:
        """获取整体统计"""
        st_stats = self._short_term.get_stats()
        lt_stats = self._long_term.get_stats()
        exp_stats = self._experience.get_stats()
        
        return MemoryStats(
            short_term_count=st_stats["count"],
            short_term_capacity=st_stats["capacity"],
            long_term_count=lt_stats["total"],
            experience_count=exp_stats["total"],
            experience_success_rate=exp_stats.get("avg_success_rate", 0.0),
            total_recall_hits=self._recall_hits,
            total_recall_misses=self._recall_misses,
        )
    
    def get_recall_rate(self) -> float:
        """获取召回命中率"""
        total = self._recall_hits + self._recall_misses
        if total == 0:
            return 0.0
        return self._recall_hits / total


# ============================================================================
# Factory Function
# ============================================================================

def create_memory_manager(
    storage_dir: Path = None,
    **kwargs,
) -> ThreeTierMemoryManager:
    """创建记忆管理器实例"""
    return ThreeTierMemoryManager(storage_dir=storage_dir, **kwargs)
