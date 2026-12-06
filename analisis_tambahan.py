#!/usr/bin/env python
"""Analisis tambahan untuk laporan: sisa impulse (R), perubahan piksel bersih (A),
ukuran jendela akhir filter adaptif, dan pengaruh ukuran jendela maksimum.

Memakai fungsi yang sama dengan denoise.py / citra.py dan skema seed yang sama
(seed = 42 + 1000 * indeks_citra + int(10 * persen)), sehingga citra noisy identik
dengan yang dipakai pada hasil_metrik.csv.

Contoh:
    python analisis_tambahan.py --input data/Set12 --output hasil_analisis
    python analisis_tambahan.py --input data/Set12 --levels 30   # satu kerapatan saja

Untuk satu kerapatan, hasil mentah disimpan ke level_<p>.json. Jalankan
`--aggregate` untuk menggabungkan semua level_*.json menjadi tabel.
"""

import argparse
import json
import time
from pathlib import Path

from citra import (
    add_salt_pepper, adaptive_median_filter, evaluate_metrics, gaussian_filter,
    insertion_sort, median_filter, neighborhood, pad_image,
)
from denoise import read_png_gray


def window_size_and_value(src, center, y, x, max_size):
    """Ulangi aturan adaptive median untuk satu piksel, lalu kembalikan
    ukuran jendela akhir dan nilai keluarannya. Aturannya sama dengan
    adaptive_pixel di citra.py; kecocokannya diperiksa di adaptive_with_window."""
    chosen, size = center, 3
    for size in range(3, max_size + 1, 2):
        ordered = insertion_sort(neighborhood(src, y, x, size // 2, max_size // 2))
        zmin, zmax = ordered[0], ordered[-1]
        zmed = ordered[len(ordered) // 2]
        lolos_a = zmed - zmin > 0 and zmed - zmax < 0
        lolos_b = center - zmin > 0 and center - zmax < 0
        chosen = center if (lolos_a and lolos_b) else zmed
        if lolos_a:
            break
    return size, chosen


def adaptive_with_window(noisy, max_size):
    """Keluaran adaptive median dari citra.py plus ukuran jendela akhir tiap piksel.
    Nilai dari citra.py dipakai sebagai acuan dan dibandingkan dengan hitungan lokal."""
    out = adaptive_median_filter(noisy, max_size)
    src = pad_image(noisy, max_size // 2)
    sizes = []
    for y in range(len(noisy)):
        row = []
        for x in range(len(noisy[0])):
            size, value = window_size_and_value(src, noisy[y][x], y, x, max_size)
            if value != out[y][x]:
                raise RuntimeError(f"Hitungan ukuran jendela tidak cocok di ({x}, {y})")
            row.append(size)
        sizes.append(row)
    return out, sizes


def compare(clean, noisy, out):
    """Hitung cacah untuk R dan A serta metrik kualitas."""
    h, w = len(clean), len(clean[0])
    changed = still = clean_total = clean_changed = 0
    for y in range(h):
        for x in range(w):
            if noisy[y][x] != clean[y][x]:
                changed += 1
                if out[y][x] == noisy[y][x]:
                    still += 1
            else:
                clean_total += 1
                if out[y][x] != clean[y][x]:
                    clean_changed += 1
    m = evaluate_metrics(clean, out)
    return {"changed": changed, "still": still, "clean_total": clean_total,
            "clean_changed": clean_changed, "mse": m["mse"],
            "psnr": m["psnr"], "ssim": m["ssim"]}


def run_level(files, level, windows, seed0):
    records = []
    for i, path in enumerate(files):
        clean = read_png_gray(path)
        noisy = add_salt_pepper(clean, level, seed0 + i * 1000 + int(level * 10))
        h, w = len(clean), len(clean[0])
        rec = {"image": path.name, "pixels": h * w, "methods": {}}
        rec["methods"]["noisy"] = compare(clean, noisy, noisy)
        out = median_filter(noisy, 3)
        rec["methods"]["median3"] = compare(clean, noisy, out)
        rec["methods"]["gaussian3"] = compare(clean, noisy, gaussian_filter(noisy))
        for ms in windows:
            if ms == 7:
                out, sizes = adaptive_with_window(noisy, 7)
            else:
                out = adaptive_median_filter(noisy, ms)
                sizes = None
            r = compare(clean, noisy, out)
            if sizes is not None:
                big_all = sum(1 for y in range(h) for x in range(w) if sizes[y][x] > 3)
                big_bad = sum(1 for y in range(h) for x in range(w)
                              if sizes[y][x] > 3 and noisy[y][x] != clean[y][x])
                r.update(window_gt3_all=big_all, window_gt3_corrupted=big_bad)
            rec["methods"][f"adaptive{ms}"] = r
        records.append(rec)
        print(f"  {level:g}% {path.name} selesai", flush=True)
    return records


def aggregate(folder):
    data = {}
    for f in sorted(Path(folder).glob("level_*.json")):
        data[float(f.stem.split("_")[1])] = json.loads(f.read_text())
    print("\n=== Rerata PSNR / SSIM dan MSE (rerata 12 citra) ===")
    for level, recs in data.items():
        for name in recs[0]["methods"]:
            ms = [r["methods"][name] for r in recs]
            psnr = [m["psnr"] if m["psnr"] is not None else float("inf") for m in ms]
            print(f"{level:>4g}%  {name:<11} MSE {sum(m['mse'] for m in ms)/len(ms):9.1f}  "
                  f"PSNR {sum(psnr)/len(psnr):7.3f}  SSIM {sum(m['ssim'] for m in ms)/len(ms):.5f}")
    print("\n=== R dan A (dijumlah atas semua piksel), persen ===")
    for level, recs in data.items():
        tot_changed = sum(r["methods"]["noisy"]["changed"] for r in recs)
        tot_px = sum(r["pixels"] for r in recs)
        line = f"{level:>4g}%  piksel berubah {100*tot_changed/tot_px:.3f}% ({tot_changed} piksel)"
        for name in ("median3", "adaptive7", "gaussian3"):
            if name not in recs[0]["methods"]:
                continue
            still = sum(r["methods"][name]["still"] for r in recs)
            ch = sum(r["methods"][name]["clean_changed"] for r in recs)
            ct = sum(r["methods"][name]["clean_total"] for r in recs)
            line += f" | {name}: R={100*still/tot_changed:.2f}% ({still}) A={100*ch/ct:.2f}%"
        print(line)
    print("\n=== Jendela akhir adaptive 3-7 ===")
    for level, recs in data.items():
        if "window_gt3_all" not in recs[0]["methods"].get("adaptive7", {}):
            continue
        px = sum(r["pixels"] for r in recs)
        ch = sum(r["methods"]["noisy"]["changed"] for r in recs)
        a = sum(r["methods"]["adaptive7"]["window_gt3_all"] for r in recs)
        b = sum(r["methods"]["adaptive7"]["window_gt3_corrupted"] for r in recs)
        print(f"{level:>4g}%  selesai di 3x3: {100*(1-a/px):.2f}%  | piksel butuh >3x3: {100*a/px:.2f}% "
              f"dari semua; {100*b/ch:.2f}% dari piksel rusak")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default="data/Set12")
    ap.add_argument("--output", default="hasil_analisis")
    ap.add_argument("--levels", default="5,10,20,30")
    ap.add_argument("--windows", default="3,5,7,9", help="Ukuran jendela maksimum adaptive median")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--aggregate", action="store_true", help="Gabungkan level_*.json menjadi tabel")
    args = ap.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    if args.aggregate:
        aggregate(out)
        return
    files = sorted(Path(args.input).rglob("*.png"))
    windows = [int(s) for s in args.windows.split(",")]
    for level in [float(s) for s in args.levels.split(",")]:
        t0 = time.perf_counter()
        recs = run_level(files, level, windows, args.seed)
        (out / f"level_{level:g}.json").write_text(json.dumps(recs))
        print(f"Level {level:g}% selesai dalam {time.perf_counter()-t0:.1f} detik")


if __name__ == "__main__":
    main()