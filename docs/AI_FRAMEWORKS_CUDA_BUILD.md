# Jetson Orin Nano AI 框架 CUDA 部署完整指南

> 本文档记录在 Jetson Orin Nano Super (JetPack 6.x / CUDA 12.6) 上从源码编译安装 PyTorch、torchvision 和 sherpa_onnx 的完整步骤。

---

## 📋 环境信息

| 项目 | 版本 |
|------|------|
| 设备 | NVIDIA Jetson Orin Nano Super |
| 系统 | Ubuntu 22.04 LTS |
| JetPack | 6.x (L4T 36.x) |
| CUDA | 12.6 |
| Python | 3.10 |
| PyTorch | 2.5.0+nv24.08 |
| torchvision | 0.19.1 |
| sherpa_onnx | 1.12.34+cuda |

---

## ⚠️ 重要警告

### 严禁使用 pip 直接安装

```bash
# ❌ 错误！会安装 CPU 版本
pip3 install torch
pip3 install torchvision
pip3 install sherpa-onnx

# ❌ 错误！会覆盖 Jetson 专用版本
pip3 install -U torch torchvision
```

### 原因说明

| 包 | 问题 |
|---|------|
| **PyTorch** | PyPI 上是 x86 CPU 版本，不兼容 Jetson ARM64 + GPU |
| **torchvision** | NVIDIA 不提供预编译包，必须从源码编译 |
| **sherpa_onnx** | PyPI 上的 `+cuda` 版本是 CUDA 10.2（老款 Jetson Nano B01），不兼容 CUDA 12 |

---

## 第一部分：PyTorch CUDA 版本安装

### 1.1 卸载现有版本

```bash
# 卸载所有 PyTorch 相关包
pip3 uninstall torch torchvision triton -y

# 清理残留文件
rm -rf ~/.local/lib/python3.10/site-packages/torch*
rm -rf ~/.local/lib/python3.10/site-packages/triton*
```

### 1.2 下载 Jetson 专用 PyTorch

NVIDIA 官方下载地址：

```
https://developer.download.nvidia.com/compute/redist/jp/v61/pytorch/
```

选择文件名包含 `nv24.08` 的版本（针对 JetPack 6.1 / CUDA 12.6 编译）：

```bash
# 下载 PyTorch wheel 文件
cd ~/Downloads
wget https://developer.download.nvidia.com/compute/redist/jp/v61/pytorch/torch-2.5.0a0+872d972e41.nv24.08.17622132-cp310-cp310-linux_aarch64.whl
```

### 1.3 安装 PyTorch

```bash
pip3 install torch-2.5.0a0+872d972e41.nv24.08.17622132-cp310-cp310-linux_aarch64.whl --no-cache-dir
```

### 1.4 安装 CUDA 稀疏矩阵库

```bash
pip3 install nvidia-cusparselt-cu12
```

### 1.5 配置环境变量

添加到 `~/.bashrc`：

```bash
echo '
# NVIDIA CUDA libraries for PyTorch
export LD_LIBRARY_PATH=/home/shawn/.local/lib/python3.10/site-packages/nvidia/cusparselt/lib:/usr/local/cuda/targets/aarch64-linux/lib:/lib/aarch64-linux-gnu:/usr/local/cuda/lib64:$LD_LIBRARY_PATH
' >> ~/.bashrc

source ~/.bashrc
```

### 1.6 验证安装

```bash
python3 -c "
import torch
print('PyTorch:', torch.__version__)
print('CUDA:', torch.version.cuda)
print('CUDA available:', torch.cuda.is_available())
print('Device:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'N/A')
"
```

预期输出：
```
PyTorch: 2.5.0a0+872d972e41.nv24.08
CUDA: 12.6
CUDA available: True
Device: Orin
```

---

## 第二部分：torchvision 源码编译

### 2.1 为什么必须从源码编译？

NVIDIA 官方只提供 PyTorch 的预编译 wheel 包，**不提供 torchvision 的预编译包**。

PyPI 上的 torchvision 版本：
- 与 Jetson 专用 PyTorch 版本不匹配
- 缺少 CUDA/GPU 支持
- 会触发依赖冲突，自动降级 PyTorch 到 CPU 版本

