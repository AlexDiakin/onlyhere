"""Build tiny structurally valid JPEG and PNG files for tests."""

import struct
import zlib


def segment(marker, payload):
    return bytes([0xFF, marker]) + struct.pack(">H", len(payload) + 2) + payload


def jpeg(scan=b"\x01\x02\x03", exif=None, comment=None, icc=None, trailer=b""):
    data = b"\xff\xd8"
    if exif is not None:
        data += segment(0xE1, b"Exif\x00\x00" + exif)
    if icc is not None:
        data += segment(0xE2, icc)
    if comment is not None:
        data += segment(0xFE, comment)
    data += segment(0xDB, b"\x00" + b"\x10" * 64)
    data += segment(0xC0, b"\x08\x00\x01\x00\x01\x01\x01\x11\x00")
    data += segment(0xDA, b"\x01\x01\x00\x00\x3f\x00")
    return data + scan + b"\xff\xd9" + trailer


def chunk(kind, payload):
    body = kind + payload
    return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body))


def png(pixels=b"\x00\xff", text=None, trailer=b""):
    data = b"\x89PNG\r\n\x1a\n"
    data += chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0))
    if text is not None:
        data += chunk(b"tEXt", b"Comment\x00" + text)
    data += chunk(b"IDAT", zlib.compress(pixels))
    return data + chunk(b"IEND", b"") + trailer
