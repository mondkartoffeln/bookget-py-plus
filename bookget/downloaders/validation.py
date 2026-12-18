"""Cheap but real image-completeness checks used before accepting a page."""

from __future__ import annotations

import io
import struct
from pathlib import Path
from typing import Tuple


def jpeg_complete(data: bytes) -> Tuple[bool, str]:
    """Check SOI, frame header, scan start and EOI (not just file size)."""
    if len(data) < 16:
        return False, "JPEG 过短"
    if data[:2] != b"\xff\xd8":
        return False, "缺少 JPEG SOI 标记"
    if not data.rstrip(b"\x00 \t\r\n").endswith(b"\xff\xd9"):
        return False, "缺少 JPEG EOI 结束标记（文件可能被截断）"
    index = 2
    width = height = 0
    has_scan = False
    while index + 1 < len(data):
        # Skip fill bytes before a marker.
        while index < len(data) and data[index] == 0xFF:
            index += 1
        if index >= len(data):
            break
        marker = data[index]
        index += 1
        if marker == 0xD9:
            break
        if marker == 0x01 or 0xD0 <= marker <= 0xD7:
            continue
        if index + 2 > len(data):
            return False, "JPEG 段头被截断"
        length = struct.unpack(">H", data[index:index + 2])[0]
        if length < 2 or index + length > len(data):
            return False, "JPEG 段长度超出文件范围"
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            if length < 7:
                return False, "JPEG 帧头不完整"
            height, width = struct.unpack(">HH", data[index + 3:index + 7])
        if marker == 0xDA:
            has_scan = True
            break
        index += length
    if width <= 0 or height <= 0:
        return False, "缺少有效的 JPEG 尺寸信息"
    if not has_scan:
        return False, "缺少 JPEG 扫描数据"
    # Pillow, when installed, performs a full codec check.  The format is
    # still accepted without Pillow because the structural EOI/frame checks
    # above already reject the common "interrupted download" failures.
    try:
        from PIL import Image
    except ImportError:
        return True, ""
    try:
        with Image.open(io.BytesIO(data)) as image:
            image.load()
        return True, ""
    except Exception as exc:
        return False, f"JPEG 无法完整解码: {exc}"


def jpeg_file_valid(path) -> bool:
    try:
        return jpeg_complete(Path(path).read_bytes())[0]
    except OSError:
        return False
