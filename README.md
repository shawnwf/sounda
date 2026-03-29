# S1 VLM Robot - DJI 机甲大师 S1 智能机器人

## 📋 项目概述

基于 **NVIDIA Jetson Orin Nano** 的 DJI RoboMaster S1 机器人智能交互系统，集成：

- **语音交互**: Sherpa-ONNX 离线语音识别 (ASR) + TTS 语音合成
- **视觉语言**: Qwen-VL 在线多模态大模型 (Bailian Coding Plan API)
- **行为树**: py_trees 实时决策系统 (避障 + 任务 + 自主行为)
- **障碍物检测**: YOLOv8-nano 实时视觉检测
- **机器人控制**: DJI RoboMaster S1 CAN 协议 (剑桥大学开源)
- **边缘计算**: NVIDIA Jetson Orin Nano Super 8GB

## ✅ 当前状态

### ⚠️ Jetson Unified Memory Architecture

**Jetson Orin Nano Super 8GB 使用 CPU/GPU 共享内存架构 (Unified Memory)！**

- **CPU 和 GPU 共享同一块 8GB 物理内存**
- **nvidia-smi 无法显示单独的 GPU 进程** - 所有内存使用统一显示在系统内存中
- **资源监控必须使用系统内存工具**：`ps aux`, `cat /proc/meminfo`, `top`

### 实际资源占用 (实测数据)

| 组件 | 状态 | 内存占用 | 说明 |
|------|------|----------|------|
| **audio_node (KWS+ASR+TTS)** | ✅ GPU 加速 | ~1300 MB | Sherpa-ONNX 1.12.34+cuda (CUDA 12) |
| **obstacle_detector (YOLO)** | ✅ GPU 加速 | ~660 MB | YOLOv8-nano GPU 加速 |
| **gst_camera_node (NVMM)** | ✅ 硬件加速 | ~230 MB | GStreamer NVMM 硬件缓冲 |
| **behavior_tree_node** | ✅ 运行中 | ~120 MB | py_trees 10Hz tick |
| **qwen_vlm_node** | ✅ 在线 | ~120 MB | Qwen-VL via Bailian API |
| **vlm_parser_node** | ✅ 运行中 | ~55 MB | JSON 解析 |
| **s1_control_node** | ✅ 运行中 | ~55 MB | CAN 控制 |
| **CAN 驱动** | ✅ 已编译 | - | 剑桥 RoboMaster SDK |
| **ROS2 包** | ✅ 已编译 | - | `s1_vlm_robot` |

**总内存占用**: ~2.5 GB (CPU+GPU共享)

**剩余可用内存**: ~1.4 GB (系统保留 ~2GB 用于其他进程)

## 🧠 行为树系统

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
                                      ↓
                               /cmd_vel → 底盘
```

### 行为树结构

```
Root (Selector, 无记忆)
├── 🚨 紧急避障
│   ├── Condition: IsObstacleNearby
│   └── Action: EmergencyAvoid (后退 + 转向)
│
├── 📋 任务执行
│   ├── Condition: HasPendingTask
│   └── Action: ExecuteTask (VLM 下发的动作)
│
└── 🤖 自主行为
    ├── 👥 跟随模式
    ├── 🔍 巡逻模式
    └── 💤 待命
```

### 语音切换模式

| 语音指令 | 模式 | 行为 |
|---------|------|------|
| "跟着我" / "跟我来" | follow | 自动跟随检测到的人 |
| "去巡逻" / "巡逻" | patrol | 自主探索周围环境 |
| "停下" / "待命" | idle | 保持静止等待指令 |

### 避障优先级

**障碍物检测在 50cm 内触发紧急避障，优先级最高，会打断所有正在执行的任务。**

## 🛠️ 系统要求

### 硬件
- **计算平台**: NVIDIA Jetson Orin Nano Super 8GB
- **音频设备**: USB 麦克风/扬声器
- **摄像头**: CSI 或 USB 摄像头
- **存储**: 2GB+ (音频模型 430MB + YOLO 模型 + PyTorch + 代码)

### 软件
- **系统**: Ubuntu 22.04 LTS (JetPack 6.x / L4T 36.x)
- **ROS2**: Humble Hawksbill
- **Python**: 3.10
- **CUDA**: 12.6

## 📦 快速开始

### 1. 安装 AI 框架 (PyTorch + torchvision + sherpa_onnx)

⚠️ **重要**: 必须从源码编译，详见 [docs/AI_FRAMEWORKS_CUDA_BUILD.md](docs/AI_FRAMEWORKS_CUDA_BUILD.md)

```bash
# 下载并安装 Jetson 专用 PyTorch (CUDA 12.6)
# 详见 docs/AI_FRAMEWORKS_CUDA_BUILD.md
pip3 install torch-2.5.0a0+872d972e41.nv24.08.xxx.whl

# 安装 CUDA 库
pip3 install nvidia-cusparselt-cu12

