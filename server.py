#!/usr/bin/env python
"""Server lokal untuk aplikasi perbandingan filter denoising."""
import argparse
import base64
import json
import threading
import time
import uuid
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from citra import (
    adaptive_median_filter,
    add_salt_pepper,
    evaluate_metrics,
    filter_trace,
    gaussian_filter,
    image_analysis,
    median_filter,
)
from denoise import png_gray_bytes, read_png_gray

root = Path(__file__).resolve().parent
data_dir = root / "data" / "Set12"
sessions = {}
session_lock = threading.Lock()
labels = ["Median Filter", "Adaptive Median", "Gaussian Filter"]


def image_data(image):
    return "data:image/png;base64," + base64.b64encode(png_gray_bytes(image)).decode("ascii")


def integer(body, key, default=None):
    value = body.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{key} harus bilangan bulat.")
    return value


def session_for(body):
    with session_lock:
        session = sessions.get(str(body.get("session", "")))
        if session is None or time.monotonic() - session["created"] > 5400:
            raise ValueError("Sesi tidak tersedia. Buat noise lagi untuk memulai.")
        return session


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(root), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def send_json(self, status, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def emit(self, event):
        line = json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n"
        self.wfile.write(line.encode("utf-8"))
        self.wfile.flush()

    def do_GET(self):
        if self.path == "/api/images":
            self.send_json(200, {"images": sorted(p.name for p in data_dir.glob("*.png"))})
            return
        super().do_GET()

    def handle_prepare(self, body):
        name = body.get("image")
        available = {p.name for p in data_dir.glob("*.png")}
        if not isinstance(name, str) or name not in available:
            raise ValueError("Pilih gambar dari galeri Set12.")
        level, seed = integer(body, "noise", 10), integer(body, "seed", 42)
        if level not in (5, 10, 20, 30) or not 0 <= seed <= 2147483647:
            raise ValueError("Noise atau seed tidak valid.")

        clean = read_png_gray(data_dir / name)
        noisy = add_salt_pepper(clean, level, seed)
        h, w = len(clean), len(clean[0])
        analysis = {"original": image_analysis(clean), "noisy": image_analysis(noisy)}

        baseline = {}
        for label, candidate in (("original", clean), ("noisy", noisy)):
            measured = evaluate_metrics(clean, candidate)
            baseline[label] = {key: measured[key] for key in ("mse", "psnr", "ssim")}

        x0, y0, best = w // 2, h // 2, float("inf")
        for y in range(h):
            for x in range(w):
                if clean[y][x] != noisy[y][x]:
                    distance = (x - w // 2) ** 2 + (y - h // 2) ** 2
                    if distance < best:
                        x0, y0, best = x, y, distance

        token = uuid.uuid4().hex
        session = {
            "clean": clean,
            "noisy": noisy,
            "results": {},
            "created": time.monotonic(),
            "busy": False,
        }
        with session_lock:
            stale = [k for k, v in sessions.items() if time.monotonic() - v["created"] > 5400]
            for k in stale:
                del sessions[k]
            if len(sessions) >= 8:
                idle = [k for k, v in sessions.items() if not v["busy"]]
                if not idle:
                    raise ValueError("Semua sesi sedang berjalan. Coba kembali sebentar lagi.")
                del sessions[min(idle, key=lambda k: sessions[k]["created"])]
            sessions[token] = session

        self.send_json(200, {
            "session": token,
            "image": name,
            "noise": level,
            "seed": seed,
            "width": w,
            "height": h,
            "count": round(w * h * level / 100),
            "x": x0,
            "y": y0,
            "original": image_data(clean),
            "noisy": image_data(noisy),
            "analysis": analysis,
            "baseline": baseline,
        })

    def handle_trace(self, session, method, body):
        x, y = integer(body, "x"), integer(body, "y")
        if not (0 <= x < len(session["noisy"][0]) and 0 <= y < len(session["noisy"])):
            raise ValueError("Koordinat di luar gambar.")
        self.send_json(200, filter_trace(session["noisy"], method, x, y))

    def handle_process(self, session, method):
        if method in session["results"]:
            self.emit({"type": "result", "cached": True, **session["results"][method]})
            return

        def progress(phase, done, total, accumulator=None):
            if done == 1 or done == total or done % max(1, total // 40) == 0:
                self.emit({
                    "type": "progress",
                    "phase": phase,
                    "done": done,
                    "total": total,
                    "accumulator": accumulator,
                })

        fn = (median_filter, adaptive_median_filter, gaussian_filter)[method]

        def preview(rows, done, total):
            if done == total or done % max(1, total // 12) == 0:
                frame = rows[:done] + session["noisy"][done:]
                self.emit({
                    "type": "preview",
                    "image": image_data(frame),
                    "done": done,
                    "total": total,
                })

        restored = fn(
            session["noisy"],
            on_progress=lambda done, total: progress("filter", done, total),
            on_preview=preview,
        )
        preview_img = image_data(restored)
        self.emit({"type": "filtered", "image": preview_img})

        metrics = evaluate_metrics(session["clean"], restored, on_progress=progress)
        result = {
            "method": method,
            "label": labels[method],
            "image": preview_img,
            "metrics": metrics,
            "analysis": image_analysis(restored),
        }
        session["results"][method] = result
        self.emit({"type": "result", "cached": False, **result})

    def do_POST(self):
        if self.path not in ("/api/prepare", "/api/trace", "/api/process"):
            self.send_json(404, {"error": "Halaman tidak ditemukan."})
            return

        streaming = False
        session = None
        claimed = False
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > 16384:
                raise ValueError("Ukuran permintaan tidak valid.")
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError("Permintaan harus berupa objek JSON.")

            if self.path == "/api/prepare":
                self.handle_prepare(body)
                return

            session = session_for(body)
            method = integer(body, "method")
            if method not in (0, 1, 2):
                raise ValueError("Metode tidak dikenal.")

            if self.path == "/api/trace":
                self.handle_trace(session, method, body)
                return

            with session_lock:
                if session["busy"]:
                    raise ValueError("Perhitungan sesi ini masih berjalan.")
                session["busy"] = True
                claimed = True

            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            streaming = True
            self.handle_process(session, method)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
            if streaming:
                self.emit({"type": "error", "error": str(exc)})
            else:
                self.send_json(400, {"error": str(exc)})
        except Exception as exc:
            if streaming:
                self.emit({"type": "error", "error": f"Perhitungan gagal: {exc}"})
            else:
                self.send_json(500, {"error": f"Perhitungan gagal: {exc}"})
        finally:
            if claimed:
                with session_lock:
                    session["busy"] = False

    def log_message(self, format, *args):
        print("[website] " + format % args)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--data", type=Path, default=data_dir)
    args = parser.parse_args()
    data_dir = args.data.resolve()
    if not any(data_dir.glob("*.png")):
        raise SystemExit(f"Dataset Set12 tidak ditemukan: {data_dir}")
    print(f"Website siap dibuka: http://127.0.0.1:{args.port}")
    try:
        ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
    except KeyboardInterrupt:
        print("\nServer shutdown.")
