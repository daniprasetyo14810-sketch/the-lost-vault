# The Lost Vault: Shattered Seal

Gim dungeon 2D (Python, Pygame) dengan agen cerdas yang memadukan A* Search, Logika Fuzzy Mamdani, dan Genetic Algorithm.
Tugas besar Praktikum Kecerdasan Buatan, Telkom University Surabaya.

## Menjalankan

```powershell
py -m pip install -r requirements.txt
py main.py
```

## Kontrol

| Tombol | Fungsi |
|---|---|
| WASD / panah | Bergerak |
| Spasi / Shift | Menyerang / menghindar |
| E | Interaksi |
| 1–6, Q | Pilih dan pakai item |
| R | Istirahat |
| G / X | Aktifkan / hentikan agen AI |
| F6, I/K, O/L, U/J | Simulasi masukan fuzzy (Health, Energy, Danger) |
| F5 | Tampilkan jalur A* |
| M / N | Peta penuh / minimap |

## Konfigurasi peta

Ubah `config/dungeon_config.json`, lalu jalankan ulang. Contoh peta dengan rintangan tambahan:

```powershell
$env:LOSTVAULT_CONFIG="config/demo_obstacle.json"; py main.py
Remove-Item Env:LOSTVAULT_CONFIG
```

## Test dan percobaan

```powershell
py -m unittest discover -s tests
py -m pip install -r requirements-experiments.txt
py evaluasi/exp.py          # A*, Fuzzy, GA, brute force (menimpa CSV)
py evaluasi/more.py         # gameplay otonom (menimpa CSV)
py evaluasi/play_logged.py  # bermain dengan pencatatan otomatis
```

Data percobaan yang dipakai di laporan ada di `evaluasi/results/`.

## Aset

Kredit dan lisensi aset ada di `ASSET_CREDITS.md`. Aset tidak boleh didistribusikan ulang secara terpisah.
