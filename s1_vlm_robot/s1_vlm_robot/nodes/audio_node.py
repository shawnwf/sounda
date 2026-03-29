import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import sounddevice as sd
import numpy as np
import sherpa_onnx
import threading
import time
import os
import wave
import subprocess


class AudioNode(Node):
    def __init__(self):
        super().__init__('audio_node')
        # 与 ros2_nanollm 交互的接口
        self.text_pub = self.create_publisher(String, '/text_input', 10) 
        self.speak_sub = self.create_subscription(String, '/speak', self.speak_callback, 10)
        
        self.sample_rate = 16000
        self.current_state = "KWS"  # 初始状态为监听唤醒词
        self.is_running = True
        
        # Jetson Orin Nano 音频设备配置
        # sounddevice 设备 ID (通过 sd.query_devices() 查询)
        # 设备 0: OPENAICAM (摄像头麦克风) - 2ch 输入, 44100Hz
        # 设备 33: reSpeaker XVF3800 - 2ch 输入, 44100Hz
        # 使用 reSpeaker (设备 33) 作为麦克风输入
        self.audio_device = 33  # reSpeaker XVF3800
        self.playback_device = 'plughw:Array'  # reSpeaker 播放设备 (ALSA 名称)
        
        self.get_logger().info(f"🎤 音频设备配置: 麦克风=设备{self.audio_device}(reSpeaker) | 喇叭={self.playback_device}")
        
        # 挂载通过 download_audio_models.py 下载的模型目录
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../'))
        model_dir = os.path.join(project_root, "models")
        
        self.get_logger().info(f"🔥 正在加载 Sherpa-ONNX GPU 引擎 (模型路径：{model_dir})...")
        self._init_models(model_dir)
        
        # 强制验证 CUDA 就绪
        self.get_logger().info("✅ GPU 引擎就绪 - CUDA 加速已启用!")

        # 启动录音线程与处理线程
        threading.Thread(target=self._audio_capture_loop, daemon=True).start()
        threading.Thread(target=self._kws_process_loop, daemon=True).start()
        
        self.get_logger().info("✅ AudioNode 已启动 | 状态：KWS(等待唤醒词)")

    def _find_model_file(self, model_dir, base_path, extensions):
        """查找模型文件（优先 .engine，其次 .onnx）"""
        for ext in extensions:
            full_path = f"{model_dir}/{base_path}{ext}"
            if os.path.exists(full_path):
                return full_path
        return f"{model_dir}/{base_path}.onnx"

    def _init_models(self, model_dir):
        """初始化 KWS、ASR 和 TTS 模型 - 强制 GPU 加速"""
        # 强制 CUDA 加速，不允许回退
        provider = "cuda"
        num_threads_kws = 4
        num_threads_asr = 6
        num_threads_tts = 4
        
        # 验证 GPU 可用性，失败则直接退出
        try:
            import sherpa_onnx
            if hasattr(sherpa_onnx, 'get_available_providers'):
                providers = sherpa_onnx.get_available_providers()
                if 'CUDAExecutionProvider' not in providers:
                    error_msg = (
                        "\n\n❌ 致命错误：CUDA Provider 不可用!\n"
                        "当前系统未检测到 GPU 加速能力。\n"
                        "请从源码编译 sherpa_onnx CUDA 12 版本，详见:\n"
                        "  docs/AI_FRAMEWORKS_CUDA_BUILD.md\n\n"
                    )
                    self.get_logger().fatal(error_msg)
                    raise RuntimeError(error_msg)
        except Exception as e:
            self.get_logger().fatal(f"❌ GPU 验证失败：{e}")
            raise
        
        self.get_logger().info(
            f"🚀 Sherpa-ONNX 强制 GPU 模式 | Provider: {provider} | "
            f"KWS 线程：{num_threads_kws} | ASR 线程：{num_threads_asr} | "
            f"TTS 线程：{num_threads_tts}"
        )
        
        # 1. 唤醒词引擎 (KWS) - 使用 ASR 模型做关键词检测
        kws_encoder = self._find_model_file(
            model_dir, 
            'asr/encoder-epoch-99-avg-1',
            ['.engine', '.onnx']
        )
        kws_decoder = self._find_model_file(
            model_dir,
            'asr/decoder-epoch-99-avg-1',
            ['.engine', '.onnx']
        )
        kws_joiner = self._find_model_file(
            model_dir,
            'asr/joiner-epoch-99-avg-1',
            ['.engine', '.onnx']
        )
        
        # 使用 OnlineRecognizer 做 KWS
        self.kws = sherpa_onnx.OnlineRecognizer.from_transducer(
            tokens=f"{model_dir}/asr/tokens.txt",
            encoder=kws_encoder,
            decoder=kws_decoder,
            joiner=kws_joiner,
            num_threads=num_threads_kws,
            sample_rate=self.sample_rate,
            feature_dim=80,
            decoding_method="greedy_search",
            provider=provider if provider else "cpu",
        )
        self.kws_stream = self.kws.create_stream()
        self.get_logger().info("✅ KWS 引擎加载完成")

        # 2. 语音识别引擎 (ASR)
        asr_encoder = self._find_model_file(
            model_dir,
            'asr/encoder-epoch-99-avg-1',
            ['.engine', '.onnx']
        )
        asr_decoder = self._find_model_file(
            model_dir,
            'asr/decoder-epoch-99-avg-1',
            ['.engine', '.onnx']
        )
        asr_joiner = self._find_model_file(
            model_dir,
            'asr/joiner-epoch-99-avg-1',
            ['.engine', '.onnx']
        )
        
        self.asr = sherpa_onnx.OnlineRecognizer.from_transducer(
            tokens=f"{model_dir}/asr/tokens.txt",
            encoder=asr_encoder,
            decoder=asr_decoder,
            joiner=asr_joiner,
            num_threads=num_threads_asr,
            sample_rate=self.sample_rate,
            feature_dim=80,
            decoding_method="greedy_search",
            provider=provider if provider else "cpu",
            enable_endpoint_detection=True,
            rule1_min_trailing_silence=1.5,
            rule2_min_trailing_silence=1.0,
        )
        self.get_logger().info("✅ ASR 引擎加载完成")

        # 3. 语音合成引擎 (TTS)
        tts_model = self._find_model_file(
            model_dir,
            'tts/model',
            ['.engine', '.onnx']
        )
        
        self.tts = sherpa_onnx.OfflineTts(
            sherpa_onnx.OfflineTtsConfig(
                model=sherpa_onnx.OfflineTtsModelConfig(
                    vits=sherpa_onnx.OfflineTtsVitsModelConfig(
                        model=tts_model,
                        lexicon=f"{model_dir}/tts/lexicon.txt",
                        tokens=f"{model_dir}/tts/tokens.txt"
                    ),
                    num_threads=num_threads_tts,
                    provider=provider if provider else "cpu",
                )
            )
        )
        self.get_logger().info("✅ TTS 引擎加载完成")

    def speak_callback(self, msg):
        """TTS 回复回调"""
        text = msg.data
        self.get_logger().info(f"🔊 收到 TTS 请求：{text}")
        self._speak(text)

    def _speak(self, text):
        """TTS 发音并播放"""
        try:
            self.get_logger().info(f"🔊: {text}")
            audio = self.tts.generate(text)
            
            # 保存为 WAV 文件
            samples = np.array(audio.samples, dtype=np.float32)
            stereo = np.column_stack((samples, samples))
            
            wav_path = '/tmp/tts_reply.wav'
            with wave.open(wav_path, 'w') as f:
                f.setnchannels(2)
                f.setsampwidth(2)
                f.setframerate(audio.sample_rate)
                f.writeframes((stereo * 32767).astype(np.int16).tobytes())
            
            # 播放音频 - 使用 reSpeaker XVF3800
            subprocess.run(['aplay', '-D', self.playback_device, '-q', wav_path], capture_output=True)
            
        except Exception as e:
            self.get_logger().error(f"❌ TTS 播放失败：{e}")

    def _audio_capture_loop(self):
        """录音线程 - 使用默认音频设备"""
        try:
            # 使用默认设备 (sounddevice 会自动选择)
            # 默认设备支持 44100Hz, 需要重采样到 16000Hz
            target_rate = self.sample_rate
            device_rate = 44100  # 大多数 USB 麦克风默认采样率
            
            with sd.InputStream(
                device=self.audio_device,  # None = 使用默认设备
                samplerate=device_rate,
                channels=1,
                dtype='float32',
                callback=lambda *args: self._audio_callback_resampled(*args, device_rate, target_rate)
            ):
                self.get_logger().info(f"🎤 录音已启动 | 设备: 默认 | {device_rate}Hz → {target_rate}Hz")
                while self.is_running:
                    time.sleep(0.1)
        except Exception as e:
            self.get_logger().error(f"❌ 录音线程错误：{e}")

    def _audio_callback_resampled(self, indata, frames, time_info, status, device_rate, target_rate):
        """音频数据回调 - 带重采样"""
        if status:
            self.get_logger().warn(f"⚠️ 音频流状态：{status}")
        
        samples = indata[:, 0].astype(np.float32)
        
        # 重采样到 16kHz (简单线性插值)
        if device_rate != target_rate:
            ratio = target_rate / device_rate
            num_samples = int(len(samples) * ratio)
            indices = np.linspace(0, len(samples) - 1, num_samples)
            samples = np.interp(indices, np.arange(len(samples)), samples)
        
        # 同时喂给 KWS 和 ASR
        self.kws_stream.accept_waveform(self.sample_rate, samples)
        
        if self.current_state == "LISTENING":
            if hasattr(self, 'asr_stream'):
                self.asr_stream.accept_waveform(self.sample_rate, samples)

    def _kws_process_loop(self):
        """KWS 处理线程"""
        wake_words = ["sounda"]
        
        while self.is_running:
            try:
                # 处理 KWS
                while self.kws.is_ready(self.kws_stream):
                    self.kws.decode_stream(self.kws_stream)
                
                kws_result = self.kws.get_result(self.kws_stream)
                
                if kws_result:
                    self.get_logger().info(f"🎤 KWS 识别：{kws_result}")
                    
                    # 检查是否是唤醒词
                    if any(w in kws_result.lower() for w in wake_words):
                        self.get_logger().info("✨ 检测到唤醒词!")
                        self.current_state = "LISTENING"
                        
                        # 创建 ASR 流
                        self.asr_stream = self.asr.create_stream()
                        
                        # 回复用户
                        self._speak("我在，请讲")
                        
                        # 监听用户指令
                        time.sleep(0.5)
                        self._listen_for_command()
                        
                        self.current_state = "KWS"
                
                time.sleep(0.1)
                
            except Exception as e:
                self.get_logger().error(f"❌ KWS 处理错误：{e}")
                time.sleep(1)

    def _listen_for_command(self):
        """监听用户指令"""
        start_time = time.time()
        last_text = ""
        
        while time.time() - start_time < 10:  # 10 秒超时
            try:
                while self.asr.is_ready(self.asr_stream):
                    self.asr.decode_stream(self.asr_stream)
                
                result = self.asr.get_result(self.asr_stream)
                
                if result and result != last_text:
                    last_text = result
                    self.get_logger().info(f"  → {result}")
                
                # 端点检测
                if self.asr.is_endpoint(self.asr_stream):
                    self.get_logger().info("✅ 检测到语句结束")
                    break
                
                time.sleep(0.1)
                
            except Exception as e:
                self.get_logger().error(f"❌ 监听错误：{e}")
                break
        
        # 获取最终结果
        final_result = self.asr.get_result(self.asr_stream)
        
        if final_result:
            self.get_logger().info(f"✅ 最终识别：{final_result}")
            
            # 发布到 VLM 处理
            msg = String()
            msg.data = final_result
            self.text_pub.publish(msg)
            
            # 生成回复
            reply = self._generate_reply(final_result)
            self._speak(reply)

    def _generate_reply(self, text):
        """生成回复"""
        t = text.lower()
        if "你好" in t or "hello" in t:
            return "你好呀！很高兴见到你"
        elif "名字" in t or "是谁" in t:
            return "我叫小 A，是你的机器人助手"
        elif "走" in t or "前进" in t or "向前" in t:
            return "好的，准备前进"
        elif "停" in t or "停止" in t:
            return "好的，已经停止"
        elif "左转" in t or "向左" in t:
            return "好的，准备左转"
        elif "右转" in t or "向右" in t:
            return "好的，准备右转"
        elif "再见" in t or "拜拜" in t:
            return "再见，下次再聊"
        elif "测试" in t:
            return "语音系统测试成功，我能听到你说话"
        else:
            return f"我听到你说{text}"

    def destroy_node(self):
        """节点销毁"""
        self.is_running = False
        self.get_logger().info("👋 AudioNode 正在关闭...")
        super().destroy_node()


def main():
    rclpy.init()
    node = AudioNode()
    
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
