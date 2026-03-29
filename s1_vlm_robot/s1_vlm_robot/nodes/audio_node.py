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
import asyncio
import edge_tts


class AudioNode(Node):
    def __init__(self):
        super().__init__('audio_node')
        
        # ==============================================================================
        # 状态机变量
        # ==============================================================================
        self.current_state = "INIT"  # INIT, WAIT_RESPONSE, KWS, INTERACTIVE
        self.state_start_time = None
        self.response_timeout = 60.0
        self.interactive_timeout = 60.0
        self.is_running = True
        self.sample_rate = 16000
        
        # ==============================================================================
        # 内部组件启动状态
        # ==============================================================================
        self.tts_ready = False  # EdgeTTS（在线）
        self.asr_ready = False
        self.kws_ready = False
        self.audio_device_ready = False
        
        # EdgeTTS 配置
        self.tts_voice = "zh-CN-XiaoxiaoNeural"  # 中文女声，支持中英文混合
        
        # ==============================================================================
        # 其他节点启动检测
        # ==============================================================================
        self.startup_complete = False
        self.failed_nodes = []
        self.startup_nodes_ready = {
            'camera': False,
            'obstacle': False,
            'brain': False,
            'behavior_tree': False,
        }
        
        # ==============================================================================
        # 话题接口配置
        # ==============================================================================
        self.text_pub = self.create_publisher(String, '/text_input', 10)
        self.speak_sub = self.create_subscription(String, '/speak', self.speak_callback, 10)
        self.behavior_sub = self.create_subscription(String, '/behavior_status', self._behavior_callback, 10)
        
        # 行为树状态
        self.behavior_status = "IDLE"
        
        # Jetson Orin Nano 音频设备配置
        # 输入设备：reSpeaker XVF3800 (设备 0, 16000Hz 原生采样率)
        # 输出设备：reSpeaker XVF3800 USB 音频输出 (pulseaudio 设备)
        self.audio_device = 0
        # 使用 pulseaudio 的 reSpeaker 设备（避免与 Jetson 默认音频混淆）
        self.playback_device = 'alsa_output.usb-Seeed_Studio_reSpeaker_XVF3800_4-Mic_Array_114993701260500456-00.analog-stereo'
        
        self.get_logger().info(f"🎤 音频设备配置：麦克风=设备{self.audio_device}(reSpeaker) | 喇叭={self.playback_device}")
        
        # 模型目录
        model_dir = os.path.expanduser("~/Documents/sounda/models")
        
        # ==============================================================================
        # 第一阶段：内部组件加载
        # ==============================================================================
        self.get_logger().info(f"🔥 正在加载 Sherpa-ONNX GPU 引擎 (模型路径：{model_dir})...")
        self._init_models(model_dir)
        
        # ==============================================================================
        # 第二阶段：启动录音设备
        # ==============================================================================
        try:
            threading.Thread(target=self._audio_capture_loop, daemon=True).start()
            self.audio_device_ready = True
            self.get_logger().info("✅ 录音设备启动成功")
        except Exception as e:
            self.get_logger().error(f"❌ 录音设备启动失败：{e}")
            self._speak("录音设备启动失败，请检查麦克风连接")
            raise RuntimeError("录音设备启动失败")
        
        # 启动 KWS 处理线程
        threading.Thread(target=self._kws_process_loop, daemon=True).start()
        
        # ==============================================================================
        # 第三阶段：其他节点启动检测
        # ==============================================================================
        self._setup_startup_detection()
        
        # 启动检测定时器（30 秒超时）
        self.startup_timer = self.create_timer(30.0, self._check_startup_status)
        self.greet_timer = None
        
        self.get_logger().info("✅ AudioNode 内部组件启动成功")
        self.get_logger().info("⏳ 正在等待其他节点启动...")

    def _find_model_file(self, model_dir, base_path, extensions):
        """查找模型文件（优先 .engine，其次 .onnx）"""
        for ext in extensions:
            full_path = f"{model_dir}/{base_path}{ext}"
            if os.path.exists(full_path):
                return full_path
        return f"{model_dir}/{base_path}.onnx"

    def _init_models(self, model_dir):
        """初始化 KWS、ASR 和 TTS 模型 - 强制 GPU 加速"""
        provider = "cuda"
        num_threads_kws = 4
        num_threads_asr = 6
        
        # 验证 GPU 可用性
        try:
            if hasattr(sherpa_onnx, 'get_available_providers'):
                providers = sherpa_onnx.get_available_providers()
                if 'CUDAExecutionProvider' not in providers:
                    error_msg = "❌ CUDA Provider 不可用!"
                    self.get_logger().fatal(error_msg)
                    raise RuntimeError(error_msg)
        except Exception as e:
            self.get_logger().fatal(f"❌ GPU 验证失败：{e}")
            raise
        
        self.get_logger().info(
            f"🚀 Sherpa-ONNX GPU 模式 | Provider: {provider} | "
            f"KWS 线程：{num_threads_kws} | ASR 线程：{num_threads_asr} | "
            f"TTS: EdgeTTS ({self.tts_voice})"
        )
        
        # 1. KWS 引擎
        try:
            kws_encoder = self._find_model_file(model_dir, 'asr/encoder-epoch-99-avg-1', ['.engine', '.onnx'])
            kws_decoder = self._find_model_file(model_dir, 'asr/decoder-epoch-99-avg-1', ['.engine', '.onnx'])
            kws_joiner = self._find_model_file(model_dir, 'asr/joiner-epoch-99-avg-1', ['.engine', '.onnx'])
            
            self.kws = sherpa_onnx.OnlineRecognizer.from_transducer(
                tokens=f"{model_dir}/asr/tokens.txt",
                encoder=kws_encoder,
                decoder=kws_decoder,
                joiner=kws_joiner,
                num_threads=num_threads_kws,
                sample_rate=self.sample_rate,
                feature_dim=80,
                decoding_method="greedy_search",
                provider=provider,
            )
            self.kws_stream = self.kws.create_stream()
            self.kws_ready = True
            self.get_logger().info("✅ KWS 引擎加载成功")
            
        except Exception as e:
            self.get_logger().fatal(f"❌ KWS 引擎加载失败：{e}")
        
        # 2. ASR 引擎
        try:
            asr_encoder = self._find_model_file(model_dir, 'asr/encoder-epoch-99-avg-1', ['.engine', '.onnx'])
            asr_decoder = self._find_model_file(model_dir, 'asr/decoder-epoch-99-avg-1', ['.engine', '.onnx'])
            asr_joiner = self._find_model_file(model_dir, 'asr/joiner-epoch-99-avg-1', ['.engine', '.onnx'])
            
            self.asr = sherpa_onnx.OnlineRecognizer.from_transducer(
                tokens=f"{model_dir}/asr/tokens.txt",
                encoder=asr_encoder,
                decoder=asr_decoder,
                joiner=asr_joiner,
                num_threads=num_threads_asr,
                sample_rate=self.sample_rate,
                feature_dim=80,
                decoding_method="greedy_search",
                provider=provider,
                enable_endpoint_detection=True,
                rule1_min_trailing_silence=1.5,
                rule2_min_trailing_silence=1.0,
            )
            self.asr_ready = True
            self.get_logger().info("✅ ASR 引擎加载成功")
            
        except Exception as e:
            self.get_logger().fatal(f"❌ ASR 引擎加载失败：{e}")
        
        # 3. EdgeTTS（在线 TTS，支持中英文混合）
        try:
            # 检查 edge_tts 是否可用
            communicate = edge_tts.Communicate("测试", self.tts_voice)
            self.tts_ready = True
            self.get_logger().info("✅ EdgeTTS 引擎加载成功 (在线)")
            
        except Exception as e:
            self.get_logger().warn(f"⚠️ EdgeTTS 加载失败：{e}，将尝试离线 TTS")
            # 回退到 Sherpa-ONNX 离线 TTS
            try:
                tts_model = self._find_model_file(model_dir, 'tts/model', ['.engine', '.onnx'])
                self.tts = sherpa_onnx.OfflineTts(
                    sherpa_onnx.OfflineTtsConfig(
                        model=sherpa_onnx.OfflineTtsModelConfig(
                            vits=sherpa_onnx.OfflineTtsVitsModelConfig(
                                model=tts_model,
                                lexicon=f"{model_dir}/tts/lexicon.txt",
                                tokens=f"{model_dir}/tts/tokens.txt"
                            ),
                            num_threads=4,
                            provider=provider,
                        )
                    )
                )
                self.tts_ready = True
                self.get_logger().info("✅ Sherpa-ONNX TTS 引擎加载成功 (离线回退)")
            except Exception as e2:
                self.get_logger().fatal(f"❌ TTS 引擎加载失败：{e2}")
                raise RuntimeError("TTS 引擎加载失败，无法继续")

    def _setup_startup_detection(self):
        """设置启动检测订阅"""
        from sensor_msgs.msg import Image
        
        self.image_startup_sub = self.create_subscription(
            Image, '/image_raw', self._camera_startup_callback, 10
        )
        
        self.obstacle_startup_sub = self.create_subscription(
            String, '/obstacle_status', self._obstacle_startup_callback, 10
        )
        
        self.vlm_startup_sub = self.create_subscription(
            String, '/vlm_request', self._brain_startup_callback, 10
        )
        
        self.behavior_startup_sub = self.create_subscription(
            String, '/behavior_status', self._behavior_startup_callback, 10
        )
        
        self.get_logger().info("📡 已订阅启动检测话题")

    def _camera_startup_callback(self, msg):
        """摄像头启动检测"""
        if not self.startup_nodes_ready['camera']:
            self.startup_nodes_ready['camera'] = True
            self.get_logger().info("✅ 摄像头启动成功")
            self._check_all_nodes_ready()

    def _obstacle_startup_callback(self, msg):
        """障碍物检测启动"""
        if not self.startup_nodes_ready['obstacle']:
            self.startup_nodes_ready['obstacle'] = True
            self.get_logger().info("✅ 障碍物检测启动成功")
            self._check_all_nodes_ready()

    def _brain_startup_callback(self, msg):
        """大脑启动检测"""
        if not self.startup_nodes_ready['brain']:
            self.startup_nodes_ready['brain'] = True
            self.get_logger().info("✅ 大脑启动成功")
            self._check_all_nodes_ready()

    def _behavior_startup_callback(self, msg):
        """行为决策系统启动检测"""
        if not self.startup_nodes_ready['behavior_tree']:
            self.startup_nodes_ready['behavior_tree'] = True
            self.get_logger().info("✅ 行为决策系统启动成功")
            self._check_all_nodes_ready()

    def _check_all_nodes_ready(self):
        """检查所有节点是否启动完成"""
        if all(self.startup_nodes_ready.values()):
            if not self.startup_complete:
                self.startup_complete = True
                self.startup_timer.cancel()
                
                self.get_logger().info("🎉 所有节点启动成功！")
                
                self.greet_timer = self.create_timer(2.0, self._startup_greeting)

    def _check_startup_status(self):
        """启动状态检测（30 秒超时）"""
        self.startup_timer.cancel()
        
        if not self.startup_complete:
            failed_nodes = [
                name for name, ready in self.startup_nodes_ready.items() if not ready
            ]
            
            self.failed_nodes = failed_nodes
            
            if failed_nodes:
                failure_message = self._generate_failure_message(failed_nodes)
                self.get_logger().error(f"❌ 系统启动失败：{failure_message}")
                self._speak(failure_message)
            else:
                self.get_logger().warn("⚠️ 系统启动超时，但所有节点已就绪")
            
            self.greet_timer = self.create_timer(2.0, self._startup_greeting)

    def _generate_failure_message(self, failed_nodes):
        """生成失败播报信息"""
        node_names = {
            'camera': '摄像头',
            'obstacle': '障碍物检测',
            'brain': '大脑',
            'behavior_tree': '行为决策系统',
        }
        
        if len(failed_nodes) == 1:
            name = node_names[failed_nodes[0]]
            return f"{name}启动失败，请检查硬件连接"
        
        elif len(failed_nodes) > 1:
            names = [node_names[n] for n in failed_nodes]
            names_str = "和".join(names)
            return f"{names_str}启动失败，请检查硬件连接"
        
        else:
            return "系统启动超时，请检查硬件连接"

    def speak_callback(self, msg):
        """TTS 回复回调"""
        text = msg.data
        self.get_logger().info(f"🔊 收到 TTS 请求：{text}")
        self._speak(text)
    
    def _behavior_callback(self, msg):
        """行为树状态回调"""
        self.behavior_status = msg.data
        
        if msg.data == "EXECUTING":
            if self.current_state == "KWS":
                self.get_logger().debug("📊 行为树执行中，暂停唤醒回复")
                self.current_state = "WAITING"
        elif msg.data == "IDLE":
            if self.current_state == "WAITING":
                self.get_logger().debug("📊 行为树空闲，恢复唤醒监听")
                self.current_state = "KWS"

    def _speak(self, text):
        """TTS 发音并播放（后台线程）"""
        threading.Thread(target=self._speak_worker, args=(text,), daemon=True).start()
    
    def _speak_worker(self, text):
        """TTS 播放工作线程 - 使用 EdgeTTS + GStreamer 直接播放 MP3"""
        mp3_path = '/tmp/tts_reply.mp3'
        
        try:
            self.get_logger().info(f"🔊: {text}")
            
            # 使用 EdgeTTS 生成 MP3
            async def generate_edge_tts():
                communicate = edge_tts.Communicate(text, self.tts_voice)
                await communicate.save(mp3_path)
            
            asyncio.run(generate_edge_tts())
            
            self.get_logger().info(f"🔊 播放 MP3：{mp3_path}")
            
            # 使用 GStreamer 直接播放 MP3 到 reSpeaker (16kHz, stereo)
            result = subprocess.run([
                'gst-launch-1.0', '-q',
                'filesrc', f'location={mp3_path}',
                '!', 'decodebin',
                '!', 'audioconvert',
                '!', 'audioresample',
                '!', 'audio/x-raw,rate=16000,channels=2',
                '!', 'pulsesink',
                f'device={self.playback_device}'
            ], capture_output=True, text=True)
            
            if result.returncode != 0:
                self.get_logger().error(f"❌ GStreamer 播放失败：{result.stderr}")
                # 回退到 aplay (需要先转换)
                wav_path = '/tmp/tts_reply.wav'
                subprocess.run(['ffmpeg', '-y', '-i', mp3_path, '-ar', '16000', '-ac', '2', wav_path], capture_output=True)
                subprocess.run(['aplay', '-D', 'hw:1,0', wav_path], capture_output=True, text=True)
            
        except Exception as e:
            self.get_logger().error(f"❌ EdgeTTS 播放失败：{e}")
            # 回退到 Sherpa-ONNX TTS（如果可用）
            if hasattr(self, 'tts') and self.tts:
                wav_path = '/tmp/tts_reply.wav'
                try:
                    audio = self.tts.generate(text)
                    samples = np.array(audio.samples, dtype=np.float32)
                    sample_rate = audio.sample_rate
                    
                    target_rate = 16000
                    if sample_rate != target_rate:
                        from scipy import signal
                        num_samples = int(len(samples) * target_rate / sample_rate)
                        samples = signal.resample(samples, num_samples)
                        sample_rate = target_rate
                    
                    stereo = np.column_stack((samples, samples))
                    
                    with wave.open(wav_path, 'w') as f:
                        f.setnchannels(2)
                        f.setsampwidth(2)
                        f.setframerate(sample_rate)
                        f.writeframes((stereo * 32767).astype(np.int16).tobytes())
                    
                    subprocess.run(['gst-launch-1.0', '-q', 'filesrc', f'location={wav_path}', '!', 'wavparse', '!', 'audioconvert', '!', 'pulsesink', f'device={self.playback_device}'], capture_output=True, text=True)
                    self.get_logger().info("✅ Sherpa-ONNX TTS 回退播放成功")
                except Exception as e2:
                    self.get_logger().error(f"❌ Sherpa-ONNX TTS 回退失败：{e2}")

    def _audio_capture_loop(self):
        """录音线程"""
        try:
            # reSpeaker 原生 16000Hz，不需要重采样
            with sd.InputStream(
                device=self.audio_device,
                samplerate=self.sample_rate,
                channels=1,
                dtype='float32',
                callback=self._audio_callback
            ):
                self.get_logger().info(f"🎤 录音已启动 | 设备={self.audio_device} | {self.sample_rate}Hz")
                while self.is_running:
                    time.sleep(0.1)
        except Exception as e:
            self.get_logger().error(f"❌ 录音线程错误：{e}")

    def _audio_callback(self, indata, frames, time_info, status):
        """音频数据回调 - 无重采样"""
        if status:
            self.get_logger().debug(f"⚠️ 音频流状态：{status}")
        
        samples = indata[:, 0].astype(np.float32)
        
        # 直接喂给 KWS 和 ASR (16000Hz 原生)
        self.kws_stream.accept_waveform(self.sample_rate, samples)
        
        if self.current_state in ["WAIT_RESPONSE", "INTERACTIVE"]:
            if hasattr(self, 'asr_stream'):
                self.asr_stream.accept_waveform(self.sample_rate, samples)

    def _kws_process_loop(self):
        """KWS 处理线程"""
        wake_words = ["sounda"]
        
        while self.is_running:
            try:
                self._check_timeout()
                
                while self.kws.is_ready(self.kws_stream):
                    self.kws.decode_stream(self.kws_stream)
                
                kws_result = self.kws.get_result(self.kws_stream)
                
                if kws_result and self.current_state == "KWS":
                    self.get_logger().info(f"🎤 KWS 识别：{kws_result}")
                    
                    if any(w in kws_result.lower() for w in wake_words):
                        self.get_logger().info("✨ 检测到唤醒词!")
                        
                        self.current_state = "INTERACTIVE"
                        self.state_start_time = time.time()
                        
                        self.asr_stream = self.asr.create_stream()
                        
                        self._speak("我在")
                        
                        self.get_logger().info("✅ 进入 INTERACTIVE 状态 (等待 60 秒)")
                
                time.sleep(0.1)
                
            except Exception as e:
                self.get_logger().error(f"❌ KWS 处理错误：{e}")
                time.sleep(1)

    def _continuous_asr_loop(self):
        """持续监听 ASR - 用于 WAIT_RESPONSE 和 INTERACTIVE 状态"""
        self.get_logger().info("🔊 持续监听线程已启动")
        while self.is_running:
            try:
                if self.current_state in ["WAIT_RESPONSE", "INTERACTIVE"]:
                    if hasattr(self, 'asr_stream') and self.asr_stream:
                        # 检查 ASR 是否就绪
                        if self.asr.is_ready(self.asr_stream):
                            self.asr.decode_stream(self.asr_stream)
                        
                        # 检查是否有结果（endpoint detected）
                        if self.asr.is_endpoint(self.asr_stream):
                            result = self.asr.get_result(self.asr_stream)
                            self.get_logger().info(f"🔍 ASR endpoint detected, result: {result}")
                            
                            if result:
                                self.get_logger().info(f"  → ASR: {result}")
                                self._handle_voice_command(result)
                                self.state_start_time = time.time()
                            
                            # 重置 stream
                            self.asr_stream = self.asr.create_stream()
                
                time.sleep(0.1)
                
            except Exception as e:
                self.get_logger().error(f"❌ 持续监听错误：{e}")
                time.sleep(1)

    def _handle_voice_command(self, text):
        """处理语音指令"""
        self.get_logger().info(f"📝 用户指令：{text}")
        
        # 检测唤醒词（在任何状态下都响应）
        wake_words = ["sounda", "songda", "sangda"]
        if any(w in text.lower() for w in wake_words):
            self.get_logger().info("✨ 检测到唤醒词!")
            self.current_state = "INTERACTIVE"
            self.state_start_time = time.time()
            if hasattr(self, 'asr_stream'):
                del self.asr_stream
            self.asr_stream = self.asr.create_stream()
            self._speak("我在")
            self.get_logger().info("✅ 进入 INTERACTIVE 状态")
            return
        
        # 检测是否是查询失败节点
        if any(kw in text.lower() for kw in ["哪里失败", "哪些失败", "哪里启动失败", "什么失败"]):
            if self.failed_nodes:
                failure_message = self._generate_failure_message(self.failed_nodes)
                self._speak(failure_message)
            else:
                self._speak("系统启动正常，没有失败的节点")
            return
        
        # 检测是否是停止指令
        if self._is_stop_command(text):
            self.get_logger().info("🛑 检测到停止指令，立即发布")
            
            msg = String()
            msg.data = "停止"
            self.text_pub.publish(msg)
            
            # 重置 ASR 流
            if hasattr(self, 'asr_stream'):
                del self.asr_stream
            self.asr_stream = self.asr.create_stream()
            return
        
        # 其他指令发送到 VLM parser
        msg = String()
        msg.data = text
        self.text_pub.publish(msg)

    def _is_stop_command(self, text):
        """检测停止指令"""
        stop_keywords = ["停止", "停", "别动", "不要动"]
        return any(kw in text.lower() for kw in stop_keywords)

    def _check_timeout(self):
        """检测状态超时"""
        if self.state_start_time is None:
            return
        
        elapsed = time.time() - self.state_start_time
        
        if self.current_state == "WAIT_RESPONSE" and elapsed >= self.response_timeout:
            self.get_logger().info("⏰ 等待响应超时 (60 秒)，进入 KWS 状态")
            self._switch_to_kws()
        
        elif self.current_state == "INTERACTIVE" and elapsed >= self.interactive_timeout:
            self.get_logger().info("⏰ 交互超时 (60 秒)，进入 KWS 状态")
            self._switch_to_kws()

    def _switch_to_kws(self):
        """切换到 KWS 状态"""
        self.current_state = "KWS"
        self.state_start_time = None
        
        if hasattr(self, 'asr_stream'):
            del self.asr_stream
        
        self.get_logger().info("✅ 进入 KWS 状态 (等待唤醒词)")

    def _startup_greeting(self):
        """启动问候"""
        self.greet_timer.cancel()
        
        self._speak("指挥官你好，我是 sounda，请问有什么指示？")
        
        self.current_state = "WAIT_RESPONSE"
        self.state_start_time = time.time()
        
        self.asr_stream = self.asr.create_stream()
        
        # 启动持续监听线程
        threading.Thread(target=self._continuous_asr_loop, daemon=True).start()
        
        self.get_logger().info("✅ 进入 WAIT_RESPONSE 状态 (等待 60 秒)")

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
