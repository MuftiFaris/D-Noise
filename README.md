# Ruang Citra — Perbandingan Denoising

Website lokal untuk membandingkan Median, Adaptive Median, dan Gaussian terhadap salt-and-pepper noise pada citra grayscale Set12. Seluruh rumus filter dan metrik ditulis langsung di `citra.py`.

## Menjalankan

Pasang dependensi (`Pillow` untuk baca/tulis PNG):

```sh
pip install -r requirements.txt
python server.py
```

Buka `http://127.0.0.1:8000`. Untuk menjalankan evaluasi batch ke CSV dari terminal:

```sh
python denoise.py --input data/Set12 --output hasil_denoising
```

## Alur visual

1. Pilih foto. Citra asli langsung tampil.
2. Pilih noise 5%, 10%, 20%, atau 30%. Citra noisy muncul, kemudian ketiga filter otomatis dijalankan berurutan dengan masukan noisy yang sama.
3. Setiap kartu menampilkan pratinjau hasil dari atas ke bawah. Baris di atas garis merupakan keluaran yang sudah dihitung; baris di bawah masih noisy. Server mengirim pratinjau sekitar 12 kali per metode, tanpa jeda komputasi buatan. Pada gambar kecil proses bisa singkat.
4. MSE, PSNR, dan SSIM muncul otomatis setelah filter selesai dihitung.
5. Bandingkan grafik semua metode atau satu metode. Tombol pada setiap kartu memilih metode tersebut di grafik. Unduh metrik atau data titik grafik sebagai CSV.

Kontrol pengaturan dinonaktifkan selama proses. Mengubah foto atau seed membersihkan hasil sebelumnya. Setelah mengubah seed, pilih noise atau tekan **Jalankan ulang**. Kegagalan menampilkan pesan dan memungkinkan pengulangan; hasil metode yang sudah selesai tetap dapat dianalisis.

Animasi transisi menghormati pengaturan reduced motion. Kecepatan filter mengikuti waktu perhitungan sebenarnya, bukan timer.

## Letak rumus

Semua rumus ada di satu file, `citra.py`, dengan urutan:

```text
fungsi bantu   padding, tetangga, insertion sort
noise          salt-and-pepper
filter         Median, Adaptive Median, Gaussian
metrik         MSE, PSNR, SSIM
analisis       histogram, profil intensitas, trace satu piksel
```

Server memanggil rumus dari `citra.py` dan baca/tulis PNG dari `denoise.py`. `charts.js` menggambar grafik SVG dari data yang dikirim server.

`math` dipakai untuk operasi skalar (exp, akar, log), `random` untuk lokasi noise, dan `Pillow` hanya untuk membaca/menulis berkas PNG. Filter, pengurutan, normalisasi kernel, konvolusi, statistik, dan metrik tidak menggunakan library pengolahan citra pihak ketiga. HTTP server memakai standard library Python.

## Konfigurasi eksperimen

- Dataset: Set12 di `data/Set12`, sumber FFDNet: https://github.com/cszn/FFDNet/tree/master/testsets/Set12.
- Noise: lokasi unik sebanyak `round(lebar * tinggi * persen / 100)`, penggantian bergantian 0 dan 255, seed dapat diulang. Lokasi terpilih yang nilainya sudah sama mungkin tidak berubah.
- Median: window 3x3, insertion sort.
- Adaptive Median: window 3x3 hingga 7x7, tahap A dan B.
- Gaussian: kernel 3x3 [1,2,1;2,4,2;1,2,1]/16. Bukan sigma 1.
- Padding: replicate untuk semua filter. Hasil grayscale 8-bit; Gaussian dibulatkan half-up.
- SSIM: mean, varians sampel, kovarians sampel per blok 8x8 tidak tumpang tindih, lalu rata-rata blok. Ini berbeda dari SSIM Gaussian 11x11.
- MSE nol: PSNR tak hingga, ditulis `null` pada API dan ditampilkan sebagai simbol infinity. Tidak digambar sebagai batang dengan panjang hingga.

## Grafik analisis

Profil intensitas mengambil baris tengah yang sama (`y = tinggi // 2`) pada semua citra, dengan sumbu intensitas 0 sampai 255 dan tanpa smoothing. Ini analisis lokal, bukan skor seluruh citra.

Histogram menghitung frekuensi 256 intensitas dari seluruh piksel. Total semua bin harus sama dengan jumlah piksel. Histogram tidak menyimpan posisi spasial.

Grafik MSE/PSNR/SSIM dan tabel mencakup citra asli, noisy, dan hasil metode yang selesai. Citra asli memiliki MSE 0, PSNR tak hingga, dan SSIM 1. SSIM memakai skala tetap -1 sampai 1. MSE dan PSNR memakai maksimum nilai hingga pada seri yang sedang ditampilkan, jadi baca sumbu ketika berpindah pilihan.

CSV metrik memuat identitas citra, noise, seed, metode, MSE, PSNR, dan SSIM. CSV grafik memuat setiap titik profil dan bin histogram, termasuk baris y untuk profil. Nilai ekspor tidak dibulatkan seperti tampilan.

## Pengujian

```sh
python -B -m unittest discover -s tests -v
node tests/test_visual.cjs
```

Node hanya untuk pengujian alur antarmuka, bukan syarat menjalankan situs. Tes memeriksa rumus, tepi citra, trace, progres, pratinjau tiap baris, kecocokan metrik dan grafik, alur otomatis, reset, serta pemulihan setelah error.

Sesi disimpan di memori server, maksimum 8 sesi dan kedaluwarsa 90 menit. Restart menghapus sesi. Rute `/api/images`, `/api/prepare`, `/api/process`, dan `/api/trace` tersedia.
