#!/usr/bin/env python3
"""
从 SRT 字幕文件生成 TTS 配音音频

用法:
  python gen_tts.py subtitle.srt output.mp3 [--voice zh-CN-XiaoxiaoNeural]
  python gen_tts.py --text "你好，欢迎观看" output.mp3

依赖: edge-tts, pysrt
"""
import argparse
import asyncio
import os
import sys
import subprocess
import tempfile


def parse_srt(srt_path):
    import pysrt
    subs = pysrt.open(srt_path)
    result = []
    for sub in subs:
        result.append({
            "index": sub.index,
            "start": sub.start.ordinal,
            "end": sub.end.ordinal,
            "text": sub.text.replace("\n", " "),
            "duration_s": (sub.end.ordinal - sub.start.ordinal) / 1000,
        })
    return result


async def gen_single(text, voice, out_path):
    from edge_tts import Communicate
    await Communicate(text, voice).save(out_path)
    print(f"  TTS: {text[:50]}... -> {out_path}")


def merge_audio_segments(segments, output_path):
    """按时间轴合并多个 TTS 音频段"""
    if len(segments) == 1:
        os.replace(segments[0]["path"], output_path)
        return

    filter_parts = []
    input_parts = []
    for i, seg in enumerate(segments):
        offset_ms = seg["start_ms"]
        input_parts.append(f"-i \"{seg['path']}\"")
        filter_parts.append(
            f"[{i}:a]adelay={offset_ms}|{offset_ms}[a{i}]"
        )

    mix_inputs = "".join(f"[a{i}]" for i in range(len(segments)))
    filter_parts.append(
        f"{mix_inputs}amix=inputs={len(segments)}:duration=longest[out]"
    )

    inputs_str = " ".join(input_parts)
    filter_str = "; ".join(filter_parts)
    cmd = (
        f"ffmpeg -y -hide_banner -loglevel warning "
        f"{inputs_str} "
        f"-filter_complex \"{filter_str}\" "
        f"-map \"[out]\" \"{output_path}\""
    )
    subprocess.run(cmd, shell=True, check=True)
    print(f"合并完成: {output_path}")


def from_srt(srt_path, output_path, voice):
    segments = parse_srt(srt_path)
    if not segments:
        print("ERROR: SRT 文件中没有字幕")
        sys.exit(1)

    with tempfile.TemporaryDirectory() as tmpdir:
        audio_segs = []
        total = len(segments)
        for i, seg in enumerate(segments):
            tmp = os.path.join(tmpdir, f"seg_{i:03d}.mp3")
            asyncio.run(gen_single(seg["text"], voice, tmp))
            audio_segs.append({
                "path": tmp,
                "start_ms": seg["start"],
            })
            print(f"  [{i+1}/{total}] {seg['text'][:40]}")

        merge_audio_segments(audio_segs, output_path)

    # 计算总时长
    total_s = (segments[-1]["end"] / 1000) if segments else 0
    print(f"\nTTS 音频: {output_path}")
    print(f"总时长: {total_s:.1f} 秒")


def from_text(text, output_path, voice):
    asyncio.run(gen_single(text, voice, output_path))
    print(f"TTS 生成完成: {output_path}")


def main():
    parser = argparse.ArgumentParser(description="从 SRT 字幕生成 TTS 配音")
    parser.add_argument("input", nargs="?", help="SRT 字幕文件路径")
    parser.add_argument("output", help="输出音频文件 (mp3)")
    parser.add_argument("--voice", default="zh-CN-XiaoxiaoNeural",
                        help="TTS 语音 (默认: zh-CN-XiaoxiaoNeural)")
    parser.add_argument("--text", help="直接输入文本 (不指定 SRT 文件时使用)")
    args = parser.parse_args()

    if not args.output:
        parser.print_help()
        sys.exit(1)

    if args.text:
        from_text(args.text, args.output, args.voice)
    elif args.input:
        from_srt(args.input, args.output, args.voice)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
