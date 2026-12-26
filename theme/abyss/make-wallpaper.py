#!/usr/bin/env python3
"""Turn the generated picture into the 4K wallpaper of SkillFish Abyss.

usage: make-wallpaper.py PICTURE OUT.jpg

The picture is a slow gradient in the darkest tones: enlarged at 8 bits it
shows bands. So the work is done in floating point, and a grain of less than
one level is added just before going back to 8 bits. The seed is fixed: the
same picture always gives the same file.
"""
import sys

import numpy as np
from PIL import Image

WIDTH, HEIGHT = 3840, 2160


def enlarge(channel):
    image = Image.fromarray(channel, mode="F")
    w, h = image.size
    cut = (h - w * HEIGHT / WIDTH) / 2          # the model works in steps of 64 px
    return np.asarray(image.resize((WIDTH, HEIGHT), Image.LANCZOS, box=(0, cut, w, h - cut)))


def blur(picture, sigma):
    reach = int(3 * sigma)
    kernel = np.exp(-np.arange(-reach, reach + 1) ** 2 / (2 * sigma ** 2))
    kernel /= kernel.sum()
    for axis in (0, 1):
        edges = [(0, 0)] * 3
        edges[axis] = (reach, reach)
        padded = np.pad(picture, edges, mode="edge")
        picture = np.apply_along_axis(np.convolve, axis, padded, kernel, mode="valid")
    return picture.astype(np.float32)


def main(source, out):
    picture = np.asarray(Image.open(source).convert("RGB"), dtype=np.float32)
    # the noise of the 8 bit source would be enlarged into blotches: smooth the
    # water, and keep what really stands out of it (particles, ripples)
    soft = blur(picture, 5)
    detail = np.abs(blur(picture, 1) - soft).max(axis=2, keepdims=True)
    keep = np.clip((detail - 3) / 5, 0, 1)
    picture = soft + (picture - soft) * keep
    big = np.stack([enlarge(picture[..., c].copy()) for c in range(3)], axis=2)
    grain = np.random.default_rng(250).normal(0, 0.8, (HEIGHT, WIDTH, 1))
    big = np.clip(np.rint(big + grain), 0, 255).astype(np.uint8)
    Image.fromarray(big).save(out, quality=92, subsampling=0, optimize=True)


if __name__ == "__main__":
    main(*sys.argv[1:3])