# 设置环境变量 (添加到 ~/.bashrc)
export LD_LIBRARY_PATH=/home/shawn/.local/lib/python3.10/site-packages/nvidia/cusparselt/lib:/usr/local/cuda/targets/aarch64-linux/lib:/lib/aarch64-linux-gnu:/usr/local/cuda/lib64:$LD_LIBRARY_PATH
```

### 2. 编译 torchvision 和 sherpa_onnx

```bash
# 详细步骤见 docs/AI_FRAMEWORKS_CUDA_BUILD.md
```

### 3. 安装其他依赖

```bash
pip install py-trees ultralytics sherpa-onnx sounddevice requests
```

### 4. 编译 CAN 驱动

```bash
cd ~/sounda/robomaster_sdk_can
bash build.sh
```

### 5. 下载音频模型

```bash
python3 ~/sounda/s1_vlm_robot/scripts/download_audio_models.py
```

### 6. 启动 API 代理服务

API 代理服务将请求转发到阿里云 Bailian API (Qwen-VL 视觉语言模型)。

```bash
# 配置 API Key (推荐使用环境变量)
export BAILIAN_API_KEY=your-api-key

# 或编辑配置文件
nano ~/Documents/sounda/api_proxy/config.json

# 启动代理服务
cd ~/Documents/sounda/api_proxy
./start_proxy.sh

# 验证服务运行
curl http://localhost:8080/health
```

**获取 API Key:** 访问 [阿里云百炼平台](https://bailian.console.aliyun.com/) 开通服务。

### 7. 编译 ROS2 包

```bash
cd ~/Documents/sounda/ros2_ws
source /opt/ros/humble/setup.bash
colcon build --packages-select s1_vlm_robot
source install/setup.bash
```

### 8. 启动系统

```bash
# 完整系统 (行为树 + 障碍物检测)
ros2 launch s1_vlm_robot s1_vlm_robot_qwen.launch.py

# 禁用行为树
ros2 launch s1_vlm_robot s1_vlm_robot_qwen.launch.py use_behavior_tree:=false

# 禁用障碍物检测
ros2 launch s1_vlm_robot s1_vlm_robot_qwen.launch.py use_obstacle_detection:=false
```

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

## 📁 项目结构

```
sounda/
├── api_proxy/                  # API 代理服务
│   ├── bailian_proxy.py        # 代理服务主程序
│   ├── config.json             # API Key 配置
│   └── start_proxy.sh          # 启动脚本
├── models/                     # 模型目录
├── ros2_ws/                   # ROS2 工作空间
├── robomaster_sdk_can/       # 剑桥 CAN 驱动
└── s1_vlm_robot/             # ROS2 包
    ├── nodes/
    │   ├── audio_node.py            # 🎤 语音交互
    │   ├── qwen_vlm_node.py         # 🧠 Qwen-VL (Bailian API)
    │   ├── vlm_parser_node.py       # 📝 JSON 解析
    │   ├── s1_control_node.py       # 🎮 CAN 控制
    │   ├── behavior_tree_node.py    # 🌳 行为树
    │   ├── obstacle_detector.py     # 🚧 障碍物检测
    │   └── behaviors/               # 行为节点
    ├── config/
    │   ├── behavior_config.yaml     # 行为树配置
    │   └── vlm_prompt.yaml          # VLM 提示词
    └── launch/
        └── s1_vlm_robot_qwen.launch.py
```

## 📊 性能指标

| 指标 | GPU 加速值 | 说明 |
|------|-----------|------|
| KWS 唤醒检测延迟 | **30-50 ms** | GPU 加速 |
| ASR 实时因子 | **~0.2x RTF** | GPU 加速 |
| TTS 语音合成 | **0.5-1 秒** | GPU 加速 |
| YOLO 障碍物检测 | **~30 ms** | GPU 加速 |
| 行为树 tick | **~5 ms** | 10 Hz |
| 端到端避障 | **<100 ms** | 紧急响应 |
| 端到端响应 | **~2-4 秒** | 语音到动作 |

## 🔧 故障排除

### py_trees 未找到
```bash
pip install py-trees
```

### YOLO 模型下载慢
```bash
wget https://github.com/ultralytics/assets/releases/download/v8.1.0/yolov8n.pt
mv yolov8n.pt ~/sounda/s1_vlm_robot/
```

### API 代理服务未运行
```bash
# 检查服务状态
curl http://localhost:8080/health

# 启动服务
cd ~/Documents/sounda/api_proxy && ./start_proxy.sh
```

### API Key 未配置
```bash
# 设置环境变量
export BAILIAN_API_KEY=your-api-key

# 或编辑配置文件
nano ~/Documents/sounda/api_proxy/config.json
```

### ROS2 包未找到
```bash
cd ~/Documents/sounda/ros2_ws
rm -rf build install log
source /opt/ros/humble/setup.bash
colcon build --packages-select s1_vlm_robot
source install/setup.bash
```

## 📚 相关文档

- [docs/AI_FRAMEWORKS_CUDA_BUILD.md](docs/AI_FRAMEWORKS_CUDA_BUILD.md) - ⭐ AI 框架 CUDA 编译指南 (必读)
- [QUICK_START.md](QUICK_START.md) - 快速开始指南
- [BUILD_AND_DEPLOY_GUIDE.md](BUILD_AND_DEPLOY_GUIDE.md) - 编译部署指南

## 🙏 致谢

- **剑桥大学** - RoboMaster CAN 协议逆向工程
- **K2 Software Foundation** - Sherpa-ONNX 语音框架
- **Qwen Team** - Qwen-VL 多模态大模型
- **Ultralytics** - YOLOv8 目标检测
- **py_trees** - 行为树框架
- **NVIDIA** - Jetson 硬件支持

---

**版本**: 5.0.0 (Behavior Tree + PyTorch CUDA Edition) | **更新日期**: 2026-03-27