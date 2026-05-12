#!/usr/bin/env python3
"""
音频混合工具：将视频原声 + TTS 配音 + 背景音乐 混合

用法:
  # TTS + 背景音乐 + 视频
  python merge_audio.py video.mp4 tts.mp3 bgm.mp3 output.mp4 --bgm-volume 0.3

  # 只有 TTS + 视频（无背景音乐）
  python merge_audio.py video.mp4 tts.mp3 output.mp4

  # 预览前 15 秒
  python merge_audio.py video.mp4 tts.mp3 bgm.mp3 output.mp4 --duration 15

依赖: ffmpeg
"""
import argparse
import os
import subprocess
import sys


def merge(video, tts, bgm, output, tts_vol, bgm_vol, duration):
    duration_args = ["-t", str(duration)] if duration else []

    if bgm and os.path.exists(bgm):
        print("[merge] 混合: 视频原声 + TTS + 背景音乐")
        # BGM 循环到视频长度，音量降低
        # TTS 保持主音量
        filter_complex = (
            f"[1:a]volume={tts_vol}[tts];"
            f"[2:a]volume={bgm_vol},adelay=0|0,aloop=loop=-1:size=2147483647[bgm];"
            f"[tts][bgm]amix=inputs=2:duration=first:dropout_transition=2[outa]"
        )
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
            "-i", video, "-i", tts, "-i", bgm,
        ] + duration_args + [
            "-filter_complex", filter_complex,
            "-map", "0:v", "-map", "[outa]",
            "-c:v", "copy", "-c:a", "aac",
            "-shortest",
            output,
        ]
    else:
        print("[merge] 混合: 视频原声 + TTS")
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
            "-i", video, "-i", tts,
        ] + duration_args + [
            "-c:v", "copy", "-c:a", "aac",
            "-map", "0:v", "-map", "1:a",
            "-shortest",
            output,
        ]

    subprocess.run(cmd, check=True)
    print(f"[merge] 完成: {output}")


def main():
    parser = argparse.ArgumentParser(description="音频混合：视频+TTS+背景音乐")
    parser.add_argument("video", help="输入视频（已有字幕）")
    parser.add_argument("tts", help="TTS 配音音频")
    parser.add_argument("bgm", nargs="?", default=None, help="背景音乐（可选）")
    parser.add_argument("output", help="输出视频文件")
    parser.add_argument("--tts-volume", type=float, default=1.0, help="TTS 音量")
    parser.add_argument("--bgm-volume", type=float, default=0.3, help="背景音乐音量")
    parser.add_argument("--duration", type=float, help="预览时长（秒）")
    args = parser.parse_args()

    if not os.path.exists(args.video):
        print("ERROR: 视频不存在")
        sys.exit(1)
    if not os.path.exists(args.tts):
        print("ERROR: TTS 文件不存在")
        sys.exit(1)

    merge(
        args.video, args.tts, args.bgm, args.output,
        args.tts_volume, args.bgm_volume, args.duration,
    )


if __name__ == "__main__":
    main()
