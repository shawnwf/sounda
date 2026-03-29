import py_trees
import time
import random
import math
from geometry_msgs.msg import Twist


class FollowTarget(py_trees.behaviour.Behaviour):
    """跟随目标"""
    
    def __init__(self, node, target_distance: float = 1.0, max_speed: float = 0.3):
        super().__init__("FollowTarget")
        self.node = node
        self.target_distance = target_distance
        self.max_speed = max_speed
        self.last_target_update = 0.0
    
    def update(self):
        with self.node.state_lock:
            target = self.node.tracking_target
        
        if target is None:
            return py_trees.common.Status.FAILURE
        
        distance = target.get('distance', 2.0)
        angle = target.get('angle', 0.0)
        
        twist = Twist()
        
        if distance > self.target_distance + 0.3:
            twist.linear.x = min(self.max_speed, (distance - self.target_distance) * 0.3)
        elif distance < self.target_distance - 0.3:
            twist.linear.x = max(-self.max_speed * 0.5, (distance - self.target_distance) * 0.3)
        
        twist.angular.z = -angle * 0.02
        
        self.node.cmd_vel_pub.publish(twist)
        return py_trees.common.Status.RUNNING
    
    def terminate(self, new_status):
        twist = Twist()
        self.node.cmd_vel_pub.publish(twist)


class PatrolExplore(py_trees.behaviour.Behaviour):
    """巡逻探索"""
    
    def __init__(self, node, move_duration: float = 3.0, turn_duration: float = 1.0):
        super().__init__("PatrolExplore")
        self.node = node
        self.move_duration = move_duration
        self.turn_duration = turn_duration
        self.state = 0
        self.start_time = None
        self.turn_direction = 1
    
    def initialise(self):
        self.state = 0
        self.start_time = time.time()
        self.turn_direction = random.choice([-1, 1])
        self.node.get_logger().info("🔍 开始巡逻探索")
    
    def update(self):
        if self.start_time is None:
            self.start_time = time.time()
        
        elapsed = time.time() - self.start_time
        twist = Twist()
        
        if self.state == 0:
            twist.linear.x = 0.2
            self.node.cmd_vel_pub.publish(twist)
            
            if elapsed > self.move_duration:
                self.state = 1
                self.start_time = time.time()
                self.turn_direction = random.choice([-1, 1])
            return py_trees.common.Status.RUNNING
        
        else:
            twist.angular.z = 0.5 * self.turn_direction
            self.node.cmd_vel_pub.publish(twist)
            
            if elapsed > self.turn_duration:
                self.state = 0
                self.start_time = time.time()
            return py_trees.common.Status.RUNNING
    
    def terminate(self, new_status):
        twist = Twist()
        self.node.cmd_vel_pub.publish(twist)


class Idle(py_trees.behaviour.Behaviour):
    """待命状态"""
    
    def __init__(self, node):
        super().__init__("Idle")
        self.node = node
        self.last_log_time = 0.0
    
    def update(self):
        now = time.time()
        if now - self.last_log_time > 5.0:
            self.node.get_logger().debug("💤 待命中...")
            self.last_log_time = now
        
        twist = Twist()
        self.node.cmd_vel_pub.publish(twist)
        return py_trees.common.Status.SUCCESS