#!/usr/bin/env python3
"""
GStreamer 硬件加速摄像头节点
使用 Jetson NVMM 硬件编解码，降低 CPU 占用并提高帧率

优化 4: GStreamer 硬件编解码
- 使用 nvarguscamerasrc 替代 v4l2src
- 使用 NVMM 零拷贝内存
- 支持多种分辨率和帧率
"""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
import numpy as np
import threading
import time
import os

# GStreamer 导入 - 必须在文件顶部导入，以便回调函数可用
try:
    import gi
    gi.require_version('Gst', '1.0')
    gi.require_version('GstApp', '1.0')
    from gi.repository import Gst, GLib
    Gst.init(None)
    GST_AVAILABLE = True
except (ImportError, ValueError):
    Gst = None
    GLib = None
    GST_AVAILABLE = False

# 导入 Jetson 优化器
try:
    from .jetson_optimizer import GStreamerCamera, get_optimizer
    JETSON_OPTIMIZER_AVAILABLE = True
except ImportError:
    JETSON_OPTIMIZER_AVAILABLE = False
    GStreamerCamera = None


class GstCameraNode(Node):
    """
    GStreamer 硬件加速摄像头节点
    
    支持的摄像头类型:
    - CSI 摄像头 (使用 nvarguscamerasrc)
    - USB 摄像头 (使用 v4l2src)
    """
    
    def __init__(self):
        super().__init__('gst_camera_node')
        
        # 摄像头参数
        self.declare_parameter('camera_type', 'csi')  # 'csi' 或 'usb'
        self.declare_parameter('width', 640)
        self.declare_parameter('height', 480)
        self.declare_parameter('framerate', 30)
        self.declare_parameter('device', '/dev/video0')
        self.declare_parameter('sensor_id', 0)
        self.declare_parameter('use_nvmm', True)
        
        self.camera_type = self.get_parameter('camera_type').get_parameter_value().string_value
        self.width = self.get_parameter('width').get_parameter_value().integer_value
        self.height = self.get_parameter('height').get_parameter_value().integer_value
        self.framerate = self.get_parameter('framerate').get_parameter_value().integer_value
        self.device = self.get_parameter('device').get_parameter_value().string_value
        self.sensor_id = self.get_parameter('sensor_id').get_parameter_value().integer_value
        self.use_nvmm = self.get_parameter('use_nvmm').get_parameter_value().bool_value
        
        # 发布图像话题
        self.image_pub = self.create_publisher(Image, '/image_raw', 10)
        
        # CV Bridge
        self.bridge = CvBridge()
        
        # GStreamer 相关
        self.pipeline = None
        self.is_running = False
        self.frame_count = 0
        self.last_fps_time = time.time()
        self.current_fps = 0.0
        
        # 初始化优化器
        self.optimizer = None
        if JETSON_OPTIMIZER_AVAILABLE:
            self.optimizer = get_optimizer()
        
        self.get_logger().info(
            f"📷 GStreamer 摄像头节点初始化 | "
            f"类型：{self.camera_type} | "
            f"分辨率：{self.width}x{self.height} | "
            f"帧率：{self.framerate}fps | "
            f"NVMM 硬件加速：{'✅' if self.use_nvmm else '❌'}"
        )
        
        # 启动摄像头
        self._start_camera()
    
    def _create_gst_pipeline(self) -> str:
        """
        创建 GStreamer 管道
        
        Returns:
            GStreamer 管道字符串
        """
        if self.camera_type == 'csi':
            # CSI 摄像头 - 使用 nvarguscamerasrc (硬件 ISP)
            if self.use_nvmm and self.optimizer and self.optimizer.gpu_available:
                # NVMM 硬件加速管道 (零拷贝)
                pipeline = (
                    f"nvarguscamerasrc sensor-id={self.sensor_id} ! "
                    f"video/x-raw(memory:NVMM), "
                    f"width={self.width}, height={self.height}, "
                    f"framerate={self.framerate}/1, format=NV12 ! "
                    f"nvvidconv ! "
                    f"video/x-raw, format=BGRx ! "
                    f"videoconvert ! "
                    f"video/x-raw, format=BGR ! "
                    f"appsink name=sink emit-signals=true sync=false"
                )
                self.get_logger().info("✅ 使用 NVMM 硬件加速管道")
            else:
                # 标准 CSI 管道
                pipeline = (
                    f"nvarguscamerasrc sensor-id={self.sensor_id} ! "
                    f"video/x-raw(memory:NVMM), "
                    f"width={self.width}, height={self.height}, "
                    f"framerate={self.framerate}/1, format=NV12 ! "
                    f"nvvidconv ! "
                    f"video/x-raw, format=BGR ! "
                    f"appsink name=sink emit-signals=true sync=false"
                )
                self.get_logger().info("⚠️ 使用标准 CSI 管道 (无 NVMM)")
        else:
            # USB 摄像头 - 使用 v4l2src
            if self.use_nvmm:
                # 尝试使用 nvv4l2camerasrc (需要 GStreamer NVIDIA 插件)
                pipeline = (
                    f"nvv4l2camerasrc device={self.device} ! "
                    f"image/jpeg, width={self.width}, height={self.height}, framerate={self.framerate}/1 ! "
                    f"nvjpegdec ! "
                    f"video/x-raw, format=BGR ! "
                    f"appsink name=sink emit-signals=true sync=false"
                )
                self.get_logger().info("✅ 使用 NVJPEG 硬件解码 (USB 摄像头)")
            else:
                # 标准 USB 摄像头管道
                pipeline = (
                    f"v4l2src device={self.device} ! "
                    f"image/jpeg, width={self.width}, height={self.height}, framerate={self.framerate}/1 ! "
                    f"jpegdec ! "
                    f"videoconvert ! "
                    f"video/x-raw, format=BGR ! "
                    f"appsink name=sink emit-signals=true sync=false"
                )
                self.get_logger().info("⚠️ 使用标准 USB 摄像头管道")
        
        return pipeline
    
    def _start_camera(self):
        """启动摄像头"""
        if not GST_AVAILABLE:
            self.get_logger().error("❌ GStreamer 未安装，尝试 OpenCV...")
            self._fallback_to_opencv()
            return
        
        try:
            # GStreamer 已在文件顶部初始化
            
            # 创建管道
            pipeline_str = self._create_gst_pipeline()
            self.get_logger().info(f"🔧 GStreamer 管道：{pipeline_str}")
            
            self.pipeline = Gst.parse_launch(pipeline_str)
            
            # 获取 appsink
            sink = self.pipeline.get_by_name('sink')
            sink.connect('new-sample', self._on_new_sample)
            
            # 启动管道
            self.pipeline.set_state(Gst.State.PLAYING)
            self.is_running = True
            
            # 启动 FPS 监控
            threading.Thread(target=self._fps_monitor, daemon=True).start()
            
            self.get_logger().info("✅ GStreamer 摄像头已启动")
            
        except Exception as e:
            self.get_logger().error(f"❌ GStreamer 启动失败：{e}")
            self.get_logger().warning("⚠️ 回退到 OpenCV 标准摄像头")
            self._fallback_to_opencv()
    
    def _fallback_to_opencv(self):
        """回退到 OpenCV 摄像头"""
        try:
            import cv2
            
            self.get_logger().info("📷 使用 OpenCV 打开摄像头...")
            
            if self.camera_type == 'csi':
                # CSI 摄像头使用 nvargus-daemon
                cap = cv2.VideoCapture(
                    f"gstreamer: nvarguscamerasrc sensor-id={self.sensor_id} ! "
                    f"video/x-raw(memory:NVMM), width={self.width}, height={self.height}, "
                    f"framerate={self.framerate}/1, format=NV12 ! "
                    f"nvvidconv ! video/x-raw, format=BGRx ! videoconvert ! video/x-raw, format=BGR ! "
                    f"appsink",
                    cv2.CAP_GSTREAMER
                )
            else:
                # USB 摄像头
                cap = cv2.VideoCapture(int(self.device[-1]), cv2.CAP_V4L2)
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
                cap.set(cv2.CAP_PROP_FPS, self.framerate)
            
            if not cap.isOpened():
                self.get_logger().error("❌ 无法打开摄像头")
                return
            
            # 启动读取线程
            threading.Thread(target=self._opencv_capture_loop, args=(cap,), daemon=True).start()
            self.get_logger().info("✅ OpenCV 摄像头已启动")
            
        except Exception as e:
            self.get_logger().error(f"❌ OpenCV 也失败：{e}")
    
    def _opencv_capture_loop(self, cap):
        """OpenCV 捕获循环"""
        import cv2
        
        while self.is_running:
            try:
                ret, frame = cap.read()
                if not ret:
                    continue
                
                # 发布图像
                self._publish_image(frame)
                
            except Exception as e:
                self.get_logger().error(f"OpenCV 读取失败：{e}")
                break
        
        cap.release()
    
    def _on_new_sample(self, sink):
        """GStreamer 新帧回调"""
        try:
            sample = sink.emit('pull-sample')
            if sample:
                buffer = sample.get_buffer()
                success, map_info = buffer.map(Gst.MapFlags.READ)
                
                if success:
                    # 获取帧尺寸和格式
                    caps = sample.get_caps()
                    structure = caps.get_structure(0)
                    width = structure.get_value('width')
                    height = structure.get_value('height')
                    format_str = structure.get_value('format') if structure.has_field('format') else 'BGR'
                    
                    # 根据格式确定通道数
                    if format_str == 'BGR':
                        channels = 3
                    elif format_str in ['BGRx', 'BGRA']:
                        channels = 4
                    else:
                        channels = 3  # 默认 BGR
                    
                    # 转换为 numpy 数组
                    frame = np.ndarray(
                        (height, width, channels),
                        buffer=map_info.data,
                        dtype=np.uint8
                    )
                    
                    # 如果是 4 通道，转为 3 通道
                    if channels == 4:
                        frame = frame[:, :, :3]
                    
                    # 发布图像
                    self._publish_image(frame)
                    
                    buffer.unmap(map_info)
                    self.frame_count += 1
                
                return Gst.FlowReturn.OK
                
        except Exception as e:
            self.get_logger().error(f"帧处理错误：{e}")
            return Gst.FlowReturn.ERROR
    
    def _publish_image(self, frame):
        """发布图像消息"""
        try:
            msg = self.bridge.cv2_to_imgmsg(frame, encoding='bgr8')
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.header.frame_id = 'camera'
            self.image_pub.publish(msg)
        except Exception as e:
            self.get_logger().error(f"图像发布失败：{e}")
    
    def _fps_monitor(self):
        """FPS 监控"""
        while self.is_running:
            time.sleep(1.0)
            now = time.time()
            elapsed = now - self.last_fps_time
            if elapsed > 0:
                self.current_fps = self.frame_count / elapsed
            self.frame_count = 0
            self.last_fps_time = now
            
            if self.current_fps > 0:
                self.get_logger().debug(f"📊 当前 FPS: {self.current_fps:.1f}")
    
    def destroy_node(self):
        """清理资源"""
        self.is_running = False
        
        if self.pipeline:
            self.pipeline.set_state(Gst.State.NULL)
            self.pipeline = None
        
        super().destroy_node()


def main():
    rclpy.init()
    node = GstCameraNode()
    
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()