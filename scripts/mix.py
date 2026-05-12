#!/usr/bin/env python3
"""
短视频混剪主脚本 — 一键完成：视频剪辑、字幕添加、TTS 配音、背景音乐混合

用法:
  python mix.py config.json

配置文件格式 (config.json):
{
  "output": "final.mp4",
  "fps": 30,
  "width": 1080,
  "height": 1920,
  "clips": [
    {"source": "input1.mp4", "start": "00:00:05", "end": "00:00:15"},
    {"source": "input2.mp4", "start": "00:00:30", "end": "00:01:00"}
  ],
  "subtitle_srt": "subtitle.srt",
  "tts_enabled": true,
  "tts_lang": "zh-CN",
  "tts_voice": "zh-CN-XiaoxiaoNeural",
  "bgm_file": "background.mp3",
  "bgm_volume": 0.3,
  "tts_volume": 1.0,
  "preview_seconds": null
}

依赖: ffmpeg, edge-tts, pysrt
"""
import json
import os
import sys
import shutil
import subprocess
import tempfile
from pathlib import Path


# 可执行文件路径（如不在 PATH 中可在此指定）
FFMPEG = shutil.which("ffmpeg") or r"C:\Users\75286\.local\bin\ffmpeg.exe"
FFPROBE = shutil.which("ffprobe") or r"C:\Users\75286\.local\bin\ffprobe.exe"


def log(msg):
    print(f"[mix] {msg}")


def sec_to_hms(sec):
    """将秒数转换为 ffmpeg 时间格式 HH:MM:SS.xxx"""
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def check_deps():
    """检查运行时依赖"""
    if not os.path.exists(FFMPEG):
        log("ERROR: ffmpeg 未找到，请设置 FFMPEG 路径")
        sys.exit(1)
    for mod in ["pysrt"]:
        try:
            __import__(mod)
        except ImportError:
            log(f"ERROR: {mod} 未安装。运行: pip install {mod}")
            sys.exit(1)


def load_config(config_path):
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    # 默认值
    cfg.setdefault("fps", 30)
    cfg.setdefault("width", 1080)
    cfg.setdefault("height", 1920)
    cfg.setdefault("bgm_volume", 0.3)
    cfg.setdefault("tts_volume", 1.0)
    cfg.setdefault("tts_lang", "zh-CN")
    cfg.setdefault("tts_voice", "zh-CN-XiaoxiaoNeural")
    cfg.setdefault("tts_enabled", True)
    cfg.setdefault("preview_seconds", None)
    cfg.setdefault("orientation", "portrait")
    cfg.setdefault("background_dir", "")
    cfg.setdefault("background_index", 0)
    cfg.setdefault("target_duration", None)
    cfg.setdefault("video_height", 950)
    return cfg


def run_ffmpeg(args, desc=""):
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "warning"] + args
    log(f"运行: {' '.join(cmd[:6])}...")
    subprocess.run(cmd, check=True)


def get_background_images(bg_dir):
    """扫描背景图片目录，返回排序后的图片路径列表"""
    bg_path = Path(bg_dir)
    if not bg_path.exists():
        return []
    exts = {'.jpg', '.jpeg', '.png', '.bmp', '.webp'}
    images = sorted([str(f) for f in bg_path.iterdir() if f.suffix.lower() in exts])
    return images


def parse_time_str(t_str):
    """将 HH:MM:SS.xxx 或 SS.xxx 转换为秒数"""
    if not t_str:
        return 0
    parts = str(t_str).split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    elif len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    return float(t_str)


def extract_clip_srt(srt_path, offset_sec, duration_sec, output_path):
    """从完整 SRT 中提取片段对应的字幕段，时间偏移到以 0 开始"""
    import pysrt
    subs = pysrt.open(srt_path)
    clip_end_sec = offset_sec + duration_sec

    entries = []
    for sub in subs:
        start_ms = sub.start.ordinal
        end_ms = sub.end.ordinal
        start_sec = start_ms / 1000
        end_sec = end_ms / 1000

        # 检查是否与片段时间重叠
        if start_sec < clip_end_sec and end_sec > offset_sec:
            new_start = max(0.0, start_sec - offset_sec)
            new_end = min(duration_sec, end_sec - offset_sec)
            entries.append((new_start, new_end, sub.text))

    with open(output_path, "w", encoding="utf-8") as f:
        for i, (s, e, text) in enumerate(entries):
            f.write(f"{i+1}\n")
            f.write(f"{sec_to_srt_time(s)} --> {sec_to_srt_time(e)}\n")
            f.write(f"{text}\n\n")
    return len(entries) > 0


