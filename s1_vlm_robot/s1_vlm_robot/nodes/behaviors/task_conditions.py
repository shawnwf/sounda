import py_trees


class HasPendingTask(py_trees.behaviour.Behaviour):
    """检查是否有待执行的任务"""
    
    def __init__(self, node):
        super().__init__("HasPendingTask")
        self.node = node
    
    def update(self):
        with self.node.state_lock:
            task = self.node.current_task
        
        if task is not None:
            action = task.get('action', 'stop')
            if action not in ['stop', None]:
                self.node.get_logger().info(f"📋 待执行任务: {action}")
                return py_trees.common.Status.SUCCESS
        
        return py_trees.common.Status.FAILURE