#!/usr/bin/env python
"""Baca/tulis PNG grayscale dan skrip batch denoising Set12."""

import argparse
import csv
import io
from pathlib import Path

from PIL import Image

from citra import (
    adaptive_median_filter,
    add_salt_pepper,
    evaluate_metrics,
    gaussian_filter,
    median_filter,
)


def read_png_gray(path):
    with Image.open(path) as img:
        gray = img.convert("L")
        w, h = gray.size
        pixels = gray.tobytes()
    return [list(pixels[y * w:(y + 1) * w]) for y in range(h)]


def png_gray_bytes(image):
    h, w = len(image), len(image[0])
    img = Image.new("L", (w, h))
    img.putdata([max(0, min(255, int(v))) for row in image for v in row])
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def write_png_gray(path, image):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(png_gray_bytes(image))


def metric_row(clean, image, name, level, seed, path):
    """Hitung MSE, PSNR, dan SSIM sekali saja, lalu jadikan satu baris CSV."""
    m = evaluate_metrics(clean, image)
    psnr_value = "inf" if m["psnr"] is None else f"{m['psnr']:.6f}"
    return {
        "image": path.name, "noise_percent": level, "method": name,
        "mse": f"{m['mse']:.6f}", "psnr_db": psnr_value,
        "ssim_block8": f"{m['ssim']:.6f}", "seed": seed,
    }


def main():
    parser = argparse.ArgumentParser(description="Bandingkan filter denoising pada dataset PNG.")
    parser.add_argument("--input", required=True, help="Folder dataset PNG, misalnya testsets/Set12")
    parser.add_argument("--output", default="hasil_denoising", help="Folder untuk hasil dan CSV")
    parser.add_argument("--levels", default="5,10,20,30", help="Persentase salt-and-pepper, dipisahkan koma")
    parser.add_argument("--seed", type=int, default=42, help="Seed agar posisi noise bisa diulang")
    args = parser.parse_args()

    source, output = Path(args.input), Path(args.output)
    files = sorted(source.rglob("*.png"))
    if not files:
        raise SystemExit(f"Tidak ada PNG di {source}")
    levels = [float(s) for s in args.levels.split(",")]
    rows = []
    for file_index, path in enumerate(files):
        clean = read_png_gray(path)
        for level in levels:
            seed = args.seed + file_index * 1000 + int(level * 10)
            noisy = add_salt_pepper(clean, level, seed)
            stem = f"{path.stem}_noise{level:g}"
            write_png_gray(output / "noisy" / f"{stem}.png", noisy)
            rows.append(metric_row(clean, noisy, "NoFilter", level, seed, path))
            methods = {
                "Median_3x3": median_filter(noisy, 3),
                "AdaptiveMedian_3to7": adaptive_median_filter(noisy, 7),
                "Gaussian_3x3": gaussian_filter(noisy),
            }
            for name, restored in methods.items():
                write_png_gray(output / name / f"{stem}_{name}.png", restored)
                rows.append(metric_row(clean, restored, name, level, seed, path))
        print(f"Selesai: {path.name} ({len(clean[0])}x{len(clean)})")
    output.mkdir(parents=True, exist_ok=True)
    with (output / "hasil_metrik.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nHasil tersimpan di: {output.resolve()}")


if __name__ == "__main__":
    main()