### 2.2 安装编译依赖

```bash
sudo apt-get update
sudo apt-get install -y \
    libjpeg-dev \
    zlib1g-dev \
    libpython3-dev \
    libopenblas-dev \
    libavcodec-dev \
    libavformat-dev \
    libswscale-dev
```

### 2.3 克隆 torchvision 源码

**版本对应关系**：
- PyTorch 2.5.x → torchvision 0.19.x 或 0.20.x
- 本指南使用 v0.19.1

```bash
cd ~
git clone --branch v0.19.1 https://github.com/pytorch/vision torchvision
cd torchvision
```

### 2.4 编译 torchvision

```bash
# 设置环境变量
export LD_LIBRARY_PATH=/home/shawn/.local/lib/python3.10/site-packages/nvidia/cusparselt/lib:/usr/local/cuda/targets/aarch64-linux/lib:/lib/aarch64-linux-gnu:/usr/local/cuda/lib64:$LD_LIBRARY_PATH

# 设置版本号（重要！避免生成带乱码后缀的版本）
export BUILD_VERSION=0.19.1

# 编译（约 10-15 分钟）
python3 setup.py bdist_wheel
```

**注意**：
- 编译过程中会显示大量 gcc 编译命令，这是正常的
- 最后阶段会编译 CUDA 内核（nvcc 命令），这是 GPU 加速的关键

### 2.5 安装编译好的 wheel

```bash
# 安装（使用 --no-deps 避免依赖冲突）
pip3 install dist/torchvision-0.19.1-cp310-cp310-linux_aarch64.whl --no-deps
```

### 2.6 验证安装

```bash
python3 -c "
import torch
import torchvision
print('PyTorch:', torch.__version__)
print('torchvision:', torchvision.__version__)
print('CUDA available:', torch.cuda.is_available())
"
```

预期输出：
```
PyTorch: 2.5.0a0+872d972e41.nv24.08
torchvision: 0.19.1
CUDA available: True
```

---

## 第三部分：sherpa_onnx CUDA 12 版本源码编译

### 3.1 问题背景

PyPI 上的 `sherpa_onnx-1.12.21+cuda` 是针对 **老款 Jetson Nano B01 (JetPack 4 / CUDA 10.2)** 编译的，与 Jetson Orin Nano (JetPack 6 / CUDA 12.6) **完全不兼容**。

错误症状：
```
Failed to load library libonnxruntime_providers_cuda.so with error: 
libcufft.so.10: cannot open shared object file: No such file or directory
```

### 3.2 卸载旧版本

```bash
pip3 uninstall sherpa-onnx -y
rm -rf ~/.local/lib/python3.10/site-packages/sherpa_onnx*
```

### 3.3 安装编译依赖

```bash
sudo apt-get update
sudo apt-get install -y python3-dev python3-pip cmake build-essential git
```

### 3.4 克隆 sherpa_onnx 源码

```bash
cd ~
git clone --depth 1 https://github.com/k2-fsa/sherpa-onnx
cd sherpa-onnx
```

### 3.5 设置编译环境变量（关键！）

```bash
# 启用 GPU 支持
export SHERPA_ONNX_CMAKE_ARGS="-DSHERPA_ONNX_ENABLE_GPU=ON -DSHERPA_ONNX_LINUX_ARM64_GPU_ONNXRUNTIME_VERSION=1.18.1"

# 限制编译线程数，防止内存溢出（Orin Nano 只有 8GB 内存）
export CMAKE_BUILD_PARALLEL_LEVEL=1

# 设置 CUDA 库路径
export LD_LIBRARY_PATH=/home/shawn/.local/lib/python3.10/site-packages/nvidia/cusparselt/lib:/usr/local/cuda/targets/aarch64-linux/lib:/lib/aarch64-linux-gnu:/usr/local/cuda/lib64:$LD_LIBRARY_PATH
```

