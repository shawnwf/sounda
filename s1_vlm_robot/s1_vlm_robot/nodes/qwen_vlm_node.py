#!/usr/bin/env python3
"""
Qwen VLM ROS2 节点 - 使用 Bailian Coding Plan API

模型: qwen3.5-plus (支持视觉)
API 端点: localhost:8080 (需要运行 API 代理服务)

支持的动作:
- move: 移动 {"action":"move", "vx":0.5, "wz":0.0, "duration":2.0}
- stop: 停止 {"action":"stop"}
- set_mode: 模式切换 {"action":"set_mode", "mode":"follow|patrol|idle"}
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
import threading
import time
import base64
import cv2
import requests


VLM_PROMPT = '''当前主人指令：{user_command}。
请结合摄像头画面，严格只输出JSON格式！

可用动作：
1. 移动：{"reply":"回复","action":"move","vx":速度(-1到1),"wz":转向速度(-1到1),"duration":持续秒数}
2. 停止：{"reply":"回复","action":"stop"}
3. 切换模式：{"reply":"回复","action":"set_mode","mode":"follow|patrol|idle"}

模式说明：
- follow: 跟随模式，机器人会自动跟随检测到的人
- patrol: 巡逻模式，机器人会自主探索周围环境
- idle: 待命模式，机器人保持静止等待指令

示例：
- "跟我来" → {"reply":"好的，我会跟着你","action":"set_mode","mode":"follow"}
- "去巡逻" → {"reply":"开始巡逻","action":"set_mode","mode":"patrol"}
- "停下" → {"reply":"已停止","action":"stop"}
- "向前走两步" → {"reply":"好的，向前走","action":"move","vx":0.3,"wz":0,"duration":2.0}'''


class QwenVLM(Node):
    def __init__(self):
        super().__init__('qwen_vlm')
        
        self.declare_parameter('model', 'qwen3.5-plus')
        self.declare_parameter('image_quality', 70)
        self.declare_parameter('api_endpoint', 'http://localhost:8080/v1/chat/completions')
        self.declare_parameter('api_key', 'sk-placeholder')
        
        self.model = self.get_parameter('model').get_parameter_value().string_value
        self.image_quality = self.get_parameter('image_quality').get_parameter_value().integer_value
        self.api_endpoint = self.get_parameter('api_endpoint').get_parameter_value().string_value
        self.api_key = self.get_parameter('api_key').get_parameter_value().string_value
        
        self.image_sub = self.create_subscription(Image, '/image_raw', self._image_callback, 10)
        self.vlm_request_sub = self.create_subscription(String, '/vlm_request', self._vlm_request_callback, 10)
        self.output_pub = self.create_publisher(String, '/output_msg', 20)
        
        self.bridge = CvBridge()
        self.current_image_b64 = None
        
        self.request_queue = []
        self.lock = threading.Lock()
        
        threading.Thread(target=self._worker_loop, daemon=True).start()
        
        self.get_logger().info(f'✅ Qwen VLM 节点已启动 | 模型：{self.model}')
        self.get_logger().info(f'   API 端点：{self.api_endpoint}')
        self.get_logger().info('   订阅：/image_raw, /vlm_request')
        self.get_logger().info('   发布：/output_msg')
    
    def _image_callback(self, msg):
        try:
            image = self.bridge.imgmsg_to_cv2(msg, 'rgb8')
            
            h, w = image.shape[:2]
            max_dim = 1280
            if max(h, w) > max_dim:
                scale = max_dim / max(h, w)
                new_w, new_h = int(w * scale), int(h * scale)
                image = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)
            
            _, buffer = cv2.imencode('.jpg', image, [cv2.IMWRITE_JPEG_QUALITY, self.image_quality])
            self.current_image_b64 = base64.b64encode(buffer.tobytes()).decode('utf-8')
            
        except Exception as e:
            self.get_logger().warn(f'图像处理：{e}')
    
    def _vlm_request_callback(self, msg):
        """处理复杂语音指令（来自 vlm_parser_node）"""
        text = msg.data
        
        if not self.current_image_b64:
            self.get_logger().warn('⚠️ 无图像数据')
            return
        
        with self.lock:
            if len(self.request_queue) < 3:
                self.request_queue.append({
                    'text': text,
                    'image': self.current_image_b64,
                })
            else:
                self.get_logger().warn('⚠️ 请求队列已满，丢弃旧请求')
                self.request_queue.pop(0)
                self.request_queue.append({
                    'text': text,
                    'image': self.current_image_b64,
                })
    
    def _worker_loop(self):
        while True:
            request = None
            with self.lock:
                if self.request_queue:
                    request = self.request_queue.pop(0)
            
            if request:
                try:
                    self._call_api(request)
                except Exception as e:
                    self.get_logger().error(f'API 调用失败：{e}')
            else:
                time.sleep(0.05)
    
    def _call_api(self, request):
        prompt = VLM_PROMPT.format(user_command=request['text'])
        
        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
        
        payload = {
            'model': self.model,
            'messages': [
                {
                    'role': 'user',
                    'content': [
                        {'type': 'image_url', 'image_url': {'url': f'data:image/jpeg;base64,{request["image"]}'}},
                        {'type': 'text', 'text': prompt}
                    ]
                }
            ],
            'max_tokens': 512,
            'stream': False
        }
        
        try:
            response = requests.post(self.api_endpoint, headers=headers, json=payload, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                content = result.get('choices', [{}])[0].get('message', {}).get('content', '')
                if content:
                    self.output_pub.publish(String(data=content))
                    self.get_logger().info(f'✅ 响应：{content[:100]}...')
            else:
                self.get_logger().error(f'API 错误 [{response.status_code}]: {response.text[:100]}')
                
        except Exception as e:
            self.get_logger().error(f'调用异常：{e}')


def main():
    rclpy.init()
    node = QwenVLM()
    
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()