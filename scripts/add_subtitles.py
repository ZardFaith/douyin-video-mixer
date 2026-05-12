#!/usr/bin/env python3
"""
将文本或 SRT 字幕烧录到视频中

用法:
  python add_subtitles.py video.mp4 subtitle.srt [output.mp4]
  python add_subtitles.py video.mp4 --text "你好世界" [output.mp4] --pos bottom

依赖: ffmpeg
"""
import argparse
import os
import subprocess
import tempfile


def parse_srt(srt_path):
    """读取 SRT 并返回字幕行列表"""
    import pysrt
    subs = pysrt.open(srt_path)
    return [(s.index, s.start, s.end, s.text.replace("\n", " ")) for s in subs]


def make_srt_from_text(text, output_path):
    """从纯文本生成 SRT 文件（单行 10 秒）"""
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("1\n00:00:00,000 --> 00:00:10,000\n")
        f.write(f"{text}\n")
    return output_path


def build_style( **kwargs):
    """构建 ASS style 字符串"""
    style_map = {
        "font": kwargs.get("font", "Microsoft YaHei"),
        "fontsize": kwargs.get("fontsize", "22"),
        "bold": kwargs.get("bold", "1"),
        "color": kwargs.get("color", "&H00FFFFFF"),
        "outline_color": kwargs.get("outline_color", "&HFF000000"),
        "outline": kwargs.get("outline", "1.5"),
        "shadow": kwargs.get("shadow", "0"),
        "margin_v": kwargs.get("margin_v", "50"),
        "alignment": kwargs.get("alignment", "2"),  # 2=底中, 8=顶中
        "border_style": kwargs.get("border_style", "1"),  # 1=边框+阴影
    }
    return (
        f"FontName={style_map['font']},"
        f"FontSize={style_map['fontsize']},"
        f"PrimaryColour={style_map['color']},"
        f"OutlineColour={style_map['outline_color']},"
        f"BackColour=&H80000000,"
        f"Bold={style_map['bold']},Italic=0,"
        f"BorderStyle={style_map['border_style']},"
        f"Outline={style_map['outline']},"
        f"Shadow={style_map['shadow']},"
        f"MarginV={style_map['margin_v']},"
        f"Alignment={style_map['alignment']}"
    )


def burn_srt(video_path, srt_path, output_path, style_opts):
    """用 ffmpeg subtitles filter 烧录 SRT"""
    style = build_style(**style_opts)
    srt_escaped = srt_path.replace("\\", "/").replace(":", "\\:").replace("'", "'\\''")
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        "-i", video_path,
        "-vf", f"subtitles='{srt_escaped}':force_style='{style}'",
        "-c:v", "libx264", "-preset", "fast", "-crf", "22",
        "-c:a", "copy",
        output_path,
    ]
    subprocess.run(cmd, check=True)
    print(f"字幕烧录完成: {output_path}")


def main():
    parser = argparse.ArgumentParser(description="添加字幕到视频中")
    parser.add_argument("video", help="输入视频文件")
    parser.add_argument("input", nargs="?", help="SRT 字幕文件")
    parser.add_argument("output", nargs="?", help="输出视频文件 (默认: <video>_subbed.mp4)")
    parser.add_argument("--text", help="直接指定字幕文本")
    parser.add_argument("--font", default="Microsoft YaHei", help="字体")
    parser.add_argument("--fontsize", default="22", help="字号")
    parser.add_argument("--color", default="&H00FFFFFF", help="字体颜色")
    parser.add_argument("--pos", choices=["bottom", "top"], default="bottom",
                        help="字幕位置")
    args = parser.parse_args()

    if not args.video or not os.path.exists(args.video):
        print("ERROR: 视频文件不存在")
        sys.exit(1)

    output = args.output or os.path.splitext(args.video)[0] + "_subbed.mp4"

    if args.text:
        with tempfile.NamedTemporaryFile(
            suffix=".srt", delete=False, mode="w", encoding="utf-8"
        ) as f:
            f.write("1\n00:00:00,000 --> 00:00:10,000\n")
            f.write(f"{args.text}\n")
            srt_path = f.name
        cleanup = True
    elif args.input:
        srt_path = args.input
        cleanup = False
    else:
        print("ERROR: 请指定 SRT 文件或 --text")
        sys.exit(1)

    style_opts = {
        "alignment": "2" if args.pos == "bottom" else "8",
        "font": args.font,
        "fontsize": args.fontsize,
        "color": args.color,
    }

    try:
        burn_srt(args.video, srt_path, output, style_opts)
    finally:
        if cleanup:
            os.unlink(srt_path)


if __name__ == "__main__":
    main()
