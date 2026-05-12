---
name: short-video-mixer
description: 短视频混剪工具 — 裁切拼接视频、烧录 SRT/ASS 字幕、从字幕生成 TTS 配音、叠加背景音乐、支持竖屏/横屏模式、竖屏自动按背景图合成。当用户说"混剪"、"剪视频"、"合成视频"、"添加字幕"、"配音"、"加背景音乐"、"混剪这个竖屏视频"、"横屏视频"或需要处理视频/音频文件时使用。触发关键词：混剪、剪辑、字幕、配音、TTS、背景音乐、视频合成、竖屏、横屏。
---

# 短视频混剪 (Short Video Mixer)

## 快速开始

四步完成一个短视频混剪：

```bash
# 1. 准备配置
cat > config.json << 'EOF'
{
  "output": "final.mp4",
  "width": 1080, "height": 1920,
  "clips": [
    {"source": "input1.mp4", "start": "00:00:05", "end": "00:00:15"},
    {"source": "input2.mp4", "start": "00:00:30", "end": "00:01:00"}
  ],
  "subtitle_srt": "subtitle.srt",
  "tts_enabled": true,
  "tts_voice": "zh-CN-XiaoxiaoNeural",
  "bgm_file": "music.mp3",
  "bgm_volume": 0.3
}
EOF

# 2. 一键执行
python .claude/skills/short-video-mixer/scripts/mix.py config.json
```

## 环境准备

首次使用需安装依赖：

```bash
# 1. ffmpeg (核心引擎)
winget install ffmpeg
# 或下载: https://ffmpeg.org/download.html (加入 PATH)

# 2. Python 依赖
pip install edge-tts pysrt

# 验证
ffmpeg -version && python -c "import edge_tts; import pysrt; print('OK')"
```

## 工作流程

### 1. 裁切与拼接视频片段

**方式 A — 用脚本 (推荐)**
```bash
python .claude/skills/short-video-mixer/scripts/mix.py config.json
```

**方式 B — 直接 FFmpeg**
```bash
# 裁切
ffmpeg -i input.mp4 -ss 00:00:10 -to 00:00:20 -c copy clip1.mp4

# 拼接（同编码用 copy）
echo file 'clip1.mp4' > concat.txt
echo file 'clip2.mp4' >> concat.txt
ffmpeg -f concat -safe 0 -i concat.txt -c copy merged.mp4
```

**方式 C — 仅切不拼（逐段输出）**
```bash
python .claude/skills/short-video-mixer/scripts/mix.py config.json
# 在不想拼接时，直接修改脚本或者用 FFmpeg 逐个导出
```

如果各片段编码不同，用 `-c:v libx264` 重新编码。

### 2. 生成 TTS 配音

从 SRT 字幕生成语音，自动按时间轴对齐：

```bash
# 从 SRT 生成
python .claude/skills/short-video-mixer/scripts/gen_tts.py subtitle.srt tts_output.mp3

# 从纯文本生成（10秒单句）
python .claude/skills/short-video-mixer/scripts/gen_tts.py --text "大家好，欢迎收看今天的视频" output.mp3

# 指定语音
python .claude/skills/short-video-mixer/scripts/gen_tts.py subtitle.srt output.mp3 --voice zh-CN-XiaoyiNeural
```

可用中文语音：
- `zh-CN-XiaoxiaoNeural` (女声, 默认)
- `zh-CN-XiaoyiNeural` (女声, 亲切)
- `zh-CN-YunjianNeural` (男声)
- `zh-CN-YunxiNeural` (男声, 阳光)
- `zh-CN-YunyangNeural` (男声, 新闻)
- `zh-CN-YunyeNeural` (男声, 可爱)

> 注意：edge-tts 需要网络连接。如遇限制，可用 gTTS 替代：`pip install gtts`，然后修改 `gen_tts.py` 中的 TTS 引擎。

### 3. 添加/烧录字幕

```bash
# 从 SRT 文件烧录
python .claude/skills/short-video-mixer/scripts/add_subtitles.py video.mp4 subtitle.srt output.mp4

# 从纯文本（10秒居中）
python .claude/skills/short-video-mixer/scripts/add_subtitles.py video.mp4 --text "你好世界" output.mp4

# 调整样式
python .claude/skills/short-video-mixer/scripts/add_subtitles.py video.mp4 sub.srt out.mp4 \
  --font "Microsoft YaHei" --fontsize 22 --color "&H00FFFF00" --pos bottom
```

字幕样式参数详见 `references/ffmpeg-guide.md` 的字幕部分。

### 4. 叠加背景音乐

