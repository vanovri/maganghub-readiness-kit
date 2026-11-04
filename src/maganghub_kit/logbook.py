"""Deterministic generator & validator for MagangHub Kemnaker Daily & Weekly Activity Logbooks.

Also includes the 30-60-90 Day Engineering Onboarding Milestone Planner tailored for
Ardhya Novri Ramadhan, S.T. across SIAPkerja Kemnaker verified tracks:
- Teknik, Perangkat Keras (Electrical Power/UPS/Protection Relay/SCADA, Embedded STM32/ESP32 IoT)
- Teknik, Perangkat Lunak (Python/Node.js Automation, Signal Processing, Web Engineering)
"""

from __future__ import annotations

import csv
import io
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any

VALID_TRACKS = (
    "Teknik, Perangkat Keras",
    "Teknik, Perangkat Lunak",
)

VALID_MENTOR_STATUSES = (
    "Disetujui",
    "Menunggu Verifikasi",
    "Perlu Revisi",
)

ENGINEERING_ACTION_KEYWORDS = (
    "inspeksi",
    "pengukuran",
    "kalibrasi",
    "pengujian",
    "analisis",
    "implementasi",
    "integrasi",
    "konfigurasi",
    "pemeliharaan",
    "verifikasi",
    "validasi",
    "komisioning",
    "otomasi",
    "optimasi",
    "pengembangan",
    "mengembangkan",
    "membangun",
    "akuisisi",
    "perhitungan",
    "debugging",
    "simulasi",
    "monitoring",
    "audit",
    "evaluasi",
    "perancangan",
)


