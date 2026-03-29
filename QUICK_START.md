# 🚀 快速启动指南 - 行为树版本

## ⚠️ Jetson Unified Memory Architecture

**Jetson Orin Nano Super 8GB 使用 CPU/GPU 共享内存架构！**

- CPU 和 GPU 共享同一块 8GB 物理内存
- **nvidia-smi 无法显示 GPU 进程** - 所有内存统一显示在系统内存中
- 资源监控必须使用 `ps aux`, `cat /proc/meminfo`, `top`
- 实测总占用: ~2.5 GB (audio_node 1.3GB + YOLO 660MB + 其他)

详见 [docs/AI_FRAMEWORKS_CUDA_BUILD.md#附录-a-jetson-unified-memory-architecture](docs/AI_FRAMEWORKS_CUDA_BUILD.md)

---

## ✅ 当前状态

| 组件 | 状态 | 版本 |
|------|------|------|
| **PyTorch** | ✅ GPU 加速 | 2.5.0+nv24.08 (CUDA 12.6) |
| **torchvision** | ✅ 源码编译 | 0.19.1 |
| **sherpa-onnx** | ✅ GPU 加速 | 1.12.34+cuda (CUDA 12) |
| **ROS2 包** | ✅ 已编译 | s1_vlm_robot |
| **CAN 驱动** | ⚠️ 待编译 | - |
| **行为树** | ✅ 运行中 | py_trees |
| **障碍物检测** | ✅ GPU 加速 | YOLOv8-nano |
| **VLM API** | ✅ 在线 | Bailian Coding Plan |

---

## ⚠️ 重要：AI 框架 CUDA 编译

**必须从源码编译 PyTorch、torchvision、sherpa_onnx！** 详见 [docs/AI_FRAMEWORKS_CUDA_BUILD.md](docs/AI_FRAMEWORKS_CUDA_BUILD.md)

```bash
# ❌ 错误！会安装 CPU 版本
pip3 install torch

# ✅ 正确！使用 Jetson 专用版本
pip3 install torch-2.5.0a0+872d972e41.nv24.08.xxx.whl
```

---

## 🔧 快速部署

### 1. 安装 AI 框架

详见 [docs/AI_FRAMEWORKS_CUDA_BUILD.md](docs/AI_FRAMEWORKS_CUDA_BUILD.md)

```bash
# 设置环境变量 (必须！)
export LD_LIBRARY_PATH=/home/shawn/.local/lib/python3.10/site-packages/nvidia/cusparselt/lib:/usr/local/cuda/targets/aarch64-linux/lib:/lib/aarch64-linux-gnu:/usr/local/cuda/lib64:$LD_LIBRARY_PATH
```

### 2. 安装其他依赖

```bash
pip install py-trees ultralytics sherpa-onnx sounddevice requests
```

### 3. 编译 CAN 驱动

```bash
cd ~/sounda/robomaster_sdk_can
bash build.sh
```

### 4. 下载音频模型 (~430 MB)

```bash
python3 ~/sounda/s1_vlm_robot/scripts/download_audio_models.py
```

### 5. 启动 API 代理服务

API 代理服务将请求转发到阿里云 Bailian API (Qwen-VL 视觉语言模型)。

**配置 API Key:**

```bash
# 方法1: 环境变量 (推荐)
export BAILIAN_API_KEY=your-api-key

# 方法2: 编辑配置文件
nano ~/Documents/sounda/api_proxy/config.json
# 设置 "api_key": "your-api-key"
```

**启动代理服务:**

```bash
# 启动 (默认端口 8080)
cd ~/Documents/sounda/api_proxy
./start_proxy.sh

# 或直接运行 Python
python3 ~/Documents/sounda/api_proxy/bailian_proxy.py --api-key your-api-key

# 验证服务
curl http://localhost:8080/health
```

**获取 API Key:**

1. 访问 [阿里云百炼平台](https://bailian.console.aliyun.com/)
2. 开通服务并获取 API Key (DashScope API Key)
3. 支持模型: qwen-vl-plus, qwen-vl-max

### 6. 编译 ROS2 包

```bash
cd ~/Documents/sounda/ros2_ws
source /opt/ros/humble/setup.bash
colcon build --packages-select s1_vlm_robot
source install/setup.bash
```

### 7. 启动系统

```bash
# 完整系统
ros2 launch s1_vlm_robot s1_vlm_robot_qwen.launch.py

# 禁用行为树
ros2 launch s1_vlm_robot s1_vlm_robot_qwen.launch.py use_behavior_tree:=false

# 禁用障碍物检测
ros2 launch s1_vlm_robot s1_vlm_robot_qwen.launch.py use_obstacle_detection:=false
```

---

## 🎤 语音交互

### 唤醒词

| 类型 | 唤醒词 |
|------|--------|
| **英文** | `sounda`, `songda`, `sangda` |
| **中文** | `桑打`, `桑大`, `桑达`, `桑答` |

### 指令示例

| 指令 | 响应 |
|------|------|
| "你好" | "你好呀！很高兴见到你" |
| "向前走" | 执行移动动作 |
| "跟着我" | 切换到跟随模式 |
| "去巡逻" | 切换到巡逻模式 |
| "停止" | 停止移动 |

---

## 🌳 行为树系统

### 架构

```
摄像头 ──→ obstacle_detector ──→ /obstacle_status
                                      ↓
语音 ──→ VLM ──→ vlm_parser ──→ /behavior_task
                                      ↓
                          behavior_tree_node (10 Hz)
                          ┌─────────────────────────┐
                          │ 优先级: 避障 > 任务 > 自主 │
                          └─────────────────────────┘
```

### 语音切换模式

| 指令 | 模式 | 行为 |
|------|------|------|
| "跟着我" | follow | 自动跟随检测到的人 |
| "去巡逻" | patrol | 自主探索周围环境 |
| "待命" | idle | 保持静止 |

### 避障

**障碍物检测在 50cm 内触发紧急避障，优先级最高。**

---

## 📊 性能指标

| 组件 | GPU 性能 |
|------|---------|
| KWS 唤醒 | 30-50 ms |
| ASR 识别 | 0.2x RTF |
| TTS 合成 | 0.5-1 s |
| YOLO 检测 | ~30 ms |
| 行为树 tick | ~5 ms |
| 端到端避障 | <100 ms |

---

## 🔧 故障排查

### PyTorch CUDA 不可用
```bash
# 检查 CUDA
python3 -c "import torch; print('CUDA:', torch.cuda.is_available())"

# 如果显示 False，检查环境变量
export LD_LIBRARY_PATH=/home/shawn/.local/lib/python3.10/site-packages/nvidia/cusparselt/lib:/lib/aarch64-linux-gnu:/usr/local/cuda/lib64:$LD_LIBRARY_PATH
```

### torchvision 报错
```bash
# torchvision 必须从源码编译，详见
cat docs/AI_FRAMEWORKS_CUDA_BUILD.md
```

### sherpa_onnx CUDA 不兼容
```bash
# sherpa_onnx 必须从源码编译 CUDA 12 版本，详见
cat docs/AI_FRAMEWORKS_CUDA_BUILD.md
```

### 行为树报错
```bash
pip install py-trees
```

### YOLO 模型下载慢
```bash
wget https://github.com/ultralytics/assets/releases/download/v8.1.0/yolov8n.pt
```

### API 代理服务未运行
```bash
# 检查服务状态
curl http://localhost:8080/health

# 启动服务
cd ~/Documents/sounda/api_proxy && ./start_proxy.sh

# 检查端口占用
lsof -i:8080
```

### API Key 未配置
```bash
# 检查配置
curl http://localhost:8080/config

# 设置环境变量
export BAILIAN_API_KEY=your-api-key

# 或编辑配置文件
nano ~/Documents/sounda/api_proxy/config.json
```

### 麦克风未识别
```bash
arecord -l
```

---

## ✅ 检查清单

- [ ] PyTorch CUDA 版本已安装 (torch.cuda.is_available() = True)
- [ ] torchvision 已从源码编译
- [ ] sherpa_onnx 已从源码编译 (CUDA 12 版本)
- [ ] LD_LIBRARY_PATH 环境变量已设置
- [ ] CAN 驱动已编译
- [ ] 音频模型已下载
- [ ] API 代理服务运行中 (localhost:8080)
- [ ] py-trees 已安装
- [ ] ultralytics 已安装

---

**版本**: 5.1.0 | **更新日期**: 2026-03-29