```bash
# TTS + BGM + 视频
python .claude/skills/short-video-mixer/scripts/merge_audio.py video_with_subs.mp4 tts.mp3 bgm.mp3 final.mp4

# 仅 TTS + 视频
python .claude/skills/short-video-mixer/scripts/merge_audio.py video.mp4 tts.mp3 final.mp4

# 调整音量
python .claude/skills/short-video-mixer/scripts/merge_audio.py video.mp4 tts.mp3 bgm.mp3 final.mp4 \
  --tts-volume 1.0 --bgm-volume 0.2

# 只导出前 15 秒预览
python .claude/skills/short-video-mixer/scripts/merge_audio.py video.mp4 tts.mp3 bgm.mp3 prev.mp4 --duration 15
```

### 5. 一键全流程

```python
# config.json 完整配置
{
  "output": "final.mp4",           # 输出路径
  "width": 1080,                    # 输出宽度
  "height": 1920,                   # 输出高度 (9:16 竖屏)
  "orientation": "portrait",        # portrait(竖屏 1080x1920) 或 landscape(横屏 1920x1080)
  "background_dir": "背景图片",      # 竖屏模式下的背景图目录（可选）
  "background_index": 0,            # 使用背景图目录中的第几张（从0开始，用于批量按序切换）
  "video_height": 950,              # 竖屏模式下中间视频的高度（px）
  "target_duration": 10,            # 总时长(秒)，设置后自动均分给所有片段（可选）
  "clips": [                        # 视频片段列表
    {"source": "clip1.mp4", "start": "00:00:00", "end": "00:00:05"},
    {"source": "clip2.mp4", "start": "00:00:00", "end": "00:00:05"}
  ],
  # target_duration 模式下 clips 可不设 start/end：
  # {"source": "clip1.mp4"},
  # {"source": "clip2.mp4"},
  "subtitle_srt": "subtitle.srt",   # SRT 字幕文件
  "tts_enabled": true,              # 是否生成 TTS 配音
  "tts_voice": "zh-CN-XiaoxiaoNeural", # TTS 语音
  "bgm_file": "background.mp3",     # 背景音乐文件
  "bgm_volume": 0.3,                # 背景音乐音量
  "tts_volume": 1.0,                # TTS 配音音量
  "preview_seconds": null           # 预览时长 (null=完整)
}
```

执行：`python scripts/mix.py config.json`

## 典型场景

### 混剪多段视频 + 配音 + 字幕 + 背景音乐
```bash
# 1. 准备 SRT 字幕
# 2. 运行全流程
python scripts/mix.py config.json
```

### 给已有视频添加字幕
```bash
python scripts/add_subtitles.py my_video.mp4 my_subtitles.srt output.mp4
```

### 给一段文案生成配音
```bash
# 先做 SRT，再生成 TTS
python scripts/gen_tts.py subtitle.srt voice.mp3
```

### 拼接多个视频片段（无字幕）
```bash
# 用 FFmpeg 直接拼接
ffmpeg -f concat -safe 0 -i concat.txt -c copy merged.mp4
```

## 注意事项

- **ffmpeg 必需**：所有脚本都依赖 ffmpeg，必须安装并添加到 PATH
- **edge-tts 需要网络**：TTS 功能需要联网。无网络时使用 `gTTS` 或 `pyttsx3` 替代
- **字幕时间同步**：SRT 时间轴与 TTS 配音自动对齐。如果语音时长超出字幕时间，TTS 段末尾会截断
- **竖屏/横屏模式**：`orientation: "portrait"` 输出 1080x1920，`orientation: "landscape"` 输出 1920x1080
- **竖屏背景图**：每个生成任务只取一张背景图，通过 `background_index` 控制使用第几张（按序切换，用于批量操作）
- **竖屏视频高度**：`video_height` 控制中间视频高度（默认 950px），视频居中显示在背景图上
- **竖屏字幕位置**：字幕自动定位在中间视频最下方（不是背景最下方），字号 16px
- **自动均分时长**：设置 `target_duration` 后，每个片段自动从源开头截取 `总时长/片段数` 秒，无需手动设 start/end
- **横屏无背景**：横屏模式直接缩放+黑边填充，不使用背景图片
- **编码兼容**：拼接不同编码的视频时，用 `-c:v libx264` 重新编码避免错误
- **预览模式**：设置 `preview_seconds` 可快速输出短版本检查效果

## 脚本参考

| 脚本 | 功能 | 依赖 |
|------|------|------|
| `scripts/mix.py` | 一键全流程 | ffmpeg, edge-tts, pysrt |
| `scripts/gen_tts.py` | SRT/文本 → TTS 音频 | ffmpeg, edge-tts, pysrt |
| `scripts/add_subtitles.py` | 视频 + SRT → 字幕视频 | ffmpeg, pysrt |
| `scripts/merge_audio.py` | 视频 + TTS + BGM → 合成 | ffmpeg |

所有脚本均支持 `--help` 查看详细参数。

FFmpeg 底层命令参考见 `references/ffmpeg-guide.md`。
