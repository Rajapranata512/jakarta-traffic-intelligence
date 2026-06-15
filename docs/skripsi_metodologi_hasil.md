p# Template Metodologi dan Hasil Skripsi

Dokumen ini disusun agar konsisten dengan dashboard, API, dan pipeline data yang ada di project.

## 1. Metodologi Penelitian

### 1.1 Tujuan

Penelitian ini bertujuan membangun sistem web mapping kemacetan lalu lintas Jakarta secara real-time dengan dukungan prediksi jangka pendek menggunakan metode statistik deret waktu ARIMA pada data traffic counting per jam.

### 1.2 Sumber Data

Data penelitian berasal dari workbook traffic counting per jam yang kemudian dinormalisasi menjadi dataset master multi-ruas. Setiap record memuat:
- `datetime`
- `location`
- `direction`
- `Jumlah MC`
- `Jumlah LV`
- `Jumlah HV`
- `Jumlah Kendaraan`
- `VOL_SMP`
- `AVG_SPD`

Koordinat ruas dan sumber street centerline/polyline per ruas digabungkan dari referensi spasial sehingga hasil analisis
dapat divisualisasikan pada peta interaktif sebagai titik lokasi dan koridor jalan yang mengikuti bentuk ruas sebenarnya.

### 1.3 Tahap Pengolahan Data

Tahapan pengolahan data dalam sistem adalah sebagai berikut:
1. Workbook Excel diimpor ke dataset master menggunakan importer otomatis.
2. Nama ruas dinormalisasi agar dapat dipasangkan dengan koordinat.
3. Data dibentuk menjadi deret waktu per ruas dan per arah.
4. Exploratory Data Analysis dilakukan untuk memeriksa kualitas data, korelasi variabel, pola jam-hari, dan distribusi per ruas sebelum pemodelan.
5. Missing value pada seri per jam diinterpolasi secara terbatas untuk menjaga kontinuitas deret.
6. Snapshot kota dihitung untuk memperoleh status kemacetan per ruas.

### 1.4 Pembentukan Indeks Kemacetan

Status kemacetan dihitung dari kombinasi dua komponen:
1. kenaikan `VOL_SMP` relatif terhadap baseline historis ruas
2. penurunan `AVG_SPD` relatif terhadap baseline historis ruas

Skor gabungan dinormalisasi ke rentang `0-100`, lalu dipetakan menjadi:
- `Lancar`
- `Padat`
- `Macet`

### 1.5 Pemodelan ARIMA

Pemodelan dilakukan pada tingkat ruas jalan dengan langkah berikut:
1. data dibagi menjadi `80% train` dan `20% test`
2. orde `(p,d,q)` dipilih melalui grid search kecil pada data train
3. model terbaik digunakan untuk memprediksi data test
4. model kemudian di-fit ulang pada seluruh data untuk forecast horizon berikutnya

### 1.6 Evaluasi Model

Evaluasi performa model menggunakan:
- `MAE`
- `MSE`
- `RMSE`
- `MAPE`

Diagnostik tambahan yang digunakan:
- `ADF test` untuk indikasi stasioneritas
- `Ljung-Box test` untuk memeriksa autokorelasi residual
- `ACF` dan `PACF`
- plot residual

## 2. Implementasi Sistem

### 2.1 Arsitektur

Implementasi sistem terdiri atas:
1. `Streamlit` sebagai dashboard web penelitian
2. `FastAPI` sebagai backend API
3. importer workbook untuk pembentukan dataset master
4. scheduler Windows untuk impor dataset historis per jam
5. scheduler koleksi snapshot live periodik untuk kebutuhan real-time web mapping

### 2.2 Fitur Utama

Fitur utama sistem yang diimplementasikan:
1. dashboard pemetaan kemacetan kota berbasis peta interaktif
2. analisis detail per ruas
3. tab EDA eksplisit untuk mendukung tahap eksplorasi data sesuai metodologi penelitian
4. validasi ARIMA 80:20
5. API ringkas untuk frontend/mobile, termasuk mode `live-first` pada snapshot dan endpoint EDA ringkas
6. impor otomatis workbook setiap jam
7. exporter tabel ranking performa model per ruas untuk kebutuhan Bab 4
8. snapshot live eksternal berbasis HERE atau TomTom untuk mode real-time

## 3. Hasil dan Pembahasan

### 3.1 Ringkasan Dataset

Gunakan angka terbaru dari dashboard atau endpoint `/summary`:
- jumlah baris data: `506.459`
- jumlah ruas: `51`
- jumlah arah: `2`

Tuliskan bahwa seluruh ruas pada dataset telah memiliki koordinat sehingga seluruh titik dapat divisualisasikan pada peta.

