# D-Noise

Program untuk membandingkan tiga filter penghilang noise pada citra grayscale yang kena salt-and-pepper noise:

- Median filter
- Adaptive median filter
- Gaussian filter

Hasilnya diukur dengan MSE, PSNR, dan SSIM. Datanya memakai Set12 (12 citra). Ini proyek akhir mata kuliah Pengolahan Citra Digital.

Semua rumus filter dan metrik ditulis sendiri di `citra.py`. Pustaka Pillow hanya dipakai untuk membaca dan menyimpan file PNG. Tidak ada fungsi filter dari pustaka lain.

## Cara pakai

Pasang dulu kebutuhannya:

```sh
pip install -r requirements.txt
```

### 1. Lewat website

```sh
python server.py
```

Lalu buka `http://127.0.0.1:8000` di browser. Kalau port 8000 sudah dipakai, tambahkan `--port 8001` (atau angka lain).

Cara memakainya:

1. Pilih satu foto.
2. Pilih tingkat noise: 5%, 10%, 20%, atau 30%.
3. Ketiga filter jalan otomatis. Hasilnya muncul bertahap dari atas ke bawah.
4. MSE, PSNR, dan SSIM muncul setelah filter selesai.
5. Bandingkan hasilnya lewat grafik. Tabel dan data grafik bisa diunduh sebagai CSV.

Seed noise diisi otomatis dengan rumus yang sama seperti di `denoise.py`, jadi hasil di website sama dengan hasil di CSV. Seed bisa diubah, lalu tekan **Jalankan ulang**.

### 2. Lewat terminal (semua citra sekaligus)

```sh
python denoise.py --input data/Set12 --output hasil_denoising
```

Proses ini memakan waktu sekitar 1 sampai 2 menit. Hasilnya:

- folder `noisy/` berisi citra yang sudah diberi noise,
- satu folder untuk tiap filter,
- `hasil_metrik.csv`.

Kolom CSV: `image`, `noise_percent`, `method`, `mse`, `psnr_db`, `ssim_block8`, `seed`. Baris `NoFilter` adalah citra noisy tanpa filter, jadi bisa dipakai sebagai pembanding.

Pilihan lain: `--levels 5,10` untuk memilih tingkat noise, dan `--seed 7` untuk mengganti seed dasar.

### 3. Analisis tambahan

Skrip ini menghitung hal-hal yang dibahas di laporan: berapa noise yang masih tersisa, berapa piksel bersih yang ikut berubah, jendela akhir filter adaptif, dan pengaruh ukuran jendela maksimum (3, 5, 7, 9).

```sh
python analisis_tambahan.py --levels 5,10,20,30 --output hasil_analisis
python analisis_tambahan.py --aggregate --output hasil_analisis
```

Perintah pertama sekitar 2 menit. Perintah kedua mencetak semua tabelnya.

Hubungan dengan laporan: Tabel 2 berasal dari `denoise.py`, sedangkan Tabel 3 dan Tabel 4 berasal dari `analisis_tambahan.py`.

## Isi folder

```text
citra.py              semua rumus: noise, tiga filter, MSE, PSNR, SSIM
denoise.py            baca/tulis PNG dan evaluasi semua citra dari terminal
analisis_tambahan.py  analisis tambahan untuk laporan
server.py             server lokal untuk website
index.html, app.js, charts.js, lab.css   tampilan website
data/Set12/           12 citra uji
docs/                 penjelasan teori dan rumus
tests/                pengujian
```

Urutan isi `citra.py`: fungsi bantu (padding, tetangga, insertion sort), noise, filter, metrik, lalu analisis histogram dan profil intensitas.

## Pengaturan eksperimen

- **Data:** Set12 dari [FFDNet](https://github.com/cszn/FFDNet/tree/master/testsets/Set12).
- **Noise:** posisi dipilih acak tanpa pengulangan sebanyak `round(lebar × tinggi × persen / 100)`. Nilainya bergantian 0 dan 255. Seed tiap citra: `42 + 1000 × nomor_citra + 10 × persen`, jadi hasilnya bisa diulang.
- **Median:** jendela 3×3, memakai insertion sort.
- **Adaptive median:** jendela 3×3 sampai 7×7. Kalau sampai 7×7 belum menemukan nilai yang cocok, hasilnya median 7×7.
- **Gaussian:** kernel 3×3 `[1 2 1; 2 4 2; 1 2 1] / 16`. Hasilnya dibulatkan ke integer 8 bit.
- **Tepi citra:** semua filter memakai padding replicate (piksel tepi diulang).
- **SSIM:** dihitung per blok 8×8 yang tidak tumpang tindih, lalu dirata-rata. Ini berbeda dari SSIM dengan jendela Gaussian 11×11, jadi angkanya tidak bisa langsung dibandingkan dengan paper yang memakai versi itu.
- **PSNR:** kalau MSE sama dengan 0, PSNR tak hingga. Di CSV ditulis `inf`, di API `null`, dan di website ditampilkan sebagai simbol tak hingga.

## Pengujian

```sh
python -B -m unittest discover -s tests -v
node tests/test_visual.cjs
```

Perintah kedua hanya untuk menguji alur tampilan website. Node.js tidak dibutuhkan untuk menjalankan programnya.

## Catatan

- Website berjalan lokal saja (`127.0.0.1`), tidak bisa diakses dari komputer lain.
- Sesi disimpan di memori server: maksimal 8 sesi dan kedaluwarsa setelah 90 menit. Kalau server di-restart, sesi hilang.
- Penjelasan rumus ada di `docs/TEORI_DAN_RUMUS.md`.

## Lisensi

MIT. Lihat file `LICENSE`.