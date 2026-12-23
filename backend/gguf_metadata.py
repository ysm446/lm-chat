"""GGUF ヘッダーのメタデータ読み取り。"""
from __future__ import annotations

import logging
import struct
from pathlib import Path

logger = logging.getLogger(__name__)

_GGUF_UINT8 = 0
_GGUF_INT8 = 1
_GGUF_UINT16 = 2
_GGUF_INT16 = 3
_GGUF_UINT32 = 4
_GGUF_INT32 = 5
_GGUF_FLOAT32 = 6
_GGUF_BOOL = 7
_GGUF_STRING = 8
_GGUF_ARRAY = 9
_GGUF_UINT64 = 10
_GGUF_INT64 = 11
_GGUF_FLOAT64 = 12


def _read_gguf_string(handle) -> str:
    length = struct.unpack("<Q", handle.read(8))[0]
    return handle.read(length).decode("utf-8", errors="replace") if length else ""


def _read_gguf_value(handle, value_type: int) -> object:
    if value_type == _GGUF_UINT8:
        return struct.unpack("<B", handle.read(1))[0]
    if value_type == _GGUF_INT8:
        return struct.unpack("<b", handle.read(1))[0]
    if value_type == _GGUF_UINT16:
        return struct.unpack("<H", handle.read(2))[0]
    if value_type == _GGUF_INT16:
        return struct.unpack("<h", handle.read(2))[0]
    if value_type == _GGUF_UINT32:
        return struct.unpack("<I", handle.read(4))[0]
    if value_type == _GGUF_INT32:
        return struct.unpack("<i", handle.read(4))[0]
    if value_type == _GGUF_FLOAT32:
        return struct.unpack("<f", handle.read(4))[0]
    if value_type == _GGUF_BOOL:
        return struct.unpack("<?", handle.read(1))[0]
    if value_type == _GGUF_STRING:
        return _read_gguf_string(handle)
    if value_type == _GGUF_UINT64:
        return struct.unpack("<Q", handle.read(8))[0]
    if value_type == _GGUF_INT64:
        return struct.unpack("<q", handle.read(8))[0]
    if value_type == _GGUF_FLOAT64:
        return struct.unpack("<d", handle.read(8))[0]
    if value_type == _GGUF_ARRAY:
        array_type = struct.unpack("<I", handle.read(4))[0]
        length = struct.unpack("<Q", handle.read(8))[0]
        return [_read_gguf_value(handle, array_type) for _ in range(length)]
    raise ValueError(f"Unsupported GGUF metadata value type: {value_type}")


def read_gguf_metadata(path: Path) -> dict[str, object]:
    try:
        with path.open("rb") as handle:
            if handle.read(4) != b"GGUF":
                return {}
            version = struct.unpack("<I", handle.read(4))[0]
            if version not in {2, 3}:
                logger.debug("Unsupported GGUF version %s for %s", version, path)
                return {}
            _tensor_count = struct.unpack("<Q", handle.read(8))[0]
            metadata_count = struct.unpack("<Q", handle.read(8))[0]
            metadata: dict[str, object] = {}
            for _ in range(metadata_count):
                key = _read_gguf_string(handle)
                value_type = struct.unpack("<I", handle.read(4))[0]
                metadata[key] = _read_gguf_value(handle, value_type)
            return metadata
    except Exception as exc:
        logger.debug("Failed to read GGUF metadata for %s: %s", path, exc)
        return {}
