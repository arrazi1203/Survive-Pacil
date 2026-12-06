# -*- coding: utf-8 -*-
"""
KIAMAT PACIL - Simulasi kehidupan mahasiswa & literasi keuangan (Tugas Akhir DDP1)

Cara menjalankan:
    python kiamat_pacil.py              -> GUI (tkinter)
    python kiamat_pacil.py --terminal   -> versi terminal (prototipe)

Struktur file (supaya tim mudah membagi kerja):
    1. KONFIGURASI   : angka-angka yang masih boleh disepakati/diubah tim.
    2. DATA CERITA   : intro, event tetap, 12 kartu event acak (tinggal edit dialog/angka).
    3. ENGINE        : class Game (status pemain, aturan, ending). Tidak bergantung GUI.
    4. GUI           : class AplikasiGUI (tkinter).
    5. TERMINAL      : versi teks sederhana.

Catatan: IP simulasi = akademik / 25 (maks 4,00) BUKAN perhitungan IP resmi kampus.
"""

import random
import sys

# =====================================================================
# 1. KONFIGURASI
# =====================================================================
UANG_AWAL = 2_000_000
KESEHATAN_AWAL = 80
KEBAHAGIAAN_AWAL = 70
AKADEMIK_AWAL = 70
BIAYA_MAKAN_DASAR = 20_000
TOTAL_HARI = 30

# False = pemain hanya melihat biaya (uang) sebelum memilih, dampak bar baru terlihat sesudahnya.
# True  = dampak semua bar ditampilkan di tombol (lebih mudah, kurang "kejutan").
TAMPILKAN_EFEK_PILIHAN = False

FASE = [
    (1, 7, "Minggu Pertama"),
    (8, 14, "Minggu Kedua"),
    (15, 21, "Minggu Ketiga"),
    (22, 30, "Akhir Bulan"),
]


def rp(n):
    return "Rp" + f"{int(n):,}".replace(",", ".")


# =====================================================================
# 2. DATA CERITA
# =====================================================================
# pembicara None = teks latar / arahan panggung
INTRO = [
    ("Narator", "Selamat! Kamu resmi menjadi mahasiswa Fakultas Ilmu Komputer Universitas Indonesia."),
    ("Narator", "Tempat tugas datang tanpa henti, deadline terasa lebih cepat daripada waktu tidur, "
                "dan kuis Kalkulus selalu punya cara untuk mengejutkanmu."),
    ("Narator", "Kamu akan menjalani 30 hari sebagai seekor Panda, mahasiswa Pacil yang baru saja "
                "menerima uang saku bulanan."),
    ("Panda", "Bulan ini gue pasti bisa hidup hemat, rajin belajar, tidur cukup, dan masih sempat nongkrong!"),
    ("Narator", "Terdengar mudah, bukan?"),
    (None, "Sayangnya... kamu belum tahu apa yang akan terjadi selama 30 hari ke depan."),
]

CARA_MAIN = (
    "Kamu adalah Panda, mahasiswa Pacil. Bertahan 30 hari dengan uang saku Rp1.200.000.\n\n"
    "UANG         : habis untuk makan, hiburan, transportasi, dan kejadian tak terduga.\n"
    "KESEHATAN    : turun karena begadang/kelelahan, naik dengan makan dan istirahat.\n"
    "                      Kalau mencapai 0, Panda tumbang.\n"
    "KEBAHAGIAAN  : naik lewat teman dan self-reward, turun bila terlalu tertekan.\n"
    "AKADEMIK     : naik saat belajar/mengerjakan tugas, turun bila kuliah diabaikan.\n\n"
    "Setiap hari ada satu kejadian utama. Pilih salah satu jawaban; dampaknya\n"
    "terlihat setelah kamu memilih. Di hari tanpa kejadian makan, biaya makan dasar\n"
    f"{rp(BIAYA_MAKAN_DASAR)} dipotong otomatis. Pilihan yang melebihi saldo tidak bisa dipilih."
)

AMBIEN = [
    "Pagi berlalu dengan kuliah seperti biasa. Makan dan kebutuhan dasar sudah beres.",
    "Hari ini Panda sudah kuliah, sudah makan, dan sudah mengecek ponsel berkali-kali.",
    "Kelas selesai tanpa drama. Setidaknya, sampai sekarang.",
]


def O(label, hasil, uang=0, kes=0, keb=0, aka=0, kuis=None):
    """Satu pilihan. uang = biaya (positif = mengurangi saldo)."""
    return {"label": label, "hasil": hasil, "uang": uang, "kes": kes,
            "keb": keb, "aka": aka, "kuis": kuis}


def E(kode, judul, kategori, waktu, baris, opsi=None, ganti_makan=False, opsi_fn=None):
    """Satu event. ganti_makan=True berarti event ini MENGGANTIKAN biaya makan dasar."""
    return {"kode": kode, "judul": judul, "kategori": kategori, "waktu": waktu,
            "baris": baris, "opsi": opsi or [], "ganti_makan": ganti_makan, "opsi_fn": opsi_fn}


# ---------- Event mingguan SCELE (template yang sama, topik beda) ----------
def event_scele(hari, topik):
    return E(
        f"scele{hari}", f"Tugas Besar SCELE - Minggu {hari // 7}", "Akademik", "20.00",
        [(None, "20.00. Panda membuka laptop; notifikasi pengumpulan tugas muncul."),
         ("SCELE", f"Pengingat: tenggat {topik} besok pukul 23.59."),
         ("Panda", "Baru juga kemarin gue ngerjain tugas. Kok SCELE sudah manggil lagi?")],
        [O("Kerjakan sekarang sampai beres", "Tugas selesai. Panda boleh bernapas sebentar.",
           aka=12, kes=-8, keb=-4),
         O("Tunda, malam ini istirahat dulu", "Malam ini tenang. Besok mungkin notifikasinya tidak setenang ini.",
           kes=6, keb=6, aka=-9)])


# ---------- Hari 5: hasil bergantung pada persiapan_kuis ----------
def opsi_kuis(game):
    k = game.persiapan_kuis
    if k == 2:
        o = O("Kerjakan kuis", "“Wah, yang semalam dibahas keluar!” Belajar bareng ternyata ada hasilnya.",
              aka=10, keb=4)
    elif k == 1:
        o = O("Kerjakan kuis", "“Masih ada yang susah, tapi setidaknya gue bisa mulai.”", aka=7)
    else:
        o = O("Kerjakan kuis", "“Ini integral atau surat perpisahan?” Panda pulang dengan wajah pucat.",
              aka=-10, keb=-6)
    return [o]


