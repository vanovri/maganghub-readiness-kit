"""Unit test suite for the MagangHub Kemnaker / SIAPkerja Day-1 Engineering & Onboarding Kit."""

from __future__ import annotations

import json

import pytest

from maganghub_kit.cli import main as cli_main
from maganghub_kit.field_calculators import (
    calculate_crc32,
    calculate_modbus_crc16,
    calculate_modbus_uart_timing,
    calculate_ups_autonomy,
    evaluate_checklist_readiness,
    generate_pm_checklist,
    verify_modbus_frame,
)
from maganghub_kit.logbook import (
    VALID_TRACKS,
    compile_weekly_summary,
    export_logbook_csv,
    export_logbook_markdown,
    generate_onboarding_plan,
    generate_sample_daily_entries,
    validate_logbook_entry,
)


def test_sample_daily_entries_and_validator_pass():
    entries = generate_sample_daily_entries("all")
    assert len(entries) == 5
    tracks_found = {e.jalur_kompetensi for e in entries}
    assert tracks_found == set(VALID_TRACKS)

    for entry in entries:
        validation = validate_logbook_entry(entry)
        assert validation["is_valid"] is True
        assert validation["quality_score"] == 100
        assert validation["errors"] == []


def test_logbook_validator_catches_invalid_fields():
    bad_entry = {
        "tanggal": "09-11-2026",  # invalid ISO date
        "hari_ke": 0,
        "jalur_kompetensi": "Jalur Tidak Ada",
        "uraian_kegiatan": "Terlalu pendek",
        "kompetensi_teknis": [],
        "output_bukti_kerja": "Singkat",
        "kendala_solusi": "Aman",
        "verifikasi_mentor": "Status Asal",
        "durasi_jam": 16.0,
    }
    res = validate_logbook_entry(bad_entry)
    assert res["is_valid"] is False
    assert res["quality_score"] < 50
    assert len(res["errors"]) >= 6


def test_weekly_summary_and_markdown_csv_exports():
    entries = generate_sample_daily_entries("all")
    summary = compile_weekly_summary(entries, week_number=1)
    assert summary["total_days"] == 5
    assert summary["total_hours"] == 40.0
    assert summary["average_quality_score"] == 100.0
    assert summary["approval_rate_pct"] == 100.0
    assert summary["all_valid"] is True

    md = export_logbook_markdown(entries, week_number=1)
    assert "# LOGBOOK AKTIVITAS MAGANGHUB KEMNAKER (MINGGU KE-1)" in md
    assert "Ardhya Novri Ramadhan, S.T." in md
    assert "Teknik, Perangkat Keras" in md
    assert "Teknik, Perangkat Lunak" in md

    csv_text = export_logbook_csv(entries)
    lines = [line for line in csv_text.strip().splitlines() if line]
    assert len(lines) == 6  # 1 header + 5 entries
    assert "Kompetensi_Teknis_yang_Diterapkan" in lines[0]


def test_onboarding_plan_30_60_90_structure():
    plan = generate_onboarding_plan(track="hybrid")
    assert plan["candidate"] == "Ardhya Novri Ramadhan, S.T."
    assert len(plan["phases"]) == 3
    phase_names = [p["phase"] for p in plan["phases"]]
    assert phase_names == ["30-Day", "60-Day", "90-Day"]
    for phase in plan["phases"]:
        assert len(phase["objectives"]) >= 3
        assert len(phase["hardware_milestones"]) >= 2
        assert len(phase["software_milestones"]) >= 2
        assert len(phase["deliverables"]) >= 3


def test_ups_battery_autonomy_calculator_adequate_and_undersized():
    # Case 1: 30 kVA load, PF 0.85 -> 25.5 kW, eff 0.92 -> 27.717 kW DC
    # 384 VDC bus -> 72.18 A DC discharge current; 100 Ah * 2 strings = 200 Ah
    res_ok = calculate_ups_autonomy(
        load_kva=30.0,
        power_factor=0.85,
        inverter_efficiency=0.92,
        dc_bus_voltage=384.0,
        battery_ah=100.0,
        parallel_strings=2,
        target_backup_minutes=60.0,
    )
    assert res_ok.active_power_kw == 25.5
    assert res_ok.num_12v_blocks_per_string == 32
    assert res_ok.total_12v_blocks == 64
    assert res_ok.meets_target is True
    assert res_ok.status == "ADEQUATE"
    assert res_ok.estimated_autonomy_minutes > 90.0

    # Case 2: Single 65 Ah string trying to hold 40 kVA load for 60 minutes -> UNDERSIZED
    res_low = calculate_ups_autonomy(
        load_kva=40.0,
        power_factor=0.90,
        inverter_efficiency=0.90,
        dc_bus_voltage=384.0,
        battery_ah=65.0,
        parallel_strings=1,
        target_backup_minutes=60.0,
    )
    assert res_low.meets_target is False
    assert res_low.status == "UNDERSIZED"
    assert res_low.recommended_ah_for_target > res_low.total_installed_ah


