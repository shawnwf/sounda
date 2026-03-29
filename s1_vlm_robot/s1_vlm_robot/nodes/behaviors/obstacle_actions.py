import py_trees
import time
from geometry_msgs.msg import Twist


class EmergencyAvoid(py_trees.behaviour.Behaviour):
    """紧急避障动作 - 非阻塞状态机"""
    
    def __init__(self, node, backup_duration: float = 0.5, turn_duration: float = 1.0):
        super().__init__("EmergencyAvoid")
        self.node = node
        self.backup_duration = backup_duration
        self.turn_duration = turn_duration
        self.state = 0
        self.start_time = None
    
    def initialise(self):
        self.state = 0
        self.start_time = time.time()
        self.node.get_logger().warn("🚨 启动紧急避障!")
    
    def update(self):
        if self.start_time is None:
            self.start_time = time.time()
        
        elapsed = time.time() - self.start_time
        twist = Twist()
        
        if self.state == 0:
            self.node.cmd_vel_pub.publish(twist)
            self.state = 1
            self.start_time = time.time()
            return py_trees.common.Status.RUNNING
        
        elif self.state == 1:
            twist.linear.x = -0.2
            self.node.cmd_vel_pub.publish(twist)
            
            if elapsed > self.backup_duration:
                self.state = 2
                self.start_time = time.time()
            return py_trees.common.Status.RUNNING
        
        else:
            with self.node.state_lock:
                status = self.node.obstacle_status
                angle = 0.0
                if status:
                    angle = status.get('obstacle_angle', 0.0)
            
            twist.angular.z = -0.5 if angle > 0 else 0.5
            self.node.cmd_vel_pub.publish(twist)
            
            if elapsed > self.turn_duration:
                self.node.get_logger().info("✅ 避障完成")
                return py_trees.common.Status.SUCCESS
            
            return py_trees.common.Status.RUNNING
    
    def terminate(self, new_status):
        twist = Twist()
        self.node.cmd_vel_pub.publish(twist)