EVENT_TETAP = {
    1: E("hari1", "Transfer dari Ibu", "Keuangan", "07.00 / 12.00",
         [(None, "07.00. Kamar kos Panda. Notifikasi ponsel menyala dua kali."),
          ("M-banking", "Transfer masuk sebesar Rp1.200.000."),
          ("Ibu", "Ibu sudah kirim uang bulanan, ya, Nak. Dipakai baik-baik. Jangan lupa makan yang benar."),
          ("Panda", "Siap, Bu! Bulan ini gue bakal jadi mahasiswa paling hemat se-Pacil."),
          (None, "12.00. Saat istirahat kuliah, Panda harus memutuskan makan siang.")],
         [O("Makan hemat di sekitar kampus",
            "Perut kenyang. Rekening aman. Ini baru namanya awal bulan yang bertanggung jawab.",
            uang=20_000, kes=5, keb=2),
          O("Makan enak buat merayakan gajian",
            "Baru hari pertama, tapi Panda sudah merasa seperti sultan. Semoga tidak menyesal.",
            uang=50_000, kes=7, keb=10)],
         ganti_makan=True),

    4: E("hari4", "Ajakan Belajar Bareng", "Akademik", "15.00",
         [(None, "15.00. Ponsel Panda bergetar; pesan dari teman sekelas."),
          ("Teman", "Besok kuis Kalkulus! Mau belajar bareng di kafe, belajar di kos, atau... pasrah?"),
          ("Panda", "Kalau integral bisa masuk ke otak lewat Wi-Fi, gue udah beli paket data.")],
         [O("Belajar bareng di kafe", "Mahal dikit, tapi belajar bareng bikin rumus mulai masuk akal.",
            uang=35_000, aka=12, keb=5, kuis=2),
          O("Belajar mandiri di kos", "Hening, fokus, dan nggak perlu bayar minuman kafe.",
            aka=10, keb=-2, kuis=1),
          O("Nanti aja, rebahan dulu", "Gue percaya diri. Itu masalah buat Panda besok.",
            aka=-8, keb=8, kuis=0)]),

    5: E("hari5", "Kuis Kalkulus", "Akademik", "08.00",
         [(None, "08.00. Ruang kelas. Dosen membagikan soal kuis."),
          ("Dosen", "Silakan mulai. Waktu pengerjaan 45 menit."),
          ("Panda", "Tuhan, semoga yang keluar bukan soal dari dimensi lain.")],
         opsi_fn=opsi_kuis),

    7: event_scele(7, "latihan Matdis"),
    14: event_scele(14, "debug DDP"),
    21: event_scele(21, "laporan PSD"),
    28: event_scele(28, "tugas kelompok"),

    15: E("hari15", "Krisis Pertengahan Bulan", "Akademik / Organisasi", "20.00",
          [(None, "20.00. Panda hendak tidur. Dua notifikasi grup datang bersamaan."),
           ("Grup DDP1", "Guys, reminder tugas kelompok dikumpulkan besok jam 23.59!"),
           ("Grup Panitia", "Besok rapat persiapan acara, ya. Ditunggu semua!"),
           ("Panda", "Tugas butuh gue. Panitia butuh gue. Panda yang asli cuma satu.")],
          [O("Prioritaskan tugas kelompok", "Tugas kelompok aman, walau Panda harus mengorbankan waktu santai.",
             aka=12, kes=-5, keb=-4),
           O("Datang rapat, kerjakan tugas setelahnya",
             "Ketemu teman-teman seru, tapi deadline menatap Panda dari kejauhan.",
             keb=10, kes=-7, aka=-8)]),

    30: E("hari30", "Hari Penghakiman", "Makanan / Sosial", "07.00",
          [(None, "07.00. Kalender berganti menjadi HARI 30/30. Ponsel bergetar."),
           ("Narator", "Akhirnya hari ke-30. Panda telah melewati kelas, kuis, tugas, ajakan nongkrong, dan godaan diskon."),
           ("Teman", "Hari terakhir nih! Gas makan bareng buat ngerayain!"),
           ("Panda", "Boleh. Tapi gue perlu tanya saldo rekening dulu, masih kuat apa nggak.")],
          [O("Ikut makan bersama teman", "Makan bareng sukses. Panda membuka m-banking dengan satu mata tertutup.",
             uang=50_000, keb=12, kes=5),
           O("Rayakan sederhana di kos", "Nggak harus mahal untuk merayakan berhasil bertahan.",
             uang=15_000, keb=6, kes=5)],
          ganti_makan=True),
}