@dataclass
class LogbookEntry:
    """Single daily or weekly MagangHub Kemnaker activity logbook entry."""

    tanggal: str
    hari_ke: int
    jalur_kompetensi: str
    uraian_kegiatan: str
    kompetensi_teknis: list[str]
    output_bukti_kerja: str
    kendala_solusi: str
    verifikasi_mentor: str = "Menunggu Verifikasi"
    nama_mentor: str = "Pembimbing Lapangan / Senior Engineer"
    durasi_jam: float = 8.0
    catatan_mentor: str = "Sesuai SOP & target kompetensi."

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def validate_logbook_entry(entry: LogbookEntry | dict[str, Any]) -> dict[str, Any]:
    """Validate a MagangHub Kemnaker logbook entry for completeness and technical rigor.

    Returns a dictionary containing:
    - is_valid (bool)
    - quality_score (int, 0..100)
    - errors (list[str])
    - warnings (list[str])
    - rubric_breakdown (dict[str, int])
    """
    if isinstance(entry, dict):
        raw_komp = entry.get("kompetensi_teknis", [])
        if isinstance(raw_komp, str):
            raw_komp = [k.strip() for k in raw_komp.split(",") if k.strip()]
        entry = LogbookEntry(
            tanggal=str(entry.get("tanggal", "")),
            hari_ke=int(entry.get("hari_ke", 1)),
            jalur_kompetensi=str(entry.get("jalur_kompetensi", "")),
            uraian_kegiatan=str(entry.get("uraian_kegiatan", "")),
            kompetensi_teknis=list(raw_komp),
            output_bukti_kerja=str(entry.get("output_bukti_kerja", "")),
            kendala_solusi=str(entry.get("kendala_solusi", "")),
            verifikasi_mentor=str(entry.get("verifikasi_mentor", "Menunggu Verifikasi")),
            nama_mentor=str(entry.get("nama_mentor", "Pembimbing Lapangan")),
            durasi_jam=float(entry.get("durasi_jam", 8.0)),
            catatan_mentor=str(entry.get("catatan_mentor", "")),
        )

    errors: list[str] = []
    warnings: list[str] = []
    rubric = {
        "tanggal_dan_durasi": 0,
        "jalur_dan_kompetensi": 0,
        "uraian_kegiatan": 0,
        "output_bukti_kerja": 0,
        "kendala_dan_solusi": 0,
        "verifikasi_mentor": 0,
    }

    # 1. Tanggal & Durasi (15 pts)
    try:
        date.fromisoformat(entry.tanggal.strip())
        rubric["tanggal_dan_durasi"] += 8
    except ValueError:
        errors.append(f"Format tanggal tidak valid ('{entry.tanggal}'), gunakan YYYY-MM-DD.")

    if entry.hari_ke < 1:
        errors.append("Nomor hari_ke harus >= 1.")
    if 0.5 <= entry.durasi_jam <= 12.0:
        rubric["tanggal_dan_durasi"] += 7
    else:
        errors.append(f"Durasi kerja ({entry.durasi_jam} jam) di luar rentang wajar (0.5 - 12.0 jam).")

    # 2. Jalur & Kompetensi Teknis (20 pts)
    if entry.jalur_kompetensi in VALID_TRACKS:
        rubric["jalur_dan_kompetensi"] += 10
    else:
        errors.append(
            f"Jalur kompetensi '{entry.jalur_kompetensi}' tidak terdaftar. Pilih salah satu dari: {', '.join(VALID_TRACKS)}."
        )

    clean_komp = [k.strip() for k in entry.kompetensi_teknis if k.strip()]
    if len(clean_komp) >= 2:
        rubric["jalur_dan_kompetensi"] += 10
    elif len(clean_komp) == 1:
        rubric["jalur_dan_kompetensi"] += 6
        warnings.append("Sebaiknya cantumkan minimal 2 kompetensi teknis spesifik yang diterapkan.")
    else:
        errors.append("Kompetensi Teknis yang Diterapkan tidak boleh kosong.")

    # 3. Uraian Kegiatan (25 pts)
    uraian = entry.uraian_kegiatan.strip()
    if len(uraian) < 25:
        errors.append("Uraian Kegiatan terlalu singkat (< 25 karakter). Jelaskan metode, alat, dan parameter teknis.")
    else:
        rubric["uraian_kegiatan"] += 15
        lower_uraian = uraian.lower()
        if any(kw in lower_uraian for kw in ENGINEERING_ACTION_KEYWORDS):
            rubric["uraian_kegiatan"] += 10
        else:
            rubric["uraian_kegiatan"] += 5
            warnings.append(
                "Uraian Kegiatan belum memuat kata kerja teknis eksplisit (mis. inspeksi, pengujian, implementasi, kalibrasi)."
            )

    # 4. Output / Bukti Kerja (20 pts)
    output_str = entry.output_bukti_kerja.strip()
    if len(output_str) < 12:
        errors.append("Output / Bukti Kerja wajib mencantumkan artefak terukur (dokumen, log, skrip, atau foto pengukuran).")
    else:
        rubric["output_bukti_kerja"] += 20

    # 5. Kendala & Solusi (10 pts)
    kendala_str = entry.kendala_solusi.strip()
    if len(kendala_str) < 10:
        errors.append("Kendala & Solusi wajib diisi (minimal catatan mitigasi risiko jika tidak ada kendala mayor).")
    else:
        rubric["kendala_dan_solusi"] += 10

    # 6. Verifikasi Mentor (10 pts)
    if entry.verifikasi_mentor in VALID_MENTOR_STATUSES:
        rubric["verifikasi_mentor"] += 10
    else:
        errors.append(
            f"Status Verifikasi Mentor '{entry.verifikasi_mentor}' tidak valid. Gunakan: {', '.join(VALID_MENTOR_STATUSES)}."
        )

    quality_score = sum(rubric.values())
    is_valid = len(errors) == 0 and quality_score >= 70

    return {
        "is_valid": is_valid,
        "quality_score": quality_score,
        "errors": errors,
        "warnings": warnings,
        "rubric_breakdown": rubric,
    }


