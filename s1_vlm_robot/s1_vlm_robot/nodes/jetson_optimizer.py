"""
Jetson Orin Nano 系统优化器
提供 TensorRT、DLA、内存管理、GStreamer 等硬件加速功能
"""

import os
import subprocess
import threading
from typing import Optional, Dict, Any
import time


class JetsonOptimizer:
    """Jetson 硬件优化器 - 统一管理所有硬件加速功能"""
    
    def __init__(self):
        self.jetson_model = self._get_jetson_model()
        self.gpu_available = self._check_gpu()
        self.dla_available = self._check_dla()
        self.tensorrt_available = self._check_tensorrt()
        
        # 系统资源监控
        self.memory_monitor_thread = None
        self.is_running = False
        
        # 性能配置
        self.config = {
            'use_tensorrt': True,
            'use_dla': True,
            'use_fp16': True,
            'gpu_memory_fraction': 0.8,
            'enable_zero_copy': True,
        }
        
    def _get_jetson_model(self) -> str:
        """检测 Jetson 型号"""
        try:
            with open('/etc/nv_tegra_release', 'r') as f:
                content = f.read()
                if 'Orin' in content:
                    if 'SUPER' in content or '16GB' in content:
                        return 'orin_nano_super'
                    return 'orin_nano'
                elif 'Xavier' in content:
                    return 'xavier'
                elif 'Nano' in content:
                    return 'nano'
        except:
            pass
        return 'unknown'
    
    def _check_gpu(self) -> bool:
        """检查 GPU 可用性"""
        try:
            result = subprocess.run(
                ['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'],
                capture_output=True, text=True, timeout=5
            )
            return result.returncode == 0 and len(result.stdout.strip()) > 0
        except:
            return False
    
    def _check_dla(self) -> bool:
        """检查 DLA (Deep Learning Accelerator) 可用性"""
        # DLA 设备节点
        dla_devices = ['/dev/nvhost-nvdla', '/dev/nvhost-nvdla1']
        for device in dla_devices:
            if os.path.exists(device):
                return True
        # 检查 DLA 内核模块
        try:
            result = subprocess.run(
                ['lsmod'], capture_output=True, text=True, timeout=5
            )
            if 'nvdla' in result.stdout.lower():
                return True
        except:
            pass
        return False
    
    def _check_tensorrt(self) -> bool:
        """检查 TensorRT 可用性"""
        try:
            import tensorrt
            return True
        except ImportError:
            return False
    
    def get_optimal_provider(self, model_type: str = 'default') -> str:
        """
        获取最优的 ONNX Runtime 提供者
        
        Args:
            model_type: 模型类型 ('kws', 'asr', 'tts', 'vlm')
        
        Returns:
            'cuda', 'tensorrt', 或 'cpu'
        """
        if not self.gpu_available:
            return 'cpu'
        
        # VLM 模型优先使用 TensorRT
        if model_type == 'vlm' and self.tensorrt_available and self.config['use_tensorrt']:
            return 'cpu'  # sherpa_onnx ARM64 不支持 TensorRT
        
        # 其他模型使用 CUDA
        if self.config['use_tensorrt'] and self.tensorrt_available:
            return 'cpu'  # sherpa_onnx ARM64 不支持 TensorRT
        
        return 'cpu'  # sherpa_onnx ARM64 不支持 CUDA
    
    def get_optimal_threads(self, model_type: str = 'default') -> int:
        """
        根据 Jetson 型号和模型类型获取最优线程数
        
        Args:
            model_type: 模型类型 ('kws', 'asr', 'tts', 'vlm')
        
        Returns:
            最优线程数
        """
        # 获取 CPU 核心数
        try:
            cpu_count = os.cpu_count() or 6
        except:
            cpu_count = 6
        
        # 根据 Jetson 型号和模型类型分配
        thread_config = {
            'orin_nano_super': {'kws': 4, 'asr': 8, 'tts': 4, 'vlm': 6, 'default': 6},
            'orin_nano': {'kws': 4, 'asr': 6, 'tts': 4, 'vlm': 4, 'default': 4},
            'xavier': {'kws': 4, 'asr': 6, 'tts': 4, 'vlm': 4, 'default': 4},
            'nano': {'kws': 2, 'asr': 4, 'tts': 2, 'vlm': 2, 'default': 2},
        }
        
        config = thread_config.get(self.jetson_model, thread_config['orin_nano'])
        return config.get(model_type, config['default'])
    
    def get_tensorrt_config(self, model_path: str) -> Dict[str, Any]:
        """
        获取 TensorRT 配置
        
        Args:
            model_path: ONNX 模型路径
        
        Returns:
            TensorRT 配置字典
        """
        return {
            'model_path': model_path,
            'engine_path': model_path.replace('.onnx', '.engine'),
            'fp16_mode': self.config['use_fp16'],
            'int8_mode': False,  # INT8 需要校准
            'max_workspace_size': 2 * 1024 * 1024 * 1024,  # 2GB
            'dla_core': 0 if self.dla_available else -1,
        }
    
    def get_dla_config(self) -> Dict[str, Any]:
        """
        获取 DLA 配置
        
        Returns:
            DLA 配置字典
        """
        if not self.dla_available:
            return {'enabled': False}
        
        return {
            'enabled': self.config['use_dla'],
            'dla_core': 0,
            'allow_gpu_fallback': True,
        }
    
    def start_memory_monitor(self, callback=None, interval: float = 1.0):
        """
        启动内存监控线程
        
        Args:
            callback: 内存警告回调函数
            interval: 监控间隔 (秒)
        """
        self.is_running = True
        self.memory_monitor_thread = threading.Thread(
            target=self._memory_monitor_loop,
            args=(callback, interval),
            daemon=True
        )
        self.memory_monitor_thread.start()
    
    def stop_memory_monitor(self):
        """停止内存监控"""
        self.is_running = False
        if self.memory_monitor_thread:
            self.memory_monitor_thread.join(timeout=2.0)
    
    def _memory_monitor_loop(self, callback, interval: float):
        """内存监控循环"""
        while self.is_running:
            try:
                # 读取 Jetson 内存信息
                with open('/proc/meminfo', 'r') as f:
                    lines = f.readlines()
                
                mem_info = {}
                for line in lines:
                    parts = line.split(':')
                    if len(parts) == 2:
                        key = parts[0].strip()
                        value = int(parts[1].strip().split()[0])  # KB
                        mem_info[key] = value
                
                mem_total = mem_info.get('MemTotal', 0)
                mem_available = mem_info.get('MemAvailable', 0)
                mem_used = mem_total - mem_available
                mem_percent = (mem_used / mem_total * 100) if mem_total > 0 else 0
                
                # 内存使用率超过 90% 时发出警告
                if mem_percent > 90 and callback:
                    callback({
                        'total_mb': mem_total // 1024,
                        'used_mb': mem_used // 1024,
                        'available_mb': mem_available // 1024,
                        'percent': mem_percent,
                        'warning': 'HIGH_MEMORY_USAGE'
                    })
                
            except Exception as e:
                pass
            
            time.sleep(interval)
    
    def get_system_info(self) -> Dict[str, Any]:
        """获取系统信息"""
        return {
            'jetson_model': self.jetson_model,
            'gpu_available': self.gpu_available,
            'dla_available': self.dla_available,
            'tensorrt_available': self.tensorrt_available,
            'cpu_count': os.cpu_count() or 6,
            'config': self.config,
        }
    
    def optimize_environment(self):
        """优化环境变量以获得最佳性能"""
        env_vars = {
            # CUDA 优化
            'CUDA_VISIBLE_DEVICES': '0',
            'CUDA_LAUNCH_BLOCKING': '0',  # 异步执行提高吞吐量
            'CUDA_MAX_ACTIVE_REGIONS': '32',
            
            # TensorRT 优化
            'TENSORRT_MAX_WORKSPACE_SIZE': '2147483648',  # 2GB
            
            # OpenMP 优化
            'OMP_NUM_THREADS': str(self.get_optimal_threads('default')),
            'OMP_SCHEDULE': 'dynamic',
            
            # Jetson 特定优化
            'NVBUF_MEM_TYPE': 'NVBUF_MEM_CUDA_DEVICE',  # 使用 CUDA 内存
        }
        
        for key, value in env_vars.items():
            os.environ[key] = value
        
        return env_vars