# ---------- 12 kartu event acak ----------
KARTU = {
    1: E("k01", "Kancil Penuh!", "Makanan / sekitar UI", "12.00",
         [(None, "12.00 - Kancil. Semua kursi penuh. Panda melihat antrean, lalu melihat perut sendiri."),
          ("Panda", "Kancil penuh? Perut gue nggak bisa booking kursi, nih?")],
         [O("Cari makan di Dallas", "Perjalanan sebentar, perut selamat, dompet masih aman.", uang=20_000, kes=5, keb=3),
          O("Makan di luar kampus", "Agak mahal, tapi akhirnya Panda mendapat meja dan ketenangan.", uang=40_000, kes=7, keb=9),
          O("Makan bekal/roti sederhana", "Sederhana, tapi cukup untuk lanjut kelas.", uang=12_000, kes=3, keb=1)],
         ganti_makan=True),
    2: E("k02", "Diskon 50%, Ongkir 100% Terasa", "Makanan / keuangan", "12.00",
         [(None, "12.00 - Notifikasi promo muncul saat Panda merasa lapar."),
          ("Panda", "Promo 50 persen, total bayarnya kok masih bikin nyesek?")],
         [O("Pesan makanan promo", "Makanan sampai dengan selamat. Saldo Panda tidak ikut bahagia.", uang=42_000, kes=5, keb=12),
          O("Beli makan hemat", "Kadang diskon terbesar adalah pengeluaran yang berhasil dihindari.", uang=15_000, kes=5, keb=2)],
         ganti_makan=True),
    3: E("k03", "Ajakan Nongkrong: “Cuma Minum Kok”", "Sosial / keuangan", "15.00",
         [(None, "15.00 - Teman mengajak geser selepas kelas."),
          ("Teman", "Ayo nongkrong! Cuma beli minum doang, serius.")],
         [O("Ikut nongkrong", "Memori baru terbentuk; mutasi rekening ikut bertambah.", uang=55_000, keb=15, kes=-3),
          O("Pulang dan bereskan catatan", "Dompet aman. Panda cuma harus tahan melihat story teman-temannya.", aka=7, keb=-4)]),
    4: E("k04", "Laptop Memilih Pensiun Dini", "Akademik / keuangan", "20.00",
         [(None, "20.00 - Laptop Panda freeze saat tugas belum tersimpan."),
          ("Panda", "Tolong jangan mati sekarang. Gue belum nge-save!")],
         [O("Bawa ke servis", "Laptop hidup lagi. Saldo Panda sekarang butuh pertolongan.", uang=150_000, aka=10, keb=-5),
          O("Pinjam laptop teman dulu", "Masih bisa mengerjakan tugas, meskipun harus menyesuaikan diri.", aka=5, keb=-6)]),
    5: E("k05", "Kuis Dadakan: Plot Twist Semester", "Akademik", "08.00",
         [(None, "08.00 - Dosen mengumumkan kuis singkat sebelum materi dimulai."),
          ("Panda", "Singkat buat dosen, panjang buat perjuangan batin gue.")],
         [O("Kerjakan dengan serius", "Panda mengerahkan semua rumus yang masih tersisa di kepala.", aka=12, kes=-5, keb=-5),
          O("Kerjakan sebisanya", "Nggak semuanya terjawab, tapi Panda nggak panik berlebihan.", aka=-5, keb=3)]),
    6: E("k06", "Rapat Lagi, Rapat Lagi", "Organisasi / sosial", "15.00",
         [(None, "15.00 - Grup kepanitiaan kembali ramai."),
          ("Panda", "Katanya nambah relasi. Yang nambah kok kalender rapat gue?")],
         [O("Datang rapat", "Panda ketemu teman-teman, walau tugas masih menunggu.", keb=10, kes=-8, aka=-5),
          O("Izin dan fokus belajar", "Tugas maju selangkah. FOMO datang setengah langkah.", aka=10, keb=-4)]),
    7: E("k07", "Volunteer OH Fasilkom", "Kegiatan kampus", "15.00",
         [(None, "15.00 - Seorang teman meminta bantuan untuk kepanitiaan kegiatan kampus."),
          ("Teman", "Bantu sebentar dong. Seru kok acaranya!")],
         [O("Ikut bantu jadi volunteer", "Dapat teman dan pengalaman baru, tapi tugas di kos belum berkurang.", keb=14, kes=-8, aka=-8),
          O("Tidak ikut, kerjakan tugas", "Panda memilih menuntaskan prioritas hari itu.", aka=12, keb=-4)]),
    8: E("k08", "Satu Match Lagi, Janji", "Self-reward", "20.00",
         [(None, "20.00 - Panda selesai kuliah dan ingin mabar sebelum tidur."),
          ("Panda", "Satu match terakhir. Kalimat yang selalu berbahaya.")],
         [O("Mabar sampai puas", "Rank naik. Jam tidur Panda menurun drastis.", keb=15, kes=-10, aka=-7),
          O("Main sebentar, lalu tidur", "Ternyata satu match memang bisa berarti satu match.", keb=7, kes=6)]),
    9: E("k09", "Tubuh Mengajukan Cuti", "Kesehatan", "07.00",
         [(None, "07.00 - Panda bangun dengan tubuh pegal setelah beberapa hari sibuk."),
          ("Panda", "Kayaknya baterai Panda tinggal tiga persen.")],
         [O("Tetap ikut aktivitas seharian", "Kelas terlewati, tapi Panda makin kelelahan.", aka=8, kes=-12, keb=-5),
          O("Izin dan beristirahat", "Panda memilih pulih agar bisa aktif lagi besok.", kes=15, aka=-5, keb=4)]),
    10: E("k10", "Bus Kuning, Jangan PHP!", "Transportasi", "07.00",
          [(None, "07.00 - Panda kesiangan; kelas mulai sebentar lagi."),
           ("Panda", "Kalau bus datang sekarang, kita masih bisa selamat.")],
          [O("Pesan ojek online", "Panda sampai tepat waktu. Rekening sedikit terpotong.", uang=18_000, aka=8, keb=3),
           O("Tunggu transportasi kampus", "Ongkos hemat, tetapi Panda harus mengejar waktu masuk kelas.", aka=-5, kes=-3)]),
    11: E("k11", "Deadline 23.59", "Akademik", "20.00",
          [(None, "20.00 - Notifikasi SCELE: pengumpulan tugas tinggal beberapa jam."),
           ("Panda", "Kenapa error paling setia muncul pas deadline?")],
          [O("Fokus debug sampai selesai", "23.58. Submitted! Laptop selamat, mata Panda belum tentu.", aka=15, kes=-12, keb=-6),
           O("Kerjakan semampunya, lalu tidur", "Panda bisa bangun lebih segar, meski tugas tidak maksimal.", aka=-8, kes=8, keb=3)]),
    12: E("k12", "Self-Reward Setelah Pekan Berat", "Self-reward / keuangan", "20.00",
          [(None, "20.00 - Panda ingin merayakan seminggu penuh tugas dan kelas."),
           ("Panda", "Gue pantas self-reward. Tapi dompet gue punya opini lain.")],
          [O("Makan enak dan hiburan berbayar", "Hari menyenangkan! Mutasi saldo menyusul setelahnya.", uang=90_000, keb=20, kes=7),
           O("Film gratis dan camilan di kos", "Cukup bahagia, tanpa harus menguras uang bulanan.", uang=15_000, keb=9, kes=10)]),
}

# Hari random -> kartu yang cocok dengan tema hari tsb (tabel Phase di skrip)
PREFERENSI = {
    2: [1, 2], 3: [3, 10], 6: [6, 7, 8, 12],
    8: [1, 2], 9: [2, 12, 4], 10: [5, 11, 4], 11: [3, 6], 12: [7, 6], 13: [9],
    16: [4, 12, 2], 17: [5, 11], 18: [7, 6], 19: [9], 20: [3, 8, 12],
    22: [1, 2], 23: [10], 24: [5, 11], 25: [2, 12, 4], 26: [8, 12], 27: [9],
    29: list(range(1, 13)),
}

