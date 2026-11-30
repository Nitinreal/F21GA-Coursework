"""
make_textures.py  -  F21GA Part 2 (Engine Animation)
-----------------------------------------------------
Generates the tileable PBR helper textures used by the engine materials in
Blender AND in Unreal Engine (same files, so the pipeline is consistent).

All textures are procedurally generated with NumPy (FFT-filtered noise), so they
tile seamlessly and there are no third-party image licences to worry about.

Normal maps are written in OpenGL convention (+Y / green up), which is what
Blender expects. Unreal Engine uses DirectX convention, so the Unreal import
script flips the green channel on import (a real pipeline fix worth explaining).

Run:  python make_textures.py  <output_folder>
"""
import os
import sys
import numpy as np
from PIL import Image

SIZE = 1024
RNG = np.random.default_rng(21)


def spectral_noise(size, beta=2.0, aniso=(1.0, 1.0), lo=1.0, hi=None):
    """Periodic (tileable) 1/f^beta noise via FFT filtering. Returns 0..1 float."""
    white = RNG.standard_normal((size, size))
    fx = np.fft.fftfreq(size)[None, :] * size / aniso[0]
    fy = np.fft.fftfreq(size)[:, None] * size / aniso[1]
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1.0
    amp = 1.0 / np.power(f, beta / 2.0)
    amp[f < lo] = 0.0
    if hi is not None:
        amp[f > hi] = 0.0
    out = np.real(np.fft.ifft2(np.fft.fft2(white) * amp))
    out -= out.min()
    out /= max(out.max(), 1e-9)
    return out


def height_to_normal(h, strength):
    """Tileable normal map (OpenGL convention) from a height field."""
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    nx = -dx * strength
    ny = dy * strength          # image rows go down; +Y (green) up = OpenGL
    nz = np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    n = np.stack([nx / ln, ny / ln, nz / ln], axis=-1)
    return ((n * 0.5 + 0.5) * 255.0 + 0.5).clip(0, 255).astype(np.uint8)


def save_gray(arr, path):
    Image.fromarray((arr.clip(0, 1) * 255.0 + 0.5).astype(np.uint8), "L").save(path, optimize=True)


def save_rgb(arr, path):
    Image.fromarray(arr, "RGB").save(path, optimize=True)


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)

    # 1) Generic roughness / grime variation (soft blotches + fine grain)
    blotch = spectral_noise(SIZE, beta=3.2, lo=1.0)
    grain = spectral_noise(SIZE, beta=1.0, lo=40.0)
    rough = 0.5 + 0.32 * (blotch - 0.5) + 0.12 * (grain - 0.5)
    save_gray(rough, os.path.join(out_dir, "T_Noise_Rough.png"))

    # 2) Sand-cast iron surface (block, oil pan): grainy height with a few pits
    sand = spectral_noise(SIZE, beta=1.4, lo=30.0)
    pits = spectral_noise(SIZE, beta=2.5, lo=8.0)
    h = sand * 0.8 + np.where(pits > 0.82, (pits - 0.82) * -3.0, 0.0)
    save_rgb(height_to_normal(h, strength=6.0), os.path.join(out_dir, "T_CastIron_N.png"))

    # 3) Brushed / machined metal (head, cam cover, pistons): streaks along U
    streak = spectral_noise(SIZE, beta=1.6, aniso=(40.0, 1.0), lo=2.0)
    save_rgb(height_to_normal(streak, strength=3.0), os.path.join(out_dir, "T_Brushed_N.png"))
    save_gray(0.5 + 0.35 * (streak - 0.5), os.path.join(out_dir, "T_Brushed_Rough.png"))

    # 4) Rubber / fabric weave for the timing belt
    y, x = np.mgrid[0:SIZE, 0:SIZE] / SIZE
    weave = 0.5 + 0.25 * np.sin(2 * np.pi * 64 * x) * np.sin(2 * np.pi * 64 * y)
    weave += 0.15 * (spectral_noise(SIZE, beta=1.0, lo=50.0) - 0.5)
    save_rgb(height_to_normal(weave, strength=2.0), os.path.join(out_dir, "T_Fabric_N.png"))

    # 5) Studio floor: large soft smudges so reflections break up realistically
    floor = 0.5 + 0.45 * (spectral_noise(SIZE, beta=3.6, lo=1.0) - 0.5)
    save_gray(floor, os.path.join(out_dir, "T_Floor_Rough.png"))

    print("Textures written to", out_dir)
    for f in sorted(os.listdir(out_dir)):
        print("  ", f, os.path.getsize(os.path.join(out_dir, f)) // 1024, "KB")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "02_Export", "Textures"))