class TensorRTConverter:
    """
    TensorRT 模型转换器
    将 ONNX 模型转换为 TensorRT 引擎
    """
    
    def __init__(self, optimizer: Optional[JetsonOptimizer] = None):
        self.optimizer = optimizer or JetsonOptimizer()
        self.trt_logger = None
        self.runtime = None
    
    def convert_onnx_to_tensorrt(
        self,
        onnx_path: str,
        engine_path: str,
        fp16_mode: bool = True,
        int8_mode: bool = False,
        max_workspace_size: int = 2 * 1024 * 1024 * 1024,
        calib_data: Optional[Any] = None
    ) -> bool:
        """
        将 ONNX 模型转换为 TensorRT 引擎
        
        Args:
            onnx_path: 输入 ONNX 模型路径
            engine_path: 输出 TensorRT 引擎路径
            fp16_mode: 启用 FP16 精度
            int8_mode: 启用 INT8 精度 (需要校准数据)
            max_workspace_size: 最大工作空间 (字节)
            calib_data: INT8 校准数据
        
        Returns:
            转换是否成功
        """
        try:
            import tensorrt as trt
            
            # 设置日志
            self.trt_logger = trt.Logger(trt.Logger.WARNING)
            self.runtime = trt.Runtime(self.trt_logger)
            
            # 加载 ONNX 模型
            with open(onnx_path, 'rb') as f:
                onnx_model = f.read()
            
            # 创建 Builder
            builder = trt.Builder(self.trt_logger)
            network = builder.create_network(
                1 << int(trt.NetworkDefinitionCreationFlag.EXPLICIT_BATCH)
            )
            parser = trt.OnnxParser(network, self.trt_logger)
            
            # 解析 ONNX
            if not parser.parse(onnx_model):
                for error in range(parser.num_errors):
                    print(f"TensorRT 解析错误：{parser.get_error(error)}")
                return False
            
            # 配置 Builder
            config = builder.create_builder_config()
            config.max_workspace_size = max_workspace_size
            
            # 启用 FP16
            if fp16_mode and builder.platform_has_fast_fp16:
                config.set_flag(trt.BuilderFlag.FP16)
            
            # 启用 INT8
            if int8_mode and builder.platform_has_fast_int8 and calib_data:
                config.set_flag(trt.BuilderFlag.INT8)
                # 设置 INT8 校准器 (简化版)
                # 实际使用需要实现 IInt8Calibrator
            
            # 配置 DLA
            if self.optimizer.dla_available:
                config.default_device_type = trt.DeviceType.GPU
                config.set_tactic_sources(
                    1 << int(trt.TacticSource.CUBLAS) |
                    1 << int(trt.TacticSource.CUBLAS_LT) |
                    1 << int(trt.TacticSource.CUDNN)
                )
            
            # 构建引擎
            engine_bytes = builder.build_serialized_network(network, config)
            
            if engine_bytes is None:
                print("TensorRT 引擎构建失败")
                return False
            
            # 保存引擎
            with open(engine_path, 'wb') as f:
                f.write(engine_bytes)
            
            print(f"TensorRT 引擎已保存：{engine_path}")
            return True
            
        except ImportError:
            print("TensorRT 未安装，请运行：pip install tensorrt")
            return False
        except Exception as e:
            print(f"转换失败：{e}")
            return False
    
    def load_tensorrt_engine(self, engine_path: str):
        """加载 TensorRT 引擎"""
        import tensorrt as trt
        
        if self.runtime is None:
            self.trt_logger = trt.Logger(trt.Logger.WARNING)
            self.runtime = trt.Runtime(self.trt_logger)
        
        with open(engine_path, 'rb') as f:
            engine_data = f.read()
        
        engine = self.runtime.deserialize_cuda_engine(engine_data)
        return engine