RESPONS_PER_EVENT = {
    "hari1": [
        "Lumayan, bisa kenyang tanpa ngeluarin uang yang banyak"
        "Damn enak bangett, tapi uangnya harus hemat nih sampai akhir bulan..."
    ],
    "k01": [
        "Masih ada kantin dallas, jadi aman lah"
        "Makan di luar kampus boleh juga, asal nggak tiap hari.",
        "Bekal sederhana juga cukup. Yang penting kenyang!"
    ],
    "k02": [
        "Katanya diskon, tapi saldonya jadi ngurang banyak yah..."
        "Untung nggak tergoda promo. Dompet masih aman"
    ]
}

ENDING = {
    "tumbang": ("PANDA TUMBANG", "Tugas bisa dikejar, tubuh perlu dijaga."),
    "kiamat": ("KIAMAT PACIL", "Saldo nol. Kalender masih jalan."),
    "academic": ("ACADEMIC WEAPON", "Nilai tinggi, waktu tidur dicari."),
    "seimbang": ("PANDA SEIMBANG", "Berhasil bertahan tanpa melupakan diri."),
    "survivor": ("SURVIVOR PACIL", "Nggak sempurna, tapi berhasil sampai akhir bulan."),
}


# =====================================================================
# 3. ENGINE
# =====================================================================
def fase_hari(hari):
    for no, (a, b, nama) in enumerate(FASE, start=1):
        if a <= hari <= b:
            return no, nama
    return len(FASE), FASE[-1][2]


def format_delta(d):
    bagian = []
    if d["uang"]:
        bagian.append(f"Uang {'+' if d['uang'] > 0 else '-'}{rp(abs(d['uang']))}")
    for kunci, nama in (("kes", "Kesehatan"), ("keb", "Kebahagiaan"), ("aka", "Akademik")):
        if d[kunci]:
            bagian.append(f"{nama} {d[kunci]:+d}")
    return "  |  ".join(bagian) if bagian else "Tidak ada perubahan"


def format_efek(o):
    d = {"uang": -o["uang"], "kes": o["kes"], "keb": o["keb"], "aka": o["aka"]}
    return format_delta(d)


class Game:
    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.reset()

    def reset(self):
        self.hari = 1
        self.uang = UANG_AWAL
        self.kes = KESEHATAN_AWAL
        self.keb = KEBAHAGIAAN_AWAL
        self.aka = AKADEMIK_AWAL
        self.persiapan_kuis = 0          # 0/1/2, diatur Hari 4, dibaca Hari 5
        self.total_keluar = 0
        self.kartu_kemarin = None
        self.kartu_dipakai = set()
        self.event = None
        self.sudah_pilih = False
        self.selesai = False             # True jika hari 30 selesai / Panda tumbang
        self.tumbang = False

    # ---------- pemilihan event ----------
    def mulai_hari(self):
        h = self.hari
        self.sudah_pilih = False
        if h in EVENT_TETAP:
            self.event = EVENT_TETAP[h]
            self.kartu_kemarin = None
            return self.event
        pref = PREFERENSI.get(h, list(KARTU))
        kandidat = [k for k in pref if k != self.kartu_kemarin]
        if not kandidat:
            kandidat = [k for k in KARTU if k != self.kartu_kemarin]
        baru = [k for k in kandidat if k not in self.kartu_dipakai]
        pilihan = self.rng.choice(baru or kandidat)
        self.kartu_kemarin = pilihan
        self.kartu_dipakai.add(pilihan)
        self.event = KARTU[pilihan]
        return self.event

    def teks_ambien(self):
        if self.event["waktu"][:5] in ("12.00", "15.00", "20.00"):
            return self.rng.choice(AMBIEN)
        return None

    def daftar_opsi(self):
        ev = self.event
        opsi = ev["opsi_fn"](self) if ev["opsi_fn"] else [dict(o) for o in ev["opsi"]]
        # Jaga agar pemain selalu punya pilihan yang bisa dijalankan.
        if not any(o["uang"] <= self.uang for o in opsi):
            if ev["ganti_makan"]:
                opsi.append(O("Makan seadanya (uang sisa habis)",
                              "Panda makan seadanya. Perut belum benar-benar puas, saldo sudah menyentuh nol.",
                              uang=self.uang, kes=-10, keb=-3))
            else:
                opsi.append(O("Lewati saja (saldo tidak cukup)",
                              "Panda tidak punya cukup uang dan memilih melewatkan kesempatan ini.",
                              keb=-5))
        return opsi

    # ---------- menjalankan pilihan ----------
    def pilih(self, i):
        if self.sudah_pilih:
            raise RuntimeError("Hari ini sudah memilih")
        opsi = self.daftar_opsi()[i]
        if opsi["uang"] > self.uang:
            raise ValueError("Saldo tidak cukup")
        sebelum = (self.uang, self.kes, self.keb, self.aka)
        catatan = []

        self.uang -= opsi["uang"]
        self.total_keluar += opsi["uang"]
        self.kes += opsi["kes"]
        self.keb += opsi["keb"]
        self.aka += opsi["aka"]
        if opsi["kuis"] is not None:
            self.persiapan_kuis = opsi["kuis"]

        # Biaya makan dasar hanya di hari yang BUKAN event makanan (tidak dipotong dua kali)
        if not self.event["ganti_makan"]:
            if self.uang >= BIAYA_MAKAN_DASAR:
                self.uang -= BIAYA_MAKAN_DASAR
                self.total_keluar += BIAYA_MAKAN_DASAR
                catatan.append(f"Biaya makan dasar hari ini: {rp(BIAYA_MAKAN_DASAR)}")
            else:
                self.total_keluar += self.uang
                self.uang = 0
                self.kes -= 10
                catatan.append("Saldo tidak cukup untuk makan dasar: uang Rp0, Kesehatan -10")

        self.kes = max(0, min(100, self.kes))
        self.keb = max(0, min(100, self.keb))
        self.aka = max(0, min(100, self.aka))
        self.uang = max(0, self.uang)

        delta = {"uang": self.uang - sebelum[0], "kes": self.kes - sebelum[1],
                 "keb": self.keb - sebelum[2], "aka": self.aka - sebelum[3]}
        self.sudah_pilih = True
        self.tumbang = self.kes <= 0
        self.selesai = self.tumbang or self.hari >= TOTAL_HARI
        return {"hasil": opsi["hasil"], "delta": delta, "catatan": catatan}

    def lanjut(self):
        if not self.sudah_pilih or self.selesai:
            return False
        self.hari += 1
        return True

    # ---------- tampilan & rapor ----------
    def suasana(self):
        if self.kes <= 0:
            return "tumbang"
        if self.kes < 40:
            return "lelah"
        if self.keb < 35:
            return "sedih"
        if self.keb >= 60:
            return "senang"
        return "biasa"

    def kode_ending(self):
        if self.kes <= 0:
            return "tumbang"
        if self.uang == 0 and self.kes < 35:
            return "kiamat"
        if self.aka >= 85 and (self.kes < 45 or self.keb < 35):
            return "academic"
        if self.uang >= 100_000 and self.kes >= 50 and self.keb >= 50 and self.aka >= 70:
            return "seimbang"
        return "survivor"

    def tips(self):
        if self.uang < 100_000:
            return "Sisihkan dana untuk kebutuhan mendadak sebelum membelanjakan sisanya."
        if self.keb < 50:
            return "Self-reward tidak harus mahal: film di kos pun bisa mengisi ulang semangat."
        return "Catat pengeluaran kecil yang berulang; di situlah uang bulanan sering menghilang."

    def rapor(self):
        kode = self.kode_ending()
        nama, dialog = ENDING[kode]
        return {"kode": kode, "ending": nama, "dialog": dialog, "hari": self.hari,
                "saldo": self.uang, "pengeluaran": self.total_keluar,
                "kes": self.kes, "keb": self.keb, "aka": self.aka,
                "ip": min(4.0, self.aka / 25), "tips": self.tips()}


