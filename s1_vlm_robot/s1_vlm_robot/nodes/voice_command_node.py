"""
语音指令管理器节点

功能:
- 管理语音指令队列
- 处理指令优先级冲突
- 防止指令重复执行
- 与行为树协同工作

话题订阅:
- /text_input (String): 语音识别结果
- /behavior_status (String): 行为树状态

话题发布:
- /behavior_task (String): 行为树指令
- /voice_cmd_status (String): 语音指令状态
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from collections import deque
import time


class VoiceCommandManager(Node):
    """语音指令管理器"""
    
    def __init__(self):
        super().__init__('voice_command_manager')
        
        # 参数声明
        self.declare_parameter('max_queue_size', 5)
        self.declare_parameter('priority_mode', 'voice_first')
        self.declare_parameter('dedup_interval', 2.0)
        self.declare_parameter('voice_cmd_prefix', '[VOICE_CMD]')
        
        # 获取参数
        self.max_queue_size = self.get_parameter('max_queue_size').value
        self.priority_mode = self.get_parameter('priority_mode').value
        self.dedup_interval = self.dedup_interval = self.get_parameter('dedup_interval').value
        self.voice_cmd_prefix = self.get_parameter('voice_cmd_prefix').value
        
        # 订阅语音指令
        self.cmd_sub = self.create_subscription(
            String,
            '/text_input',
            self.cmd_callback,
            10
        )
        
        # 订阅行为树状态
        self.behavior_sub = self.create_subscription(
            String,
            '/behavior_status',
            self.behavior_callback,
            10
        )
        
        # 发布到行为树
        self.task_pub = self.create_publisher(
            String,
            '/behavior_task',
            10
        )
        
        # 发布语音指令状态
        self.status_pub = self.create_publisher(
            String,
            '/voice_cmd_status',
            10
        )
        
        # 指令队列
        self.cmd_queue = deque(maxlen=self.max_queue_size)
        self.current_cmd = None
        self.last_cmd_time = 0
        self.last_cmd_text = ""
        
        # 行为树状态
        self.behavior_status = "IDLE"  # IDLE, EXECUTING, WAITING
        
        # 定时器：处理指令队列
        self.timer = self.create_timer(0.1, self._process_queue)
        
        self.get_logger().info("✅ 语音指令管理器已启动")
        self.get_logger().info(f"📊 配置：队列大小={self.max_queue_size}, 优先级={self.priority_mode}")
    
    def cmd_callback(self, msg):
        """接收语音指令"""
        text = msg.data
        
        # 去除语音指令标记
        if text.startswith(self.voice_cmd_prefix):
            text = text.replace(self.voice_cmd_prefix, "")
            is_voice_cmd = True
        else:
            is_voice_cmd = False
        
        # 去重检查
        current_time = time.time()
        if text == self.last_cmd_text:
            if current_time - self.last_cmd_time < self.dedup_interval:
                self.get_logger().debug(f"⏭️  跳过重复指令：{text}")
                return
        
        # 添加到队列
        self.cmd_queue.append({
            'text': text,
            'is_voice': is_voice_cmd,
            'time': current_time
        })
        
        self.get_logger().info(f"🎤 收到指令：{text} (语音={is_voice_cmd})")
    
    def behavior_callback(self, msg):
        """接收行为树状态"""
        self.behavior_status = msg.data
        self.get_logger().debug(f"📊 行为树状态：{self.behavior_status}")
    
    def _process_queue(self):
        """处理指令队列"""
        # 如果当前有指令在执行，等待完成
        if self.current_cmd is not None:
            return
        
        # 队列为空，返回
        if not self.cmd_queue:
            return
        
        # 行为树正在执行其他任务，等待
        if self.behavior_status == "EXECUTING":
            return
        
        # 取出队列中的第一个指令
        cmd = self.cmd_queue.popleft()
        
        # 发布到行为树
        task_msg = String()
        task_msg.data = cmd['text']
        self.task_pub.publish(task_msg)
        
        # 更新状态
        self.current_cmd = cmd['text']
        self.last_cmd_time = cmd['time']
        self.last_cmd_text = cmd['text']
        
        # 发布状态
        status_msg = String()
        status_msg.data = f"EXECUTING:{cmd['text']}"
        self.status_pub.publish(status_msg)
        
        self.get_logger().info(f"🚀 发布指令：{cmd['text']}")
        
        # 重置当前指令 (2 秒后)
        self.create_timer(2.0, self._reset_current_cmd)
    
    def _reset_current_cmd(self):
        """重置当前指令状态"""
        self.current_cmd = None


def main():
    """主函数"""
    rclpy.init()
    node = VoiceCommandManager()
    
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
