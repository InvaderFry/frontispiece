"""Native 1-bit and 2-bit BMP writer for the Xteink X4 (480x800).

Pillow saves palette images as 8-bit BMPs, so this module writes the file
directly: BITMAPFILEHEADER + BITMAPINFOHEADER + palette + bottom-up rows,
each row padded to a 4-byte boundary, pixels packed most-significant-bit first.

Palettes:
  2-bit: indices 0..3 -> grays 0, 85, 170, 255
  1-bit: indices 0..1 -> grays 0, 255
"""
from __future__ import annotations

import struct

import numpy as np
from PIL import Image

WIDTH = 480
HEIGHT = 800

PALETTES = {
    2: (0, 85, 170, 255),
    1: (0, 255),
}

FILE_HEADER_SIZE = 14
INFO_HEADER_SIZE = 40


def row_stride(width: int, bit_depth: int) -> int:
    """Bytes per row, padded to a multiple of 4."""
    return ((width * bit_depth + 31) // 32) * 4


def quantize_to_indices(img: Image.Image | np.ndarray, bit_depth: int) -> np.ndarray:
    """Map grayscale pixels to the nearest palette index (no dithering).

    Accepts a Pillow image (converted to "L") or a 2-D uint8 gray array.
    Dithering is done upstream; this only snaps already-quantized values.
    """
    if bit_depth not in PALETTES:
        raise ValueError(f"bit_depth must be 1 or 2, got {bit_depth}")
    gray = np.asarray(img.convert("L") if isinstance(img, Image.Image) else img)
    if gray.ndim != 2:
        raise ValueError("expected a 2-D grayscale image")
    levels = np.array(PALETTES[bit_depth], dtype=np.int16)
    diff = np.abs(gray.astype(np.int16)[..., None] - levels)
    return diff.argmin(axis=-1).astype(np.uint8)


def encode_indices(indices: np.ndarray, bit_depth: int) -> bytes:
    """Encode a 2-D array of palette indices as a BMP file."""
    if bit_depth not in PALETTES:
        raise ValueError(f"bit_depth must be 1 or 2, got {bit_depth}")
    indices = np.asarray(indices, dtype=np.uint8)
    if indices.ndim != 2:
        raise ValueError("expected a 2-D array of palette indices")
    height, width = indices.shape
    max_index = len(PALETTES[bit_depth]) - 1
    if indices.size and int(indices.max()) > max_index:
        raise ValueError(f"palette index above {max_index} for {bit_depth}-bit")

    per_byte = 8 // bit_depth
    stride = row_stride(width, bit_depth)

    # Pad width to a whole number of bytes, then pack MSB-first.
    padded_w = -(-width // per_byte) * per_byte
    padded = np.zeros((height, padded_w), dtype=np.uint8)
    padded[:, :width] = indices
    groups = padded.reshape(height, -1, per_byte)
    shifts = np.arange(per_byte - 1, -1, -1, dtype=np.uint8) * bit_depth
    packed = np.bitwise_or.reduce(groups << shifts, axis=-1).astype(np.uint8)

    rows = np.zeros((height, stride), dtype=np.uint8)
    rows[:, : packed.shape[1]] = packed
    pixel_data = rows[::-1].tobytes()  # bottom-up

    palette = PALETTES[bit_depth]
    palette_bytes = b"".join(struct.pack("<BBBB", g, g, g, 0) for g in palette)
    offset = FILE_HEADER_SIZE + INFO_HEADER_SIZE + len(palette_bytes)
    file_size = offset + len(pixel_data)

    file_header = struct.pack("<2sIHHI", b"BM", file_size, 0, 0, offset)
    info_header = struct.pack(
        "<IiiHHIIiiII",
        INFO_HEADER_SIZE,
        width,
        height,  # positive = bottom-up
        1,  # planes
        bit_depth,
        0,  # BI_RGB, uncompressed
        len(pixel_data),
        2835,  # ~72 DPI
        2835,
        len(palette),
        len(palette),
    )
    return file_header + info_header + palette_bytes + pixel_data


def encode_image(img: Image.Image | np.ndarray, bit_depth: int = 2) -> bytes:
    """Encode a grayscale image (480x800 expected for cards) as a BMP."""
    return encode_indices(quantize_to_indices(img, bit_depth), bit_depth)


def save(img: Image.Image | np.ndarray, path: str, bit_depth: int = 2,
         require_screen_size: bool = True) -> None:
    indices = quantize_to_indices(img, bit_depth)
    if require_screen_size and indices.shape != (HEIGHT, WIDTH):
        raise ValueError(f"card must be {WIDTH}x{HEIGHT}, got "
                         f"{indices.shape[1]}x{indices.shape[0]}")
    with open(path, "wb") as fh:
        fh.write(encode_indices(indices, bit_depth))


def validate(data: bytes, bit_depth: int = 2) -> None:
    """Raise ValueError unless data is a 480x800 card in the expected format."""
    if len(data) < FILE_HEADER_SIZE + INFO_HEADER_SIZE or data[:2] != b"BM":
        raise ValueError("not a BMP file")
    _, file_size, _, _, offset = struct.unpack_from("<2sIHHI", data, 0)
    (hsize, w, h, planes, bpp, comp, img_size, _, _, ncolors, _) = struct.unpack_from(
        "<IiiHHIIiiII", data, FILE_HEADER_SIZE)
    expected_pixels = row_stride(WIDTH, bit_depth) * HEIGHT
    palette = PALETTES[bit_depth]
    checks = {
        "file size": file_size == len(data),
        "info header size": hsize == INFO_HEADER_SIZE,
        "dimensions": (w, h) == (WIDTH, HEIGHT),
        "planes": planes == 1,
        "bit depth": bpp == bit_depth,
        "compression": comp == 0,
        "image size": img_size == expected_pixels,
        "palette length": ncolors == len(palette),
        "pixel offset": offset == FILE_HEADER_SIZE + INFO_HEADER_SIZE + 4 * len(palette),
        "data length": len(data) == offset + expected_pixels,
    }
    for i, g in enumerate(palette):
        entry = data[FILE_HEADER_SIZE + INFO_HEADER_SIZE + 4 * i:][:4]
        checks[f"palette[{i}]"] = entry == bytes((g, g, g, 0))
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise ValueError("invalid card BMP: " + ", ".join(failed))
