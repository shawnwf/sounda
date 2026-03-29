import py_trees


class IsFollowMode(py_trees.behaviour.Behaviour):
    """检查是否处于跟随模式"""
    
    def __init__(self, node):
        super().__init__("IsFollowMode")
        self.node = node
    
    def update(self):
        with self.node.state_lock:
            mode = self.node.current_mode
        
        if mode == 'follow':
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE


class IsPatrolMode(py_trees.behaviour.Behaviour):
    """检查是否处于巡逻模式"""
    
    def __init__(self, node):
        super().__init__("IsPatrolMode")
        self.node = node
    
    def update(self):
        with self.node.state_lock:
            mode = self.node.current_mode
        
        if mode == 'patrol':
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE


class HasTarget(py_trees.behaviour.Behaviour):
    """检查是否检测到跟踪目标"""
    
    def __init__(self, node):
        super().__init__("HasTarget")
        self.node = node
    
    def update(self):
        with self.node.state_lock:
            tracking_target = self.node.tracking_target
        
        if tracking_target is not None:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE