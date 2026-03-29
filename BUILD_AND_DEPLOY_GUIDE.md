# 🚀 RoboMaster S1 完整项目编译部署指南

> 本指南帮助你从源代码编译 RoboMaster CAN 驱动，并将所有组件部署到 Jetson Orin Nano Super 上。

---

## ⚠️ Jetson Unified Memory Architecture

**Jetson Orin Nano Super 8GB 使用 CPU/GPU 共享内存架构 (Unified Memory)！**

### 关键特性
- **CPU 和 GPU 共享同一块 8GB 物理内存** - 没有独立的 GPU 显存
- **nvidia-smi 无法显示 GPU 进程** - 所有内存使用统一显示在系统内存中
- **资源监控必须使用系统内存工具** - `ps aux`, `top`, `htop`, `cat /proc/meminfo`

### 实测资源占用 (系统完整启动)

| 节点 | 内存占用 | 说明 |
|------|----------|------|
| audio_node (Sherpa-ONNX) | ~1300 MB | KWS+ASR+TTS GPU 加速 |
| obstacle_detector (YOLO) | ~660 MB | YOLOv8-nano GPU 加速 |
| gst_camera_node (NVMM) | ~230 MB | GStreamer 硬件缓冲 |
| 其他节点 | ~350 MB | behavior_tree, VLM, control |
| **总计** | **~2.5 GB** | CPU + GPU 共享 |

**剩余可用**: ~1.4 GB (系统保留 ~2GB)

