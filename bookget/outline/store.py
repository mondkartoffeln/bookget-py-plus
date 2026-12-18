"""Persistence for the canonical outline and its offline rebuild path."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

from .iiif import outline_from_manifest
from .model import OutlineDocument

logger = logging.getLogger(__name__)


def is_iiif_manifest_like(data) -> bool:
    """Cheap shape check used before trying the generic IIIF outline parser."""
    if not isinstance(data, dict):
        return False
    context = str(data.get("@context", "")).lower()
    return bool(data.get("sequences") or data.get("structures") or "iiif" in context)


def save_structure(book_dir, document: OutlineDocument) -> Path:
    path = Path(book_dir) / "structure.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(document.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
    return path


def load_structure(book_dir) -> Optional[OutlineDocument]:
    path = Path(book_dir) / "structure.json"
    if not path.is_file() or not path.stat().st_size:
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return OutlineDocument.from_dict(data)
    except (OSError, ValueError, TypeError, KeyError):
        logger.warning("structure.json 无法读取，将从原始清单解析: %s", path)
        return None


def load_or_build_document(book_dir) -> Optional[OutlineDocument]:
    """Load structure.json, or rebuild it from the saved raw IIIF manifest."""
    book_dir = Path(book_dir)
    document = load_structure(book_dir)
    if document is not None:
        return document
    for raw_path in sorted(book_dir.glob("raw.*.json")):
        try:
            manifest = json.loads(raw_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(manifest, dict) or not (
            manifest.get("sequences") or manifest.get("structures") or manifest.get("items")
        ):
            continue
        try:
            document = outline_from_manifest(manifest)
        except Exception as exc:
            logger.warning("无法从 %s 构建目录: %s", raw_path.name, exc)
            continue
        if document.canvas_count:
            save_structure(book_dir, document)
            return document
    return None
