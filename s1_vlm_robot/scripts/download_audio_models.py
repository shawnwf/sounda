#!/usr/bin/env python3
"""
Sherpa-ONNX 中文音频模型下载脚本
下载 KWS (唤醒词) / ASR (语音识别) / TTS (语音合成) 模型到 models/ 目录

更新后的模型仓库：
- KWS: 使用 Paraformer 小模型作为轻量级唤醒词检测
- ASR: sherpa-onnx-streaming-zipformer-zh-14M (中文语音识别)
- TTS: sherpa-onnx-vits-zh-ll (中文语音合成)
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path

# 获取项目根目录
project_root = Path(__file__).parent.parent.parent
models_dir = project_root / "models"

# 确保模型目录存在
models_dir.mkdir(parents=True, exist_ok=True)

print("=" * 80)
print("🔥 Sherpa-ONNX 中文音频模型下载器")
print("=" * 80)

# 检查是否可以使用镜像站点
use_mirror = os.environ.get("HF_ENDPOINT", "") == "https://hf-mirror.com"
if use_mirror:
    print("⚙️  使用 HuggingFace 镜像站点：hf-mirror.com")
else:
    print("⚙️  使用 HuggingFace 主站：huggingface.co")
print("")

# ============================================================================
# 1. 下载 KWS (关键词唤醒) 模型
# 使用小型 ASR 模型配合关键词检测，因为专门的 KWS 模型已不可用
# ============================================================================
print("\n📥 第一步：下载 KWS (唤醒词识别) 模型...")
print("   注意：使用轻量级 ASR 模型进行关键词检测")
kws_dir = models_dir / "kws"
kws_dir.mkdir(parents=True, exist_ok=True)

# 使用 Paraformer 小模型作为 KWS 的替代方案
kws_repo = "csukuangfj/sherpa-onnx-paraformer-zh-small-2024-03-09"
kws_models = {
    "model.onnx": f"https://huggingface.co/{kws_repo}/resolve/main/model.onnx",
    "tokens.txt": f"https://huggingface.co/{kws_repo}/resolve/main/tokens.txt",
    "keywords.txt": "https://raw.githubusercontent.com/k2-fsa/sherpa-onnx/master/kws-models/keywords.txt",
}

for filename, url in kws_models.items():
    filepath = kws_dir / filename
    if filepath.exists() and filepath.stat().st_size > 0:
        print(f"  ✅ {filename} already exists, skipping...")
    else:
        print(f"  ⬇️  Downloading {filename}...")
        try:
            # 使用 wget 并添加重试和超时
            result = subprocess.run(
                ["wget", "-q", "--timeout=30", "--tries=3", url, "-O", str(filepath)],
                check=True, capture_output=True
            )
            if filepath.exists() and filepath.stat().st_size > 0:
                print(f"  ✅ {filename} downloaded successfully!")
            else:
                print(f"  ❌ {filename} downloaded but file is empty")
        except subprocess.CalledProcessError as e:
            print(f"  ❌ Failed to download {filename}")
            print(f"     URL: {url}")
            # 如果下载失败，删除空文件
            if filepath.exists():
                filepath.unlink()

# ============================================================================
# 2. 下载 ASR (语音识别) 模型 - 使用 Zipformer 中文模型
# ============================================================================
print("\n📥 第二步：下载 ASR (语音识别) 模型...")
asr_dir = models_dir / "asr"
asr_dir.mkdir(parents=True, exist_ok=True)

# 使用 sherpa-onnx-streaming-zipformer-zh-14M 中文 ASR 模型
asr_repo = "csukuangfj/sherpa-onnx-streaming-zipformer-zh-14M-2023-02-23"
asr_models = {
    "encoder-epoch-99-avg-1.onnx": 
        f"https://huggingface.co/{asr_repo}/resolve/main/encoder-epoch-99-avg-1.onnx",
    "decoder-epoch-99-avg-1.onnx": 
        f"https://huggingface.co/{asr_repo}/resolve/main/decoder-epoch-99-avg-1.onnx",
    "joiner-epoch-99-avg-1.onnx": 
        f"https://huggingface.co/{asr_repo}/resolve/main/joiner-epoch-99-avg-1.onnx",
    "tokens.txt": 
        f"https://huggingface.co/{asr_repo}/resolve/main/tokens.txt",
}

for filename, url in asr_models.items():
    filepath = asr_dir / filename
    if filepath.exists() and filepath.stat().st_size > 0:
        print(f"  ✅ {filename} already exists, skipping...")
    else:
        print(f"  ⬇️  Downloading {filename}...")
        try:
            result = subprocess.run(
                ["wget", "-q", "--timeout=30", "--tries=3", url, "-O", str(filepath)],
                check=True, capture_output=True
            )
            if filepath.exists() and filepath.stat().st_size > 0:
                print(f"  ✅ {filename} downloaded successfully!")
            else:
                print(f"  ❌ {filename} downloaded but file is empty")
        except subprocess.CalledProcessError as e:
            print(f"  ❌ Failed to download {filename}")
            print(f"     URL: {url}")
            if filepath.exists():
                filepath.unlink()

# ============================================================================
# 3. 下载 TTS (语音合成) 模型 - VITS 中文模型
# ============================================================================
print("\n📥 第三步：下载 TTS (语音合成) 模型...")
tts_dir = models_dir / "tts"
tts_dir.mkdir(parents=True, exist_ok=True)

# 使用 VITS 快速中文 TTS 模型
tts_repo = "csukuangfj/sherpa-onnx-vits-zh-ll"
tts_models = {
    "model.onnx": f"https://huggingface.co/{tts_repo}/resolve/main/model.onnx",
    "lexicon.txt": f"https://huggingface.co/{tts_repo}/resolve/main/lexicon.txt",
    "tokens.txt": f"https://huggingface.co/{tts_repo}/resolve/main/tokens.txt",
}

for filename, url in tts_models.items():
    filepath = tts_dir / filename
    if filepath.exists() and filepath.stat().st_size > 0:
        print(f"  ✅ {filename} already exists, skipping...")
    else:
        print(f"  ⬇️  Downloading {filename}...")
        try:
            result = subprocess.run(
                ["wget", "-q", "--timeout=30", "--tries=3", url, "-O", str(filepath)],
                check=True, capture_output=True
            )
            if filepath.exists() and filepath.stat().st_size > 0:
                print(f"  ✅ {filename} downloaded successfully!")
            else:
                print(f"  ❌ {filename} downloaded but file is empty")
        except subprocess.CalledProcessError as e:
            print(f"  ❌ Failed to download {filename}")
            print(f"     URL: {url}")
            if filepath.exists():
                filepath.unlink()

print("\n" + "=" * 80)
print("✅ 所有音频模型下载完成！")
print(f"📂 模型位置：{models_dir}")
print("=" * 80)

# 显示模型大小
print("\n📊 模型大小统计:")
for subdir in ["kws", "asr", "tts"]:
    dir_path = models_dir / subdir
    if dir_path.exists():
        total_size = sum(f.stat().st_size for f in dir_path.glob("*") if f.is_file())
        print(f"   {subdir.upper()}: {total_size / 1024 / 1024:.2f} MB")
