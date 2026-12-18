"""Independent BMP reader for tests: parses headers and unpacks pixels bit by
bit, sharing no code with tools.render.bmp_encoder."""
import struct


def read_bmp(data: bytes) -> dict:
    assert data[:2] == b"BM"
    file_size, offset = struct.unpack("<I", data[2:6])[0], struct.unpack("<I", data[10:14])[0]
    hsize, width, height, planes, bpp, comp, img_size = struct.unpack("<IiiHHII", data[14:38])
    ncolors = struct.unpack("<I", data[46:50])[0] or (1 << bpp)
    palette = [tuple(data[54 + 4 * i: 54 + 4 * i + 3]) for i in range(ncolors)]
    stride = (width * bpp + 31) // 32 * 4
    bottom_up = height > 0
    h = abs(height)
    pixels = []
    for y in range(h):
        src_row = (h - 1 - y) if bottom_up else y
        start = offset + src_row * stride
        row = []
        for x in range(width):
            bit = x * bpp
            byte = data[start + bit // 8]
            shift = 8 - bpp - (bit % 8)
            idx = (byte >> shift) & ((1 << bpp) - 1)
            row.append(palette[idx][0])  # gray: B == G == R
        pixels.append(row)
    return dict(file_size=file_size, offset=offset, header_size=hsize, width=width,
                height=height, planes=planes, bpp=bpp, compression=comp,
                image_size=img_size, palette=palette, pixels=pixels)
