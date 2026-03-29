#!/usr/bin/env python3
"""
TensorRT 模型转换脚本
将 Sherpa-ONNX 的 ONNX 模型转换为 TensorRT 引擎，实现 3-5x 加速

使用方法:
    python3 convert_models_to_tensorrt.py

转换后的引擎文件将保存在 models/ 目录下，扩展名为 .engine
"""

import os
import sys
from pathlib import Path
import argparse

# 添加项目路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root / 's1_vlm_robot' / 's1_vlm_robot' / 'nodes'))

from jetson_optimizer import TensorRTConverter, JetsonOptimizer, print_system_status


def convert_audio_models():
    """转换所有音频模型到 TensorRT"""
    models_dir = project_root / "models"
    converter = TensorRTConverter()
    optimizer = converter.optimizer
    
    print("=" * 80)
    print("🔥 TensorRT 模型转换器 - Sherpa-ONNX 音频模型")
    print("=" * 80)
    
    # 打印系统状态
    print_system_status()
    
    if not optimizer.tensorrt_available:
        print("\n❌ TensorRT 未安装!")
        print("   请运行：pip install tensorrt")
        print("   或从 NVIDIA 官网下载：https://developer.nvidia.com/tensorrt")
        return False
    
    print(f"\n✅ TensorRT 已就绪")
    print(f"   GPU: {'可用' if optimizer.gpu_available else '不可用'}")
    print(f"   DLA: {'可用' if optimizer.dla_available else '不可用'}")
    print(f"   FP16: {'启用' if optimizer.config['use_fp16'] else '禁用'}")
    
    # 模型配置
    models_to_convert = {
        'kws': [
            'encoder-epoch-12-avg-2-chunk-16-left-64.onnx',
            'decoder-epoch-12-avg-2-chunk-16-left-64.onnx',
            'joiner-epoch-12-avg-2-chunk-16-left-64.onnx',
        ],
        'asr': [
            'encoder-epoch-99-avg-1.onnx',
            'decoder-epoch-99-avg-1.onnx',
            'joiner-epoch-99-avg-1.onnx',
        ],
        'tts': [
            'vits.onnx',
        ],
    }
    
    total_models = sum(len(v) for v in models_to_convert.values())
    converted = 0
    skipped = 0
    failed = 0
    
    for model_type, model_files in models_to_convert.items():
        print(f"\n{'='*60}")
        print(f"📦 转换 {model_type.upper()} 模型")
        print(f"{'='*60}")
        
        model_dir = models_dir / model_type
        
        for model_file in model_files:
            onnx_path = model_dir / model_file
            engine_path = model_dir / model_file.replace('.onnx', '.engine')
            
            print(f"\n  处理：{model_file}")
            
            # 检查源文件
            if not onnx_path.exists():
                print(f"    ⚠️  源文件不存在，跳过")
                skipped += 1
                continue
            
            # 检查是否已转换
            if engine_path.exists():
                print(f"    ✅ TensorRT 引擎已存在，跳过")
                print(f"       如需重新转换，请先删除：{engine_path}")
                skipped += 1
                continue
            
            # 获取模型大小
            onnx_size = onnx_path.stat().st_size / (1024 * 1024)
            print(f"    源文件大小：{onnx_size:.2f} MB")
            
            # 转换
            print(f"    🔄 正在转换 (FP16 模式)...")
            success = converter.convert_onnx_to_tensorrt(
                onnx_path=str(onnx_path),
                engine_path=str(engine_path),
                fp16_mode=optimizer.config['use_fp16'],
                int8_mode=False,  # INT8 需要校准数据
                max_workspace_size=512 * 1024 * 1024,  # 512MB per model
            )
            
            if success:
                engine_size = engine_path.stat().st_size / (1024 * 1024)
                print(f"    ✅ 转换成功!")
                print(f"       引擎文件大小：{engine_size:.2f} MB")
                converted += 1
            else:
                print(f"    ❌ 转换失败")
                failed += 1
    
    # 总结
    print(f"\n{'='*80}")
    print("📊 转换总结")
    print(f"{'='*80}")
    print(f"   总模型数：{total_models}")
    print(f"   ✅ 成功：{converted}")
    print(f"   ⏭️  跳过：{skipped}")
    print(f"   ❌ 失败：{failed}")
    
    if converted > 0:
        print(f"\n💡 性能提升预期:")
        print(f"   - KWS 唤醒延迟：100ms → 30-50ms (2-3x 提升)")
        print(f"   - ASR 实时因子：0.5x → 0.15-0.2x (2.5-3x 提升)")
        print(f"   - TTS 合成速度：1-2s → 0.3-0.5s (3-4x 提升)")
        print(f"\n🎯 使用方法:")
        print(f"   在 audio_node.py 中设置 use_tensorrt=True 即可自动加载 .engine 文件")
    
    return failed == 0


def main():
    parser = argparse.ArgumentParser(description='TensorRT 音频模型转换器')
    parser.add_argument(
        '--type',
        choices=['audio'],
        default='audio',
        help='转换类型：audio(音频模型)'
    )
    parser.add_argument(
        '--fp16',
        action='store_true',
        default=True,
        help='启用 FP16 精度 (默认启用)'
    )
    parser.add_argument(
        '--int8',
        action='store_true',
        default=False,
        help='启用 INT8 精度 (需要校准数据)'
    )
    
    args = parser.parse_args()
    
    success = convert_audio_models()
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()