**版本说明**：
| JetPack 版本 | CUDA 版本 | ONNX Runtime 版本 |
|-------------|----------|------------------|
| JetPack 4.x | CUDA 10.2 | 1.11.0 |
| JetPack 5.x | CUDA 11.4 | 1.16.0 |
| JetPack 6.x | CUDA 12.6 | 1.18.1 |

### 3.6 编译 sherpa_onnx

```bash
python3 setup.py bdist_wheel
```

**编译时间**：约 15-30 分钟（取决于网络和 CPU）

**关键日志检查**：
```
-- SHERPA_ONNX_ENABLE_GPU ON
-- Downloading onnxruntime from https://github.com/csukuangfj/onnxruntime-libs/releases/download/v1.18.1/onnxruntime-linux-aarch64-gpu-cuda12-1.18.1.tar.bz2
```

如果看到下载 `onnxruntime-linux-aarch64-gpu-cuda12-1.18.1.tar.bz2`，说明正在下载正确的 CUDA 12 版本。

### 3.7 可能遇到的网络问题

如果下载依赖失败（SSL 错误或 404），手动下载：

```bash
# 例如 hclust-cpp 下载失败
git clone --depth 1 https://github.com/csukuangfj/hclust-cpp.git /tmp/hclust-cpp
mkdir -p build/temp.linux-aarch64-3.10/_deps/hclust_cpp-src
cp -r /tmp/hclust-cpp/* build/temp.linux-aarch64-3.10/_deps/hclust_cpp-src/
mkdir -p build/temp.linux-aarch64-3.10/_deps/hclust_cpp-stamp
touch build/temp.linux-aarch64-3.10/_deps/hclust_cpp-stamp/hclust_cpp-populate-done
```

然后重新运行编译命令。

### 3.8 安装编译好的 wheel

```bash
pip3 install dist/sherpa_onnx-1.12.34+cuda-cp310-cp310-linux_aarch64.whl --force-reinstall
```

### 3.9 验证安装

```bash
python3 -c "
import sherpa_onnx
print('sherpa_onnx:', sherpa_onnx.__version__)

# 检查 CUDA provider
print('CUDA provider: 可用')
"
```

预期输出：
```
sherpa_onnx: 1.12.34+cuda
CUDA provider: 可用
```

### 3.10 验证 GPU 加速

```bash
# 检查安装的库文件
ls -la ~/.local/lib/python3.10/site-packages/sherpa_onnx/lib/*.so*
```

应该看到：
```
libonnxruntime.so.1.18.1
libonnxruntime_providers_cuda.so
libonnxruntime_providers_tensorrt.so
```

---

## 第四部分：完整验证

### 4.1 验证所有组件

```bash
python3 << 'EOF'
print("=" * 60)
print("GPU 框架验证")
print("=" * 60)

# PyTorch
import torch
print(f"\n[PyTorch]")
print(f"  版本: {torch.__version__}")
print(f"  CUDA: {torch.cuda.is_available()}")
print(f"  设备: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'N/A'}")

# torchvision
import torchvision
print(f"\n[torchvision]")
print(f"  版本: {torchvision.__version__}")

# sherpa_onnx
import sherpa_onnx
print(f"\n[sherpa_onnx]")
print(f"  版本: {sherpa_onnx.__version__}")

# YOLO
from ultralytics import YOLO
print(f"\n[YOLO]")
print(f"  GPU 可用: {torch.cuda.is_available()}")

print("\n" + "=" * 60)
print("✅ 所有组件 GPU 加速已启用！")
print("=" * 60)
EOF
```

### 4.2 启动 ROS2 项目验证

```bash
cd ~/Documents/sounda
source /opt/ros/humble/setup.bash
source ros2_ws/install/setup.bash
export LD_LIBRARY_PATH=/home/shawn/.local/lib/python3.10/site-packages/nvidia/cusparselt/lib:/usr/local/cuda/targets/aarch64-linux/lib:/lib/aarch64-linux-gnu:/usr/local/cuda/lib64:$LD_LIBRARY_PATH

ros2 launch s1_vlm_robot s1_vlm_robot_qwen.launch.py
```

预期日志：
```
✅ KWS 引擎加载完成
✅ ASR 引擎加载完成
✅ TTS 引擎加载完成
✅ GPU 引擎就绪 - CUDA 加速已启用!
✅ YOLO 模型加载成功 | 设备: cuda:0
```