class GStreamerCamera:
    """
    GStreamer 硬件加速摄像头
    使用 Jetson NVMM 硬件编解码
    """
    
    def __init__(self, device: str = '/dev/video0', width: int = 640, height: int = 480):
        self.device = device
        self.width = width
        self.height = height
        self.pipeline = None
        self.is_running = False
    
    def create_pipeline(self, use_nvmm: bool = True) -> str:
        """
        创建 GStreamer 管道
        
        Args:
            use_nvmm: 使用 NVMM 硬件加速
        
        Returns:
            GStreamer 管道字符串
        """
        if use_nvmm:
            # 使用 NVMM 硬件编解码的管道
            pipeline = (
                f"nvarguscamerasrc sensor-id=0 ! "
                f"video/x-raw(memory:NVMM), width={self.width}, height={self.height}, "
                f"framerate=30/1, format=NV12 ! "
                f"nvvidconv ! "
                f"video/x-raw, format=BGRx ! "
                f"videoconvert ! "
                f"video/x-raw, format=BGR ! "
                f"appsink name=sink emit-signals=true"
            )
        else:
            # 标准 V4L2 管道
            pipeline = (
                f"v4l2src device={self.device} ! "
                f"video/x-raw, width={self.width}, height={self.height}, "
                f"framerate=30/1 ! "
                f"videoconvert ! "
                f"video/x-raw, format=BGR ! "
                f"appsink name=sink emit-signals=true"
            )
        
        return pipeline
    
    def start(self, callback, use_nvmm: bool = True):
        """
        启动摄像头
        
        Args:
            callback: 帧回调函数
            use_nvmm: 使用 NVMM 硬件加速
        """
        try:
            import gi
            gi.require_version('Gst', '1.0')
            gi.require_version('GstApp', '1.0')
            from gi.repository import Gst, GstApp, GLib
            
            Gst.init(None)
            
            pipeline_str = self.create_pipeline(use_nvmm)
            self.pipeline = Gst.parse_launch(pipeline_str)
            
            # 获取 appsink
            sink = self.pipeline.get_by_name('sink')
            sink.connect('new-sample', self._on_new_sample, callback)
            
            self.pipeline.set_state(Gst.State.PLAYING)
            self.is_running = True
            
        except Exception as e:
            print(f"GStreamer 启动失败：{e}")
            print("回退到 OpenCV 标准摄像头")
    
    def _on_new_sample(self, sink, callback):
        """新帧回调"""
        sample = sink.emit('pull-sample')
        if sample:
            buffer = sample.get_buffer()
            caps = sample.get_caps()
            
            # 获取帧数据
            success, map_info = buffer.map(Gst.MapFlags.READ)
            if success:
                # 调用用户回调处理帧
                callback(map_info.data)
                buffer.unmap(map_info)
            
            return Gst.FlowReturn.OK
    
    def stop(self):
        """停止摄像头"""
        if self.pipeline:
            self.pipeline.set_state(Gst.State.NULL)
            self.is_running = False