def test_modbus_rtu_crc16_and_frame_verification():
    # Standard Modbus RTU query: Slave 0x01, Function 0x03, Start 0x0000, Quantity 0x0002
    # Known Modbus CRC-16 = 0x0BC4 -> wire order: C4 0B
    crc = calculate_modbus_crc16("01 03 00 00 00 02")
    assert crc["crc16_hex_register"] == "0x0BC4"
    assert crc["crc16_wire_order_hex"] == "C4 0B"
    assert crc["complete_frame_hex"] == "01 03 00 00 00 02 C4 0B"
    assert crc["crc32_hex"] == calculate_crc32(bytes.fromhex("010300000002"))

    # Verify valid frame
    ver_ok = verify_modbus_frame("01 03 00 00 00 02 C4 0B")
    assert ver_ok["is_valid"] is True

    # Verify corrupted frame
    ver_bad = verify_modbus_frame("01 03 00 00 00 02 C4 0C")
    assert ver_bad["is_valid"] is False


def test_modbus_uart_timing_low_and_high_baud():
    low_baud = calculate_modbus_uart_timing(
        baud_rate=9600,
        request_bytes=8,
        response_bytes=9,
        bits_per_char=11,
        slave_turnaround_ms=5.0,
        num_slaves=4,
    )
    assert low_baud["timer_mode"].startswith("Char-Proportional")
    assert low_baud["t3_5_silent_interval_ms"] == pytest.approx(4.0104, rel=1e-3)
    assert low_baud["recommended_dma_ring_buffer_bytes"] == 64

    high_baud = calculate_modbus_uart_timing(
        baud_rate=115200,
        request_bytes=32,
        response_bytes=64,
        bits_per_char=11,
        slave_turnaround_ms=2.0,
        num_slaves=2,
    )
    assert high_baud["timer_mode"].startswith("Fixed High-Speed")
    assert high_baud["t1_5_interchar_max_ms"] == 0.75
    assert high_baud["t3_5_silent_interval_ms"] == 1.75
    assert high_baud["recommended_dma_ring_buffer_bytes"] == 256


def test_pm_checklist_generation_and_readiness():
    all_items = generate_pm_checklist("all")
    assert len(all_items) == 10
    readiness = evaluate_checklist_readiness(all_items)
    assert readiness["total_items"] == 10
    assert readiness["passed_items"] == 10
    assert readiness["critical_failures"] == 0
    assert readiness["ready_for_operation"] is True

    # Simulate a critical failure
    modified = [dict(item) for item in all_items]
    modified[0]["status"] = "FAIL"
    failed_eval = evaluate_checklist_readiness(modified)
    assert failed_eval["critical_failures"] == 1
    assert failed_eval["ready_for_operation"] is False


def test_cli_subcommands_end_to_end(capsys):
    rc_ups = cli_main(["ups", "--kva", "30", "--ah", "120", "--strings", "2"])
    assert rc_ups == 0
    ups_out = json.loads(capsys.readouterr().out)
    assert ups_out["status"] == "ADEQUATE"

    rc_mod = cli_main(["modbus", "--hex", "01 03 00 00 00 02", "--verify-frame", "01 03 00 00 00 02 C4 0B"])
    assert rc_mod == 0
    mod_out = json.loads(capsys.readouterr().out)
    assert mod_out["verification"]["is_valid"] is True

    rc_log = cli_main(["logbook", "--track", "hardware", "--format", "json"])
    assert rc_log == 0
    log_out = json.loads(capsys.readouterr().out)
    assert log_out["summary"]["total_days"] == 3


def test_web_workbench_and_playbook_pdf_artifacts_exist():
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    web_html = root / "web" / "index.html"
    playbook_html = root / "MAGANGHUB_DAY1_PLAYBOOK.html"
    playbook_pdf = root / "MAGANGHUB_DAY1_PLAYBOOK.pdf"

    assert web_html.is_file() and web_html.stat().st_size > 5000
    assert playbook_html.is_file() and playbook_html.stat().st_size > 3000
    assert playbook_pdf.is_file() and playbook_pdf.stat().st_size > 10000

    try:
        import pymupdf  # type: ignore[import-not-found]
    except ModuleNotFoundError:
        pdf_bytes = playbook_pdf.read_bytes()
        assert pdf_bytes.startswith(b"%PDF-")
        assert b"%%EOF" in pdf_bytes[-1024:]
        page_count = len(re.findall(rb"/Type\s*/Page\b", pdf_bytes))
        assert 1 <= page_count <= 2
    else:
        with pymupdf.open(playbook_pdf) as doc:
            assert 1 <= len(doc) <= 2

