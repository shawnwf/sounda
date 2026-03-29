#!/usr/bin/env python3
"""
行为树主节点 - 实时决策层

架构:
  Root (Selector, 无记忆)
  ├── Emergency: IsObstacleNearby → EmergencyAvoid
  ├── TaskExecution: HasPendingTask → ExecuteTask
  └── Autonomous: Follow | Patrol | Idle

异步设计:
  - 所有状态变量线程安全
  - 10 Hz tick 频率
  - 非阻塞订阅回调
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from geometry_msgs.msg import Twist
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
import py_trees
import py_trees.display
import threading
import json
import time

from .behaviors import (
    IsObstacleNearby, EmergencyAvoid,
    HasPendingTask, ExecuteTask,
    IsFollowMode, IsPatrolMode, HasTarget,
    FollowTarget, PatrolExplore, Idle
)


class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree')
        
        self.bridge = CvBridge()
        
        self.declare_parameter('tick_rate', 10.0)
        self.declare_parameter('obstacle_distance_threshold', 0.5)
        
        self.tick_rate = self.get_parameter('tick_rate').get_parameter_value().double_value
        self.distance_threshold = self.get_parameter('obstacle_distance_threshold').get_parameter_value().double_value
        
        self.cmd_vel_pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.speak_pub = self.create_publisher(String, '/speak', 10)
        
        # 语音交互状态发布 (新增)
        self.status_pub = self.create_publisher(String, '/behavior_status', 10)
        
        self.mode_sub = self.create_subscription(
            String, '/behavior_mode', self._mode_callback, 10
        )
        self.task_sub = self.create_subscription(
            String, '/behavior_task', self._task_callback, 10
        )
        self.obstacle_sub = self.create_subscription(
            String, '/obstacle_status', self._obstacle_callback, 10
        )
        self.target_sub = self.create_subscription(
            String, '/tracking_target', self._target_callback, 10
        )
        
        self.state_lock = threading.RLock()
        self.current_mode = 'idle'
        self.current_task = None
        self.obstacle_status = None
        self.tracking_target = None
        
        self.root = self._create_behavior_tree()
        self.tree = py_trees.trees.BehaviourTree(self.root)
        
        try:
            py_trees.display.render_dot_tree(self.root, target_directory='/tmp')
            self.get_logger().info("📊 行为树图已保存到 /tmp/behavior_tree.dot")
        except Exception as e:
            self.get_logger().warn(f"无法生成行为树图：{e}")
        
        self.tick_period = 1.0 / self.tick_rate
        self.timer = self.create_timer(self.tick_period, self._tick)
        
        self.get_logger().info(f"✅ 行为树节点已启动 | tick 频率：{self.tick_rate} Hz")
        self.get_logger().info("   优先级：避障 > 任务执行 > 自主行为")
    
    def _mode_callback(self, msg: String):
        """模式切换回调 - 非阻塞"""
        with self.state_lock:
            old_mode = self.current_mode
            self.current_mode = msg.data.lower().strip()
        
        if old_mode != self.current_mode:
            self.get_logger().info(f"🔄 模式切换：{old_mode} → {self.current_mode}")
    
    def _task_callback(self, msg: String):
        """任务接收回调 - 非阻塞"""
        try:
            task = json.loads(msg.data)
            with self.state_lock:
                self.current_task = task
            self.get_logger().info(f"📋 收到任务：{task.get('action', 'unknown')}")
        except json.JSONDecodeError as e:
            self.get_logger().error(f"任务 JSON 解析失败：{e}")
    
    def _obstacle_callback(self, msg: String):
        """障碍物状态回调 - 非阻塞"""
        try:
            status = json.loads(msg.data)
            with self.state_lock:
                self.obstacle_status = status
        except json.JSONDecodeError:
            pass
    
    def _target_callback(self, msg: String):
        """跟踪目标回调 - 非阻塞"""
        try:
            target = json.loads(msg.data)
            with self.state_lock:
                self.tracking_target = target
        except json.JSONDecodeError:
            pass
    
    def _tick(self):
        """行为树 tick - 每 100ms 执行一次"""
        try:
            # 发布当前状态
            status_msg = String()
            
            with self.state_lock:
                if self.current_task:
                    status_msg.data = "EXECUTING"
                else:
                    status_msg.data = "IDLE"
            
            self.status_pub.publish(status_msg)
            
            self.tree.tick()
            
        except Exception as e:
            self.get_logger().error(f"行为树 tick 错误：{e}")
    
    def _create_behavior_tree(self) -> py_trees.behaviour.Behaviour:
        """构建行为树结构"""
        root = py_trees.composites.Selector(name="Root", memory=False)
        
        emergency = py_trees.composites.Sequence(name="🚨Emergency", memory=False)
        emergency.add_child(IsObstacleNearby(self, self.distance_threshold))
        emergency.add_child(EmergencyAvoid(self))
        
        task_execution = py_trees.composites.Sequence(name="📋TaskExecution", memory=False)
        task_execution.add_child(HasPendingTask(self))
        task_execution.add_child(ExecuteTask(self))
        
        autonomous = py_trees.composites.Selector(name="🤖Autonomous", memory=False)
        
        follow = py_trees.composites.Sequence(name="👥Follow", memory=False)
        follow.add_child(IsFollowMode(self))
        follow.add_child(HasTarget(self))
        follow.add_child(FollowTarget(self))
        
        patrol = py_trees.composites.Sequence(name="🔍Patrol", memory=False)
        patrol.add_child(IsPatrolMode(self))
        patrol.add_child(PatrolExplore(self))
        
        idle = Idle(self)
        
        autonomous.add_child(follow)
        autonomous.add_child(patrol)
        autonomous.add_child(idle)
        
        root.add_child(emergency)
        root.add_child(task_execution)
        root.add_child(autonomous)
        
        return root
    
    def destroy_node(self):
        """清理资源"""
        self.get_logger().info("👋 行为树节点关闭中...")
        twist = Twist()
        self.cmd_vel_pub.publish(twist)
        super().destroy_node()


def main():
    rclpy.init()
    node = BehaviorTreeNode()
    
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
