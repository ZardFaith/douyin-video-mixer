# FFmpeg 短视频混剪命令参考

## 核心命令

### 裁切片段
```bash
ffmpeg -i source.mp4 -ss 00:00:05 -to 00:00:15 -c copy -avoid_negative_ts make_zero clip.mp4
```

### 拼接片段 (同编码)
```bash
# 创建文件列表 concat.txt:
# file 'clip1.mp4'
# file 'clip2.mp4'

ffmpeg -f concat -safe 0 -i concat.txt -c copy merged.mp4
```

### 拼接 (重新编码)
```bash
ffmpeg -f concat -safe 0 -i concat.txt -c:v libx264 -preset fast -crf 23 -c:a aac merged.mp4
```

## 字幕

### SRT 烧录到视频
```bash
ffmpeg -i video.mp4 -vf "subtitles='sub.srt':force_style='FontName=Microsoft YaHei,FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&HFF000000,BorderStyle=1,Outline=1,MarginV=40,Alignment=2'" -c:v libx264 -preset fast -crf 22 -c:a copy output.mp4
```

### 字幕样式参数
| 参数 | 说明 | 常用值 |
|------|------|--------|
| FontName | 字体 | Microsoft YaHei, SimHei |
| FontSize | 字号 | 16-24 |
| PrimaryColour | 字体颜色 | &H00FFFFFF (白) |
| OutlineColour | 描边颜色 | &HFF000000 (黑) |
| BorderStyle | 边框样式 | 1=边框, 3=不透明框 |
| Outline | 描边宽度 | 1-2 |
| MarginV | 垂直边距 | 20-60 |
| Alignment | 对齐 | 2=底部居中, 8=顶部居中 |

## 音频

### 双音频流混合 (TTS + BGM)
```bash
ffmpeg -i video.mp4 -i tts.mp3 -i bgm.mp3 \
  -filter_complex "[1:a]volume=1.0[tts];[2:a]volume=0.3,adelay=0|0,aloop=loop=-1:size=44100[bgm];[tts][bgm]amix=inputs=2:duration=first[outa]" \
  -map 0:v -map "[outa]" -c:v copy -c:a aac -shortest output.mp4
```

### 替换音频
```bash
ffmpeg -i video.mp4 -i new_audio.mp3 -c:v copy -c:a aac -map 0:v -map 1:a -shortest output.mp4
```

### 调整音量
```bash
# 两倍音量
ffmpeg -i audio.mp3 -filter:a "volume=2.0" loud.mp3

# 静音检测
ffmpeg -i audio.mp3 -af "silencedetect=noise=-30dB:d=0.5" -f null -
```

## 其他

### 缩放并裁剪 (9:16 竖屏)
```bash
ffmpeg -i video.mp4 -vf "scale=1080:1920:force_original_aspect_ratio=1, crop=1080:1920" output.mp4
```

### 获取视频信息
```bash
ffprobe -v quiet -print_format json -show_format -show_streams video.mp4
```

### 截图
```bash
# 指定时间
ffmpeg -ss 00:00:10 -i video.mp4 -vframes 1 thumb.jpg
# 每秒一帧
ffmpeg -i video.mp4 -vf fps=1 thumbs/%04d.jpg
```

### 调整帧率
```bash
ffmpeg -i input.mp4 -r 30 output.mp4
```

### 变速 (1.5x)
```bash
ffmpeg -i input.mp4 -filter_complex "[0:v]setpts=0.666*PTS[v];[0:a]atempo=1.5[a]" -map "[v]" -map "[a]" output.mp4
```

### 淡入淡出
```bash
ffmpeg -i input.mp4 -vf "fade=t=in:st=0:d=1,fade=t=out:st=10:d=1" -af "afade=t=in:st=0:d=1,afade=t=out:st=10:d=1" output.mp4
```
