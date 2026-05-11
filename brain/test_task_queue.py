"""
Hermes Brain - 任务队列系统测试
"""

import asyncio
import sys
sys.path.insert(0, '/root/Hermes-Agent')

from brain.task_queue import (
    TaskQueue, TaskPriority, TaskStatus, TaskEventCallback
)


class LoggerCallback(TaskEventCallback):
    """任务事件日志记录器"""
    
    def on_task_event(self, event):
        print(f"[EVENT] {event.event_type.upper():10} | Task {event.task_id} | {event.data}")


async def main():
    print("=" * 60)
    print("Hermes Brain - 自我驱动的任务队列系统 测试")
    print("=" * 60)
    
    # 创建任务队列(最大4个并发worker)
    queue = TaskQueue(max_workers=4)
    
    # 添加事件监听器
    logger = LoggerCallback()
    queue.subscribe(logger)
    
    print("\n[1] 创建基础任务...")
    
    # 定义一些任务函数
    def task_hello(context):
        return f"Hello, {context.get('name', 'World')}!"
    
    async def task_async_compute(context):
        await asyncio.sleep(0.1)
        return f"Computed: {context.get('value', 0) * 2}"
    
    def task_fail(context):
        if context.get('should_fail', False):
            raise ValueError("Intentional failure!")
        return "Success"
    
    # 添加独立任务
    task1_id = queue.add_task(
        name="Say Hello",
        execute_fn=task_hello,
        description="简单问候任务",
        priority=TaskPriority.HIGH,
        context={"name": "Hermes"}
    )
    print(f"  Added task1: {task1_id} - Say Hello")
    
    task2_id = queue.add_task(
        name="Async Compute",
        execute_fn=task_async_compute,
        description="异步计算任务",
        priority=TaskPriority.NORMAL,
        context={"value": 21}
    )
    print(f"  Added task2: {task2_id} - Async Compute")
    
    print("\n[2] 创建带依赖的任务链...")
    
    # 创建依赖链: task3 -> task4 -> task5
    task3_id = queue.add_task(
        name="Step 1: 数据采集",
        execute_fn=lambda c: "采集数据: 100条",
        description="依赖链第1步",
        priority=TaskPriority.CRITICAL
    )
    print(f"  Added task3: {task3_id} - Step 1")
    
    task4_id = queue.add_task(
        name="Step 2: 数据处理",
        execute_fn=lambda c: "处理数据完成",
        description="依赖链第2步",
        priority=TaskPriority.HIGH,
        dependencies=[task3_id]
    )
    print(f"  Added task4: {task4_id} - Step 2 (depends on {task3_id})")
    
    task5_id = queue.add_task(
        name="Step 3: 数据分析",
        execute_fn=lambda c: "分析完成，准确率95%",
        description="依赖链第3步",
        priority=TaskPriority.NORMAL,
        dependencies=[task4_id]
    )
    print(f"  Added task5: {task5_id} - Step 3 (depends on {task4_id})")
    
    print("\n[3] 创建失败重试任务...")
    
    fail_task_id = queue.add_task(
        name="Risky Task",
        execute_fn=task_fail,
        description="可能会失败的任务",
        priority=TaskPriority.LOW,
        context={"should_fail": True},
        max_retries=2
    )
    print(f"  Added fail_task: {fail_task_id} - Risky Task")
    
    print("\n[4] 队列状态:")
    stats = queue.get_queue_stats()
    for k, v in stats.items():
        print(f"  {k}: {v}")
    
    print("\n[5] 执行所有任务...")
    results = await queue.run_until_complete(timeout=10)
    
    print("\n[6] 执行结果:")
    for k, v in results.items():
        print(f"  {k}: {v}")
    
    print("\n[7] 最终队列状态:")
    stats = queue.get_queue_stats()
    for k, v in stats.items():
        print(f"  {k}: {v}")
    
    print("\n[8] 任务详情:")
    for task in queue.get_all_tasks():
        status_icon = {
            TaskStatus.COMPLETED: "✅",
            TaskStatus.FAILED: "❌",
            TaskStatus.RUNNING: "🔄",
            TaskStatus.PENDING: "⏳",
            TaskStatus.READY: "📋",
        }.get(task.status, "❓")
        print(f"  {status_icon} [{task.priority.name:8}] {task.name:20} | {task.status.name:10} | {task.result or task.error or ''}")
    
    print("\n[9] 测试取消功能...")
    cancel_id = queue.add_task(
        name="Task To Cancel",
        execute_fn=lambda c: "Should not run",
        priority=TaskPriority.IDLE
    )
    print(f"  Added cancel_task: {cancel_id}")
    queue.cancel_task(cancel_id)
    print(f"  Cancelled: {cancel_id}")
    
    task = queue.get_task(cancel_id)
    print(f"  Task status: {task.status.name}")
    
    print("\n" + "=" * 60)
    print("测试完成!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