### 3.2 Hasil Web Mapping

Jelaskan bahwa dashboard menampilkan:
1. snapshot kota real-time dari latest collected live snapshot atau snapshot historis dari dataset penelitian
2. distribusi status `Lancar`, `Padat`, dan `Macet`
3. ruas dengan skor kemacetan tertinggi
4. detail volume, kecepatan, posisi geografis, dan koridor centerline/polyline tiap ruas

Tambahkan screenshot:
- halaman `City Dashboard`
- halaman `Road Detail`
- halaman `EDA`
- halaman `Validation`

### 3.2.1 Real-Time Web Mapping

Jika Anda mengaktifkan provider eksternal, jelaskan bahwa:
1. snapshot kota default dapat memakai latest collected live snapshot dari provider eksternal
2. marker live dipakai untuk menampilkan kondisi kemacetan terkini secara periodik
3. koridor status hijau, oranye, dan merah tetap mengikuti centerline/polyline ruas dari cache geometry
4. analisis historis dan pemodelan ARIMA tetap berasal dari dataset penelitian

### 3.3 Hasil Forecast Per Ruas

Untuk setiap ruas sampel yang dibahas, tuliskan:
1. nama ruas dan arah analisis
2. target yang diprediksi, misalnya `VOL_SMP`
3. orde ARIMA terpilih
4. nilai `RMSE`, `MAE`, dan `MAPE`
5. interpretasi diagnostik `ADF` dan `Ljung-Box`

Contoh narasi:

> Pada ruas Antasari arah BOTH, model terbaik yang diperoleh adalah ARIMA(p,d,q). Evaluasi pada data uji 20% menghasilkan nilai RMSE, MAE, dan MAPE yang menunjukkan model mampu mengikuti pola volume lalu lintas jangka pendek dengan tingkat kesalahan yang masih dapat diterima.

Sesuaikan angka `(p,d,q)` dan metrik langsung dari dashboard atau endpoint API.

### 3.3.1 Tabel Ranking Global

Untuk memperkuat pembahasan Bab 4, gunakan file export:
- `exports/latest/road_metrics_both_vol_smp.csv`
- `exports/latest/road_metrics_both_vol_smp_summary.md`

Tabel ini dapat dipakai untuk:
1. menampilkan ranking `RMSE`, `MAE`, dan `MAPE`
2. memilih ruas terbaik dan terlemah untuk dibahas
3. menunjukkan ruas yang residual-nya masih perlu perbaikan model

### 3.4 Pembahasan Real-Time

Tuliskan secara eksplisit:

Sistem yang dibangun memenuhi tujuan `real-time web mapping` melalui koleksi snapshot live periodik dari provider eksternal dan auto-refresh dashboard setiap interval tertentu, sedangkan komponen prediksi ARIMA tetap menggunakan data historis per jam yang tervalidasi. Dengan demikian, istilah `real-time` pada penelitian ini merujuk pada pembaruan operasional berkala di web mapping, bukan stream sensor kontinu tanpa jeda.

Untuk integrasi client lain, endpoint `GET /v1/snapshot/compact` mendukung parameter `source=AUTO|LIVE|RESEARCH` dan `provider`, sedangkan endpoint `GET /v1/eda/compact` menyediakan payload eksplorasi data yang konsisten dengan tab EDA pada dashboard.

## 4. Saran Penulisan Bab Hasil

Urutan yang disarankan:
1. jelaskan cakupan dataset dan lokasi penelitian
2. tampilkan hasil pemetaan kemacetan
3. bahas 2 sampai 5 ruas sampel secara detail
4. tampilkan tabel metrik model
5. tutup dengan keterbatasan sistem dan arah pengembangan

## 5. Keterbatasan yang Jujur Secara Akademik

Bagian ini sebaiknya tetap ada:
1. pembaruan data masih berbasis workbook periodik
2. model ARIMA univariat belum memasukkan variabel eksogen seperti cuaca
3. beberapa ruas dapat memerlukan tuning model lanjutan jika residual masih berautokorelasi

## 6. Kalimat Siap Pakai

### Definisi sistem

Sistem yang dikembangkan adalah dashboard analitik lalu lintas berbasis web yang mengintegrasikan real-time traffic congestion web mapping dengan prediksi deret waktu ARIMA untuk mendukung analisis kondisi lalu lintas Jakarta.

### Definisi kontribusi

Kontribusi utama penelitian ini adalah penyediaan sistem terintegrasi yang tidak hanya melakukan prediksi statistik deret waktu, tetapi juga menyajikan visualisasi spasial real-time, evaluasi model, dan pipeline pembaruan data berkala dalam satu platform.
