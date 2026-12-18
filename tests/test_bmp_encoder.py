import numpy as np
import pytest
from PIL import Image

from tools.render import bmp_encoder as enc
from tools.render.dither import METHODS, dither
from tests.bmp_reader import read_bmp


def gradient(w=enc.WIDTH, h=enc.HEIGHT, seed=0):
    rng = np.random.default_rng(seed)
    base = np.tile(np.linspace(0, 255, w), (h, 1))
    return np.clip(base + rng.normal(0, 40, (h, w)), 0, 255).astype(np.uint8)


@pytest.mark.parametrize("bit_depth,pixel_bytes", [(2, 96_000), (1, 48_000)])
def test_headers(bit_depth, pixel_bytes):
    data = enc.encode_image(gradient(), bit_depth)
    info = read_bmp(data)
    palette_len = 4 * len(enc.PALETTES[bit_depth])
    assert info["width"] == 480 and info["height"] == 800
    assert info["bpp"] == bit_depth and info["planes"] == 1 and info["compression"] == 0
    assert info["header_size"] == 40
    assert info["image_size"] == pixel_bytes
    assert info["offset"] == 14 + 40 + palette_len
    assert info["file_size"] == len(data) == 14 + 40 + palette_len + pixel_bytes
    assert [p[0] for p in info["palette"]] == list(enc.PALETTES[bit_depth])
    enc.validate(data, bit_depth)


@pytest.mark.parametrize("bit_depth", [1, 2])
def test_pixels_round_trip(bit_depth):
    src = gradient(seed=bit_depth)
    indices = enc.quantize_to_indices(src, bit_depth)
    expected = np.array(enc.PALETTES[bit_depth], dtype=np.uint8)[indices]
    decoded = np.array(read_bmp(enc.encode_indices(indices, bit_depth))["pixels"], dtype=np.uint8)
    assert np.array_equal(decoded, expected)


def test_quantized_source_is_lossless():
    rng = np.random.default_rng(7)
    src = np.array([0, 85, 170, 255], dtype=np.uint8)[rng.integers(0, 4, (800, 480))]
    decoded = np.array(read_bmp(enc.encode_image(src, 2))["pixels"], dtype=np.uint8)
    assert np.array_equal(decoded, src)


def test_orientation_top_row_is_last_in_file():
    src = np.full((800, 480), 255, dtype=np.uint8)
    src[0, :] = 0  # top row black
    data = enc.encode_image(src, 2)
    # bottom-up: the top row is stored last; black = index 0 -> all zero bytes
    assert data[-120:] == bytes(120)
    assert data[-240:-120] == b"\xff" * 120


@pytest.mark.parametrize("bit_depth,width", [(2, 7), (1, 13), (2, 1), (1, 33)])
def test_odd_widths_are_padded(bit_depth, width):
    src = gradient(w=width, h=5)
    indices = enc.quantize_to_indices(src, bit_depth)
    data = enc.encode_indices(indices, bit_depth)
    info = read_bmp(data)
    assert info["image_size"] % 4 == 0
    assert info["image_size"] == enc.row_stride(width, bit_depth) * 5
    expected = np.array(enc.PALETTES[bit_depth], dtype=np.uint8)[indices]
    assert np.array_equal(np.array(info["pixels"], dtype=np.uint8), expected)


def test_pillow_agrees():
    """Pillow can read 1-bit BMPs; use it as a second independent check."""
    src = gradient(seed=3)
    data = enc.encode_image(src, 1)
    import io
    img = Image.open(io.BytesIO(data)).convert("L")
    expected = np.array(enc.PALETTES[1], dtype=np.uint8)[enc.quantize_to_indices(src, 1)]
    assert np.array_equal(np.asarray(img), expected)


def test_validate_rejects_bad_files():
    data = bytearray(enc.encode_image(gradient(), 2))
    with pytest.raises(ValueError):
        enc.validate(bytes(data[:-1]), 2)
    with pytest.raises(ValueError):
        enc.validate(bytes(data), 1)
    data[54] = 1  # corrupt palette[0]
    with pytest.raises(ValueError, match="palette"):
        enc.validate(bytes(data), 2)
    with pytest.raises(ValueError):
        enc.validate(enc.encode_image(gradient(w=100, h=100), 2), 2)


def test_save_requires_screen_size(tmp_path):
    with pytest.raises(ValueError):
        enc.save(gradient(w=100, h=100), tmp_path / "x.bmp")
    enc.save(Image.fromarray(gradient()), tmp_path / "ok.bmp")
    enc.validate((tmp_path / "ok.bmp").read_bytes(), 2)


def test_rejects_bad_indices():
    with pytest.raises(ValueError):
        enc.encode_indices(np.full((2, 2), 4, dtype=np.uint8), 2)
    with pytest.raises(ValueError):
        enc.encode_indices(np.full((2, 2), 2, dtype=np.uint8), 1)


@pytest.mark.parametrize("method", METHODS)
def test_dither_methods(method):
    src = gradient(w=64, h=48)
    indices, depth = dither(src, method)
    assert indices.shape == src.shape
    assert int(indices.max()) < len(enc.PALETTES[depth])
    # mean brightness is preserved roughly by error diffusion
    levels = np.array(enc.PALETTES[depth], dtype=float)
    if method != "none":
        assert abs(levels[indices].mean() - src.mean()) < 12
