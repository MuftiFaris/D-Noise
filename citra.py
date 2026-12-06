import math
import random


def validate_window_size(size):
    if type(size) is not int or size < 1 or size % 2 == 0:
        raise ValueError("Ukuran jendela harus bilangan bulat positif dan ganjil")


def pad_image(image, radius):
    h, w = len(image), len(image[0])
    hasil = []
    for y in range(-radius, h + radius):
        yy = min(max(y, 0), h - 1)
        baris = []
        for x in range(-radius, w + radius):
            xx = min(max(x, 0), w - 1)
            baris.append(image[yy][xx])
        hasil.append(baris)
    return hasil


def neighborhood(padded, y, x, radius, pad_radius=None):
    if pad_radius is None:
        pad_radius = radius
    cy, cx = y + pad_radius, x + pad_radius
    nilai = []
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            nilai.append(padded[cy + dy][cx + dx])
    return nilai


def insertion_sort(values):
    ordered = list(values)
    for i in range(1, len(ordered)):
        current = ordered[i]
        j = i - 1
        while j >= 0 and ordered[j] > current:
            ordered[j + 1] = ordered[j]
            j -= 1
        ordered[j + 1] = current
    return ordered


def run_filter(h, w, hitung_piksel, on_progress=None, on_preview=None):
    result = []
    for y in range(h):
        row = []
        for x in range(w):
            row.append(hitung_piksel(y, x))
        result.append(row)
        if on_progress:
            on_progress(y + 1, h)
        if on_preview:
            on_preview(result, y + 1, h)
    return result


def add_salt_pepper(image, percent, seed):
    h, w = len(image), len(image[0])
    out = [row[:] for row in image]
    count = round(h * w * percent / 100)
    positions = random.Random(seed).sample(range(h * w), count)
    for i, p in enumerate(positions):
        y, x = divmod(p, w)
        out[y][x] = 0 if i % 2 == 0 else 255
    return out