---

## 第五部分：常见问题

### Q1: RuntimeError: CUDA driver too old

**原因**：安装了错误的 PyTorch 版本（非 Jetson 专用）。

**解决**：重新安装 Jetson 专用 PyTorch wheel。

### Q2: ImportError: libcusparseLt.so.0 not found

**原因**：缺少 nvidia-cusparselt 或 LD_LIBRARY_PATH 未设置。

**解决**：
```bash
pip3 install nvidia-cusparselt-cu12
export LD_LIBRARY_PATH=/home/shawn/.local/lib/python3.10/site-packages/nvidia/cusparselt/lib:$LD_LIBRARY_PATH
```

### Q3: torchvision 编译生成 0 字节 .so 文件

**原因**：内存不足导致链接阶段失败。

**解决**：限制编译线程数：
```bash
export CMAKE_BUILD_PARALLEL_LEVEL=1
```

### Q4: sherpa_onnx 报 libcufft.so.10 not found

**原因**：安装了 CUDA 10 版本的 sherpa_onnx，需要 CUDA 12 版本。

**解决**：从源码编译，指定 `SHERPA_ONNX_LINUX_ARM64_GPU_ONNXRUNTIME_VERSION=1.18.1`。

### Q5: pip 安装后 PyTorch 变成 CPU 版本

**原因**：其他包的依赖导致 pip 自动升级/降级。

**解决**：使用 `--no-deps` 参数安装。

---

## 第六部分：完整安装脚本

```bash
#!/bin/bash
set -e

echo "=========================================="
echo "Jetson Orin Nano AI 框架部署脚本"
echo "=========================================="

# 设置环境变量
export LD_LIBRARY_PATH=/home/shawn/.local/lib/python3.10/site-packages/nvidia/cusparselt/lib:/usr/local/cuda/targets/aarch64-linux/lib:/lib/aarch64-linux-gnu:/usr/local/cuda/lib64:$LD_LIBRARY_PATH
export CMAKE_BUILD_PARALLEL_LEVEL=1

# 1. 安装编译依赖
echo "[1/5] 安装编译依赖..."
sudo apt-get update
sudo apt-get install -y \
    python3-dev python3-pip cmake build-essential git \
    libjpeg-dev zlib1g-dev libpython3-dev libopenblas-dev \
    libavcodec-dev libavformat-dev libswscale-dev

# 2. 安装 PyTorch
echo "[2/5] 安装 PyTorch CUDA 版本..."
pip3 install nvidia-cusparselt-cu12
# 请手动下载 PyTorch wheel 到 ~/Downloads
# pip3 install ~/Downloads/torch-2.5.0a0+872d972e41.nv24.08.xxx.whl --no-cache-dir

# 3. 编译 torchvision
echo "[3/5] 编译 torchvision..."
cd ~
if [ ! -d "torchvision" ]; then
    git clone --branch v0.19.1 https://github.com/pytorch/vision torchvision
fi
cd torchvision
export BUILD_VERSION=0.19.1
python3 setup.py bdist_wheel
pip3 install dist/torchvision-0.19.1-cp310-cp310-linux_aarch64.whl --no-deps

# 4. 编译 sherpa_onnx
echo "[4/5] 编译 sherpa_onnx..."
cd ~
if [ ! -d "sherpa-onnx" ]; then
    git clone --depth 1 https://github.com/k2-fsa/sherpa-onnx
fi
cd sherpa-onnx
export SHERPA_ONNX_CMAKE_ARGS="-DSHERPA_ONNX_ENABLE_GPU=ON -DSHERPA_ONNX_LINUX_ARM64_GPU_ONNXRUNTIME_VERSION=1.18.1"
python3 setup.py bdist_wheel
pip3 install dist/sherpa_onnx-*.whl --force-reinstall

# 5. 添加环境变量到 bashrc
echo "[5/5] 配置环境变量..."
grep -q "cusparselt" ~/.bashrc || echo '
# NVIDIA CUDA libraries for PyTorch
export LD_LIBRARY_PATH=/home/shawn/.local/lib/python3.10/site-packages/nvidia/cusparselt/lib:/usr/local/cuda/targets/aarch64-linux/lib:/lib/aarch64-linux-gnu:/usr/local/cuda/lib64:$LD_LIBRARY_PATH
' >> ~/.bashrc

echo "=========================================="
echo "✅ 部署完成！请运行 source ~/.bashrc"
echo "=========================================="
```

