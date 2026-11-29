"""Fingerprint a picture by its image data, ignoring descriptive metadata.

Two files share a fingerprint when only metadata such as EXIF, comments or
colour profiles differ. Nothing is decoded: a resized or re-compressed
picture gets a different fingerprint. Everything after the start of the image
data is included, so extras appended to a picture (motion photo videos, for
example) are never overlooked.
"""

import hashlib
from typing import BinaryIO, Optional

CHUNK_SIZE = 1024 * 1024
JPEG_EXTENSIONS = (".jpg", ".jpeg")
PNG_EXTENSIONS = (".png",)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_METADATA_CHUNKS = {b"tEXt", b"zTXt", b"iTXt", b"tIME", b"eXIf"}
# APP0-APP15 and comments; APP14 (Adobe) changes how colours are decoded
JPEG_METADATA_MARKERS = (set(range(0xE0, 0xF0)) - {0xEE}) | {0xFE}


class _Truncated(Exception):
    pass


def is_picture(name: str) -> bool:
    return name.lower().endswith(JPEG_EXTENSIONS + PNG_EXTENSIONS)


def fingerprint(stream: BinaryIO, name: str) -> Optional[str]:
    """Return the fingerprint, or None if this is not a well-formed picture."""
    lowered = name.lower()
    try:
        if lowered.endswith(JPEG_EXTENSIONS):
            return _jpeg(stream)
        if lowered.endswith(PNG_EXTENSIONS):
            return _png(stream)
    except _Truncated:
        return None
    return None


def _exactly(stream: BinaryIO, size: int) -> bytes:
    data = b""
    while len(data) < size:
        more = stream.read(size - len(data))
        if not more:
            raise _Truncated
        data += more
    return data


def _jpeg_segments(stream: BinaryIO):
    """Yield (marker, raw bytes) up to and including the start of scan."""
    if _exactly(stream, 2) != b"\xff\xd8":
        raise _Truncated
    marker = None
    while marker != 0xDA:
        if _exactly(stream, 1) != b"\xff":
            raise _Truncated
        marker = _exactly(stream, 1)[0]
        while marker == 0xFF:  # fill bytes
            marker = _exactly(stream, 1)[0]
        header = _exactly(stream, 2)
        length = int.from_bytes(header, "big")
        if length < 2:
            raise _Truncated
        yield marker, bytes([marker]) + header + _exactly(stream, length - 2)


def jpeg_data_size(stream: BinaryIO, file_size: int) -> Optional[int]:
    """Size of the image data and what follows, reading only the header.

    JPEGs with the same fingerprint always have the same data size.
    """
    try:
        for _ in _jpeg_segments(stream):
            pass
    except _Truncated:
        return None
    return file_size - stream.tell()


def _jpeg(stream: BinaryIO) -> Optional[str]:
    hasher = hashlib.sha256()
    for marker, raw in _jpeg_segments(stream):
        if marker not in JPEG_METADATA_MARKERS:
            hasher.update(raw)
    ended = False
    previous = b""
    while chunk := stream.read(CHUNK_SIZE):
        hasher.update(chunk)
        ended = ended or b"\xff\xd9" in previous + chunk
        previous = chunk[-1:]
    return f"jpeg:{hasher.hexdigest()}" if ended else None


def _png(stream: BinaryIO) -> Optional[str]:
    if _exactly(stream, len(PNG_SIGNATURE)) != PNG_SIGNATURE:
        return None
    hasher = hashlib.sha256()
    while True:
        header = _exactly(stream, 8)
        kind = header[4:]
        remaining = int.from_bytes(header[:4], "big") + 4  # data and CRC
        keep = kind not in PNG_METADATA_CHUNKS
        if keep:
            hasher.update(header)
        while remaining:
            data = _exactly(stream, min(remaining, CHUNK_SIZE))
            remaining -= len(data)
            if keep:
                hasher.update(data)
        if kind == b"IEND":
            break
    while chunk := stream.read(CHUNK_SIZE):
        hasher.update(chunk)
    return f"png:{hasher.hexdigest()}"