# =====================================================================
# 4. GUI (tkinter)
# =====================================================================
try:
    import tkinter as tk
    from tkinter import messagebox
    ADA_TK = True
except Exception:  # tkinter tidak terpasang
    ADA_TK = False

BG = "#1e1b2e"
PANEL = "#2a2640"
PANEL2 = "#332e4f"
TEKS = "#f2efe9"
REDUP = "#9a95b5"
AKSEN = "#f4b942"
W_UANG, W_KES, W_KEB, W_AKA = "#58c4a0", "#e5586e", "#f7c948", "#5aa9e6"


def gambar_panda(c, mood, lebar=220, tinggi=270):
    c.delete("all")
    cx = lebar // 2
    k = "#222222"
    c.create_oval(cx - 62, 150, cx + 62, 262, fill="white", outline=k, width=3)       # badan
    c.create_oval(cx - 92, 158, cx - 48, 218, fill=k, outline=k)                        # lengan
    c.create_oval(cx + 48, 158, cx + 92, 218, fill=k, outline=k)
    c.create_oval(cx - 78, 22, cx - 34, 66, fill=k, outline=k)                          # telinga
    c.create_oval(cx + 34, 22, cx + 78, 66, fill=k, outline=k)
    c.create_oval(cx - 72, 40, cx + 72, 172, fill="white", outline=k, width=3)          # kepala
    c.create_oval(cx - 52, 80, cx - 18, 122, fill=k, outline=k)                         # bercak mata
    c.create_oval(cx + 18, 80, cx + 52, 122, fill=k, outline=k)
    for sisi in (-1, 1):
        ex = cx + sisi * 35
        if mood == "tumbang":
            c.create_line(ex - 8, 94, ex + 8, 110, fill="white", width=3)
            c.create_line(ex - 8, 110, ex + 8, 94, fill="white", width=3)
        elif mood == "lelah":
            c.create_line(ex - 9, 103, ex + 9, 103, fill="white", width=3)
        else:
            c.create_oval(ex - 8, 94, ex + 8, 110, fill="white", outline="white")
            c.create_oval(ex - 4, 98, ex + 4, 106, fill=k, outline=k)
    c.create_oval(cx - 9, 124, cx + 9, 137, fill=k, outline=k)                          # hidung
    if mood == "senang":
        c.create_arc(cx - 20, 126, cx + 20, 160, start=200, extent=140, style="arc", outline=k, width=3)
    elif mood == "sedih":
        c.create_arc(cx - 18, 146, cx + 18, 176, start=20, extent=140, style="arc", outline=k, width=3)
    elif mood in ("lelah", "tumbang"):
        c.create_line(cx - 12, 150, cx + 12, 150, fill=k, width=3)
    else:
        c.create_arc(cx - 14, 130, cx + 14, 154, start=210, extent=120, style="arc", outline=k, width=3)
    if mood == "lelah":
        c.create_oval(cx + 58, 60, cx + 68, 78, fill="#6ec1ff", outline="")             # keringat
    if mood == "tumbang":
        c.create_text(cx, 12, text="x_x", fill=REDUP, font=("Helvetica", 11, "bold"))


