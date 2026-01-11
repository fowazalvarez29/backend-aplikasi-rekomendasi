from flask import Flask, request, jsonify
from pathlib import Path
from flask import send_file, abort
from flask_cors import CORS
import rekomendasi  # impor file rekomendasi.py kamu
import pandas as pd

app = Flask(__name__)
CORS(app)  # biar bisa diakses dari frontend Vue

@app.route('/predict', methods=['POST'])
def predict():
    try:
        # Ambil data JSON dari frontend
        data = request.get_json()

        nama = data.get('nama')
        gender = data.get('gender')
        tinggi_badan = float(data.get('tinggi'))
        pushup = int(data.get('pushUp'))
        situp = int(data.get('sitUp'))
        plank = int(data.get('plank'))
        wallsit = int(data.get('wallSit'))
        tinggi_dipakai = int(float(data.get("tinggiBusur") or 0))
        berat_dipakai = int(float(data.get("beratBusur") or 0))
        scores = list(map(float, data.get('scores', [])))

        # Jalankan fungsi dari rekomendasi.py
        hasil_df, rata_awal, cnt_baik = rekomendasi.rekomendasi_busur(
            scores, tinggi_badan, pushup, situp, plank, wallsit,
            gender, tinggi_dipakai, berat_dipakai, top_n=5
        )

        # Hitung kategori & presisi
        kategori_fisik = [
            rekomendasi.kategori_fisik(pushup, 40, 30, gender),
            rekomendasi.kategori_fisik(situp, 40, 30, gender),
            rekomendasi.kategori_fisik(plank, 100, 80, gender),
            rekomendasi.kategori_fisik(wallsit, 100, 80, gender),
        ]

        kategori_potensi = rekomendasi.kategori_potensi(rata_awal)

        # Siapkan data hasil untuk frontend (tanpa Selisih, tambah Presisi)
        hasil_list = []
        for _, row in hasil_df.iterrows():
            presisi = rekomendasi.hitung_akurasi(row["Prediksi"], rata_awal)
            hasil_list.append({
                "TinggiBusur": int(row["TinggiBusur"]),
                "BeratBusur": int(row["BeratBusur"]),
                "Prediksi": round(float(row["Prediksi"]), 2),
                "Presisi": presisi
            })

        # Bentuk respons JSON
        response = {
            "nama": nama,
            "avgScore": round(rata_awal, 2),
            "kategoriFisik": kategori_fisik,
            "kategori": kategori_potensi,
            "rekomendasi": hasil_list
        }

        response["tinggiBusur"] = tinggi_dipakai
        response["beratBusur"] = berat_dipakai

        return jsonify(response), 200

    except Exception as e:
        print("❌ ERROR:", str(e))
        return jsonify({"error": str(e)}), 500


 
# =====================  ENDPOINT BARU UNTUK UPLOAD EXCEL  =====================       

@app.route('/predict-excel', methods=['POST'])
def predict_excel():
    try:
        file = request.files['file']
        df = pd.read_excel(file)

        df.columns = df.columns.str.strip()

        required_cols = [
            'Nama', 'Gender', 'Tinggi',
            'Push-Up', 'Sit-Up', 'Plank', 'Wall-Sit',
            'Tinggi-Busur', 'Berat-Busur'
        ]

        skor_cols = [f"Sesi{i}" for i in range(1, 13)]

        for col in required_cols:
            if col not in df.columns:
                return jsonify({"error": f"Kolom '{col}' tidak ditemukan di Excel!"}), 400

        hasil_list = []

        # ==============================
        # LOOP TIAP PESERTA
        # ==============================
        for _, row in df.iterrows():

            # Ambil skor sesi
            scores = []
            for col in skor_cols:
                if col in df.columns and not pd.isna(row[col]):
                    scores.append(float(row[col]))

            if len(scores) < 5:
                return jsonify({
                    "error": f"Minimal 5 skor sesi diperlukan! Baris: {row['Nama']}"
                }), 400

            tinggi = int(float(row['Tinggi-Busur']))
            berat = int(float(row['Berat-Busur']))

            # Jalankan model rekomendasi
            rekom, rata, cnt_baik = rekomendasi.rekomendasi_busur(
                scores,
                float(row['Tinggi']),
                int(float(row['Push-Up'])),
                int(float(row['Sit-Up'])),
                int(float(row['Plank'])),
                int(float(row['Wall-Sit'])),
                str(row['Gender']).strip(),
                tinggi,
                berat,
                top_n=5
            )

            kategori_fisik = [
                rekomendasi.kategori_fisik(int(float(row['Push-Up'])), 40, 30, str(row['Gender']).strip()),
                rekomendasi.kategori_fisik(int(float(row['Sit-Up'])), 40, 30, str(row['Gender']).strip()),
                rekomendasi.kategori_fisik(int(float(row['Plank'])), 100, 80, str(row['Gender']).strip()),
                rekomendasi.kategori_fisik(int(float(row['Wall-Sit'])), 100, 80, str(row['Gender']).strip()),
            ]


            kategori_potensi = rekomendasi.kategori_potensi(rata)

            # Rekomendasi busur top_n
            hasil_rekom = []
            for _, r in rekom.iterrows():
                presisi = rekomendasi.hitung_akurasi(r["Prediksi"], rata)
                hasil_rekom.append({
                    "TinggiBusur": int(r["TinggiBusur"]),
                    "BeratBusur": int(r["BeratBusur"]),
                    "Prediksi": round(float(r["Prediksi"]), 2),
                    "Presisi": presisi
                })

            # FINAL OUTPUT PER PESERTA
            hasil_list.append({
                "Nama": row["Nama"],
                "avgScore": round(rata, 2),
                "kategoriFisik": kategori_fisik,
                "kategori": kategori_potensi,
                "rekomendasi": hasil_rekom,
                "TinggiBusur": tinggi,
                "BeratBusur": berat
            })

        return jsonify(hasil_list), 200

    except Exception as e:
        print("❌ ERROR:", str(e))
        return jsonify({"error": str(e)}), 500

#--- untuk download excel ---

@app.route('/template-excel', methods=['GET'])
def template_excel():
    # path relatif terhadap file app.py
    base = Path(__file__).resolve().parent
    file_path = base / "files" / "Template_Data_Peserta_Panah.xlsx"   # <--- taruh file di folder backend/files/

    # cek dulu apakah file ada
    if not file_path.exists():
        # debug: print lokasi yang dicari
        print("DEBUG: looking for template at:", file_path)
        return abort(404, description=f"Template not found: {file_path}")

    return send_file(
        str(file_path),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="Template_Data_Peserta_Panah.xlsx"
    )



# if __name__ == '__main__':
#     app.run(debug=True)

if __name__ == '__main__':
    import os
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

