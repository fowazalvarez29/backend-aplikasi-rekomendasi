import os
import joblib
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler

# === LOAD EXTENDED MODEL & SCALER ===
model = joblib.load('model_nn_extended.pkl')
scaler = joblib.load('scaler_nn_extended.pkl')
combos = pd.read_csv('combos.csv')

panah_per_pert = 18


# === FUNGSI UTAMA ===
def rata_perpanah(scores):
    return round(sum(scores) / (len(scores) * panah_per_pert), 4)


def kategori_fisik(nilai, batas_baik, batas_cukup, gender):
    if gender == 'L':
        return 'baik' if nilai >= batas_baik else 'cukup' if nilai >= batas_cukup else 'kurang'
    else:
        baik_p = batas_baik * 0.8
        cukup_p = batas_cukup * 0.8
        return 'baik' if nilai >= baik_p else 'cukup' if nilai >= cukup_p else 'kurang'


def kategori_potensi(score):
    if score >= 9.5:
        return 'High Potential Archer'
    elif score >= 8.5:
        return 'Average Archer'
    else:
        return 'Low Potential Archer'


def hitung_akurasi(prediksi, aktual):
    return round(max(0, 100 * (1 - abs(prediksi - aktual) / 10)), 2)


def rekomendasi_busur(scores, tinggi_badan, pushup, situp, plank, wallsit, gender,
                      tinggi_dipakai, berat_dipakai, top_n=5):
    rata_awal = rata_perpanah(scores)
    per_arr = [s / panah_per_pert for s in scores]
    std = round(np.std(per_arr), 4)

    kfisik = [
        kategori_fisik(pushup, 40, 30, gender),
        kategori_fisik(situp, 40, 30, gender),
        kategori_fisik(plank, 100, 80, gender),
        kategori_fisik(wallsit, 100, 80, gender)
    ]

    cntb = kfisik.count("baik")
    cntc = kfisik.count("cukup")
    cntk = kfisik.count("kurang")

    hasil = []
    for _, row in combos.iterrows():
        fitur = pd.DataFrame([{
            'gender_enc': 0 if gender == 'L' else 1,
            'push_up': pushup,
            'sit_up': situp,
            'plank': plank,
            'wallsit': wallsit,
            'presence_ratio': 0.75,
            'skor_rata': rata_awal,
            'skor_std': std,
            'jumlah_baik': cntb,
            'jumlah_cukup': cntc,
            'jumlah_kurang': cntk,
            'bow_height': row['TinggiBusur'],
            'bow_weight': row['BeratBusur']
        }])

        Xs = scaler.transform(fitur)
        pr = float(np.clip(model.predict(Xs)[0], 0, 10))
        hasil.append((row['TinggiBusur'], row['BeratBusur'], pr, abs(pr - rata_awal)))

    df = pd.DataFrame(hasil, columns=['TinggiBusur', 'BeratBusur', 'Prediksi', 'Selisih'])

    # === PENAMBAHAN LOGIKA FILTER ===
    # Filter tinggi badan
    if tinggi_badan <= 155:
        df = df[df["TinggiBusur"] != 70]
    elif tinggi_badan > 170:
        df = df[df["TinggiBusur"] != 66]

    # Jika banyak kategori "kurang"
    if cntk >= 2:
        df = df[df["BeratBusur"] != 20]

    # Jika fisik baik ≥2 atau cukup ≥3 → hindari 16 lbs
    if cntb >= 2 or cntc >= 3:
        df = df[df["BeratBusur"] != 16]

    return df.sort_values('Selisih').head(top_n), rata_awal, cntb