def generate_sample_daily_entries(track: str = "all") -> list[LogbookEntry]:
    """Generate realistic Day-1 to Day-5 MagangHub Kemnaker daily logbook entries."""
    hardware_entries = [
        LogbookEntry(
            tanggal="2026-11-09",
            hari_ke=1,
            jalur_kompetensi="Teknik, Perangkat Keras",
            uraian_kegiatan=(
                "Melaksanakan induksi K3 kelistrikan (LOTO & APD), orientasi single-line diagram (SLD) "
                "distribusi daya gedung/substation, serta inspeksi visual dan pengukuran tegangan apung "
                "(float voltage) sistem UPS 30 kVA & bank baterai VRLA 384 VDC."
            ),
            kompetensi_teknis=[
                "K3 Kelistrikan & LOTO (PUIL 2020)",
                "Inspeksi Sistem UPS & Rectifier",
                "Analisis Single-Line Diagram (SLD)",
            ],
            output_bukti_kerja=(
                "Form Checklist Inspeksi Harian UPS-01 (Tegangan bus DC 432.0 V float, beban 24.0 kW / PF 0.85) "
                "dan peta titik ukur panel distribusi."
            ),
            kendala_solusi=(
                "Kendala: Label blok baterai #14-#18 pada rak bawah pudar sehingga menyulitkan pencatatan tegangan sel. "
                "Solusi: Melakukan penomoran ulang menggunakan label tahan panas sesuai urutan seri SLD."
            ),
            verifikasi_mentor="Disetujui",
            nama_mentor="Ir. Hendra Wijaya, M.T. (Lead Electrical Engineer)",
            durasi_jam=8.0,
            catatan_mentor="Pemahaman cepat pada arsitektur UPS dan kepatuhan K3 sangat baik.",
        ),
        LogbookEntry(
            tanggal="2026-11-10",
            hari_ke=2,
            jalur_kompetensi="Teknik, Perangkat Keras",
            uraian_kegiatan=(
                "Melakukan pengujian komunikasi serial RS-485 Modbus RTU antara power meter digital Schneider PM5350 "
                "dan gateway mikrokontroler STM32/ESP32 pada baud rate 19200 bps (8E1), termasuk verifikasi "
                "validitas frame CRC-16 dan waktu jeda antar-frame (T3.5)."
            ),
            kompetensi_teknis=[
                "Akuisisi Data Modbus RTU (RS-485)",
                "Embedded Telemetry (STM32/ESP32)",
                "Analisis Protokol & CRC-16",
            ],
            output_bukti_kerja=(
                "Tabel hasil tangkapan paket heksadesimal (Function Code 0x03 Holding Registers) dengan 0% packet loss "
                "selama uji 1.000 siklus polling."
            ),
            kendala_solusi=(
                "Kendala: Terjadi pantulan sinyal (signal reflection) dan CRC error saat kabel RS-485 mencapai 80 meter. "
                "Solusi: Memasang resistor terminasi 120 Ohm pada ujung bus terakhir sehingga noise hilang."
            ),
            verifikasi_mentor="Disetujui",
            nama_mentor="Ir. Hendra Wijaya, M.T. (Lead Electrical Engineer)",
            durasi_jam=8.0,
            catatan_mentor="Troubleshooting lapangan pada bus RS-485 sangat sistematis.",
        ),
        LogbookEntry(
            tanggal="2026-11-11",
            hari_ke=3,
            jalur_kompetensi="Teknik, Perangkat Keras",
            uraian_kegiatan=(
                "Melaksanakan evaluasi kurva koordinasi proteksi rele arus lebih (OCR/GFR) dan perhitungan "
                "kapasitas otonomi baterai cadangan gardu menggunakan standar IEEE 485 untuk skenario beban puncak."
            ),
            kompetensi_teknis=[
                "Koordinasi Rele Proteksi (OCR/GFR)",
                "Perhitungan Otonomi Baterai (IEEE 485)",
                "Evaluasi Keandalan Sistem Tenaga",
            ],
            output_bukti_kerja=(
                "Lembar kerja kalkulasi otonomi baterai (estimasi 46.8 menit pada beban 24 kW) dan kurva waktu-arus terverifikasi."
            ),
            kendala_solusi=(
                "Kendala: Data faktor penuaan (aging factor) baterai lama tidak tercantum di datasheet ringkas. "
                "Solusi: Mengacu pada standar IEEE 485 (aging factor 1.25 dan DoD 80%) yang disetujui supervisor."
            ),
            verifikasi_mentor="Disetujui",
            nama_mentor="Ir. Hendra Wijaya, M.T. (Lead Electrical Engineer)",
            durasi_jam=8.0,
            catatan_mentor="Perhitungan teknis akurat dan siap dilampirkan ke laporan bulanan.",
        ),
    ]

    software_entries = [
        LogbookEntry(
            tanggal="2026-11-12",
            hari_ke=4,
            jalur_kompetensi="Teknik, Perangkat Lunak",
            uraian_kegiatan=(
                "Mengembangkan layanan Python otomatis untuk akuisisi data telemetri harian, validasi integritas "
                "payload sensor (CRC-16/CRC-32), serta pembersihan derau sinyal menggunakan filter digital "
                "sebelum disimpan ke database."
            ),
            kompetensi_teknis=[
                "Otomasi Python & Pemrosesan Sinyal",
                "Validasi Integritas Data (CRC/Schema)",
                "Rekayasa Pipeline Telemetri",
            ],
            output_bukti_kerja=(
                "Modul Python `telemetry_validator.py` beserta 12 unit test (`pytest` 100% pass) dan ekspor otomatis CSV/JSON."
            ),
            kendala_solusi=(
                "Kendala: Beberapa paket sensor IoT mengirimkan timestamp dengan zona waktu tidak konsisten (UTC vs WIB). "
                "Solusi: Menambahkan normalisasi ISO-8601 (`UTC+07:00`) di lapisan ingestion parser."
            ),
            verifikasi_mentor="Disetujui",
            nama_mentor="Budi Santoso, S.Kom., M.Cs. (Senior Software & Automation Lead)",
            durasi_jam=8.0,
            catatan_mentor="Kode bersih, deterministik, dan sudah dilengkapi unit testing.",
        ),
        LogbookEntry(
            tanggal="2026-11-13",
            hari_ke=5,
            jalur_kompetensi="Teknik, Perangkat Lunak",
            uraian_kegiatan=(
                "Membangun antarmuka dashboard monitoring status peralatan & generator laporan mingguan otomatis "
                "(Markdown/CSV/PDF) untuk mempercepat rekapitulasi pemeliharaan preventif tim engineering."
            ),
            kompetensi_teknis=[
                "Pengembangan Web & Visualisasi Data",
                "Otomasi Pelaporan Teknis (MD/CSV/PDF)",
                "Quality Assurance & Deployment Check",
            ],
            output_bukti_kerja=(
                "Aplikasi Web Workbench offline-first dan dokumen laporan rekapitulasi mingguan yang tervalidasi penuh."
            ),
            kendala_solusi=(
                "Kendala: Komputer di ruang panel gardu tidak selalu terhubung ke internet publik. "
                "Solusi: Merancang arsitektur aplikasi 100% mandiri (zero external CDN dependency) sehingga berjalan luring."
            ),
            verifikasi_mentor="Disetujui",
            nama_mentor="Budi Santoso, S.Kom., M.Cs. (Senior Software & Automation Lead)",
            durasi_jam=8.0,
            catatan_mentor="Inisiatif desain offline-first sangat membantu operasional di lapangan.",
        ),
    ]

    norm = track.strip().lower()
    if norm in ("hardware", "perangkat keras", "teknik, perangkat keras"):
        return hardware_entries
    if norm in ("software", "perangkat lunak", "teknik, perangkat lunak"):
        return software_entries
    return hardware_entries + software_entries


