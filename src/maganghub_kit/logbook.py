"""Deterministic generator, validator, claim-boundary auditor & exporter for MagangHub Logbooks.

Also includes the 30-60-90 Day Engineering Onboarding Milestone Planner tailored for
Ardhya Novri Ramadhan, S.T. across SIAPkerja Kemnaker verified tracks:
- Teknik, Perangkat Keras (Electrical Power/UPS/Protection Relay/SCADA, Embedded STM32/ESP32 IoT)
- Teknik, Perangkat Lunak (Python/Node.js Automation, Signal Processing, Web Engineering)
"""

from __future__ import annotations

import csv
import html
import io
import json
import logging
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any, Final, TypedDict

logger = logging.getLogger(__name__)

VALID_TRACKS: Final[tuple[str, ...]] = (
    "Teknik, Perangkat Keras",
    "Teknik, Perangkat Lunak",
)

VALID_MENTOR_STATUSES: Final[tuple[str, ...]] = (
    "Disetujui",
    "Menunggu Verifikasi",
    "Perlu Revisi",
)

ENGINEERING_ACTION_KEYWORDS: Final[tuple[str, ...]] = (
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

_VALID_TRACK_SET: Final[frozenset[str]] = frozenset(VALID_TRACKS)
_VALID_MENTOR_STATUS_SET: Final[frozenset[str]] = frozenset(VALID_MENTOR_STATUSES)

# Precompiled regexes for deterministic, single-pass validation and claim-boundary auditing
_ISO_DATE_RE: Final[re.Pattern[str]] = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ACTION_KEYWORD_RE: Final[re.Pattern[str]] = re.compile(
    "|".join(re.escape(kw) for kw in ENGINEERING_ACTION_KEYWORDS),
    re.IGNORECASE,
)
_CLAIM_BOUNDARY_PATTERNS: Final[tuple[tuple[str, str, re.Pattern[str]], ...]] = (
    (
        "UNSUPERVISED_HV_SWITCHING",
        "Klaim manuver/pekerjaan bertegangan tanpa LOTO atau tanpa pengawasan pembimbing melanggar batas K3 magang.",
        re.compile(
            r"\b(?:tanpa\s+(?:loto|izin|pengawasan|mentor|supervisor)|bypass\s+proteksi|energize\s+sendiri)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "UNAUTHORIZED_PRODUCTION_ACCESS",
        "Klaim akses root/admin penuh atau perubahan produksi tanpa review melampaui otoritas peserta magang.",
        re.compile(
            r"\b(?:root\s+production|akses\s+admin\s+penuh|deploy\s+langsung\s+ke\s+produksi\s+tanpa\s+review|"
            r"hapus\s+database\s+produksi)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "SOLE_CERTIFICATION_AUTHORITY",
        "Klaim penerbitan/penandatanganan tunggal Sertifikat Laik Operasi (SLO) berada di luar wewenang magang.",
        re.compile(
            r"\b(?:menandatangani\s+sertifikat\s+laik\s+operasi|mengeluarkan\s+slo\s+resmi|"
            r"otorisasi\s+tunggal\s+gardu)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "UNSUBSTANTIATED_ABSOLUTE_CLAIM",
        "Klaim absolut permanen tanpa batas teknis terukur tidak sesuai kaidah pelaporan engineering.",
        re.compile(
            r"\b(?:100%\s+bebas\s+bug\s+selamanya|zero\s+failure\s+permanen|jaminan\s+tanpa\s+risiko\s+mutlak)\b",
            re.IGNORECASE,
        ),
    ),
)
_EVIDENCE_ANCHOR_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:\b\d+(?:[.,]\d+)?\s*(?:%|v|kv|kva|kw|mv|a|ah|ohm|hz|ms|bps|jam|unit|siklus|frame|pass)\b|"
    r"\b(?:form|checklist|tabel|lembar|modul|dokumen|aplikasi|laporan|log|skrip)\b|"
    r"\b[a-z0-9_-]+\.(?:py|csv|md|json|pdf|xlsx|html)\b)",
    re.IGNORECASE,
)


class RubricBreakdown(TypedDict):
    """Typed contract for the 6-category 100-point SIAPkerja rubric breakdown."""

    tanggal_dan_durasi: int
    jalur_dan_kompetensi: int
    uraian_kegiatan: int
    output_bukti_kerja: int
    kendala_dan_solusi: int
    verifikasi_mentor: int


class LogbookValidationResult(TypedDict):
    """Typed contract returned by `validate_logbook_entry`."""

    is_valid: bool
    quality_score: int
    errors: list[str]
    warnings: list[str]
    rubric_breakdown: RubricBreakdown


class WeeklySummaryResult(TypedDict):
    """Typed contract returned by `compile_weekly_summary`."""

    week_number: int
    intern_name: str
    total_days: int
    total_hours: float
    average_quality_score: float
    approved_count: int
    approval_rate_pct: float
    tracks_covered: list[str]
    unique_competencies: list[str]
    all_valid: bool


class OnboardingPhase(TypedDict):
    """Typed contract for a single 30/60/90-day onboarding phase."""

    phase: str
    window: str
    theme: str
    objectives: list[str]
    hardware_milestones: list[str]
    software_milestones: list[str]
    deliverables: list[str]
    kpi_target: str


class OnboardingPlanResult(TypedDict):
    """Typed contract returned by `generate_onboarding_plan`."""

    candidate: str
    education: str
    track_mode: str
    company_sector: str
    verified_siapkerja_tracks: list[str]
    phases: list[OnboardingPhase]


@dataclass(frozen=True)
class LogbookEntry:
    """Immutable daily or weekly MagangHub Kemnaker activity logbook entry."""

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


@dataclass(frozen=True)
class ClaimAuditResult:
    """Immutable result of internship logbook claim-boundary & evidence auditing."""

    is_within_boundary: bool
    has_measurable_evidence: bool
    violation_codes: list[str]
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _parse_competencies_field(raw_komp: Any, coercion_errors: list[str]) -> list[str]:
    """Normalize raw `kompetensi_teknis` from a mapping into a clean list of strings."""
    if raw_komp is None:
        return []
    if isinstance(raw_komp, str):
        return [item.strip() for item in raw_komp.split(",") if item.strip()]
    if isinstance(raw_komp, Sequence) and not isinstance(raw_komp, (bytes, bytearray)):
        return [str(item).strip() for item in raw_komp if item is not None and str(item).strip()]
    coercion_errors.append("Format kompetensi_teknis tidak valid (gunakan list string atau string dipisah koma).")
    return []


def _coerce_logbook_entry(entry: LogbookEntry | Mapping[str, Any]) -> tuple[LogbookEntry, list[str]]:
    """Safely coerce a dict/mapping or LogbookEntry into a canonical LogbookEntry without raising."""
    if isinstance(entry, LogbookEntry):
        return entry, []
    if not isinstance(entry, Mapping):
        raise TypeError("entry must be a LogbookEntry or mapping")

    coercion_errors: list[str] = []
    raw_hari = entry.get("hari_ke", 1)
    if isinstance(raw_hari, bool) or raw_hari is None:
        parsed_hari = 0
    else:
        try:
            parsed_hari = int(raw_hari)
        except (TypeError, ValueError):
            parsed_hari = 0

    raw_durasi = entry.get("durasi_jam", 8.0)
    if isinstance(raw_durasi, bool) or raw_durasi is None:
        parsed_durasi = -1.0
    else:
        try:
            parsed_durasi = float(raw_durasi)
            if not math.isfinite(parsed_durasi):
                parsed_durasi = -1.0
        except (TypeError, ValueError):
            parsed_durasi = -1.0

    def _clean_str(key: str, default: str = "") -> str:
        val = entry.get(key, default)
        return default if val is None else str(val)

    coerced = LogbookEntry(
        tanggal=_clean_str("tanggal"),
        hari_ke=parsed_hari,
        jalur_kompetensi=_clean_str("jalur_kompetensi"),
        uraian_kegiatan=_clean_str("uraian_kegiatan"),
        kompetensi_teknis=_parse_competencies_field(entry.get("kompetensi_teknis", []), coercion_errors),
        output_bukti_kerja=_clean_str("output_bukti_kerja"),
        kendala_solusi=_clean_str("kendala_solusi"),
        verifikasi_mentor=_clean_str("verifikasi_mentor", "Menunggu Verifikasi"),
        nama_mentor=_clean_str("nama_mentor", "Pembimbing Lapangan"),
        durasi_jam=parsed_durasi,
        catatan_mentor=_clean_str("catatan_mentor"),
    )
    return coerced, coercion_errors


def _score_date_and_duration(entry: LogbookEntry, errors: list[str]) -> int:
    """Evaluate ISO-8601 YYYY-MM-DD date, day index, and shift duration (max 15 points)."""
    points = 0
    stripped_date = entry.tanggal.strip() if isinstance(entry.tanggal, str) else ""
    if _ISO_DATE_RE.match(stripped_date):
        try:
            date.fromisoformat(stripped_date)
            points += 8
        except ValueError:
            errors.append(f"Format tanggal tidak valid ('{entry.tanggal}'), gunakan YYYY-MM-DD.")
    else:
        errors.append(f"Format tanggal tidak valid ('{entry.tanggal}'), gunakan YYYY-MM-DD.")

    if isinstance(entry.hari_ke, bool) or not isinstance(entry.hari_ke, int) or entry.hari_ke < 1:
        errors.append("Nomor hari_ke harus >= 1.")

    if (
        not isinstance(entry.durasi_jam, bool)
        and isinstance(entry.durasi_jam, (int, float))
        and math.isfinite(float(entry.durasi_jam))
        and 0.5 <= float(entry.durasi_jam) <= 12.0
    ):
        points += 7
    else:
        errors.append(f"Durasi kerja ({entry.durasi_jam} jam) di luar rentang wajar (0.5 - 12.0 jam).")
    return points


def _score_track_and_competencies(
    entry: LogbookEntry, errors: list[str], warnings: list[str]
) -> int:
    """Evaluate SIAPkerja competency track and applied technical competencies (max 20 points)."""
    points = 0
    if entry.jalur_kompetensi in _VALID_TRACK_SET:
        points += 10
    else:
        errors.append(
            f"Jalur kompetensi '{entry.jalur_kompetensi}' tidak terdaftar. "
            f"Pilih salah satu dari: {', '.join(VALID_TRACKS)}."
        )

    clean_komp = [str(k).strip() for k in entry.kompetensi_teknis if str(k).strip()]
    if len(clean_komp) >= 2:
        points += 10
    elif len(clean_komp) == 1:
        points += 6
        warnings.append("Sebaiknya cantumkan minimal 2 kompetensi teknis spesifik yang diterapkan.")
    else:
        errors.append("Kompetensi Teknis yang Diterapkan tidak boleh kosong.")
    return points


def _score_activity_description(uraian: str, errors: list[str], warnings: list[str]) -> int:
    """Evaluate activity description length and engineering action verb presence (max 25 points)."""
    cleaned = uraian.strip()
    if len(cleaned) < 25:
        errors.append(
            "Uraian Kegiatan terlalu singkat (< 25 karakter). Jelaskan metode, alat, dan parameter teknis."
        )
        return 0

    if _ACTION_KEYWORD_RE.search(cleaned):
        return 25
    warnings.append(
        "Uraian Kegiatan belum memuat kata kerja teknis eksplisit "
        "(mis. inspeksi, pengujian, implementasi, kalibrasi)."
    )
    return 20


def _score_deliverables_and_mentor(entry: LogbookEntry, errors: list[str]) -> tuple[int, int, int]:
    """Evaluate measurable deliverable, obstacle/mitigation note, and mentor status (20+10+10 pts)."""
    output_pts = 0
    if len(entry.output_bukti_kerja.strip()) < 12:
        errors.append(
            "Output / Bukti Kerja wajib mencantumkan artefak terukur (dokumen, log, skrip, atau foto pengukuran)."
        )
    else:
        output_pts = 20

    kendala_pts = 0
    if len(entry.kendala_solusi.strip()) < 10:
        errors.append(
            "Kendala & Solusi wajib diisi (minimal catatan mitigasi risiko jika tidak ada kendala mayor)."
        )
    else:
        kendala_pts = 10

    mentor_pts = 0
    if entry.verifikasi_mentor in _VALID_MENTOR_STATUS_SET:
        mentor_pts = 10
    else:
        errors.append(
            f"Status Verifikasi Mentor '{entry.verifikasi_mentor}' tidak valid. "
            f"Gunakan: {', '.join(VALID_MENTOR_STATUSES)}."
        )
    return output_pts, kendala_pts, mentor_pts


def validate_logbook_entry(entry: LogbookEntry | Mapping[str, Any]) -> LogbookValidationResult:
    """Validate a MagangHub Kemnaker logbook entry for completeness and technical rigor."""
    normalized, errors = _coerce_logbook_entry(entry)
    warnings: list[str] = []

    date_pts = _score_date_and_duration(normalized, errors)
    track_pts = _score_track_and_competencies(normalized, errors, warnings)
    uraian_pts = _score_activity_description(normalized.uraian_kegiatan, errors, warnings)
    output_pts, kendala_pts, mentor_pts = _score_deliverables_and_mentor(normalized, errors)

    rubric: RubricBreakdown = {
        "tanggal_dan_durasi": date_pts,
        "jalur_dan_kompetensi": track_pts,
        "uraian_kegiatan": uraian_pts,
        "output_bukti_kerja": output_pts,
        "kendala_dan_solusi": kendala_pts,
        "verifikasi_mentor": mentor_pts,
    }
    quality_score = (
        date_pts + track_pts + uraian_pts + output_pts + kendala_pts + mentor_pts
    )
    is_valid = len(errors) == 0 and quality_score >= 70

    return {
        "is_valid": is_valid,
        "quality_score": quality_score,
        "errors": errors,
        "warnings": warnings,
        "rubric_breakdown": rubric,
    }


def audit_logbook_claims(entry: LogbookEntry | Mapping[str, Any]) -> ClaimAuditResult:
    """Audit an internship logbook entry for K3/authority claim boundaries and measurable evidence."""
    normalized, _ = _coerce_logbook_entry(entry)
    combined_text = (
        f"{normalized.uraian_kegiatan} {normalized.output_bukti_kerja} {normalized.kendala_solusi}"
    )

    violation_codes: list[str] = []
    audit_warnings: list[str] = []
    for code, message, pattern in _CLAIM_BOUNDARY_PATTERNS:
        if pattern.search(combined_text):
            violation_codes.append(code)
            audit_warnings.append(message)
            logger.warning("Claim boundary violation [%s] detected on day %s", code, normalized.hari_ke)

    has_evidence = bool(_EVIDENCE_ANCHOR_RE.search(normalized.output_bukti_kerja))
    if not has_evidence:
        audit_warnings.append(
            "Output / Bukti Kerja belum mencantumkan angka parameter terukur atau nama artefak spesifik."
        )

    return ClaimAuditResult(
        is_within_boundary=len(violation_codes) == 0,
        has_measurable_evidence=has_evidence,
        violation_codes=violation_codes,
        warnings=audit_warnings,
    )


def _build_hardware_sample_entries() -> list[LogbookEntry]:
    """Build deterministic Day 1–3 hardware engineering sample entries."""
    return [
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


def _build_software_sample_entries() -> list[LogbookEntry]:
    """Build deterministic Day 4–5 software & automation engineering sample entries."""
    return [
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


def generate_sample_daily_entries(track: str = "all") -> list[LogbookEntry]:
    """Generate realistic Day-1 to Day-5 MagangHub Kemnaker daily logbook entries."""
    if not isinstance(track, str):
        raise TypeError("track must be a string")
    norm = track.strip().lower()
    if norm in ("hardware", "perangkat keras", "teknik, perangkat keras"):
        return _build_hardware_sample_entries()
    if norm in ("software", "perangkat lunak", "teknik, perangkat lunak"):
        return _build_software_sample_entries()
    if norm == "all":
        return _build_hardware_sample_entries() + _build_software_sample_entries()
    raise ValueError(
        f"Unknown track '{track}'. Choose from: 'all', 'hardware', 'software', "
        "'Teknik, Perangkat Keras', or 'Teknik, Perangkat Lunak'."
    )


def _validate_week_number(week_number: int) -> int:
    """Require `week_number` to be a strict integer >= 1."""
    if isinstance(week_number, bool) or not isinstance(week_number, int) or week_number < 1:
        raise ValueError("week_number must be an integer >= 1")
    return week_number


def compile_weekly_summary(
    entries: Sequence[LogbookEntry],
    week_number: int = 1,
    intern_name: str = "Ardhya Novri Ramadhan, S.T.",
) -> WeeklySummaryResult:
    """Compile aggregated weekly KPIs and competency statistics from daily logbook entries."""
    valid_week = _validate_week_number(week_number)
    if not isinstance(intern_name, str) or not intern_name.strip():
        raise ValueError("intern_name must be a non-empty string")

    if not entries:
        return {
            "week_number": valid_week,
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

    # O(1) hash-set deduplication preserving insertion order
    tracks_seen: list[str] = []
    tracks_set: set[str] = set()
    competencies_seen: list[str] = []
    competencies_set: set[str] = set()
    for e in entries:
        if e.jalur_kompetensi not in tracks_set:
            tracks_set.add(e.jalur_kompetensi)
            tracks_seen.append(e.jalur_kompetensi)
        for comp in e.kompetensi_teknis:
            if comp not in competencies_set:
                competencies_set.add(comp)
                competencies_seen.append(comp)

    return {
        "week_number": valid_week,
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


def _sanitize_markdown_cell(value: str) -> str:
    """Keep user text literal inside a Markdown table or summary."""
    text = html.escape(" ".join(str(value).splitlines()).strip(), quote=False)
    return re.sub(r"([\\|*_!`\[\]])", r"\\\1", text)


def _csv_cell(value: str | int | float) -> str | int | float:
    if isinstance(value, str) and value.lstrip().startswith(tuple("=+@-＝＋＠－")):
        return "'" + value
    return value


def export_logbook_markdown(
    entries: Sequence[LogbookEntry],
    week_number: int = 1,
    intern_name: str = "Ardhya Novri Ramadhan, S.T.",
) -> str:
    """Export daily logbook entries and weekly summary into a SIAPkerja-ready Markdown document."""
    summary = compile_weekly_summary(entries, week_number=week_number, intern_name=intern_name)
    lines = [
        f"# LOGBOOK AKTIVITAS MAGANGHUB KEMNAKER (MINGGU KE-{summary['week_number']})",
        "",
        f"- **Nama Peserta**: {_sanitize_markdown_cell(intern_name)} (S1 Teknik Elektro UNDIP — IPK 3.43/4.00)",
        f"- **Jalur Kompetensi SIAPkerja**: {_sanitize_markdown_cell(', '.join(summary['tracks_covered']) or '-')}",
        f"- **Total Hari & Jam Kerja**: {summary['total_days']} Hari ({summary['total_hours']} Jam)",
        f"- **Skor Kualitas Logbook Rata-Rata**: {summary['average_quality_score']} / 100",
        (
            f"- **Status Verifikasi Mentor**: {summary['approved_count']}/{summary['total_days']} "
            f"Disetujui ({summary['approval_rate_pct']}%)"
        ),
        "",
        "## Tabel Rekapitulasi Harian",
        "",
        "| Hari | Tanggal | Jalur Kompetensi | Uraian Kegiatan | Kompetensi Teknis yang Diterapkan | Output / Bukti Kerja | Kendala & Solusi | Verifikasi Mentor |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]

    for e in entries:
        komp_str = _sanitize_markdown_cell("; ".join(e.kompetensi_teknis))
        verif_str = f"**{_sanitize_markdown_cell(e.verifikasi_mentor)}** ({_sanitize_markdown_cell(e.nama_mentor)})"
        lines.append(
            f"| H-{e.hari_ke} | {_sanitize_markdown_cell(e.tanggal)} | "
            f"{_sanitize_markdown_cell(e.jalur_kompetensi)} | {_sanitize_markdown_cell(e.uraian_kegiatan)} | "
            f"{komp_str} | {_sanitize_markdown_cell(e.output_bukti_kerja)} | "
            f"{_sanitize_markdown_cell(e.kendala_solusi)} | {verif_str} |"
        )

    lines.extend(["", "## Ringkasan Kompetensi Teknis Minggu Ini", ""])
    for idx, comp in enumerate(summary["unique_competencies"], start=1):
        lines.append(f"{idx}. {_sanitize_markdown_cell(comp)}")

    return "\n".join(lines) + "\n"


def export_logbook_csv(entries: Sequence[LogbookEntry]) -> str:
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
            _csv_cell(value) for value in (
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
            )
        )
    return output.getvalue()


def export_logbook_json(
    entries: Sequence[LogbookEntry],
    week_number: int = 1,
    intern_name: str = "Ardhya Novri Ramadhan, S.T.",
) -> str:
    """Export weekly summary, claim-boundary audit, and daily entries to deterministic UTF-8 JSON."""
    summary = compile_weekly_summary(entries, week_number=week_number, intern_name=intern_name)
    payload = {
        "summary": summary,
        "entries": [e.to_dict() for e in entries],
        "claim_audits": [audit_logbook_claims(e).to_dict() for e in entries],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def save_logbook_report(
    entries: Sequence[LogbookEntry],
    output_path: str | Path,
    fmt: str = "markdown",
    week_number: int = 1,
    intern_name: str = "Ardhya Novri Ramadhan, S.T.",
) -> Path:
    """Write logbook export (`markdown`, `csv`, or `json`) deterministically to UTF-8 disk file."""
    if not isinstance(fmt, str):
        raise TypeError("fmt must be a string")
    norm_fmt = fmt.strip().lower()
    if norm_fmt == "markdown":
        content = export_logbook_markdown(entries, week_number=week_number, intern_name=intern_name)
    elif norm_fmt == "csv":
        _validate_week_number(week_number)
        content = export_logbook_csv(entries)
    elif norm_fmt == "json":
        content = export_logbook_json(entries, week_number=week_number, intern_name=intern_name)
    else:
        raise ValueError(f"Unsupported export format '{fmt}'. Choose from: 'markdown', 'csv', 'json'.")

    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)
    logger.info("Saved %s logbook report (%d entries) to %s", norm_fmt, len(entries), target)
    return target


def _build_onboarding_phases() -> list[OnboardingPhase]:
    """Return structured 30-60-90 day engineering onboarding milestone phases."""
    return [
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


def generate_onboarding_plan(
    track: str = "hybrid",
    company_sector: str = "Industrial Power, Critical Infrastructure & IoT Automation",
) -> OnboardingPlanResult:
    """Generate a deterministic 30-60-90 Day Engineering Onboarding Milestone Plan."""
    if not isinstance(track, str):
        raise TypeError("track must be a string")
    norm_track = track.strip().lower()
    if norm_track not in ("hybrid", "hardware", "software"):
        raise ValueError(
            f"Unknown onboarding track '{track}'. Choose from: 'hybrid', 'hardware', 'software'."
        )
    if not isinstance(company_sector, str) or not company_sector.strip():
        raise ValueError("company_sector must be a non-empty string")

    return {
        "candidate": "Ardhya Novri Ramadhan, S.T.",
        "education": "S1 Teknik Elektro — Universitas Diponegoro (IPK 3.43/4.00)",
        "track_mode": norm_track,
        "company_sector": company_sector.strip(),
        "verified_siapkerja_tracks": list(VALID_TRACKS),
        "phases": _build_onboarding_phases(),
    }
