import py_trees
import time
from geometry_msgs.msg import Twist
from std_msgs.msg import String


class ExecuteTask(py_trees.behaviour.Behaviour):
    """执行 VLM 下发的任务"""
    
    def __init__(self, node):
        super().__init__("ExecuteTask")
        self.node = node
        self.start_time = None
        self.duration = 0.0
        self.task = None
    
    def initialise(self):
        with self.node.state_lock:
            self.task = self.node.current_task.copy() if self.node.current_task else None
        
        if self.task:
            self.start_time = time.time()
            self.duration = float(self.task.get('duration', 2.0))
            self.node.get_logger().info(
                f"▶️ 执行任务: vx={self.task.get('vx', 0)}, wz={self.task.get('wz', 0)}, duration={self.duration}s"
            )
    
    def update(self):
        if self.task is None:
            return py_trees.common.Status.FAILURE
        
        if self.start_time is None:
            return py_trees.common.Status.FAILURE
        
        # 检查是否有新任务（中断检查）
        with self.node.state_lock:
            current_task = self.node.current_task
        
        if current_task != self.task:
            self.node.get_logger().info("🛑 检测到新任务，中断当前任务")
            
            twist = Twist()
            self.node.cmd_vel_pub.publish(twist)
            
            return py_trees.common.Status.FAILURE
        
        elapsed = time.time() - self.start_time
        
        if elapsed < self.duration:
            twist = Twist()
            twist.linear.x = float(self.task.get('vx', 0.0))
            twist.angular.z = float(self.task.get('wz', 0.0))
            self.node.cmd_vel_pub.publish(twist)
            return py_trees.common.Status.RUNNING
        
        twist = Twist()
        self.node.cmd_vel_pub.publish(twist)
        
        reply = self.task.get('reply', '')
        if reply:
            self.node.speak_pub.publish(String(data=reply))
        
        with self.node.state_lock:
            self.node.current_task = None
        
        self.node.get_logger().info("✅ 任务完成")
        return py_trees.common.Status.SUCCESS
    
    def terminate(self, new_status):
        twist = Twist()
        self.node.cmd_vel_pub.publish(twist)