def compile_weekly_summary(
    entries: list[LogbookEntry],
    week_number: int = 1,
    intern_name: str = "Ardhya Novri Ramadhan, S.T.",
) -> dict[str, Any]:
    """Compile aggregated weekly KPIs and competency statistics from daily logbook entries."""
    if not entries:
        return {
            "week_number": week_number,
            "intern_name": intern_name,
            "total_days": 0,
            "total_hours": 0.0,
            "average_quality_score": 0.0,
            "approved_count": 0,
            "approval_rate_pct": 0.0,
            "tracks_covered": [],
            "unique_competencies": [],
            "all_valid": False,
        }

    validations = [validate_logbook_entry(e) for e in entries]
    total_hours = round(sum(e.durasi_jam for e in entries), 2)
    avg_score = round(sum(v["quality_score"] for v in validations) / len(validations), 1)
    approved_count = sum(1 for e in entries if e.verifikasi_mentor == "Disetujui")
    approval_rate = round((approved_count / len(entries)) * 100.0, 1)

    tracks_seen: list[str] = []
    competencies_seen: list[str] = []
    for e in entries:
        if e.jalur_kompetensi not in tracks_seen:
            tracks_seen.append(e.jalur_kompetensi)
        for c in e.kompetensi_teknis:
            if c not in competencies_seen:
                competencies_seen.append(c)

    return {
        "week_number": week_number,
        "intern_name": intern_name,
        "total_days": len(entries),
        "total_hours": total_hours,
        "average_quality_score": avg_score,
        "approved_count": approved_count,
        "approval_rate_pct": approval_rate,
        "tracks_covered": tracks_seen,
        "unique_competencies": competencies_seen,
        "all_valid": all(v["is_valid"] for v in validations),
    }