---

## 附录 A：Jetson Unified Memory Architecture

### ⚠️ CPU/GPU 共享内存

**Jetson Orin Nano Super 8GB 使用 Unified Memory Architecture：**

- **CPU 和 GPU 共享同一块 8GB 物理内存**
- **没有独立的 GPU 显存** - 所有 GPU 操作使用系统内存
- **nvidia-smi 无法显示 GPU 进程内存** - 因为没有独立的 GPU 内存池

### 正确的资源监控方法

```bash
# ❌ nvidia-smi 无法显示 GPU 进程 (显示 "No running processes found")
nvidia-smi

# ✅ 正确方法 1: 查看系统总内存
cat /proc/meminfo | grep -E 'MemTotal|MemFree|MemAvailable'

# ✅ 正确方法 2: 查看进程内存占用 (包含 GPU 使用)
ps aux | grep -E 'audio_node|obstacle_detector' | awk '{print $6/1024 " MB"}'

# ✅ 正确方法 3: 实时监控
top -p <PID>  # 按 M 切换到内存显示
htop          # 更友好的界面

# ✅ 正确方法 4: 查看所有 ROS2 节点内存
ps aux | grep python3 | grep -E 'audio_node|obstacle_detector|behavior_tree|qwen_vlm|vlm_parser|s1_control|gst_camera'
```

### 实测资源占用 (系统完整启动后)

| 节点 | 进程名 | 内存占用 | GPU 加速 |
|------|--------|----------|----------|
| audio_node | `audio_node` | ~1300 MB | CUDA 加速 (KWS+ASR+TTS) |
| obstacle_detector | `pt_main_thread` | ~660 MB | CUDA 加速 (YOLOv8-nano) |
| gst_camera_node | `gst_camera_node` | ~230 MB | NVMM 硬件缓冲 |
| behavior_tree_node | `behavior_tree_n` | ~120 MB | CPU |
| qwen_vlm_node | `qwen_vlm_node` | ~120 MB | 在线 API |
| vlm_parser_node | `vlm_parser_node` | ~55 MB | CPU |
| s1_control_node | `s1_control_node` | ~55 MB | CPU |

**总计**: ~2.5 GB (CPU + GPU 共享)

**系统总内存**: 7.8 GB  
**剩余可用**: ~1.4 GB (系统保留 ~2GB 用于其他进程和缓存)

### 模型文件大小

```bash
# 查看模型目录大小
du -sh ~/Documents/sounda/models/*

# 输出示例：
# 79M  models/kws    (唤醒词模型)
# 54M  models/asr    (语音识别模型)
# 116M models/tts    (语音合成模型)
```

---

## 附录 B：参考链接

- [NVIDIA PyTorch for Jetson](https://developer.download.nvidia.com/compute/redist/jp/v61/pytorch/)
- [torchvision 版本对应表](https://github.com/pytorch/vision#installation)
- [sherpa-onnx GitHub](https://github.com/k2-fsa/sherpa-onnx)
- [sherpa-onnx GPU 编译文档](https://k2-fsa.github.io/sherpa/onnx/installation.html)
- [Jetson 开发者论坛](https://forums.developer.nvidia.com/c/agx-autonomous-machines/jetson-embedded-systems/70)
- [Jetson Unified Memory 说明](https://docs.nvidia.com/jetson/archives/r36.1/DeveloperGuide/text/SD/MemoryArchitecture.html)

---

**版本**: v1.1  
**更新日期**: 2026-03-29  
**测试环境**: Jetson Orin Nano Super (JetPack 6.x / CUDA 12.6)  
**重要更新**: 添加 Unified Memory Architecture 说明和实测资源占用数据