# === MODE INTERAKTIF (opsional, hanya jika dijalankan langsung) ===
if __name__ == "__main__":
    print("\n=== Rekomendasi Busur Berdasarkan Fisik & Skor ===")
    name = input("Nama siswa: ").strip()
    gender = input("Jenis kelamin (L/P): ").strip().upper()
    tinggi_badan = float(input("Tinggi badan (cm): "))
    pushup = int(input("Push-Up (5 menit): "))
    situp = int(input("Sit-Up (5 menit): "))

    while True:
        plank = int(input("Plank (detik, maks 120): "))
        if plank <= 120:
            break
        print("⚠️ Plank maksimal 120 detik.")

    while True:
        wallsit = int(input("Wall-Sit (detik, maks 120): "))
        if wallsit <= 120:
            break
        print("⚠️ Wall-Sit maksimal 120 detik.")

    while True:
        tinggi_dipakai = int(input("Tinggi busur yang dipakai (66/68/70 inch): "))
        if tinggi_dipakai in [66, 68, 70]:
            break
        print("⚠️ Hanya boleh 66, 68, atau 70 inch.")

    while True:
        berat_dipakai = int(input("Berat busur yang dipakai (16/18/20 lbs): "))
        if berat_dipakai in [16, 18, 20]:
            break
        print("⚠️ Hanya boleh 16, 18, atau 20 lbs.")

    print("\nMasukkan skor 5–12 pertemuan terakhir (maks 180 per sesi):")
    scores = []
    for i in range(1, 13):
        v = input(f" Skor pertemuan ke-{i} (kosong untuk berhenti): ").strip()
        if not v:
            break
        val = float(v)
        scores.append(val)

    if len(scores) < 5:
        print("\n❌ Minimal 5 skor diperlukan. Jalankan ulang.")
    else:
        hasil, rata_awal, cnt_baik = rekomendasi_busur(
            scores, tinggi_badan, pushup, situp, plank, wallsit, gender,
            tinggi_dipakai, berat_dipakai, top_n=5
        )
        kat_akhir = kategori_potensi(rata_awal)

        print(f"\n{name} — Rata-rata skor per panah awal: {rata_awal:.2f}")
        print(f"🏹 (Busur {tinggi_dipakai}\" / {berat_dipakai} lbs)\n")

        print("🧍 Kategori Fisik:")
        kat_list = [
            kategori_fisik(pushup, 40, 30, gender),
            kategori_fisik(situp, 40, 30, gender),
            kategori_fisik(plank, 100, 80, gender),
            kategori_fisik(wallsit, 100, 80, gender)
        ]
        print(f"• Push-Up : {kat_list[0]}")
        print(f"• Sit-Up : {kat_list[1]}")
        print(f"• Plank : {kat_list[2]}")
        print(f"• Wall-Sit : {kat_list[3]}\n")

        cnt_baik = kat_list.count("baik")
        cnt_kurang = kat_list.count("kurang")

        if cnt_baik >= 3:
            eval_fisik = 'Sangat Baik'
        elif cnt_kurang >= 1:
            eval_fisik = 'Baik'
        elif cnt_kurang >= 3:
            eval_fisik = 'Sangat Kurang'
        else:
            eval_fisik = 'Cukup'

        print(f"💪 Evaluasi Fisik Keseluruhan: {eval_fisik}\n")

        print("🎯 Rekomendasi Busur (Tinggi\", Berat lbs, Prediksi Skor/Anak Panah, Presisi):")
        for _, r in hasil.iterrows():
            pr = round(r['Prediksi'], 4)
            presisi = hitung_akurasi(pr, rata_awal)
            print(f"• {int(r['TinggiBusur'])}\" / {int(r['BeratBusur'])} lb ⇒ "
                  f"Skor rata-rata {pr:.2f} (Presisi: {presisi:.2f}%)")

        print(f"\n📊 {kat_akhir}")

        if kat_akhir == 'High Potential Archer':
            if cnt_baik >= 3:
                print("\n✅ Direkomendasikan memilih berat busur **26–30 lbs**")
            elif cnt_baik >= 2:
                print("\n✅ Direkomendasikan memilih berat busur **22–26 lbs**")
            else:
                print("\n✅ Direkomendasikan memilih berat busur **20–22 lbs**")

        elif kat_akhir == 'Average Archer':
            if cnt_baik >= 3:
                print("\n✅ Direkomendasikan memilih berat busur **22–26 lbs**")
            elif cnt_baik >= 2:
                print("\n✅ Direkomendasikan memilih berat busur **20–24 lbs**")
            else:
                print("\n🔁 Tingkatkan latihan fisik untuk hasil optimal!")

        else:  # Low Potential Archer
            print("\n🔁 Tingkatkan latihan dan evaluasi fisik lebih lanjut.")