def median_pixel(src, y, x, radius):
    values = neighborhood(src, y, x, radius)
    ordered = insertion_sort(values)
    return ordered[len(ordered) // 2]


def median_filter(image, size=3, on_progress=None, on_preview=None):
    validate_window_size(size)
    radius = size // 2
    src = pad_image(image, radius)
    return run_filter(
        len(image),
        len(image[0]),
        lambda y, x: median_pixel(src, y, x, radius),
        on_progress,
        on_preview,
    )


def adaptive_pixel(src, center, y, x, max_size):
    chosen = center
    for size in range(3, max_size + 1, 2):
        values = neighborhood(src, y, x, size // 2, max_size // 2)
        ordered = insertion_sort(values)
        zmin, zmax = ordered[0], ordered[-1]
        zmed = ordered[len(ordered) // 2]
        a1, a2 = zmed - zmin, zmed - zmax
        b1, b2 = center - zmin, center - zmax
        lolos_a = a1 > 0 and a2 < 0
        lolos_b = b1 > 0 and b2 < 0
        chosen = center if (lolos_a and lolos_b) else zmed
        if lolos_a:
            break
    return chosen


def adaptive_median_filter(image, max_size=7, on_progress=None, on_preview=None):
    validate_window_size(max_size)
    if max_size < 3:
        raise ValueError("Ukuran maksimum adaptive median minimal 3")
    src = pad_image(image, max_size // 2)
    return run_filter(
        len(image),
        len(image[0]),
        lambda y, x: adaptive_pixel(src, image[y][x], y, x, max_size),
        on_progress,
        on_preview,
    )


kernel_gaussian_3x3 = [
    [1, 2, 1],
    [2, 4, 2],
    [1, 2, 1],
]


def gaussian_weights(size, sigma):
    radius = size // 2
    weights, total = [], 0.0
    for v in range(-radius, radius + 1):
        row = []
        for u in range(-radius, radius + 1):
            w = math.exp(-(u * u + v * v) / (2 * sigma * sigma))
            row.append(w)
            total += w
        weights.append(row)
    return weights, total


def gaussian_kernel(size=3, sigma=None):
    validate_window_size(size)
    if sigma is None:
        if size == 3:
            return [[v / 16 for v in row] for row in kernel_gaussian_3x3]
        sigma = 1.0
    if type(sigma) not in (int, float) or not math.isfinite(sigma) or sigma <= 0:
        raise ValueError("Sigma harus angka positif dan berhingga")
    weights, total = gaussian_weights(size, sigma)
    return [[w / total for w in row] for row in weights]


def gaussian_pixel(src, y, x, kernel):
    radius = len(kernel) // 2
    total = 0.0
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            weight = kernel[radius - dy][radius - dx]
            pixel = src[y + radius + dy][x + radius + dx]
            total += weight * pixel
    return max(0, min(255, int(total + 0.5)))


def gaussian_filter(image, size=3, sigma=None, on_progress=None, on_preview=None):
    kernel = gaussian_kernel(size, sigma)
    radius = size // 2
    src = pad_image(image, radius)
    return run_filter(
        len(image),
        len(image[0]),
        lambda y, x: gaussian_pixel(src, y, x, kernel),
        on_progress,
        on_preview,
    )


c1 = (0.01 * 255) ** 2
c2 = (0.03 * 255) ** 2


def ssim_block(original, restored, y0, x0, block=8):
    a_vals, b_vals = [], []
    for y in range(y0, min(y0 + block, len(original))):
        for x in range(x0, min(x0 + block, len(original[0]))):
            a_vals.append(float(original[y][x]))
            b_vals.append(float(restored[y][x]))
    n = len(a_vals)
    ma, mb = sum(a_vals) / n, sum(b_vals) / n
    va_sum = vb_sum = cov_sum = 0.0
    for a, b in zip(a_vals, b_vals):
        da, db = a - ma, b - mb
        va_sum += da * da
        vb_sum += db * db
        cov_sum += da * db
    divisor = n - 1 if n > 1 else 1
    va, vb, cov = va_sum / divisor, vb_sum / divisor, cov_sum / divisor
    lum_n, str_n = 2 * ma * mb + c1, 2 * cov + c2
    lum_d, str_d = ma * ma + mb * mb + c1, va + vb + c2
    return (lum_n * str_n) / (lum_d * str_d)


def evaluate_metrics(original, restored, on_progress=None):
    height, width = len(original), len(original[0])

    squared_error = 0
    for y in range(height):
        for x in range(width):
            delta = original[y][x] - restored[y][x]
            squared_error += delta * delta
        if on_progress:
            on_progress("mse", y + 1, height)
    mse = squared_error / (height * width)
    psnr_value = 10 * math.log10(65025 / mse) if mse else None

    block_count = ((height + 7) // 8) * ((width + 7) // 8)
    total_ssim, processed = 0.0, 0
    for y0 in range(0, height, 8):
        for x0 in range(0, width, 8):
            total_ssim += ssim_block(original, restored, y0, x0)
            processed += 1
            if on_progress:
                on_progress("ssim", processed, block_count)

    return {"mse": mse, "psnr": psnr_value, "ssim": total_ssim / processed}


def psnr(original, restored):
    hasil = evaluate_metrics(original, restored)["psnr"]
    return float("inf") if hasil is None else hasil


def ssim_block_average(original, restored):
    return evaluate_metrics(original, restored)["ssim"]


def image_analysis(image, row=None):
    height, width = len(image), len(image[0])
    if row is None:
        row = height // 2
    if type(row) is not int or not 0 <= row < height:
        raise ValueError("Baris analisis di luar citra.")
    histogram = [0] * 256
    for y in range(height):
        for x in range(width):
            histogram[image[y][x]] += 1
    profile = list(image[row])
    return {
        "profile_row": row,
        "profile": profile,
        "histogram": histogram,
        "pixel_count": height * width,
    }
