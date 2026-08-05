#!/usr/bin/env python3
"""
Video Segment Generator - 视频分段生成工具
功能：提取视频尾帧、获取视频信息、拼接多个视频片段、分辨率校验、音频采样率自动修复、批量输入解析
"""

import subprocess
import os
import sys
import json


def extract_last_frame(video_path, output_image_path):
    """提取视频的最后一帧并保存为图片"""
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"视频文件不存在: {video_path}")

    output_dir = os.path.dirname(output_image_path)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)

    probe_cmd = [
        "ffprobe", "-v", "quiet",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        video_path
    ]
    probe_result = subprocess.run(probe_cmd, capture_output=True, text=True)
    duration = float(probe_result.stdout.strip())

    cmd = [
        "ffmpeg", "-y",
        "-sseof", str(-min(1.0, duration - 0.1)),
        "-i", video_path,
        "-vf", "select=eq(n\\,0)",
        "-vframes", "1",
        "-q:v", "2",
        output_image_path
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"提取尾帧失败:\n{result.stderr}")

    print(f"✓ 已提取尾帧: {output_image_path}")
    return output_image_path


def get_video_info(video_path):
    """获取视频的基本信息（时长、分辨率等）"""
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"视频文件不存在: {video_path}")

    cmd = [
        "ffprobe", "-v", "quiet",
        "-print_format", "json",
        "-show_streams", "-show_format",
        video_path
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"获取视频信息失败:\n{result.stderr}")

    info = json.loads(result.stdout)

    video_stream = next(
        (s for s in info["streams"] if s["codec_type"] == "video"), None
    )
    if not video_stream:
        raise ValueError("视频中未找到视频流")

    duration = float(info["format"]["duration"])
    width = int(video_stream["width"])
    height = int(video_stream["height"])
    fps = eval(video_stream.get("r_frame_rate", "30/1"))

    return {
        "duration": round(duration, 2),
        "width": width,
        "height": height,
        "fps": fps,
        "aspect_ratio": f"{width}:{height}"
    }


def get_audio_info(video_path):
    """获取视频的音频信息（采样率、声道数）"""
    cmd = [
        "ffprobe", "-v", "quiet",
        "-print_format", "json",
        "-show_streams",
        video_path
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    info = json.loads(result.stdout)
    audio_stream = next(
        (s for s in info["streams"] if s["codec_type"] == "audio"), None
    )
    if not audio_stream:
        return None
    return {
        "codec": audio_stream.get("codec_name", "unknown"),
        "sample_rate": int(audio_stream.get("sample_rate", 0)),
        "channels": int(audio_stream.get("channels", 0))
    }


def validate_resolution(video_paths):
    """校验多个视频的分辨率、帧率和音频采样率是否一致，返回校验结果"""
    if len(video_paths) < 2:
        return {"valid": True, "message": "仅一个视频，无需校验"}

    infos = []
    errors = []

    for i, path in enumerate(video_paths):
        if not os.path.exists(path):
            errors.append(f"第{i+1}段文件不存在: {path}")
            continue
        try:
            info = get_video_info(path)
            audio = get_audio_info(path)
            info["index"] = i + 1
            info["path"] = path
            info["audio"] = audio
            infos.append(info)
        except Exception as e:
            errors.append(f"第{i+1}段获取信息失败: {e}")

    if errors:
        return {"valid": False, "errors": errors}

    base = infos[0]
    mismatches = []
    audio_mismatch = False

    for info in infos[1:]:
        diffs = []
        if info["width"] != base["width"] or info["height"] != base["height"]:
            diffs.append(f"分辨率 {info['width']}x{info['height']} != {base['width']}x{base['height']}")
        if info["fps"] != base["fps"]:
            diffs.append(f"帧率 {info['fps']} != {base['fps']}")
        if info.get("audio") and base.get("audio"):
            if info["audio"]["sample_rate"] != base["audio"]["sample_rate"]:
                diffs.append(f"音频采样率 {info['audio']['sample_rate']}Hz != {base['audio']['sample_rate']}Hz")
                audio_mismatch = True
        if diffs:
            mismatches.append({
                "segment": info["index"],
                "path": info["path"],
                "diffs": diffs
            })

    if mismatches:
        return {
            "valid": False,
            "base": {"width": base["width"], "height": base["height"], "fps": base["fps"],
                     "audio_sample_rate": base.get("audio", {}).get("sample_rate")},
            "mismatches": mismatches,
            "audio_mismatch": audio_mismatch
        }

    return {
        "valid": True,
        "resolution": f"{base['width']}x{base['height']}",
        "fps": base["fps"],
        "audio_sample_rate": base.get("audio", {}).get("sample_rate"),
        "total_duration": sum(i["duration"] for i in infos),
        "segment_count": len(infos)
    }


def concatenate_videos(input_paths, output_path):
    """将多个视频片段拼接成一个完整视频，拼接前自动校验分辨率和音频采样率"""
    if len(input_paths) < 2:
        raise ValueError("至少需要两个视频片段才能拼接")

    validation = validate_resolution(input_paths)
    if not validation["valid"]:
        if "mismatches" in validation:
            if validation.get("audio_mismatch"):
                only_audio = all(
                    all("音频采样率" in d for d in m["diffs"])
                    for m in validation["mismatches"]
                )
                if only_audio:
                    print("⚠ 检测到音频采样率不一致，自动重编码修复...")
                    target_sr = validation["base"]["audio_sample_rate"]
                    fixed_paths = [input_paths[0]]
                    for m in validation["mismatches"]:
                        fixed_path = f"/tmp/segment_fixed_{m['segment']}.mp4"
                        cmd = [
                            "ffmpeg", "-y",
                            "-i", m["path"],
                            "-c:v", "copy",
                            "-c:a", "aac", "-ar", str(target_sr),
                            fixed_path
                        ]
                        result = subprocess.run(cmd, capture_output=True, text=True)
                        if result.returncode != 0:
                            raise RuntimeError(f"音频重编码失败:\n{result.stderr}")
                        fixed_paths.append(fixed_path)
                        print(f"  ✓ 第{m['segment']}段音频已重编码为 {target_sr}Hz")
                    input_paths = fixed_paths
                else:
                    msg = "分辨率/帧率不一致，无法直接拼接：\n"
                    for m in validation["mismatches"]:
                        msg += f"  第{m['segment']}段: {', '.join(m['diffs'])}\n"
                    msg += f"  基准(第1段): {validation['base']['width']}x{validation['base']['height']} @ {validation['base']['fps']}fps"
                    raise ValueError(msg)
            else:
                msg = "分辨率/帧率不一致，无法直接拼接：\n"
                for m in validation["mismatches"]:
                    msg += f"  第{m['segment']}段: {', '.join(m['diffs'])}\n"
                msg += f"  基准(第1段): {validation['base']['width']}x{validation['base']['height']} @ {validation['base']['fps']}fps"
                raise ValueError(msg)
        elif "errors" in validation:
            raise ValueError("\n".join(validation["errors"]))

    output_dir = os.path.dirname(output_path)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)

    list_file = "/tmp/video_concat_list.txt"
    with open(list_file, "w") as f:
        for path in input_paths:
            abs_path = os.path.abspath(path)
            f.write(f"file '{abs_path}'\n")

    cmd = [
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", list_file,
        "-c", "copy",
        output_path
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"视频拼接失败:\n{result.stderr}")

    if os.path.exists(list_file):
        os.remove(list_file)

    total_duration = sum(
        get_video_info(p)["duration"] for p in input_paths
    )
    print(f"✓ 已拼接 {len(input_paths)} 个片段，总时长: {total_duration:.1f}秒")
    print(f"  输出文件: {output_path}")
    return output_path


