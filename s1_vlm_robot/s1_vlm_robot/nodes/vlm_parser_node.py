import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from geometry_msgs.msg import Twist
import json
import threading
import time
from queue import Queue


class VLMParser(Node):
    """
    VLM 输出解析节点 - 将 VLM 的 JSON 输出转换为行为树任务
    
    输入: /output_msg (VLM 原始输出)
    输出:
      - /behavior_task (任务发送到行为树)
      - /behavior_mode (模式切换)
      - /speak (语音回复)
    
    支持的动作:
      - move: 移动 {"action":"move", "vx":0.5, "wz":0.0, "duration":2.0, "reply":"..."}
      - stop: 停止 {"action":"stop"}
      - set_mode: 模式切换 {"action":"set_mode", "mode":"follow|patrol|idle"}
    """
    
    def __init__(self):
        super().__init__('vlm_parser')
        
        # VLM 输出订阅
        self.vlm_sub = self.create_subscription(
            String, '/output_msg', self.vlm_callback, 20
        )
        
        # 语音指令订阅 (新增)
        self.voice_sub = self.create_subscription(
            String, '/text_input', self.voice_callback, 10
        )
        
        self.task_pub = self.create_publisher(String, '/behavior_task', 20)
        self.mode_pub = self.create_publisher(String, '/behavior_mode', 20)
        self.speak_pub = self.create_publisher(String, '/speak', 20)
        
        # 复杂指令转发到大脑
        self.vlm_request_pub = self.create_publisher(String, '/vlm_request', 10)
        
        self.is_running = True
        self.parse_queue = Queue(maxsize=5)
        self.parse_thread = threading.Thread(target=self._parse_worker, daemon=True)
        self.parse_thread.start()
        
        self.get_logger().info("✅ VLM 解析节点已启动")
        self.get_logger().info("   订阅：/output_msg, /text_input")
        self.get_logger().info("   发布：/behavior_task, /behavior_mode, /speak, /vlm_request")

    def voice_callback(self, msg):
        """处理语音指令 - 指令分类中心"""
        text = msg.data
        
        if text.startswith('[VOICE_CMD]'):
            text = text.replace('[VOICE_CMD]', '')
        
        task = self._parse_quick_command(text)
        
        if task:
            self.get_logger().info(f"⚡ 快速指令：{text}")
            self.task_pub.publish(String(data=json.dumps(task)))
        else:
            self.get_logger().info(f"🧠 复杂指令：{text}")
            self.vlm_request_pub.publish(String(data=text))

    def vlm_callback(self, msg):
        """快速接收，丢入队列，立即返回"""
        try:
            if self.parse_queue.full():
                self.get_logger().warn("⚠️ VLM 解析队列满，丢弃消息")
                try:
                    self.parse_queue.get_nowait()
                except:
                    pass
            self.parse_queue.put_nowait(msg.data)
        except Exception as e:
            self.get_logger().error(f"队列错误：{e}")

    def _parse_quick_command(self, text):
        """快速指令解析（不经过大脑）"""
        t = text.lower()
        
        if any(kw in t for kw in ["停止", "停", "别动", "不要动"]):
            return {"action": "stop"}
        
        elif any(kw in t for kw in ["前进", "向前", "走"]):
            return {"action": "move", "vx": 0.5, "wz": 0.0, "duration": 3.0}
        
        elif any(kw in t for kw in ["后退", "向后"]):
            return {"action": "move", "vx": -0.3, "wz": 0.0, "duration": 2.0}
        
        elif any(kw in t for kw in ["左转", "向左"]):
            return {"action": "move", "vx": 0.0, "wz": 0.5, "duration": 1.0}
        
        elif any(kw in t for kw in ["右转", "向右"]):
            return {"action": "move", "vx": 0.0, "wz": -0.5, "duration": 1.0}
        
        elif any(kw in t for kw in ["快点", "加速"]):
            return {"action": "speed_up", "factor": 1.2}
        
        elif any(kw in t for kw in ["慢点", "减速"]):
            return {"action": "speed_down", "factor": 0.8}
        
        elif any(kw in t for kw in ["跟着我", "跟随"]):
            return {"action": "set_mode", "mode": "follow"}
        
        elif any(kw in t for kw in ["巡逻", "巡逻模式"]):
            return {"action": "set_mode", "mode": "patrol"}
        
        elif any(kw in t for kw in ["待命", "休息"]):
            return {"action": "set_mode", "mode": "idle"}
        
        return None

    def _parse_worker(self):
        """后台异步解析线程"""
        while self.is_running:
            try:
                text = self.parse_queue.get(timeout=0.1)
                self._parse_vlm_output(text)
            except:
                pass

    def _parse_vlm_output(self, text):
        """核心解析逻辑"""
        try:
            start = text.find('{')
            end = text.rfind('}') + 1
            if start == -1 or end == 0:
                self.get_logger().warn(f"⚠️ 未找到 JSON: {text[:100]}")
                return
            
            json_str = text[start:end]
            plan = json.loads(json_str)
            
            action = plan.get('action', 'stop')
            reply = plan.get('reply', '')
            
            self.get_logger().info(f"🧠 解析结果: action={action}")
            
            if action == 'set_mode':
                mode = plan.get('mode', 'idle').lower()
                self.get_logger().info(f"🔄 模式切换: {mode}")
                
                self.mode_pub.publish(String(data=mode))
                
                if reply:
                    self.speak_pub.publish(String(data=reply))
            
            elif action == 'move':
                task = {
                    'action': 'move',
                    'vx': float(plan.get('vx', 0.0)),
                    'wz': float(plan.get('wz', 0.0)),
                    'duration': float(plan.get('duration', 2.0)),
                    'reply': reply
                }
                
                self.get_logger().info(
                    f"📋 发送任务: vx={task['vx']}, wz={task['wz']}, duration={task['duration']}s"
                )
                
                self.task_pub.publish(String(data=json.dumps(task)))
            
            elif action == 'stop':
                task = {
                    'action': 'stop',
                    'vx': 0.0,
                    'wz': 0.0,
                    'duration': 0.1,
                    'reply': reply
                }
                
                self.task_pub.publish(String(data=json.dumps(task)))
            
            else:
                self.get_logger().warn(f"⚠️ 未知动作: {action}")
                
                if reply:
                    self.speak_pub.publish(String(data=reply))

        except json.JSONDecodeError as e:
            self.get_logger().warn(f"⚠️ JSON 解析失败: {e}")
        except Exception as e:
            self.get_logger().error(f"❌ 解析错误: {e}")

    def stop_after(self, duration):
        """延时停止 - 由行为树处理，此处保留兼容"""
        time.sleep(duration)

    def destroy_node(self):
        self.is_running = False
        super().destroy_node()


def main():
    rclpy.init()
    node = VLMParser()
    rclpy.spin(node)
    node.is_running = False
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()