def sec_to_srt_time(sec):
    """将秒数转为 SRT 时间格式 HH:MM:SS,mmm"""
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int((sec - int(sec)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def make_portrait_clip(cfg, src, out, start, end, bg_img, srt_path=None):
    """在竖屏模式下，将视频放在背景图上，视频居中，高度 video_height"""
    w, h = cfg["width"], cfg["height"]
    vh = cfg.get("video_height", 950)
    duration = parse_time_str(end) - parse_time_str(start) if end else None

    # 字幕先缩放视频再烧录，保证文字大小不受缩放影响，位置在视频底部
    if srt_path and os.path.exists(srt_path):
        srt_escaped = srt_path.replace("\\", "/").replace(":", "\\:").replace("'", "'\\''")
        style = (
            "FontName=SimHei,FontSize=16,Bold=1,PrimaryColour=&H00FFFFFF,"
            "OutlineColour=&HFF000000,BackColour=&H80000000,BorderStyle=1,Outline=1,"
            "Shadow=0,MarginV=15,Alignment=2"
        )
        filter_chain = (
            f"[0:v]scale={w}:{h}:force_original_aspect_ratio=2,crop={w}:{h},setsar=1[bg];"
            f"[1:v]scale={w}:{vh}:force_original_aspect_ratio=2,crop={w}:{vh}[scaled];"
            f"[scaled]subtitles='{srt_escaped}':force_style='{style}'[vid];"
            f"[bg][vid]overlay=(W-w)/2:(H-h)/2"
        )
    else:
        filter_chain = (
            f"[0:v]scale={w}:{h}:force_original_aspect_ratio=2,crop={w}:{h},setsar=1[bg];"
            f"[1:v]scale={w}:{vh}:force_original_aspect_ratio=2,crop={w}:{vh}[vid];"
            f"[bg][vid]overlay=(W-w)/2:(H-h)/2"
        )

    cmd = [
        "-i", bg_img,
        "-ss", start,
        "-to", end,
        "-i", src,
        "-filter_complex", filter_chain,
        "-c:v", "libx264", "-preset", "fast", "-crf", "22",
        "-c:a", "aac",
    ]
    if duration and duration > 0:
        cmd += ["-t", f"{duration:.3f}"]
    cmd += [out]
    run_ffmpeg(cmd, f"竖屏处理 {os.path.basename(src)}")


def cut_clips(cfg, workdir):
    """Step 1: 从原始视频中裁切片段并拼接为完整视频"""
    clips = cfg["clips"]
    orientation = cfg.get("orientation", "portrait")
    bg_images = get_background_images(cfg.get("background_dir", "")) if orientation == "portrait" else []

    # 自动均分时间模式：target_duration 设定总时长，每个片段从各自源文件开头截取平均长度
    target_duration = cfg.get("target_duration")
    if target_duration and len(clips) > 0:
        per_clip = target_duration / len(clips)
        for clip in clips:
            clip["start"] = "0"
            clip["end"] = sec_to_hms(per_clip)
        log(f"自动均分: {len(clips)} 个片段 × {per_clip:.1f}s = {target_duration}s")

    # 竖屏模式：每个生成任务只取一张背景图
    bg_img = None
    if orientation == "portrait" and bg_images:
        bg_index = cfg.get("background_index", 0)
        bg_img = bg_images[bg_index % len(bg_images)]
        log(f"使用背景图 ({bg_index % len(bg_images) + 1}/{len(bg_images)}): {os.path.basename(bg_img)}")

    concat_file = os.path.join(workdir, "concat_list.txt")
    temp_clips = []
    srt_path = cfg.get("subtitle_srt")
    if srt_path and not os.path.exists(srt_path):
        srt_path = None
        log(f"WARN: 字幕文件不存在，跳过字幕")

    # 累计时间偏移，用于按片段切分字幕
    cumulative_sec = 0.0

    with open(concat_file, "w", encoding="utf-8") as f:
        for i, clip in enumerate(clips):
            src = clip["source"]
            if not os.path.exists(src):
                log(f"WARN: 源文件不存在，跳过: {src}")
                continue
            out = os.path.join(workdir, f"clip_{i:03d}.mp4")
            clip_start = clip.get("start", "0")
            clip_end = clip.get("end", "")
            clip_dur = parse_time_str(clip_end) - parse_time_str(clip_start) if clip_end else 0

            # 为当前片段生成独立的子字幕文件（时间偏移到从0开始）
            clip_srt = None
            if orientation == "portrait" and srt_path and clip_dur > 0:
                clip_srt = os.path.join(workdir, f"sub_{i:03d}.srt")
                has_sub = extract_clip_srt(srt_path, cumulative_sec, clip_dur, clip_srt)
                if not has_sub:
                    clip_srt = None
                cumulative_sec += clip_dur

            if orientation == "portrait" and bg_img:
                make_portrait_clip(cfg, src, out, clip_start, clip_end, bg_img, clip_srt)
            else:
                # 横屏或没有背景图：直接缩放裁切
                w, h = cfg["width"], cfg["height"]
                run_ffmpeg([
                    "-i", src,
                    "-ss", clip.get("start", "0"),
                    "-to", clip.get("end", ""),
                    "-vf", f"scale={w}:{h}:force_original_aspect_ratio=1,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2",
                    "-c:v", "libx264", "-preset", "fast", "-crf", "22",
                    "-c:a", "aac",
                    out,
                ], f"裁切片段 {i+1}/{len(clips)}")

            f.write(f"file '{out}'\n")
            temp_clips.append(out)

    if not temp_clips:
        log("ERROR: 没有可用的视频片段")
        sys.exit(1)

    merged = os.path.join(workdir, "merged.mp4")
    # 始终重新编码拼接（手机录制的 MP4 有 DTS 问题，-c copy 会丢帧）
    run_ffmpeg([
        "-f", "concat", "-safe", "0",
        "-i", concat_file,
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-c:a", "aac",
        merged,
    ], "拼接片段")
    return merged


def generate_tts(cfg, srt_path, workdir):
    """Step 2: 从 SRT 字幕生成 TTS 配音"""
    import pysrt
    subs = pysrt.open(srt_path)
    segments = []
    audio_files = []

    total = len(subs)
    for i, sub in enumerate(subs):
        text = sub.text.replace("\n", " ")
        out_file = os.path.join(workdir, f"tts_{i:03d}.mp3")
        segments.append({
            "file": out_file,
            "start_ms": sub.start.ordinal,
            "end_ms": sub.end.ordinal,
        })
        audio_files.append({"path": out_file, "start_ms": sub.start.ordinal})
        log(f"TTS [{i+1}/{total}]: {text[:40]}...")

        # 每段单独生成 TTS，然后按时间轴排列
        from edge_tts import Communicate
        import asyncio
        asyncio.run(Communicate(text, cfg["tts_voice"]).save(out_file))

    # 生成 silent 填充音频 (总时长)
    total_duration_ms = max(s["end_ms"] for s in segments) if segments else 0
    total_sec = total_duration_ms / 1000

    # 用 ffmpeg 将各 TTS 段按时间拼接
    if len(audio_files) == 1:
        return audio_files[0]["path"], total_sec

    # 生成多个音频流叠加
    filter_parts = []
    for i, af in enumerate(audio_files):
        offset_sec = af["start_ms"] / 1000
        filter_parts.append(f"[{i}:a]adelay={int(offset_sec*1000)}|{int(offset_sec*1000)}[a{i}]")

    inputs = "".join(f"-i \"{af['path']}\" " for af in audio_files)
    filter_complex = "; ".join(filter_parts)
    mix_inputs = "".join(f"[a{i}]" for i in range(len(audio_files)))
    filter_complex += f"; {mix_inputs}amix=inputs={len(audio_files)}:duration=longest[out]"

    tts_mixed = os.path.join(workdir, "tts_mixed.mp3")
    cmd = f"{FFMPEG} -y -hide_banner -loglevel warning {inputs}-filter_complex \"{filter_complex}\" -map \"[out]\" {tts_mixed}"
    log("混合 TTS 音频段...")
    subprocess.run(cmd, shell=True, check=True)

    return tts_mixed, total_sec


def burn_subtitles(cfg, video_path, srt_path, workdir):
    """Step 3: 将字幕烧录到视频中"""
    output = os.path.join(workdir, "subbed.mp4")
    # 竖屏模式下字幕放在中间视频最下方（不是背景最下方）
    # 中间视频高度 video_height，在 height 高的背景中居中
    # 视频底部距画面底部 = (height - video_height) / 2
    h = cfg["height"]
    vh = cfg.get("video_height", 950)
    margin_v = (h - vh) // 2 + 15  # 距底部距离，+15px 留空
    style = (
        "FontName=Microsoft YaHei,FontSize=16,Bold=1,PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&HFF000000,BackColour=&H80000000,BorderStyle=1,Outline=1,"
        f"Shadow=0,MarginV={margin_v},Alignment=2"
    )
    srt_escaped = srt_path.replace("\\", "/").replace(":", "\\:").replace("'", "'\\''")
    run_ffmpeg([
        "-i", video_path,
        "-vf", f"subtitles='{srt_escaped}':force_style='{style}'",
        "-c:v", "libx264", "-preset", "fast", "-crf", "22",
        "-c:a", "copy",
        output,
    ], "烧录字幕")
    return output


def get_video_duration(video_path):
    """用 ffprobe 获取视频时长（秒）"""
    result = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", video_path],
        capture_output=True, text=True, timeout=30,
    )
    return float(result.stdout.strip())


def compose_final(cfg, video_path, tts_path, bgm_path, workdir):
    """Step 4: 将视频 + TTS + 背景音乐 混合输出"""
    total_duration = cfg.get("preview_seconds")
    if not total_duration:
        total_duration = get_video_duration(video_path)
    duration_args = ["-t", str(total_duration)]

    if not bgm_path or not os.path.exists(bgm_path):
        bgm_path = None

    if bgm_path:
        log("混合视频 + TTS 配音 + 背景音乐...")
        # 视频 + TTS + BGM: 用 amix 混合两个音频流
        # TTS 主音量: tts_volume  BGM 背景音量: bgm_volume
        fade_start = max(0, total_duration - 3)
        filter_complex = (
            f"[1:a]volume={cfg['tts_volume']}[tts];"
            f"[2:a]volume={cfg['bgm_volume']},adelay=0|0,"
            f"aloop=loop=-1:size=2147483647,"
            f"afade=t=out:st={fade_start}:d=3[bgm];"
            f"[tts][bgm]amix=inputs=2:duration=longest:dropout_transition=2[outa]"
        )
        cmd = [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "warning",
            "-i", video_path,
            "-i", tts_path,
            "-i", bgm_path,
        ] + duration_args + [
            "-filter_complex", filter_complex,
            "-map", "0:v",
            "-map", "[outa]",
            "-c:v", "copy",
            "-c:a", "aac",
            cfg["output"],
        ]
    else:
        log("混合视频 + TTS 配音 (无背景音乐)...")
        cmd = [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "warning",
            "-i", video_path,
            "-i", tts_path,
        ] + duration_args + [
            "-c:v", "copy",
            "-c:a", "aac",
            "-map", "0:v",
            "-map", "1:a",
            cfg["output"],
        ]

    subprocess.run(cmd, check=True)
    log(f"输出完成: {cfg['output']}")
    print(f"\n{'='*50}")
    print(f"  视频已保存: {cfg['output']}")
    print(f"{'='*50}")


def main():
    if len(sys.argv) < 2:
        print("用法: python mix.py config.json")
        sys.exit(1)

    check_deps()
    cfg = load_config(sys.argv[1])

    with tempfile.TemporaryDirectory(prefix="mix_") as workdir:
        log(f"工作目录: {workdir}")

        # Step 1: 裁切拼接视频
        merged = cut_clips(cfg, workdir)
        log(f"视频拼接完成: {merged}")

        current_video = merged
        srt_path = cfg.get("subtitle_srt")

        if srt_path and os.path.exists(srt_path):
            # Step 2: 生成 TTS 配音
            if cfg.get("tts_enabled", True):
                tts_path, _ = generate_tts(cfg, srt_path, workdir)
                log(f"TTS 配音生成: {tts_path}")
            else:
                tts_path = None

            # Step 3: 烧录字幕（仅非竖屏模式，竖屏字幕已在 clip 阶段直接渲染到源视频上）
            if cfg.get("orientation") != "portrait":
                current_video = burn_subtitles(cfg, current_video, srt_path, workdir)
                log(f"字幕烧录完成: {current_video}")
            else:
                log("竖屏模式：字幕已在片段合成时烧录")
        else:
            tts_path = None
            if srt_path:
                log(f"WARN: 字幕文件不存在: {srt_path}")

        # Step 4: 最终合成
        bgm = cfg.get("bgm_file")
        compose_final(cfg, current_video, tts_path, bgm, workdir)


if __name__ == "__main__":
    main()