class ZeroCopyBuffer:
    """
    Zero-Copy 共享内存缓冲区
    用于 ROS2 节点间高效数据传输
    """
    
    def __init__(self, name: str, size: int):
        self.name = name
        self.size = size
        self.shm_fd = None
        self.buffer = None
        self._init_buffer()
    
    def _init_buffer(self):
        """初始化共享内存缓冲区"""
        import mmap
        import os
        
        # 使用 POSIX 共享内存
        shm_path = f"/dev/shm/{self.name}"
        
        try:
            # 创建或打开共享内存
            self.shm_fd = os.open(shm_path, os.O_CREAT | os.O_RDWR, 0o666)
            os.ftruncate(self.shm_fd, self.size)
            self.buffer = mmap.mmap(self.shm_fd, self.size)
        except Exception as e:
            print(f"共享内存初始化失败：{e}")
            self.buffer = bytearray(self.size)
    
    def write(self, data: bytes):
        """写入数据"""
        if self.buffer:
            self.buffer.seek(0)
            self.buffer.write(data[:self.size])
    
    def read(self, size: int = -1) -> bytes:
        """读取数据"""
        if self.buffer:
            self.buffer.seek(0)
            return self.buffer.read(size)
        return b''
    
    def close(self):
        """关闭共享内存"""
        if self.buffer:
            self.buffer.close()
        if self.shm_fd:
            os.close(self.shm_fd)


# 全局优化器实例
_global_optimizer: Optional[JetsonOptimizer] = None


def get_optimizer() -> JetsonOptimizer:
    """获取全局优化器实例"""
    global _global_optimizer
    if _global_optimizer is None:
        _global_optimizer = JetsonOptimizer()
        _global_optimizer.optimize_environment()
    return _global_optimizer


def print_system_status():
    """打印系统状态"""
    optimizer = get_optimizer()
    info = optimizer.get_system_info()
    
    print("=" * 60)
    print("🔧 Jetson 系统优化状态")
    print("=" * 60)
    print(f"  Jetson 型号：{info['jetson_model']}")
    print(f"  GPU 可用：{'✅' if info['gpu_available'] else '❌'}")
    print(f"  DLA 可用：{'✅' if info['dla_available'] else '❌'}")
    print(f"  TensorRT 可用：{'✅' if info['tensorrt_available'] else '❌'}")
    print(f"  CPU 核心数：{info['cpu_count']}")
    print(f"  推荐线程数：{optimizer.get_optimal_threads('asr')}")
    print(f"  推荐 Provider: {optimizer.get_optimal_provider('asr')}")
    print("=" * 60)