"""^GFA Z64 encoder for raster text blocks."""

from __future__ import annotations

import pytest
from PIL import Image

from app.services.zpl.graphic import decode_gfa, encode_gfa


def _checker(w: int, h: int) -> Image.Image:
    img = Image.new("1", (w, h), 255)  # white
    for y in range(h):
        for x in range(w):
            if (x + y) % 3 == 0:
                img.putpixel((x, y), 0)  # black ink
    return img


def test_round_trip_is_pixel_exact() -> None:
    img = _checker(37, 11)  # width not a multiple of 8
    cmd = encode_gfa(img)
    back = decode_gfa(cmd)
    # ^GFA carries bytes per row, not pixel width: rows come back padded.
    assert back.size == (40, 11)
    assert back.crop((0, 0, 37, 11)).convert("L").tobytes() == img.convert("L").tobytes()
    assert set(back.crop((37, 0, 40, 11)).convert("L").tobytes()) == {255}


def test_header_totals() -> None:
    cmd = encode_gfa(_checker(37, 11))
    assert cmd.startswith("^GFA,")
    total, total2, per_row = cmd[5:].split(",", 3)[:3]
    assert per_row == "5"
    assert total == total2 == str(5 * 11)
    assert ",:Z64:" in cmd


def test_black_pixel_sets_bit() -> None:
    img = Image.new("1", (8, 1), 255)
    img.putpixel((0, 0), 0)
    cmd = encode_gfa(img)
    back = decode_gfa(cmd)
    assert back.getpixel((0, 0)) == 0 and back.getpixel((1, 0)) == 255


def test_bad_crc_raises() -> None:
    cmd = encode_gfa(_checker(8, 2))
    broken = cmd[:-4] + ("0000" if not cmd.endswith("0000") else "1111")
    with pytest.raises(ValueError):
        decode_gfa(broken)
