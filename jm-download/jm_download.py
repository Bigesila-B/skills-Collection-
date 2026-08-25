#!/usr/bin/env python3
"""JM漫画下载脚本 - 下载禁漫天堂漫画并导出为 PDF / ZIP / 合成长图"""

import argparse
import os
import re
import sys
import tempfile
import json
import subprocess
import time
import zipfile
from pathlib import Path

VALID_FORMATS = ("pdf", "zip", "image")
FORMAT_LABELS = {"pdf": "PDF", "zip": "ZIP压缩包", "image": "合成长图"}


def sanitize_filename(name: str) -> str:
    """去除文件名中的非法字符"""
    name = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", name).strip()
    return name or "jm_comic"


def natural_key(name: str):
    """对图片路径做自然排序，保证页码顺序正确"""
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", name)]


def start_delayed_cleanup(file_path: str, delay: int = 60):
    """启动后台进程，延迟指定秒数后清理文件"""
    creationflags = 0
    if os.name == "nt":
        creationflags = subprocess.CREATE_NO_WINDOW
    subprocess.Popen(
        [sys.executable, __file__, "--cleanup-mode", file_path, "--delay", str(delay)],
        creationflags=creationflags,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def cleanup_file(file_path: str):
    """清理输出文件及其空目录"""
    try:
        if os.path.isfile(file_path):
            os.remove(file_path)
        parent = os.path.dirname(file_path)
        if os.path.isdir(parent) and not os.listdir(parent):
            os.rmdir(parent)
    except Exception:
        pass


def cleanup_images(base_dir: str, comic_id: str):
    """删除下载的原始图片目录（保留输出文件）"""
    import shutil

    folder = Path(base_dir) / comic_id
    if folder.is_dir():
        shutil.rmtree(folder, ignore_errors=True)


def download_images(comic_id: str, download_dir: str, domain: str):
    """下载漫画全部图片，返回 (album, image_files, download_dir)"""
    import jmcomic

    os.makedirs(download_dir, exist_ok=True)
    domain_line = f"\n  domain: {domain}" if domain else ""

    option_yml = f"""dir_rule:
  rule: Bd_Aid
  base_dir: {download_dir}
client:
  impl: api{domain_line}
download:
  image:
    suffix: .jpg
"""

    option_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yml", delete=False, encoding="utf-8"
        ) as f:
            f.write(option_yml)
            option_path = f.name

        option = jmcomic.create_option_by_file(option_path)
        album = jmcomic.download_album(comic_id, option)

        search_root = Path(download_dir) / comic_id
        if not search_root.is_dir():
            search_root = Path(download_dir)

        image_files = sorted(
            search_root.rglob("*.jpg"),
            key=lambda p: natural_key(os.path.relpath(str(p), download_dir)),
        )
        if not image_files:
            raise FileNotFoundError(f"JM{comic_id} 未下载到任何图片")
        return album, image_files, download_dir
    finally:
        if option_path and os.path.exists(option_path):
            os.unlink(option_path)