def export_logbook_markdown(
    entries: list[LogbookEntry],
    week_number: int = 1,
    intern_name: str = "Ardhya Novri Ramadhan, S.T.",
) -> str:
    """Export daily logbook entries and weekly summary into a SIAPkerja-ready Markdown document."""
    summary = compile_weekly_summary(entries, week_number=week_number, intern_name=intern_name)
    lines = [
        f"# LOGBOOK AKTIVITAS MAGANGHUB KEMNAKER (MINGGU KE-{week_number})",
        "",
        f"- **Nama Peserta**: {intern_name} (S1 Teknik Elektro UNDIP — IPK 3.43/4.00)",
        f"- **Jalur Kompetensi SIAPkerja**: {', '.join(summary['tracks_covered']) or '-'}",
        f"- **Total Hari & Jam Kerja**: {summary['total_days']} Hari ({summary['total_hours']} Jam)",
        f"- **Skor Kualitas Logbook Rata-Rata**: {summary['average_quality_score']} / 100",
        f"- **Status Verifikasi Mentor**: {summary['approved_count']}/{summary['total_days']} Disetujui ({summary['approval_rate_pct']}%)",
        "",
        "## Tabel Rekapitulasi Harian",
        "",
        "| Hari | Tanggal | Jalur Kompetensi | Uraian Kegiatan | Kompetensi Teknis yang Diterapkan | Output / Bukti Kerja | Kendala & Solusi | Verifikasi Mentor |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]

    for e in entries:
        komp_str = "; ".join(e.kompetensi_teknis)
        verif_str = f"**{e.verifikasi_mentor}** ({e.nama_mentor})"
        lines.append(
            f"| H-{e.hari_ke} | {e.tanggal} | {e.jalur_kompetensi} | {e.uraian_kegiatan} | "
            f"{komp_str} | {e.output_bukti_kerja} | {e.kendala_solusi} | {verif_str} |"
        )

    lines.extend(
        [
            "",
            "## Ringkasan Kompetensi Teknis Minggu Ini",
            "",
        ]
    )
    for idx, comp in enumerate(summary["unique_competencies"], start=1):
        lines.append(f"{idx}. {comp}")

    return "\n".join(lines) + "\n"


def export_logbook_csv(entries: list[LogbookEntry]) -> str:
    """Export MagangHub logbook entries to standard CSV format."""
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(
        [
            "Hari_Ke",
            "Tanggal",
            "Jalur_Kompetensi",
            "Durasi_Jam",
            "Uraian_Kegiatan",
            "Kompetensi_Teknis_yang_Diterapkan",
            "Output_Bukti_Kerja",
            "Kendala_dan_Solusi",
            "Verifikasi_Mentor",
            "Nama_Mentor",
            "Catatan_Mentor",
        ]
    )
    for e in entries:
        writer.writerow(
            [
                e.hari_ke,
                e.tanggal,
                e.jalur_kompetensi,
                e.durasi_jam,
                e.uraian_kegiatan,
                "; ".join(e.kompetensi_teknis),
                e.output_bukti_kerja,
                e.kendala_solusi,
                e.verifikasi_mentor,
                e.nama_mentor,
                e.catatan_mentor,
            ]
        )
    return output.getvalue()


def generate_onboarding_plan(
    track: str = "hybrid",
    company_sector: str = "Industrial Power, Critical Infrastructure & IoT Automation",
) -> dict[str, Any]:
    """Generate a deterministic 30-60-90 Day Engineering Onboarding Milestone Plan."""
    phases = [
        {
            "phase": "30-Day",
            "window": "Hari 1 – 30 (Bulan 1)",
            "theme": "Safety (K3), Architecture Mapping & Baseline Diagnostics",
            "objectives": [
                "Tuntas induksi K3 Kelistrikan (PUIL 2020 / LOTO), SOP darurat, dan tata kelola repositori/data.",
                "Memetakan arsitektur sistem tenaga (SLD, UPS, Rectifier, Rele Proteksi) dan topologi jaringan telemetri (Modbus RTU/TCP, gateway IoT, API).",
                "Menjalankan checklist pemeliharaan preventif harian bersama mentor dengan tingkat akurasi pengukuran 100%.",
            ],
            "hardware_milestones": [
                "Audit kapasitas dan profil beban aktual UPS/baterai cadangan serta verifikasi kesehatan sel VRLA.",
                "Akuisisi dan pemetaan register komunikasi serial (RS-485 Modbus RTU / UART) pada power meter & sensor.",
            ],
            "software_milestones": [
                "Setup environment standar produksi (Python/Node.js, Git workflow, automated linter & pytest).",
                "Membangun skrip otomatis validasi log telemetri dan konversi laporan inspeksi lapangan ke CSV/Markdown.",
            ],
            "deliverables": [
                "Dokumen Peta Arsitektur Sistem & Register Map (SLD + Tabel Alamat Modbus)",
                "Logbook Mingguan Minggu 1–4 Terverifikasi 100% oleh Mentor",
                "Baseline Health Assessment Report (UPS Battery Autonomy & Telemetry Integrity)",
            ],
            "kpi_target": "100% Kepatuhan K3 & SOP; >= 95% Skor Kualitas Logbook SIAPkerja",
        },
        {
            "phase": "60-Day",
            "window": "Hari 31 – 60 (Bulan 2)",
            "theme": "Guided Execution, Telemetry Automation & Reliability Improvement",
            "objectives": [
                "Mengeksekusi pengujian berkala dan troubleshooting mandiri di bawah supervisi terarah.",
                "Mengotomatiskan proses pelaporan anomali tegangan/suhu/komunikasi untuk memangkas waktu inspeksi manual.",
                "Meningkatkan keandalan komunikasi sensor tertanam (STM32/ESP32) dan pipeline pemrosesan sinyal.",
            ],
            "hardware_milestones": [
                "Kalibrasi node sensor lapangan dan optimasi terminasi/timing bus serial RS-485 untuk menekan packet loss < 0.1%.",
                "Simulasi & evaluasi koordinasi proteksi atau perhitungan derating beban kritis.",
            ],
            "software_milestones": [
                "Implementasi dashboard monitoring real-time/offline-first untuk visualisasi tren beban kVA, tegangan sel, dan alarm.",
                "Integrasi pengujian otomatis (unit & regression test) pada modul kalkulasi engineering.",
            ],
            "deliverables": [
                "Prototipe / Tool Otomasi Pemantauan & Kalkulator Engineering Lapangan",
                "Laporan Evaluasi Tengah Periode (Mid-Term Engineering Review)",
                "Logbook Mingguan Minggu 5–8 Terverifikasi Mentor",
            ],
            "kpi_target": "Reduksi waktu rekapitulasi data inspeksi >= 40%; Zero unplanned downtime akibat kesalahan prosedur",
        },
        {
            "phase": "90-Day",
            "window": "Hari 61 – 90 (Bulan 3)",
            "theme": "Independent Ownership, System Optimization & Capstone Handover",
            "objectives": [
                "Menyelesaikan proyek inovasi/optimasi teknis yang memberikan dampak terukur bagi unit kerja.",
                "Menyusun dokumentasi standar operasional (SOP/Runbook) agar solusi dapat dioperasikan berkelanjutan oleh tim.",
                "Presentasi akhir capaian kompetensi MagangHub Kemnaker di hadapan mentor dan manajemen teknis.",
            ],
            "hardware_milestones": [
                "Rekomendasi teknis komprehensif peningkatan keandalan sistem daya/UPS dan jadwal penggantian preventif berbasis data.",
                "Serah terima skema pengkabelan, daftar titik uji, dan parameter konfigurasi firmware/perangkat.",
            ],
            "software_milestones": [
                "Rilis final paket perangkat lunak pendukung pemeliharaan lengkap dengan dokumentasi pengguna dan test suite 100% hijau.",
                "Serah terima source code dan panduan deployment luring/daring kepada tim engineer.",
            ],
            "deliverables": [
                "Laporan Akhir Proyek MagangHub Kemnaker & Dokumen SOP/Runbook Serah Terima",
                "Presentasi Capstone Engineering & Evaluasi Kompetensi Akhir SIAPkerja",
                "Logbook Mingguan Minggu 9–12 Terverifikasi Penuh",
            ],
            "kpi_target": "100% Deliverable Capstone Diterima Mentor; Predikat Evaluasi Akhir 'Sangat Baik'",
        },
    ]

    return {
        "candidate": "Ardhya Novri Ramadhan, S.T.",
        "education": "S1 Teknik Elektro — Universitas Diponegoro (IPK 3.43/4.00)",
        "track_mode": track,
        "company_sector": company_sector,
        "verified_siapkerja_tracks": list(VALID_TRACKS),
        "phases": phases,
    }
