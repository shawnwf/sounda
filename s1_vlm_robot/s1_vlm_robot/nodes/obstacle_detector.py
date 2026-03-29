#!/usr/bin/env python3
"""
障碍物检测节点 - 基于 YOLO 视觉检测

异步设计:
  - 独立检测线程，不阻塞 ROS2 spin
  - 线程安全的帧缓存和状态变量
  - 30 FPS 检测频率

输出:
  /obstacle_status (JSON String):
    {
      "obstacle_detected": bool,
      "min_distance": float,  # 估计距离 (米)
      "obstacle_angle": float,  # 角度 (-180 to 180)
      "obstacle_classes": [str],  # 类别列表
      "confidence": float
    }
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
import threading
import json
import time
import numpy as np

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False
    YOLO = None


class ObstacleDetector(Node):
    def __init__(self):
        super().__init__('obstacle_detector')
        
        self.bridge = CvBridge()
        
        self.declare_parameter('model', 'yolov8n.pt')
        self.declare_parameter('confidence_threshold', 0.5)
        self.declare_parameter('distance_threshold', 0.5)
        self.declare_parameter('detection_classes', [0, 56, 57, 60])
        self.declare_parameter('use_gpu', True)
        self.declare_parameter('image_width', 640)
        self.declare_parameter('image_height', 480)
        self.declare_parameter('focal_length', 500.0)
        
        self.model_name = self.get_parameter('model').get_parameter_value().string_value
        self.confidence_threshold = self.get_parameter('confidence_threshold').get_parameter_value().double_value
        self.distance_threshold = self.get_parameter('distance_threshold').get_parameter_value().double_value
        self.detection_classes = self.get_parameter('detection_classes').get_parameter_value().integer_array_value
        self.use_gpu = self.get_parameter('use_gpu').get_parameter_value().bool_value
        self.image_width = self.get_parameter('image_width').get_parameter_value().integer_value
        self.image_height = self.get_parameter('image_height').get_parameter_value().integer_value
        self.focal_length = self.get_parameter('focal_length').get_parameter_value().double_value
        
        self.obstacle_pub = self.create_publisher(String, '/obstacle_status', 10)
        self.image_sub = self.create_subscription(
            Image, '/image_raw', self._image_callback, 10
        )
        
        self.frame_lock = threading.Lock()
        self.current_frame = None
        self.latest_obstacle_status = {
            'obstacle_detected': False,
            'min_distance': float('inf'),
            'obstacle_angle': 0.0,
            'obstacle_classes': [],
            'confidence': 0.0
        }
        
        self.model = None
        self.running = True
        self.detection_thread = None
        
        if YOLO_AVAILABLE:
            self._init_yolo()
            self.detection_thread = threading.Thread(target=self._detection_loop, daemon=True)
            self.detection_thread.start()
            self.get_logger().info(f"✅ 障碍物检测节点已启动 | 模型: {self.model_name}")
        else:
            self.get_logger().warn("⚠️ YOLO 未安装，使用简化模式")
            self._init_simple_detector()
    
    def _init_yolo(self):
        """初始化 YOLO 模型"""
        try:
            device = 'cuda:0' if self.use_gpu else 'cpu'
            self.model = YOLO(self.model_name)
            self.model.to(device)
            self.get_logger().info(f"🎯 YOLO 模型加载成功 | 设备: {device}")
        except Exception as e:
            self.get_logger().error(f"YOLO 加载失败: {e}")
            self._init_simple_detector()
    
    def _init_simple_detector(self):
        """初始化简化检测器 (无 YOLO)"""
        self.model = None
        self.get_logger().warn("使用简化检测模式 (仅检测运动)")
    
    def _image_callback(self, msg: Image):
        """图像回调 - 仅缓存帧，不处理"""
        try:
            frame = self.bridge.imgmsg_to_cv2(msg, 'bgr8')
            with self.frame_lock:
                self.current_frame = frame.copy()
        except Exception as e:
            self.get_logger().error(f"图像转换失败: {e}")
    
    def _detection_loop(self):
        """检测循环 - 独立线程"""
        last_time = time.time()
        frame_count = 0
        
        while self.running:
            try:
                frame = None
                with self.frame_lock:
                    if self.current_frame is not None:
                        frame = self.current_frame.copy()
                
                if frame is not None:
                    if self.model is not None:
                        status = self._detect_with_yolo(frame)
                    else:
                        status = self._detect_simple(frame)
                    
                    self.latest_obstacle_status = status
                    
                    msg = String()
                    msg.data = json.dumps(status)
                    self.obstacle_pub.publish(msg)
                    
                    frame_count += 1
                
                elapsed = time.time() - last_time
                if elapsed >= 1.0:
                    fps = frame_count / elapsed
                    if fps > 0:
                        self.get_logger().debug(f"检测 FPS: {fps:.1f}")
                    frame_count = 0
                    last_time = time.time()
                
                time.sleep(0.033)
                
            except Exception as e:
                self.get_logger().error(f"检测错误: {e}")
                time.sleep(0.1)
    
    def _detect_with_yolo(self, frame: np.ndarray) -> dict:
        """使用 YOLO 检测障碍物"""
        try:
            results = self.model(
                frame,
                classes=self.detection_classes,
                conf=self.confidence_threshold,
                verbose=False
            )
            
            obstacle_detected = False
            min_distance = float('inf')
            obstacle_angle = 0.0
            obstacle_classes = []
            max_confidence = 0.0
            
            center_x = self.image_width / 2
            
            for result in results:
                for box in result.boxes:
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                    cls = int(box.cls[0].cpu().numpy())
                    conf = float(box.conf[0].cpu().numpy())
                    
                    box_width = x2 - x1
                    box_height = y2 - y1
                    box_center_x = (x1 + x2) / 2
                    
                    distance = self._estimate_distance(box_width, box_height)
                    angle = self._calculate_angle(box_center_x, center_x)
                    
                    if distance < self.distance_threshold:
                        obstacle_detected = True
                        obstacle_classes.append(result.names.get(cls, str(cls)))
                        
                        if distance < min_distance:
                            min_distance = distance
                            obstacle_angle = angle
                            max_confidence = max(max_confidence, conf)
            
            return {
                'obstacle_detected': obstacle_detected,
                'min_distance': round(min_distance, 2) if min_distance != float('inf') else 10.0,
                'obstacle_angle': round(obstacle_angle, 1),
                'obstacle_classes': obstacle_classes,
                'confidence': round(max_confidence, 2)
            }
            
        except Exception as e:
            self.get_logger().error(f"YOLO 检测错误: {e}")
            return self.latest_obstacle_status
    
    def _detect_simple(self, frame: np.ndarray) -> dict:
        """简化检测 - 基于运动检测"""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (21, 21), 0)
        
        if not hasattr(self, 'prev_gray'):
            self.prev_gray = gray
            return self.latest_obstacle_status
        
        diff = cv2.absdiff(self.prev_gray, gray)
        self.prev_gray = gray
        
        thresh = cv2.threshold(diff, 25, 255, cv2.THRESH_BINARY)[1]
        thresh = cv2.dilate(thresh, None, iterations=2)
        
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        obstacle_detected = False
        min_distance = float('inf')
        
        for contour in contours:
            if cv2.contourArea(contour) < 500:
                continue
            
            x, y, w, h = cv2.boundingRect(contour)
            distance = self._estimate_distance(w, h)
            
            if distance < self.distance_threshold:
                obstacle_detected = True
                min_distance = min(min_distance, distance)
        
        return {
            'obstacle_detected': obstacle_detected,
            'min_distance': round(min_distance, 2) if min_distance != float('inf') else 10.0,
            'obstacle_angle': 0.0,
            'obstacle_classes': ['motion'] if obstacle_detected else [],
            'confidence': 0.7 if obstacle_detected else 0.0
        }
    
    def _estimate_distance(self, box_width: float, box_height: float) -> float:
        """估计障碍物距离 (简化模型)"""
        known_height = 1.7
        pixel_height = max(box_height, 1)
        distance = (known_height * self.focal_length) / pixel_height
        return min(max(distance, 0.1), 10.0)
    
    def _calculate_angle(self, box_center_x: float, image_center_x: float) -> float:
        """计算障碍物角度"""
        offset = box_center_x - image_center_x
        angle = (offset / image_center_x) * 60
        return angle
    
    def destroy_node(self):
        """清理资源"""
        self.running = False
        if self.detection_thread and self.detection_thread.is_alive():
            self.detection_thread.join(timeout=2.0)
        self.get_logger().info("👋 障碍物检测节点关闭")
        super().destroy_node()


try:
    import cv2
except ImportError:
    pass


def main():
    rclpy.init()
    node = ObstacleDetector()
    
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()