if ADA_TK:
    class Tombol(tk.Label):
        """Tombol berbasis Label supaya warna tampil sama di Windows/macOS/Linux."""

        def __init__(self, master, teks, perintah, aktif=True, anchor="center", wrap=0, lebar=None):
            warna_bg = PANEL2 if aktif else "#25223a"
            warna_fg = TEKS if aktif else "#6d6888"
            opsi = dict(text=teks, font=("Helvetica", 12, "bold"), bg=warna_bg, fg=warna_fg,
                        padx=16, pady=9, anchor=anchor, justify="left" if anchor == "w" else "center",
                        cursor="hand2" if aktif else "arrow")
            if wrap:
                opsi["wraplength"] = wrap
            if lebar:
                opsi["width"] = lebar
            super().__init__(master, **opsi)
            self._aktif = aktif
            self._perintah = perintah
            self._bg = warna_bg
            if aktif:
                self.bind("<Button-1>", lambda e: self._perintah())
                self.bind("<Enter>", lambda e: self.config(bg=AKSEN, fg="#1e1b2e"))
                self.bind("<Leave>", lambda e: self.config(bg=self._bg, fg=TEKS))

    class AplikasiGUI:
        LEBAR, TINGGI = 980, 700

        def __init__(self):
            self.root = tk.Tk()
            self.root.title("Kiamat Pacil")
            self.root.geometry(f"{self.LEBAR}x{self.TINGGI}")
            self.root.resizable(False, False)
            self.root.configure(bg="#000000")
            self.game = Game()
            self.kerangka = None
            self.mode = "intro"
            self._token = 0
            self.root.bind("<Button-1>", lambda e: self._klik_intro())
            self.root.bind("<Return>", lambda e: self._klik_intro())
            self.root.bind("<Escape>", lambda e: self._lewati_intro())
            self.tampil_intro()

        def jalankan(self):
            self.root.mainloop()

        def bersihkan(self, bg=BG):
            self._token += 1
            if self.kerangka is not None:
                self.kerangka.destroy()
            self.kerangka = tk.Frame(self.root, bg=bg)
            self.kerangka.pack(fill="both", expand=True)
            return self.kerangka

        # ---------------- INTRO (layar hitam) ----------------
        def tampil_intro(self):
            self.mode = "intro"
            f = self.bersihkan("#000000")
            self.intro_label = tk.Label(f, text="", font=("Helvetica", 21), fg="#000000", bg="#000000",
                                        wraplength=820, justify="center")
            self.intro_label.place(relx=0.5, rely=0.46, anchor="center")
            tk.Label(f, text="Klik / Enter untuk lanjut   •   Esc untuk lewati", fg="#555555",
                     bg="#000000", font=("Helvetica", 10)).place(relx=0.5, rely=0.95, anchor="center")
            self.intro_idx = -1
            self.root.after(600, self._intro_berikutnya)

        def _klik_intro(self):
            if self.mode == "intro":
                self._intro_berikutnya()

        def _lewati_intro(self):
            if self.mode == "intro":
                self.tampil_menu()

        def _intro_berikutnya(self):
            if self.mode != "intro":
                return
            self._token += 1
            token = self._token
            self.intro_idx += 1
            if self.intro_idx >= len(INTRO):
                self.tampil_menu()
                return
            pembicara, teks = INTRO[self.intro_idx]
            self.intro_target = (244, 185, 66) if pembicara == "Panda" else (255, 255, 255)
            self.intro_label.config(text=f"{pembicara}:\n“{teks}”" if pembicara else teks, fg="#000000")
            self._pudar(0, token)

        def _pudar(self, langkah, token):
            if token != self._token:
                return
            n = 12
            r, g, b = (int(v * langkah / n) for v in self.intro_target)
            self.intro_label.config(fg=f"#{r:02x}{g:02x}{b:02x}")
            if langkah < n:
                self.root.after(45, lambda: self._pudar(langkah + 1, token))
            else:
                self.root.after(2800, lambda: self._intro_auto(token))

        def _intro_auto(self, token):
            if token == self._token:
                self._intro_berikutnya()

        # ---------------- MENU ----------------
        def tampil_menu(self):
            self.mode = "menu"
            f = self.bersihkan()
            tk.Label(f, text="WELCOME TO", font=("Helvetica", 18), fg=REDUP, bg=BG).pack(pady=(34, 0))
            tk.Label(f, text="KIAMAT PACIL", font=("Helvetica", 46, "bold"), fg=AKSEN, bg=BG).pack()
            cv = tk.Canvas(f, width=220, height=270, bg=BG, highlightthickness=0)
            cv.pack(pady=4)
            gambar_panda(cv, "biasa")
            Tombol(f, "MULAI", self.mulai_game, lebar=26).pack(pady=5)
            Tombol(f, "CARA MAIN", lambda: messagebox.showinfo("Cara Main", CARA_MAIN), lebar=26).pack(pady=5)
            Tombol(f, "KELUAR", self.root.destroy, lebar=26).pack(pady=5)

        def mulai_game(self):
            self.game = Game()
            self.tampil_hari()

        # ---------------- LAYAR PERMAINAN ----------------
        def _buat_bar(self, parent, nama, warna):
            fr = tk.Frame(parent, bg=PANEL)
            lbl = tk.Label(fr, text=nama, font=("Helvetica", 10, "bold"), fg=TEKS, bg=PANEL)
            lbl.pack(anchor="w")
            cv = tk.Canvas(fr, width=190, height=14, bg="#403b60", highlightthickness=0)
            cv.pack(anchor="w", pady=(2, 0))
            return fr, lbl, cv

        def tampil_hari(self):
            self.mode = "game"
            g = self.game
            g.mulai_hari()
            f = self.bersihkan()

            hud = tk.Frame(f, bg=PANEL)
            hud.pack(fill="x", padx=16, pady=(14, 8))
            self.lbl_hari = tk.Label(hud, text="", font=("Helvetica", 13, "bold"), fg=AKSEN, bg=PANEL)
            self.lbl_hari.grid(row=0, column=0, columnspan=4, sticky="w", padx=14, pady=(10, 4))
            fu = tk.Frame(hud, bg=PANEL)
            fu.grid(row=1, column=0, padx=14, pady=(0, 10), sticky="w")
            tk.Label(fu, text="UANG", font=("Helvetica", 10, "bold"), fg=TEKS, bg=PANEL).pack(anchor="w")
            self.lbl_uang = tk.Label(fu, text="", font=("Helvetica", 17, "bold"), fg=W_UANG, bg=PANEL, width=11, anchor="w")
            self.lbl_uang.pack(anchor="w")
            self.bar = {}
            for kol, (kunci, nama, warna) in enumerate(
                    [("kes", "KESEHATAN", W_KES), ("keb", "KEBAHAGIAAN", W_KEB), ("aka", "AKADEMIK", W_AKA)], start=1):
                fr, lbl, cv = self._buat_bar(hud, nama, warna)
                fr.grid(row=1, column=kol, padx=14, pady=(0, 10), sticky="w")
                self.bar[kunci] = (nama, warna, lbl, cv)

            self.opsi_frame = tk.Frame(f, bg=BG)
            self.opsi_frame.pack(fill="x", padx=16, pady=10)

            body = tk.Frame(f, bg=BG)
            body.pack(fill="both", expand=True, padx=16)
            
            body = tk.Frame(f, bg=BG)
            body.pack(fill="both", expand=True, padx=16)
            self.cv_panda = tk.Canvas(body, width=220, height=270, bg=BG, highlightthickness=0)
            self.cv_panda.pack(side="left", anchor="n", padx=(0, 12))
            kanan = tk.Frame(body, bg=PANEL2)
            kanan.pack(side="left", fill="both", expand=True)
            self.lbl_judul = tk.Label(kanan, text="", font=("Helvetica", 14, "bold"), fg=AKSEN, bg=PANEL2, anchor="w")
            self.lbl_judul.pack(fill="x", padx=16, pady=(10, 0))
            self.teks = tk.Text(kanan, font=("Helvetica", 13), bg=PANEL2, fg=TEKS, wrap="word", relief="flat",
                                padx=16, pady=8, height=11, cursor="arrow", highlightthickness=0, spacing3=4)
            self.teks.pack(fill="both", expand=True)
            self.teks.tag_config("latar", foreground=REDUP, font=("Helvetica", 12, "italic"))
            self.teks.tag_config("nama", foreground=AKSEN, font=("Helvetica", 13, "bold"))
            self.teks.tag_config("hasil", foreground=W_UANG, font=("Helvetica", 13, "bold"))
            self.teks.tag_config("delta", foreground=W_KEB, font=("Courier", 12, "bold"))
            self.teks.tag_config("catatan", foreground=REDUP, font=("Helvetica", 11))


            self.perbarui_hud()
            self.tampilkan_scene()
            self.teks.bind("<Button-1>", self.dialog_berikutnya)

        def perbarui_hud(self):
            g = self.game
            no, nama = fase_hari(g.hari)
            self.lbl_hari.config(text=f"HARI {g.hari}/{TOTAL_HARI}   •   Fase {no} - {nama}")
            self.lbl_uang.config(text=rp(g.uang))
            for kunci, (nama_bar, warna, lbl, cv) in self.bar.items():
                nilai = getattr(g, kunci)
                lbl.config(text=f"{nama_bar}  {nilai}/100")
                cv.delete("all")
                cv.create_rectangle(0, 0, 190 * nilai / 100, 14, fill=warna, width=0)
            gambar_panda(self.cv_panda, g.suasana())

        def _tulis(self, teks, tag=None):
            self.teks.config(state="normal")
            self.teks.insert("end", teks, tag)
            self.teks.config(state="disabled")
            self.teks.see("end")

        def tampilkan_scene(self):
            g = self.game
            ev = g.event
            self.dialog_index = 0
            self.dialog_list = ev["baris"]
            self.lbl_judul.config(text=f"{ev['judul']}   [{ev['waktu']}]")
            self.teks.config(state="normal")
            self.teks.delete("1.0", "end")
            self.teks.config(state="disabled")
            ambien = g.teks_ambien()
            if ambien:
                self._tulis(f"{ambien}\n\n", "latar")

            pembicara, kalimat = self.dialog_list[self.dialog_index]

            if pembicara is None:
                self._tulis(f"{kalimat}\n", "latar")
            else:
                self._tulis(f"{pembicara}: ", "nama")
                self._tulis(f"'{kalimat}'\n")

        def dialog_berikutnya(self, event=None):
        
            if self.dialog_index + 1 >= len(self.dialog_list):
                self.teks.unbind("<Button-1>")
                self.tampilkan_opsi()
                return "break"
            
            self.dialog_index += 1

            self.teks.config(state="normal")
            self.teks.delete("1.0", "end")
            self.teks.config(state="disabled")

            pembicara, kalimat = self.dialog_list[self.dialog_index]

            if pembicara is None:
                self._tulis(f"{kalimat}\n", "latar")
            else:
                self._tulis(f"{pembicara}: ", "nama")
                self._tulis(f"“{kalimat}”\n")

            return "break"

        def tampilkan_opsi(self):
        
            for w in self.opsi_frame.winfo_children():
                w.destroy()
            g = self.game
            for i, o in enumerate(g.daftar_opsi()):
                mampu = o["uang"] <= g.uang
                teks = f"{chr(65 + i)}.  {o['label']}"
                if TAMPILKAN_EFEK_PILIHAN:
                    teks += f"\n      {format_efek(o)}"
                elif o["uang"] > 0:
                    teks += f"      [{rp(o['uang'])}]"
                if not mampu:
                    teks += "      (saldo tidak cukup)"
                Tombol(self.opsi_frame, teks, lambda i=i: self.pilih(i), aktif=mampu,
                       anchor="w", wrap=900).pack(fill="x", pady=3)

        def pilih(self, i):
            g = self.game
            if g.sudah_pilih:
                return
            r = g.pilih(i)
    
            kode_event = g.event["kode"]

            daftar_respons = RESPONS_PER_EVENT.get(kode_event, [])

            if i < len(daftar_respons):
                kalimat_panda = daftar_respons[i]
            else:
                kalimat_panda = f"Jadi keputusan gue: {g.daftar_opsi()[i]['label']}."

            self.dialog_hasil = [
                ("Narator", r["hasil"]),
                ("Panda", kalimat_panda)
            ]
            
            self.indeks_hasil = 0
            self.teks.bind("<Button-1>", self.dialog_hasil_berikutnya)
            self.teks.config(state="normal")
            self.teks.delete("1.0", "end")
            self.teks.config(state="disabled")
            self._tulis("Narator: ", "nama")
            self._tulis(f"'{r['hasil']}'\n\n")
            self._tulis(f"{format_delta(r['delta'])}\n", "delta")
            for c in r["catatan"]:
                self._tulis(f"{c}\n", "catatan")
            if g.tumbang:
                self._tulis("\nKesehatan Panda mencapai 0. Panda tumbang.\n", "hasil")
            self.perbarui_hud()
            for w in self.opsi_frame.winfo_children():
                w.destroy()
            
        def dialog_hasil_berikutnya(self, event=None):
            
            if self.indeks_hasil + 1 >= len(self.dialog_hasil):
                return "break"
            self.indeks_hasil += 1
            self.teks.config(state="normal")
            self.teks.delete("1.0", "end")
            self.teks.config(state="disabled")
            pembicara, kalimat = self.dialog_hasil[self.indeks_hasil]
            self._tulis(f"{pembicara}: ", "nama")
            self._tulis(f"“{kalimat}”\n")

            if self.indeks_hasil == len(self.dialog_hasil) - 1:
                self.teks.unbind("<Button-1>")

                if self.game.selesai:
                    Tombol(self.opsi_frame, "Lihat Rapor Akhir ▶", self.tampil_rapor,lebar=30).pack(anchor="e")
                else:
                    Tombol(self.opsi_frame, f"Lanjut ke Hari {self.game.hari + 1} ▶", self.lanjut_hari, lebar=30).pack(anchor="e")
            
            return "break"

        def lanjut_hari(self):
            if self.game.lanjut():
                self.tampil_hari()

        # ---------------- RAPOR ----------------
        def tampil_rapor(self):
            self.mode = "rapor"
            r = self.game.rapor()
            f = self.bersihkan()
            tk.Label(f, text="RAPOR AKHIR", font=("Helvetica", 14), fg=REDUP, bg=BG).pack(pady=(26, 0))
            warna = {"tumbang": W_KES, "kiamat": W_KES, "academic": W_AKA, "seimbang": W_UANG, "survivor": AKSEN}[r["kode"]]
            tk.Label(f, text=r["ending"], font=("Helvetica", 38, "bold"), fg=warna, bg=BG).pack()
            tk.Label(f, text=f"“{r['dialog']}”", font=("Helvetica", 15, "italic"), fg=TEKS, bg=BG).pack(pady=(0, 10))
            tengah = tk.Frame(f, bg=BG)
            tengah.pack(pady=6)
            cv = tk.Canvas(tengah, width=220, height=270, bg=BG, highlightthickness=0)
            cv.pack(side="left", padx=20)
            gambar_panda(cv, self.game.suasana())
            panel = tk.Frame(tengah, bg=PANEL2)
            panel.pack(side="left", padx=20)
            baris = [
                ("Hari dijalani", f"{r['hari']}/{TOTAL_HARI}"),
                ("Saldo akhir", rp(r["saldo"])),
                ("Total pengeluaran", rp(r["pengeluaran"])),
                ("Kesehatan", f"{r['kes']}/100"),
                ("Kebahagiaan", f"{r['keb']}/100"),
                ("Akademik", f"{r['aka']}/100"),
                ("IP simulasi", f"{r['ip']:.2f}  (bukan IP resmi)"),
            ]
            for n, (a, b) in enumerate(baris):
                tk.Label(panel, text=a, font=("Helvetica", 13), fg=REDUP, bg=PANEL2, anchor="w", width=18).grid(row=n, column=0, padx=(18, 4), pady=4)
                tk.Label(panel, text=b, font=("Helvetica", 13, "bold"), fg=TEKS, bg=PANEL2, anchor="w", width=24).grid(row=n, column=1, padx=(4, 18), pady=4)
            tk.Label(f, text="Tips literasi keuangan: " + r["tips"], font=("Helvetica", 13), fg=AKSEN, bg=BG,
                     wraplength=860, justify="center").pack(pady=12)
            bawah = tk.Frame(f, bg=BG)
            bawah.pack()
            Tombol(bawah, "MAIN LAGI", self.mulai_game, lebar=16).pack(side="left", padx=8)
            Tombol(bawah, "KELUAR", self.root.destroy, lebar=16).pack(side="left", padx=8)