def parse_batch_input(input_text):
    """
    解析批量输入的提示词，支持以下格式：
    1. JSON 数组: ["提示词1", "提示词2", ...]
    2. 编号列表: 1. 提示词1\n2. 提示词2\n...
    3. 分隔符模式: 用 --- 或 === 分隔各段
    返回: {"prompts": [...], "format": "json"|"numbered"|"separator"}
    """
    input_text = input_text.strip()

    if input_text.startswith("["):
        try:
            prompts = json.loads(input_text)
            if isinstance(prompts, list) and all(isinstance(p, str) for p in prompts):
                return {"prompts": prompts, "format": "json"}
        except json.JSONDecodeError:
            pass

    lines = input_text.split("\n")
    numbered = []
    is_numbered = True
    for line in lines:
        line = line.strip()
        if not line:
            continue
        import re
        m = re.match(r'^(\d+)[.、)\]]\s*(.+)$', line)
        if m:
            numbered.append((int(m.group(1)), m.group(2)))
        else:
            is_numbered = False
            break

    if is_numbered and numbered:
        numbered.sort(key=lambda x: x[0])
        return {"prompts": [p for _, p in numbered], "format": "numbered"}

    for sep in ["\n---\n", "\n===\n", "\n***\n"]:
        if sep in input_text:
            parts = input_text.split(sep)
            prompts = [p.strip() for p in parts if p.strip()]
            if prompts:
                return {"prompts": prompts, "format": "separator"}

    parts = input_text.split("\n\n")
    prompts = [p.strip() for p in parts if p.strip()]
    if len(prompts) > 1:
        return {"prompts": prompts, "format": "paragraph"}

    return {"prompts": [input_text], "format": "single"}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法:")
        print("  python video_segment_generator.py extract_last <video> <output_image>")
        print("  python video_segment_generator.py info <video>")
        print("  python video_segment_generator.py validate <video1> <video2> ...")
        print("  python video_segment_generator.py concat <output> <video1> <video2> ...")
        print("  python video_segment_generator.py parse_batch <input_text>")
        sys.exit(1)

    action = sys.argv[1]

    try:
        if action == "extract_last":
            if len(sys.argv) != 4:
                print("用法: python video_segment_generator.py extract_last <video> <output_image>")
                sys.exit(1)
            extract_last_frame(sys.argv[2], sys.argv[3])

        elif action == "info":
            if len(sys.argv) != 3:
                print("用法: python video_segment_generator.py info <video>")
                sys.exit(1)
            info = get_video_info(sys.argv[2])
            print(json.dumps(info, indent=2))

        elif action == "validate":
            if len(sys.argv) < 3:
                print("用法: python video_segment_generator.py validate <video1> <video2> ...")
                sys.exit(1)
            result = validate_resolution(sys.argv[2:])
            print(json.dumps(result, indent=2, ensure_ascii=False))

        elif action == "concat":
            if len(sys.argv) < 4:
                print("用法: python video_segment_generator.py concat <output> <video1> <video2> ...")
                sys.exit(1)
            concatenate_videos(sys.argv[3:], sys.argv[2])

        elif action == "parse_batch":
            if len(sys.argv) != 3:
                print("用法: python video_segment_generator.py parse_batch '<输入文本>'")
                sys.exit(1)
            result = parse_batch_input(sys.argv[2])
            print(json.dumps(result, indent=2, ensure_ascii=False))

        else:
            print(f"未知操作: {action}")
            sys.exit(1)

    except Exception as e:
        print(f"错误: {e}", file=sys.stderr)
        sys.exit(1)
