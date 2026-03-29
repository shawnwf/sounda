# reSpeaker XVF3800 音频设置

## 设备信息

- **设备**: Seeed Studio reSpeaker XVF3800 4-Mic Array
- **USB ID**: 2886:001a
- **Card**: card 1 (Array)
- **采样率**: 仅支持 16000Hz
- **通道**: 2 channels (Stereo)
- **格式**: S16_LE

## 播放配置

### ALSA Mixer 设置

reSpeaker 有两个 PCM 音量控制，都需要设置到最大：

```bash
# 设置主 PCM 音量（立体声）
amixer -c 1 set 'PCM' 100% unmute

# 设置 PCM,1 音量（单声道，这是实际输出）
amixer -c 1 set 'PCM',1 100% unmute
```

**重要**: `PCM,1` 是 Mono 控制，之前是 0 导致没有声音。

### PulseAudio Profile

切换到 Analog Stereo Duplex 模式：

```bash
pactl set-card-profile alsa_card.usb-Seeed_Studio_reSpeaker_XVF3800_4-Mic_Array_114993701260500456-00 output:analog-stereo+input:analog-stereo
```

### PulseAudio Sink 设备名

```
alsa_output.usb-Seeed_Studio_reSpeaker_XVF3800_4-Mic_Array_114993701260500456-00.analog-stereo
```

### 播放测试命令

使用 GStreamer 播放：

```bash
gst-launch-1.0 audiotestsrc wave=sine freq=440 \
  ! audio/x-raw,rate=16000,channels=2 \
  ! audioconvert \
  ! alsasink device=hw:1,0
```

或使用 speaker-test：

```bash
speaker-test -D hw:1,0 -r 16000 -c 2 -t sine -f 440 -l 1
```

### 开机自动设置

创建 `/home/shawn/.config/autostart/set-respeaker-volume.sh`:

```bash
#!/bin/bash
# 设置 reSpeaker XVF3800 音量到最大
amixer -c 1 set 'PCM' 100% unmute
amixer -c 1 set 'PCM',1 100% unmute
```

## 录音配置

### sounddevice 设备号

reSpeaker 在 sounddevice 中是设备 1：

```python
import sounddevice as sd
print(sd.query_devices())
# 设备 1: reSpeaker XVF3800 4-Mic Array: USB Audio (hw:1,0)
#   输入通道: 2
#   输出通道: 2
#   默认采样率: 16000.0
```

### 录音测试 Python 代码

```python
import sounddevice as sd
import numpy as np

# 录制 5 秒
recording = sd.rec(int(5 * 16000), samplerate=16000, channels=2, dtype='int16', device=1)
sd.wait()

# 播放录音
sd.play(recording, samplerate=16000, device=1)
sd.wait()
```

### 录音实时监控（进度条）

```python
import sounddevice as sd
import numpy as np

chunk_size = 1600  # 100ms at 16000Hz

with sd.InputStream(device=1, samplerate=16000, channels=2, dtype='float32', blocksize=chunk_size) as stream:
    for i in range(200):  # 20秒
        data = stream.read(chunk_size)[0]
        left = data[:, 0]
        rms = np.sqrt(np.mean(left**2))
        bar_len = min(50, int(rms * 500))
        bar = '█' * bar_len + '░' * (50 - bar_len)
        print(f"\r[{i*0.1:.1f}s] RMS: {rms:.4f} | [{bar}]", end='', flush=True)
```

### Capture 音量设置

```bash
# 查看录音音量
amixer -c 1 get 'Headset',0
amixer -c 1 get 'Headset',1

# 设置录音音量到最大
amixer -c 1 set 'Headset' 100% unmute
amixer -c 1 set 'Headset',1 100% unmute
```

## Mixer 控制列表

```
numid=3: PCM Playback Switch (立体声)
numid=4: PCM Playback Switch,1 (单声道)
numid=5: PCM Playback Volume (立体声, 0-60)
numid=6: PCM Playback Volume,1 (单声道, 0-60)
numid=8: Headset Capture Switch (立体声)
numid=9: Headset Capture Switch,1 (单声道)
numid=10: Headset Capture Volume (立体声, 0-60)
numid=11: Headset Capture Volume,1 (单声道, 0-60)
```

## 问题排查

### 没有声音

1. 检查 PCM 音量：
   ```bash
   amixer -c 1 contents | grep PCM
   ```

2. 确保 `PCM Playback Volume` 和 `PCM Playback Volume,1` 都是 60

3. 检查 PulseAudio sink 状态：
   ```bash
   pactl list sinks short | grep respeaker
   ```

### 设备重连后音量归零

USB 设备重连后 ALSA 设置可能丢失，需要重新设置：
```bash
amixer -c 1 set 'PCM' 100% unmute
amixer -c 1 set 'PCM',1 100% unmute
```

### USB 设备错误

如果遇到 `usb_set_interface failed (-71)` 或 `clock source is not valid` 错误：

1. 物理拔掉 reSpeaker USB
2. 等待 5 秒
3. 插回 USB
4. 等待系统识别（约 3-5 秒）
5. 重新设置音量

检查方法：
```bash
# 检查设备是否存在
lsusb | grep 2886

# 检查 ALSA card
cat /proc/asound/cards | grep Array

# 检查 dmesg 错误（需要 sudo）
sudo dmesg | tail -30 | grep -i usb
```

### audio_node.py 配置

在 ROS2 audio_node 中使用 sounddevice：

```python
self.audio_device = 1  # reSpeaker XVF3800 (sounddevice device index)
self.sample_rate = 16000
self.channels = 2
```

**注意**: sounddevice 设备索引是动态的，设备重连后可能变化。建议使用设备名称查找：

```python
import sounddevice as sd

def find_respeaker():
    for i, dev in enumerate(sd.query_devices()):
        if 'reSpeaker' in dev['name'] or 'XVF3800' in dev['name']:
            return i
    return None

device_index = find_respeaker()
```