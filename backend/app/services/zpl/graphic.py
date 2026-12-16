"""`^GFA` graphic field encoding (Z64) for raster text blocks.

Z64 = zlib-compressed bitmap, base64-encoded, followed by a CRC-16/XMODEM of
the base64 text (Zebra's ``CYC_CRC16_CCITT``). Bit 1 is a black (burned) dot;
each row is padded to a whole byte with white bits.
"""

from __future__ import annotations

import base64
import binascii
import zlib

from PIL import Image


def _ink_bytes(img: Image.Image) -> bytes:
    """Rows packed MSB-first with 1 = black ink, padding bits white (0)."""
    grey = img.convert("L")
    ink = grey.point(lambda p: 255 if p < 128 else 0)
    return ink.convert("1", dither=Image.Dither.NONE).tobytes()


def encode_gfa(img: Image.Image) -> str:
    width, height = img.size
    per_row = (width + 7) // 8
    data = _ink_bytes(img)
    total = per_row * height
    payload = base64.b64encode(zlib.compress(data, 9)).decode("ascii")
    crc = binascii.crc_hqx(payload.encode("ascii"), 0)
    return f"^GFA,{total},{total},{per_row},:Z64:{payload}:{crc:04X}"


def decode_gfa(cmd: str) -> Image.Image:
    """Inverse of `encode_gfa` (used by tests and diagnostics). Returns a mode
    "1" image with black ink as 0, like the encoder's input."""
    if not cmd.startswith("^GFA,"):
        raise ValueError("not a ^GFA command")
    total_s, _, per_row_s, rest = cmd[5:].split(",", 3)
    if not rest.startswith(":Z64:"):
        raise ValueError("only Z64 data is supported")
    payload, crc_s = rest[5:].rsplit(":", 1)
    if binascii.crc_hqx(payload.encode("ascii"), 0) != int(crc_s, 16):
        raise ValueError("Z64 CRC mismatch")
    data = zlib.decompress(base64.b64decode(payload))
    total, per_row = int(total_s), int(per_row_s)
    if len(data) != total:
        raise ValueError("byte count mismatch")
    height = total // per_row
    ink = Image.frombytes("1", (per_row * 8, height), data)
    grey = ink.convert("L").point(lambda p: 0 if p else 255)
    return grey.convert("1", dither=Image.Dither.NONE)
