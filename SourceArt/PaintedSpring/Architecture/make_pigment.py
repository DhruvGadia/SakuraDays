"""Bake a seamless pigment mask from three scales of brushwork, using stdlib only."""
import math
from pathlib import Path
import random
import struct
import zlib


SIZE = 512


def paint(paper, count, lengths, widths, flow, opacity, rng):
    for _ in range(count):
        x, y = rng.randrange(SIZE), rng.randrange(SIZE)
        length = rng.uniform(*lengths)
        width = rng.uniform(*widths)
        tilt = rng.uniform(*flow)
        co, si = math.cos(tilt), math.sin(tilt)
        rx = math.ceil(abs(length * co) + abs(width * si))
        ry = math.ceil(abs(length * si) + abs(width * co))
        ink = rng.uniform(0., 1.)
        for dy in range(-ry, ry + 1):
            for dx in range(-rx, rx + 1):
                along = (dx * co + dy * si) / length
                across = (dy * co - dx * si) / width
                edge = 1. - along * along - across * across
                if edge <= 0:
                    continue
                alpha = opacity * min(1., edge * 2.6)
                i = ((y + dy) % SIZE) * SIZE + (x + dx) % SIZE
                paper[i] += alpha * (ink - paper[i])


def main():
    rng = random.Random(414)
    layers = [[.5] * (SIZE * SIZE) for _ in range(3)]
    paint(layers[0], 250, (20, 79), (11, 50), (-1.6, 1.6), .67, rng)
    paint(layers[1], 1300, (5, 32), (1.1, 5.5), (-.47, .13), .74, rng)
    paint(layers[2], 5800, (1.4, 8), (.5, 2.0), (-.5, .5), .8, rng)
    pixels = bytes(round(v * 255) for triplet in zip(*layers) for v in triplet)
    rows = b''.join(b'\0' + pixels[y*SIZE*3:(y+1)*SIZE*3] for y in range(SIZE))

    def chunk(name, data):
        return struct.pack('>I', len(data)) + name + data + struct.pack('>I', zlib.crc32(name + data))

    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B', SIZE, SIZE, 8, 2, 0, 0, 0))
    Path(__file__).with_name('T_BrushWash.png').write_bytes(png + chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b''))


if __name__ == '__main__':
    main()