详见: [docs/AI_FRAMEWORKS_CUDA_BUILD.md#附录-a-jetson-unified-memory-architecture](docs/AI_FRAMEWORKS_CUDA_BUILD.md)

---

## ⚠️ 重要：AI 框架 CUDA 编译

**在开始之前，必须先完成 AI 框架 CUDA 环境编译！**

详见：[docs/AI_FRAMEWORKS_CUDA_BUILD.md](docs/AI_FRAMEWORKS_CUDA_BUILD.md)

关键要点：
- ❌ 不要使用 `pip install torch torchvision sherpa-onnx` (会安装 CPU 版本)
- ✅ PyTorch 必须使用 NVIDIA Jetson 专用 wheel
- ✅ torchvision 必须从源码编译
- ✅ sherpa_onnx 必须从源码编译 (CUDA 12 版本)
- ✅ 必须设置 LD_LIBRARY_PATH 环境变量

---

## 📋 前置准备清单

### 在工作 PC 上 (Windows/Linux/macOS)
- [ ] CMake >= 3.16 (https://cmake.org/)
- [ ] C++ 编译器 (GCC 11+/Clang/MSVC)
- [ ] Git
- [ ] Python 3.8+
- [ ] SSH 客户端 (连接 Jetson)
- [ ] 可选: Docker Desktop (用于交叉编译)

### 在 Jetson 设备上
- [ ] JetPack 6.x (搭载 CUDA 12.6)
- [ ] ROS2 Humble
- [ ] Python 3.10
- [ ] PyTorch 2.5.0+nv24.08 (Jetson 专用)
- [ ] torchvision 0.19.1 (源码编译)
- [ ] CAN 接口已配置 (`/dev/can1`)
- [ ] 摄像头和麦克风已连接

---

## 🔧 第一步：在本地编译 RoboMaster 驱动

### Linux/Jetson 本地编译（推荐）
```bash
cd ~/sounda/robomaster_sdk_can
chmod +x build.sh
./build.sh
```

**输出说明:**
```
✅ 编译完成！
📂 黑盒驱动已放入: robomaster_sdk_can/build/examples/
   - s1_move (主控制程序) ✅
   - run_vel, read_enc, move_gimbal (示例程序)
```

### Windows 本地编译

需要安装以下工具：
1. **CMake** (https://cmake.org/download/)
2. **Visual Studio** 或 **MinGW-w64**
3. **Git Bash** (用于运行脚本)

然后执行：
```powershell
cd h:\sounda\robomaster_sdk_can
.\build.bat
```

### 手动编译步骤
如果脚本不可用，手动执行：
```bash
cd ~/sounda/robomaster_sdk_can
mkdir build && cd build
cmake -DCMAKE_BUILD_TYPE=Release ..
make -j4
```

编译产物位置：
```
build/examples/
  ├── s1_move           # 👈 这是黑盒驱动！
  ├── run_vel
  ├── read_enc
  ├── move_gimbal
  └── threading
```

---

## 📦 第二步：部署 s1_move 黑盒到项目

复制编译产物到项目目录：
```bash
# Linux/Jetson
cp robomaster_sdk_can/build/examples/s1_move \
   s1_vlm_robot/blackbox/s1_move
chmod +x s1_vlm_robot/blackbox/s1_move

# 验证
ls -la s1_vlm_robot/blackbox/
```

**验证输出:**
```
-rwxr-xr-x s1_move*
```

---

## 🎵 第三步：下载音频模型 (Sherpa-ONNX)

### 自动下载脚本
```bash
cd ~/sounda
python3 s1_vlm_robot/scripts/download_audio_models.py
```

**压缩包尺寸参考:**
```
models/kws/  ≈ 80 MB    (唤醒词识别)
models/asr/  ≈ 200 MB   (语音识别)
models/tts/  ≈ 150 MB   (语音合成)
───────────
总计         ≈ 430 MB
```

### 目录结构验证
```bash
tree models/ -I "__pycache__"
```

**预期输出:**
```
models/
├── kws/
│   ├── encoder-epoch-12-avg-2-chunk-16-left-64.onnx
│   ├── decoder-epoch-12-avg-2-chunk-16-left-64.onnx
│   ├── joiner-epoch-12-avg-2-chunk-16-left-64.onnx
│   ├── tokens.txt
│   └── keywords.txt
├── asr/
│   ├── encoder-epoch-99-avg-1.onnx
│   ├── decoder-epoch-99-avg-1.onnx
│   ├── joiner-epoch-99-avg-1.onnx
│   └── tokens.txt
└── tts/
    ├── vits.onnx
    ├── lexicon.txt
    └── tokens.txt
```

---

## 👁️ 第四步：配置 VLM API (Qwen-VL)

本项目使用 **Qwen-VL 在线 API** (阿里云 Bailian)，无需本地部署模型。

### 获取 API Key

1. 访问 [阿里云百炼平台](https://bailian.console.aliyun.com/)
2. 开通服务并获取 API Key (DashScope API Key)
3. 支持模型: `qwen-vl-plus`, `qwen-vl-max`

### 启动 API 代理服务

项目已包含 API 代理服务 (`api_proxy/`)，将请求转发到 Bailian API。

```bash
# 方法1: 环境变量配置 (推荐)
export BAILIAN_API_KEY=your-api-key
cd ~/Documents/sounda/api_proxy
./start_proxy.sh

# 方法2: 编辑配置文件
nano ~/Documents/sounda/api_proxy/config.json
# 设置 "api_key": "your-api-key"
./start_proxy.sh

# 验证服务运行
curl http://localhost:8080/health
```

### API 代理服务端点

| 端点 | 说明 |
|------|------|
| `GET /health` | 健康检查 |
| `GET /config` | 显示配置状态 |
| `POST /v1/chat/completions` | OpenAI 兼容 API |

### 配置说明

VLM 配置文件位于 `config/vlm_prompt.yaml`，包含：
- API 端点地址
- 模型选择 (qwen-vl-plus)
- 提示词模板

---

## 🚀 第五步：生成最终项目结构

验证所有文件都已准备好：
```bash
cd ~/sounda
ls -la
```

**最终结构（预期）:**
```
sounda/
├── robomaster_sdk_can/          # ✅ C++ 驱动源码
│   ├── build/
│   ├── src/
│   ├── include/
│   ├── examples/
│   └── README.md
├── s1_vlm_robot/                # ✅ 完整 ROS2 项目
│   ├── setup.py
│   ├── package.xml
│   ├── s1_vlm_robot/
│   │   ├── nodes/
│   │   │   ├── audio_node.py
│   │   │   ├── qwen_vlm_node.py
│   │   │   ├── vlm_parser_node.py
│   │   │   ├── behavior_tree_node.py
│   │   │   ├── obstacle_detector.py
│   │   │   └── s1_control_node.py
│   │   ├── behaviors/            # 行为树节点
│   │   └── blackbox/
│   │       └── s1_move           # ✅ 黑盒驱动二进制
│   ├── launch/
│   │   └── s1_vlm_robot_qwen.launch.py
│   └── config/
│       ├── vlm_prompt.yaml
│       └── behavior_config.yaml
├── models/                       # ✅ 语音模型
│   ├── kws/      (80 MB)
│   ├── asr/      (200 MB)
│   └── tts/      (150 MB)
└── docs/
    └── AI_FRAMEWORKS_CUDA_BUILD.md  # ⭐ AI 框架编译指南
```

---

## 🐳 第六步：部署到 Jetson (Docker 方式)

### 在 Jetson 设备上执行

**1. 启动容器并挂载所有必需的资源:**
```bash
cd ~/sounda

jetson-containers run --name s1-robot \
    --network host \
    --device /dev/video0 \
    --device /dev/snd \
    -v $(pwd):/sounda \
    -it dustynv/nano_llm:humble /bin/bash
```

**2. 容器内安装 ROS2 依赖:**
```bash
# 在容器中
apt-get update
apt-get install -y \
    python3-pip \
    libsndfile1 \
    sox \
    alsa-utils

pip install sherpa-onnx sounddevice numpy
```

**3. 编译 ROS2 包:**
```bash
# 在容器内
cd /sounda
mkdir -p ros2_ws/src
cp -r s1_vlm_robot ros2_ws/src/

cd ros2_ws
colcon build --packages-select s1_vlm_robot
source install/setup.bash
```

**4. 启动系统:**
```bash
# 在容器内
ros2 launch s1_vlm_robot s1_vlm_robot.launch.py
```

### 直接在 Jetson 编译部署（无 Docker）

如果你的 Jetson 已有 ROS2 环境：
```bash
cd ~/sounda

# 1. 进入 ROS2 环境
source /opt/ros/humble/setup.bash

# 2. 创建工作空间
mkdir -p ~/ros2_ws/src
cd ~/ros2_ws/src
ln -s ~/sounda/s1_vlm_robot .

# 3. 编译
cd ~/ros2_ws
colcon build --symlink-install

# 4. 启动
source install/setup.bash
ros2 launch s1_vlm_robot s1_vlm_robot.launch.py
```

---

## ✅ 测试和验证

### 1. 测试黑盒驱动
```bash
# 直接测试 s1_move
./s1_vlm_robot/blackbox/s1_move can1 --vx 0.3 --omega 0.0
# 预期: S1 底盘向前移动

# 测试停止
./s1_vlm_robot/blackbox/s1_move can1 --vx 0.0 --omega 0.0
```

### 2. 测试音频识别
```bash
python3 -c "import sherpa_onnx; print(sherpa_onnx.__version__)"
# 预期: 输出版本号，如 1.9.0
```

### 3. 测试 ROS2 启动
```bash
ros2 launch s1_vlm_robot s1_vlm_robot.launch.py
# 预期: 
# [audio_node-1] 🔥 正在将 Sherpa-ONNX 引擎加载至内存...
# [vlm_parser_node-1] vlm_parser_node started
# [s1_control_node-1] s1_control_node started
```

### 4. 功能集成测试
```bash
# 在另一个终端
ros2 topic pub /speak std_msgs/String "data: 'hello world'"
# 预期: 喇叭播放 "hello world"

ros2 topic pub /cmd_vel geometry_msgs/Twist \
    "{linear: {x: 0.5, y: 0, z: 0}, angular: {x: 0, y: 0, z: 0.2}}"
# 预期: S1 底盘向前并向左转
```

---

## 🆘 常见问题排查

### 编译错误

#### 问题：CMake not found
```
Solution: 安装 CMake
sudo apt-get install cmake
```

#### 问题：C++ 编译错误（std::string 等）
```
Solution: 确保 C++17 标准被启用
cmake -DCMAKE_CXX_STANDARD=17 ..
```

#### 问题：找不到 robomaster/can_streambuf.hpp
```
Solution: 检查包含路径
cd build
cmake -DCMAKE_BUILD_TYPE=Release ..
```

### 运行时错误

#### 问题：/dev/can1 not found
```bash
# 检查 CAN 接口
ip link show | grep can

# 配置 CAN 接口
sudo ip link add dev vcan0 type vxcan
sudo ip link set up vcan0
```

#### 问题：models 目录找不到
```bash
# 确保模型路径正确
export MODEL_DIR=~/sounda/models
python3 s1_vlm_robot/scripts/download_audio_models.py
```

#### 问题：Sherpa-ONNX 包导入错误
```bash
# sherpa_onnx 必须从源码编译 CUDA 12 版本
# 详见 docs/AI_FRAMEWORKS_CUDA_BUILD.md
```

---

## 📊 项目完成度检查

- [x] **编译 RoboMaster 驱动** (C++ 黑盒)
- [x] **下载语音模型** (430 MB)
- [x] **配置 VLM API** (Qwen-VL)
- [x] **编译 AI 框架** (PyTorch + torchvision + sherpa_onnx)
- [x] **部署 ROS2 项目**
- [x] **配置启动文件**
- [x] **行为树系统**
- [ ] 在 Jetson 上完整测试运行
- [ ] 整合硬件接口 (摄像头、麦克风、CAN)
- [ ] 功能完整测试

---

## 🎯 后续优化

1. **模型量化** (INT8 推理 加速 3-5 倍)
2. **多线程优化** (ASR/TTS 并行)
3. **硬件 AEC** (回声消除)
4. **路径规划** (导航模块集成)
5. **行为树** (策略决策系统)

---

## 📞 获取帮助

如遇问题，请提供：
- [ ] 完整的编译错误日志
- [ ] 运行的完整命令
- [ ] 硬件配置 (Jetson/CAN 驱动)
- [ ] ROS2 版本: `ros2 --version`
- [ ] Python 版本: `python3 --version`

---

**祝你编译部署顺利！🚀**