# =====================================================================
# 5. VERSI TERMINAL
# =====================================================================
def tampil_hud_terminal(g):
    no, nama = fase_hari(g.hari)
    print("=" * 70)
    print(f"HARI {g.hari}/{TOTAL_HARI} | Fase {no} - {nama}")
    print(f"UANG: {rp(g.uang)} | KESEHATAN: {g.kes}/100 | KEBAHAGIAAN: {g.keb}/100 | AKADEMIK: {g.aka}/100")
    print("=" * 70)


def jalankan_terminal():
    print("\n  WELCOME TO KIAMAT PACIL\n")
    for pembicara, teks in INTRO:
        print(f"{pembicara}: “{teks}”" if pembicara else teks)
    print()
    print(CARA_MAIN)
    input("\nTekan Enter untuk MULAI...")
    g = Game()
    while True:
        g.mulai_hari()
        tampil_hud_terminal(g)
        print(f"[{g.event['judul']} - {g.event['waktu']}]")
        ambien = g.teks_ambien()
        if ambien:
            print(ambien)
        for pembicara, kalimat in g.event["baris"]:
            print(kalimat if pembicara is None else f"{pembicara}: “{kalimat}”")
        opsi = g.daftar_opsi()
        print()
        for i, o in enumerate(opsi):
            tambahan = f"  [{rp(o['uang'])}]" if o["uang"] else ""
            if TAMPILKAN_EFEK_PILIHAN:
                tambahan += f"  ({format_efek(o)})"
            mampu = "" if o["uang"] <= g.uang else "  (saldo tidak cukup)"
            print(f"  {i + 1}. {o['label']}{tambahan}{mampu}")
        while True:
            masuk = input("Pilih nomor: ").strip()
            if masuk.isdigit() and 1 <= int(masuk) <= len(opsi) and opsi[int(masuk) - 1]["uang"] <= g.uang:
                break
            print("Pilihan tidak valid atau saldo tidak cukup.")
        r = g.pilih(int(masuk) - 1)
        print(f"\nHasil: {r['hasil']}")
        print(format_delta(r["delta"]))
        for c in r["catatan"]:
            print(f"({c})")
        if g.tumbang:
            print("Kesehatan Panda mencapai 0. Panda tumbang.")
        if g.selesai:
            break
        input("\n[Enter] Lanjut hari...\n")
        g.lanjut()
    r = g.rapor()
    print("\n" + "#" * 70)
    print(f"RAPOR AKHIR -> {r['ending']}\n“{r['dialog']}”")
    print(f"Hari dijalani : {r['hari']}/{TOTAL_HARI}")
    print(f"Saldo akhir   : {rp(r['saldo'])}")
    print(f"Pengeluaran   : {rp(r['pengeluaran'])}")
    print(f"Kesehatan {r['kes']} | Kebahagiaan {r['keb']} | Akademik {r['aka']}")
    print(f"IP simulasi   : {r['ip']:.2f} (bukan IP resmi)")
    print(f"Tips          : {r['tips']}")
    print("#" * 70)


def main():
    if "--terminal" in sys.argv or not ADA_TK:
        if not ADA_TK and "--terminal" not in sys.argv:
            print("tkinter tidak ditemukan, memakai versi terminal.")
        jalankan_terminal()
        return
    try:
        app = AplikasiGUI()
    except tk.TclError as e:
        print(f"GUI tidak bisa dibuka ({e}). Memakai versi terminal.")
        jalankan_terminal()
        return
    app.jalankan()


if __name__ == "__main__":
    main()