def download_pdf(comic_id: str, download_dir: str, domain: str):
    """下载漫画并导出 PDF，返回 (pdf_path, title)"""
    import jmcomic

    os.makedirs(download_dir, exist_ok=True)
    domain_line = f"\n  domain: {domain}" if domain else ""

    option_yml = f"""dir_rule:
  rule: Bd_Aid
  base_dir: {download_dir}
client:
  impl: api{domain_line}
download:
  image:
    suffix: .jpg
"""

    option_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yml", delete=False, encoding="utf-8"
        ) as f:
            f.write(option_yml)
            option_path = f.name

        option = jmcomic.create_option_by_file(option_path)
        jmcomic.download_album(
            comic_id,
            option,
            extra=jmcomic.Feature.export_pdf(delete_original_file=True),
        )

        pdf_files = sorted(
            Path(download_dir).rglob(f"*{comic_id}*.pdf"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if not pdf_files:
            pdf_files = sorted(
                Path(download_dir).rglob("*.pdf"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )

        if pdf_files:
            pdf_path = str(pdf_files[0])
            title = pdf_files[0].stem
            return (pdf_path, title)

        raise FileNotFoundError(f"JM{comic_id} PDF 导出失败，未找到PDF文件")
    finally:
        if option_path and os.path.exists(option_path):
            os.unlink(option_path)


def export_zip(image_files, base_dir: str, title: str):
    """把图片打包为 ZIP，返回 zip_path"""
    title = sanitize_filename(title)
    zip_path = os.path.join(base_dir, f"{title}.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_STORED) as zf:
        for f in image_files:
            arc = os.path.relpath(str(f), base_dir)
            zf.write(str(f), arc)
    return zip_path


def export_long_image(image_files, base_dir: str, title: str):
    """把所有页面纵向拼接为一张长图，返回图片路径"""
    from PIL import Image

    sizes = []
    for f in image_files:
        with Image.open(str(f)) as im:
            sizes.append(im.size)

    if not sizes:
        raise FileNotFoundError("没有可用图片合成长图")

    width = max(s[0] for s in sizes)
    total_height = sum(s[1] for s in sizes)
    title = sanitize_filename(title)
    out = os.path.join(base_dir, f"{title}_长图.png")

    canvas = Image.new("RGB", (width, total_height), "white")
    y = 0
    for f, (_, h) in zip(image_files, sizes):
        with Image.open(str(f)) as im:
            im = im.convert("RGB")
            canvas.paste(im, (0, y))
        y += h
    canvas.save(out, "PNG")
    canvas.close()
    return out


def main():
    parser = argparse.ArgumentParser(
        description="下载JM漫画，导出为PDF/ZIP/合成长图"
    )
    parser.add_argument("comic_id", help="漫画ID（数字）", nargs="?")
    parser.add_argument(
        "--format",
        choices=VALID_FORMATS,
        default="pdf",
        help="导出格式：pdf(默认)/zip/image(合成长图)",
    )
    parser.add_argument("--download-dir", default=None, help="下载目录")
    parser.add_argument("--domain", default="", help="自定义禁漫域名")
    parser.add_argument(
        "--keep-files",
        action="store_true",
        default=False,
        help="保留下载文件（默认False，60秒后自动清理）",
    )
    parser.add_argument(
        "--cleanup-mode", default=None, help="清理模式：传入文件路径执行延迟清理"
    )
    parser.add_argument("--delay", type=int, default=60, help="清理延迟时间(秒)")
    args = parser.parse_args()

    if args.cleanup_mode:
        time.sleep(args.delay)
        cleanup_file(args.cleanup_mode)
        return

    if not args.comic_id:
        print(json.dumps({"success": False, "error": "请提供漫画ID"}))
        sys.exit(1)

    if not args.comic_id.isdigit():
        print(json.dumps({"success": False, "error": "漫画ID必须是数字"}))
        sys.exit(1)

    download_dir = args.download_dir or os.path.join(
        tempfile.gettempdir(), "jm_downloads"
    )

    try:
        fmt = args.format
        if fmt == "pdf":
            out_path, title = download_pdf(args.comic_id, download_dir, args.domain)
        else:
            album, image_files, base_dir = download_images(
                args.comic_id, download_dir, args.domain
            )
            title = sanitize_filename(
                getattr(album, "title", "") or args.comic_id
            )
            if fmt == "zip":
                out_path = export_zip(image_files, base_dir, title)
            else:  # image 合成长图
                out_path = export_long_image(image_files, base_dir, title)
            cleanup_images(base_dir, args.comic_id)

        print(json.dumps({
            "success": True,
            "format": fmt,
            "format_label": FORMAT_LABELS[fmt],
            "file_path": out_path,
            "title": title,
        }))

        if not args.keep_files:
            start_delayed_cleanup(out_path, delay=args.delay)
    except Exception as e:
        print(json.dumps({"success": False, "error": str(e)}))
        sys.exit(1)


if __name__ == "__main__":
    main()