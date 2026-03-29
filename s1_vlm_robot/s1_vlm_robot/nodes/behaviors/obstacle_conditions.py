import py_trees
import threading


class IsObstacleNearby(py_trees.behaviour.Behaviour):
    """检查是否有障碍物在安全距离内"""
    
    def __init__(self, node, distance_threshold: float = 0.5):
        super().__init__("IsObstacleNearby")
        self.node = node
        self.distance_threshold = distance_threshold
    
    def update(self):
        with self.node.state_lock:
            status = self.node.obstacle_status
        
        if status is None:
            return py_trees.common.Status.FAILURE
        
        obstacle_detected = status.get('obstacle_detected', False)
        min_distance = status.get('min_distance', float('inf'))
        
        if obstacle_detected and min_distance < self.distance_threshold:
            self.node.get_logger().warn(
                f"⚠️ 障碍物检测: {min_distance:.2f}m < {self.distance_threshold}m"
            )
            return py_trees.common.Status.SUCCESS
        
        return py_trees.common.Status.FAILURE