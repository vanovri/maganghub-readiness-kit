"""Comprehensive unit, characterization, boundary, adversarial, and CLI tests for maganghub-kit."""

from __future__ import annotations

import argparse
import csv
import dataclasses
import io
import json
import logging
import math
from pathlib import Path

import pytest

import maganghub_kit
from maganghub_kit import cli as cli_module
from maganghub_kit.cli import build_parser
from maganghub_kit.cli import main as cli_main
from maganghub_kit.field_calculators import (
    IEC_IDMT_CURVES,
    IDMTRelayResult,
    MCUAdcPwmResult,
    UPSCalculationResult,
    calculate_crc32,
    calculate_idmt_relay_grading,
    calculate_idmt_trip_time_s,
    calculate_mcu_adc_pwm,
    calculate_modbus_crc16,
    calculate_modbus_uart_timing,
    calculate_ups_autonomy,
    evaluate_checklist_readiness,
    generate_pm_checklist,
    verify_modbus_frame,
)
from maganghub_kit.logbook import (
    ENGINEERING_ACTION_KEYWORDS,
    VALID_MENTOR_STATUSES,
    VALID_TRACKS,
    ClaimAuditResult,
    LogbookEntry,
    audit_logbook_claims,
    compile_weekly_summary,
    export_logbook_json,
    export_logbook_csv,
    export_logbook_markdown,
    generate_onboarding_plan,
    generate_sample_daily_entries,
    save_logbook_report,
    validate_logbook_entry,
)


class TestUPSAutonomyCharacterizationAndAdversarial:
    """Tests for IEEE 485 & Peukert UPS battery sizing and runtime autonomy."""

    def test_ups_result_to_dict_and_frozen_immutability(self) -> None:
        res = calculate_ups_autonomy(
            load_kva=20.0,
            power_factor=0.90,
            inverter_efficiency=0.95,
            dc_bus_voltage=240.0,
            battery_ah=100.0,
            parallel_strings=1,
            target_backup_minutes=30.0,
        )
        assert isinstance(res, UPSCalculationResult)
        assert res.active_power_kw == 18.0
        assert res.num_12v_blocks_per_string == 20
        assert res.total_12v_blocks == 20
        payload = res.to_dict()
        assert payload["active_power_kw"] == 18.0
        assert payload["status"] in ("ADEQUATE", "UNDERSIZED")

        with pytest.raises(dataclasses.FrozenInstanceError):
            res.load_kva = 99.0  # type: ignore[misc]

    def test_ups_linear_peukert_low_voltage_and_micro_load_guard(self) -> None:
        res = calculate_ups_autonomy(
            load_kva=1.0,
            power_factor=1.0,
            inverter_efficiency=1.0,
            dc_bus_voltage=5.0,
            battery_ah=100.0,
            parallel_strings=1,
            target_backup_minutes=15.0,
            dod_limit=0.80,
            aging_factor=1.25,
            peukert_exponent=1.0,
        )
        assert res.num_12v_blocks_per_string == 1
        assert res.dc_discharge_current_a == 200.0
        assert res.estimated_autonomy_minutes == 24.0
        assert res.recommended_ah_for_target == pytest.approx(78.12, abs=0.02)
        assert res.meets_target is True

        # Ultra-light load where rounded dc_discharge_current_a == 0.00 must not divide by zero
        tiny = calculate_ups_autonomy(
            load_kva=1e-6,
            power_factor=0.8,
            inverter_efficiency=0.9,
            dc_bus_voltage=384.0,
            battery_ah=10.0,
        )
        assert tiny.dc_discharge_current_a == 0.0
        assert tiny.estimated_autonomy_minutes > 1000.0

    @pytest.mark.parametrize(
        ("kwargs", "match"),
        [
            ({"load_kva": 0.0}, "load_kva"),
            ({"load_kva": -10.0}, "load_kva"),
            ({"load_kva": 10.0, "power_factor": 0.0}, "power_factor"),
            ({"load_kva": 10.0, "power_factor": -0.5}, "power_factor"),
            ({"load_kva": 10.0, "power_factor": 0.09}, "power_factor"),
            ({"load_kva": 10.0, "power_factor": 1.01}, "power_factor"),
            ({"load_kva": 10.0, "inverter_efficiency": 0.0}, "inverter_efficiency"),
            ({"load_kva": 10.0, "inverter_efficiency": -0.2}, "inverter_efficiency"),
            ({"load_kva": 10.0, "inverter_efficiency": 0.49}, "inverter_efficiency"),
            ({"load_kva": 10.0, "inverter_efficiency": 1.05}, "inverter_efficiency"),
            ({"load_kva": 10.0, "dc_bus_voltage": 0.0}, "dc_bus_voltage"),
            ({"load_kva": 10.0, "dc_bus_voltage": -48.0}, "dc_bus_voltage"),
            ({"load_kva": 10.0, "battery_ah": 0.0}, "battery_ah"),
            ({"load_kva": 10.0, "battery_ah": -100.0}, "battery_ah"),
            ({"load_kva": 10.0, "parallel_strings": 0}, "parallel_strings"),
            ({"load_kva": 10.0, "parallel_strings": -2}, "parallel_strings"),
            ({"load_kva": 10.0, "target_backup_minutes": 0.0}, "target_backup_minutes"),
            ({"load_kva": 10.0, "target_backup_minutes": -5.0}, "target_backup_minutes"),
            ({"load_kva": 10.0, "dod_limit": 0.29}, "dod_limit"),
            ({"load_kva": 10.0, "dod_limit": 1.01}, "dod_limit"),
            ({"load_kva": 10.0, "aging_factor": 0.0}, "aging_factor"),
            ({"load_kva": 10.0, "aging_factor": 0.95}, "aging_factor"),
            ({"load_kva": 10.0, "aging_factor": 1.60}, "aging_factor"),
            ({"load_kva": 10.0, "peukert_exponent": 0.0}, "peukert_exponent"),
            ({"load_kva": 10.0, "peukert_exponent": 0.95}, "peukert_exponent"),
            ({"load_kva": 10.0, "peukert_exponent": 1.40}, "peukert_exponent"),
            ({"load_kva": 10.0, "reference_hour_rate": 0.0}, "reference_hour_rate"),
            ({"load_kva": 10.0, "reference_hour_rate": -10.0}, "reference_hour_rate"),
        ],
    )
    def test_ups_rejects_out_of_domain_parameters(
        self, kwargs: dict[str, float | int], match: str
    ) -> None:
        with pytest.raises(ValueError, match=match):
            calculate_ups_autonomy(**kwargs)  # type: ignore[arg-type]

    @pytest.mark.parametrize("bad_val", [True, False, math.nan, math.inf, -math.inf])
    def test_ups_rejects_bool_nan_and_inf_inputs(self, bad_val: float) -> None:
        with pytest.raises((ValueError, TypeError)):
            calculate_ups_autonomy(load_kva=bad_val)
        with pytest.raises(ValueError):
            calculate_ups_autonomy(load_kva=10.0, power_factor=bad_val)
        with pytest.raises(ValueError):
            calculate_ups_autonomy(load_kva=10.0, inverter_efficiency=bad_val)
        if isinstance(bad_val, bool):
            with pytest.raises(ValueError):
                calculate_ups_autonomy(load_kva=10.0, parallel_strings=bad_val)

    def test_ups_rejects_wrong_runtime_types(self) -> None:
        with pytest.raises(TypeError, match="load_kva"):
            calculate_ups_autonomy(load_kva="30")  # type: ignore[arg-type]
        with pytest.raises(TypeError, match="parallel_strings"):
            calculate_ups_autonomy(load_kva=30.0, parallel_strings=2.0)  # type: ignore[arg-type]


class TestIDMTRelayGradingAndAsymptote:
    """Tests for IEC 60255-151 IDMT overcurrent relay trip curves and coordination margins."""

    # Pre-calculated IEC 60255-151 standard reference trip times (in seconds)
    IEC_60255_151_REFERENCE_TABLE: tuple[tuple[str, float, float, float], ...] = (
        ("standard_inverse", 2.0, 1.00, 10.0291),
        ("standard_inverse", 5.0, 0.10, 0.4280),
        ("standard_inverse", 10.0, 1.00, 2.9706),
        ("standard_inverse", 20.0, 0.50, 1.1337),
        ("very_inverse", 2.0, 1.00, 13.5000),
        ("very_inverse", 5.0, 0.20, 0.6750),
        ("very_inverse", 10.0, 1.00, 1.5000),
        ("extremely_inverse", 2.0, 1.00, 26.6667),
        ("extremely_inverse", 4.0, 0.15, 0.8000),
        ("extremely_inverse", 10.0, 1.00, 0.8081),
        ("long_time_inverse", 2.0, 1.00, 120.0000),
        ("long_time_inverse", 3.0, 0.25, 15.0000),
        ("long_time_inverse", 10.0, 0.50, 6.6667),
    )

    @pytest.mark.parametrize(
        ("curve", "psm", "tms", "expected_s"),
        IEC_60255_151_REFERENCE_TABLE,
    )
    def test_idmt_all_four_iec_curves_analytical_accuracy(
        self, curve: str, psm: float, tms: float, expected_s: float
    ) -> None:
        assert curve in IEC_IDMT_CURVES
        assert calculate_idmt_trip_time_s(psm, tms=tms, curve=curve) == pytest.approx(expected_s, abs=1e-4)

    def test_idmt_upstream_downstream_coordination_margin(self) -> None:
        # Coordinated pair: downstream TMS=0.10, upstream TMS=0.25 at 6x pickup (1200 A / 200 A)
        coordinated = calculate_idmt_relay_grading(
            fault_current_a=1200.0,
            pickup_current_a=200.0,
            tms=0.10,
            curve="standard_inverse",
            upstream_tms=0.25,
            min_grading_margin_s=0.30,
        )
        assert isinstance(coordinated, IDMTRelayResult)
        assert coordinated.pickup_multiple == 6.0
        assert coordinated.upstream_trip_time_s is not None
        assert coordinated.grading_margin_s is not None
        assert coordinated.grading_margin_s >= 0.30
        assert coordinated.is_coordinated is True
        assert coordinated.to_dict()["is_coordinated"] is True

        # Uncoordinated pair: upstream TMS too close (0.12)
        uncoordinated = calculate_idmt_relay_grading(
            fault_current_a=1200.0,
            pickup_current_a=200.0,
            tms=0.10,
            upstream_tms=0.12,
            upstream_pickup_current_a=240.0,
            min_grading_margin_s=0.30,
        )
        assert uncoordinated.is_coordinated is False

        # Single relay evaluation without upstream_tms
        single = calculate_idmt_relay_grading(fault_current_a=1000.0, pickup_current_a=200.0)
        assert single.upstream_trip_time_s is None
        assert single.grading_margin_s is None
        assert single.is_coordinated is None

    @pytest.mark.parametrize(
        "bad_psm",
        [1.0, 0.9999, 0.5, 0.0, -3.0, math.nextafter(1.0, 2.0), True, math.nan, math.inf],
    )
    def test_idmt_rejects_pickup_multiple_asymptote_and_non_finite(self, bad_psm: float) -> None:
        with pytest.raises(ValueError, match="pickup_multiple"):
            calculate_idmt_trip_time_s(pickup_multiple=bad_psm)

    def test_idmt_rejects_invalid_curve_tms_and_fault_below_pickup(self) -> None:
        with pytest.raises(ValueError, match="pickup_multiple"):
            calculate_idmt_relay_grading(fault_current_a=200.0, pickup_current_a=200.0)
        with pytest.raises(ValueError, match="pickup_multiple"):
            calculate_idmt_relay_grading(fault_current_a=150.0, pickup_current_a=200.0)
        with pytest.raises(ValueError, match="tms"):
            calculate_idmt_trip_time_s(2.0, tms=0.0)
        with pytest.raises(ValueError, match="curve"):
            calculate_idmt_trip_time_s(2.0, curve="ieee_moderately_inverse")
        with pytest.raises(TypeError, match="curve"):
            calculate_idmt_trip_time_s(2.0, curve=123)  # type: ignore[arg-type]


class TestMCUAdcScalingAndPwmTimers:
    """Tests for STM32/ESP32 ADC scaling and hardware PWM ARR/CCR calculation."""

    def test_stm32_esp32_12bit_adc_and_20khz_pwm_registers(self) -> None:
        # 12-bit midpoint 2048/4095 at 3.3V, 80 MHz clock, 20 kHz PWM -> 4000 ticks -> ARR=3999, 50% -> CCR=2000
        res = calculate_mcu_adc_pwm(
            adc_raw=2048,
            adc_resolution_bits=12,
            vref_v=3.3,
            sensor_gain=100.0,
            sensor_offset=-165.0,
            duty_cycle_pct=50.0,
            pwm_frequency_hz=20_000.0,
            timer_clock_hz=80_000_000,
            prescaler=1,
        )
        assert isinstance(res, MCUAdcPwmResult)
        assert res.adc_max_code == 4095
        assert res.pwm_arr_period == 3999
        assert res.pwm_ccr_compare == 2000
        assert res.achieved_duty_cycle_pct == 50.0
        assert res.achieved_pwm_frequency_hz == 20_000.0
        assert res.to_dict()["pwm_arr_period"] == 3999

        # Boundary 0% and 100% duty cycles and full-scale ADC
        zero_duty = calculate_mcu_adc_pwm(adc_raw=0, duty_cycle_pct=0.0)
        assert zero_duty.adc_pin_voltage_v == 0.0
        assert zero_duty.pwm_ccr_compare == 0
        assert zero_duty.achieved_duty_cycle_pct == 0.0

        full_duty = calculate_mcu_adc_pwm(adc_raw=4095, duty_cycle_pct=100.0)
        assert full_duty.adc_pin_voltage_v == 3.3
        assert full_duty.pwm_ccr_compare == 4000
        assert full_duty.achieved_duty_cycle_pct == 100.0

    @pytest.mark.parametrize(
        ("kwargs", "match"),
        [
            ({"adc_raw": -1}, "adc_raw"),
            ({"adc_raw": 4096}, "adc_raw"),
            ({"adc_raw": True}, "adc_raw"),
            ({"adc_raw": 100, "adc_resolution_bits": 7}, "adc_resolution_bits"),
            ({"adc_raw": 100, "adc_resolution_bits": 32}, "adc_resolution_bits"),
            ({"adc_raw": 100, "vref_v": 0.0}, "vref_v"),
            ({"adc_raw": 100, "sensor_gain": 0.0}, "sensor_gain"),
            ({"adc_raw": 100, "sensor_offset": math.nan}, "sensor_offset"),
            ({"adc_raw": 100, "duty_cycle_pct": -0.1}, "duty_cycle_pct"),
            ({"adc_raw": 100, "duty_cycle_pct": 100.1}, "duty_cycle_pct"),
            ({"adc_raw": 100, "pwm_frequency_hz": 0.0}, "pwm_frequency_hz"),
            ({"adc_raw": 100, "pwm_frequency_hz": 60_000_000.0}, "pwm_frequency_hz"),
            ({"adc_raw": 100, "timer_clock_hz": 500}, "timer_clock_hz"),
            ({"adc_raw": 100, "prescaler": 0}, "prescaler"),
        ],
    )
    def test_mcu_adc_pwm_rejects_invalid_inputs(
        self, kwargs: dict[str, float | int], match: str
    ) -> None:
        with pytest.raises(ValueError, match=match):
            calculate_mcu_adc_pwm(**kwargs)  # type: ignore[arg-type]


class TestTelemetryCRCAndFraming:
    """Tests for Modbus RTU CRC-16, IEEE 802.3 CRC-32, frame verification, and UART DMA sizing."""

    def test_hex_delimiter_variants_and_ieee_crc32_vector(self) -> None:
        ref = calculate_modbus_crc16(b"\x01\x03\x00\x00\x00\x02")
        assert calculate_modbus_crc16("01 03 00 00 00 02") == ref
        assert calculate_modbus_crc16("0x01-0x03-00-00-00-02") == ref
        assert calculate_modbus_crc16("01,03,00,00,00,02") == ref
        assert calculate_crc32(b"123456789") == "0xCBF43926"

    @pytest.mark.parametrize("bad_payload", ["", "   ", b"", "01 03 0", "01 ZZ", "0x"])
    def test_crc_rejects_empty_odd_or_malformed_hex(self, bad_payload: bytes | str) -> None:
        with pytest.raises(ValueError):
            calculate_modbus_crc16(bad_payload)

    @pytest.mark.parametrize("bad_type", [None, 123, True, [1, 2]])
    def test_crc_rejects_non_bytes_or_str(self, bad_type: object) -> None:
        with pytest.raises(TypeError):
            calculate_modbus_crc16(bad_type)  # type: ignore[arg-type]

    def test_verify_modbus_frame_minimum_length_and_raw_bytes(self) -> None:
        with pytest.raises(ValueError, match="at least 4 bytes"):
            verify_modbus_frame(b"\x01\x03\x00")
        res = verify_modbus_frame(b"\x01\x03\x00\x00\x00\x02\xc4\x0b")
        assert res["is_valid"] is True
        assert res["received_crc_wire_hex"] == "C4 0B"

    def test_uart_timing_threshold_19200_and_adversarial_inputs(self) -> None:
        t_low = calculate_modbus_uart_timing(baud_rate=19200, request_bytes=8, response_bytes=20)
        t_high = calculate_modbus_uart_timing(baud_rate=19201, request_bytes=8, response_bytes=20)
        assert t_low["timer_mode"].startswith("Char-Proportional")
        assert t_high["timer_mode"].startswith("Fixed High-Speed")
        assert t_low["recommended_dma_ring_buffer_bytes"] == 128

        for bad_kwargs in (
            {"baud_rate": 0},
            {"baud_rate": True},
            {"request_bytes": 0},
            {"response_bytes": 0},
            {"bits_per_char": 9},
            {"slave_turnaround_ms": -0.5},
            {"slave_turnaround_ms": math.nan},
            {"slave_turnaround_ms": math.inf},
            {"slave_turnaround_ms": True},
            {"num_slaves": 0},
            {"num_slaves": False},
        ):
            with pytest.raises(ValueError):
                calculate_modbus_uart_timing(**bad_kwargs)  # type: ignore[arg-type]


class TestChecklistLogbookAndClaimAuditing:
    """Tests for PM checklists, logbook rubric validation, claim auditing, and file exports."""

    def test_pm_checklist_domains_mutation_safety_and_80_pct_gate(self) -> None:
        sub_items = generate_pm_checklist("substation_ups")
        assert len(sub_items) == 4
        sub_items[0]["status"] = "FAIL"
        # Fresh call must remain pristine PASS
        assert generate_pm_checklist("substation_ups")[0]["status"] == "PASS"

        assert len(generate_pm_checklist("iot_sensor_node")) == 3
        assert len(generate_pm_checklist("software_deployment_qa")) == 3
        with pytest.raises(ValueError, match="Unknown checklist domain"):
            generate_pm_checklist("invalid")
        with pytest.raises(TypeError, match="domain"):
            generate_pm_checklist(None)  # type: ignore[arg-type]

        empty = evaluate_checklist_readiness([])
        assert empty["ready_for_operation"] is False
        assert empty["readiness_pct"] == 0.0

        items = generate_pm_checklist("all")
        non_critical = [idx for idx, it in enumerate(items) if it["severity"] != "CRITICAL"]
        items[non_critical[0]]["status"] = "PENDING"
        items[non_critical[1]]["status"] = "PENDING"
        assert evaluate_checklist_readiness(items)["ready_for_operation"] is True
        items[non_critical[2]]["status"] = "PENDING"
        assert evaluate_checklist_readiness(items)["ready_for_operation"] is False

    def test_logbook_malformed_dict_coercion_and_warnings(self) -> None:
        res = validate_logbook_entry(
            {
                "tanggal": None,
                "hari_ke": "bukan_angka",
                "jalur_kompetensi": "Teknik, Perangkat Lunak",
                "uraian_kegiatan": "Melakukan pengujian modul validasi logbook pada input korup.",
                "kompetensi_teknis": 12345,
                "output_bukti_kerja": "Laporan hasil uji pytest terverifikasi",
                "kendala_solusi": "Input string non-numerik ditangani secara aman.",
                "durasi_jam": None,
            }
        )
        assert res["is_valid"] is False
        assert any("kompetensi_teknis" in err for err in res["errors"])

        none_komp_bad_dur = validate_logbook_entry(
            {
                "tanggal": "2026-11-12",
                "hari_ke": 4,
                "jalur_kompetensi": "Teknik, Perangkat Lunak",
                "uraian_kegiatan": "Melakukan pengujian string non-numerik pada durasi jam kerja.",
                "kompetensi_teknis": None,
                "output_bukti_kerja": "Laporan hasil uji pytest terverifikasi",
                "kendala_solusi": "Durasi string ditolak dengan pesan terstruktur.",
                "durasi_jam": "delapan",
            }
        )
        assert none_komp_bad_dur["is_valid"] is False

        # Invalid leap date & compact non-dashed ISO date
        base = generate_sample_daily_entries("software")[0].to_dict()
        assert validate_logbook_entry({**base, "tanggal": "2026-02-30"})["is_valid"] is False
        assert validate_logbook_entry({**base, "tanggal": "20261112"})["is_valid"] is False

        # Warning branch: 1 competency + no action verb -> 91/100 valid with 2 warnings
        warn_res = validate_logbook_entry(
            {
                **base,
                "uraian_kegiatan": "Menyusun dokumentasi teknis modul telemetri gardu induk secara terstruktur.",
                "kompetensi_teknis": "Dokumentasi Sistem Telemetri",
            }
        )
        assert warn_res["is_valid"] is True
        assert warn_res["quality_score"] == 91
        assert len(warn_res["warnings"]) == 2

        with pytest.raises(TypeError, match="LogbookEntry or mapping"):
            validate_logbook_entry("invalid_entry")  # type: ignore[arg-type]

    def test_logbook_rejects_bool_and_nan_duration_or_day(self) -> None:
        base = generate_sample_daily_entries("software")[0].to_dict()
        assert validate_logbook_entry({**base, "durasi_jam": True})["is_valid"] is False
        assert validate_logbook_entry({**base, "durasi_jam": math.nan})["is_valid"] is False
        assert validate_logbook_entry({**base, "durasi_jam": math.inf})["is_valid"] is False
        assert validate_logbook_entry({**base, "hari_ke": True})["is_valid"] is False

        # Direct LogbookEntry with bool/NaN also caught
        direct_bad = LogbookEntry(
            tanggal="2026-11-12",
            hari_ke=True,  # type: ignore[arg-type]
            jalur_kompetensi="Teknik, Perangkat Lunak",
            uraian_kegiatan="Melakukan pengujian langsung dataclass LogbookEntry.",
            kompetensi_teknis=["Pengujian", "Validasi"],
            output_bukti_kerja="Laporan pengujian dataclass",
            kendala_solusi="Tidak ada kendala teknis berarti.",
            durasi_jam=math.nan,
        )
        assert validate_logbook_entry(direct_bad)["is_valid"] is False

    def test_internship_claim_boundary_auditor(self, caplog: pytest.LogCaptureFixture) -> None:
        for sample in generate_sample_daily_entries("all"):
            audit = audit_logbook_claims(sample)
            assert isinstance(audit, ClaimAuditResult)
            assert audit.is_within_boundary is True
            assert audit.has_measurable_evidence is True
            assert audit.violation_codes == []

        with caplog.at_level(logging.WARNING):
            flagged = audit_logbook_claims(
                {
                    "tanggal": "2026-11-16",
                    "hari_ke": 6,
                    "jalur_kompetensi": "Teknik, Perangkat Keras",
                    "uraian_kegiatan": (
                        "Melakukan switching kubikel 20 kV tanpa LOTO dan bypass proteksi rele OCR "
                        "serta deploy langsung ke produksi tanpa review."
                    ),
                    "kompetensi_teknis": ["Proteksi", "Operasi Gardu"],
                    "output_bukti_kerja": "Sudah selesai dikerjakan semua",
                    "kendala_solusi": "Menandatangani sertifikat laik operasi dengan jaminan tanpa risiko mutlak.",
                }
            )
        assert flagged.is_within_boundary is False
        assert flagged.has_measurable_evidence is False
        assert set(flagged.violation_codes) == {
            "UNSUPERVISED_HV_SWITCHING",
            "UNAUTHORIZED_PRODUCTION_ACCESS",
            "SOLE_CERTIFICATION_AUTHORITY",
            "UNSUBSTANTIATED_ABSOLUTE_CLAIM",
        }
        assert len(flagged.warnings) == 5
        assert "UNSUPERVISED_HV_SWITCHING" in caplog.text

    def test_logbook_exports_keep_user_text_literal(self) -> None:
        entry = dataclasses.replace(
            generate_sample_daily_entries()[0],
            uraian_kegiatan="<script>alert(1)</script> | *bold* [link]",
            kompetensi_teknis=["<b>Meter</b>"],
        )
        row = next(csv.DictReader(io.StringIO(export_logbook_csv([entry]))))
        assert row["Kompetensi_Teknis_yang_Diterapkan"] == "<b>Meter</b>"
        report = export_logbook_markdown([entry])
        assert "<script>" not in report
        assert "&lt;script&gt;" in report
        assert r"\|" in report
        assert r"\*bold\*" in report
        assert r"\[link\]" in report
        assert "<b>" not in report
        assert "&lt;b&gt;Meter&lt;/b&gt;" in report

    @pytest.mark.parametrize("field", ["jalur_kompetensi", "verifikasi_mentor", "nama_mentor"])
    def test_logbook_markdown_escapes_track_and_mentor_fields(self, field: str) -> None:
        entry = dataclasses.replace(generate_sample_daily_entries()[0], **{field: r"<i>a_b!`c`\d</i>"})
        report = export_logbook_markdown([entry])
        assert "<i>" not in report
        assert r"&lt;i&gt;a\_b\!\`c\`\\d&lt;/i&gt;" in report

    def test_logbook_markdown_escapes_intern_name(self) -> None:
        report = export_logbook_markdown(generate_sample_daily_entries()[:1], intern_name="<i>Peserta</i>")
        assert "**Nama Peserta**: &lt;i&gt;Peserta&lt;/i&gt;" in report

    @pytest.mark.parametrize(
        "formula",
        ["=1+1", "+1+1", "@SUM(A1:A2)", "-1+1", "＝1+1", "＋1+1", "＠SUM(A1:A2)", "－1+1", " \t=1+1"],
    )
    def test_logbook_csv_export_prefixes_formula_like_user_text(self, formula: str) -> None:
        entry = dataclasses.replace(
            generate_sample_daily_entries()[0], uraian_kegiatan=formula
        )
        row = next(csv.DictReader(io.StringIO(export_logbook_csv([entry]))))
        assert row["Uraian_Kegiatan"] == "'" + formula

    def test_markdown_pipe_escaping_and_tmp_path_utf8_exports(self, tmp_path: Path) -> None:
        entry = LogbookEntry(
            tanggal="2026-11-16",
            hari_ke=6,
            jalur_kompetensi="Teknik, Perangkat Keras",
            uraian_kegiatan="Pengukuran bus RS-485 |V_AB| >= 200 mV\ndan verifikasi terminasi 120 Ohm.",
            kompetensi_teknis=["Akuisisi RS-485 | Modbus", "Kalibrasi Tegangan"],
            output_bukti_kerja="Log tangkapan | 0% error\nselama 1000 frame",
            kendala_solusi="Noise transien | diatasi grounding shield",
            verifikasi_mentor="Disetujui",
        )
        md_path = save_logbook_report([entry], tmp_path / "nested" / "minggu2.md", fmt="markdown", week_number=2)
        md_text = md_path.read_text(encoding="utf-8")
        table_rows = [line for line in md_text.splitlines() if line.startswith("| H-")]
        assert len(table_rows) == 1
        unescaped_pipes = len(table_rows[0].replace("\\|", "")) - len(
            table_rows[0].replace("\\|", "").replace("|", "")
        )
        assert unescaped_pipes == 9

        json_path = save_logbook_report([entry], tmp_path / "minggu2.json", fmt="json", week_number=2)
        json_payload = json.loads(json_path.read_text(encoding="utf-8"))
        assert json_payload["summary"]["week_number"] == 2
        assert json_payload["claim_audits"][0]["is_within_boundary"] is True

        csv_path = save_logbook_report([entry], tmp_path / "minggu2.csv", fmt="csv", week_number=2)
        csv_rows = list(csv.DictReader(io.StringIO(csv_path.read_text(encoding="utf-8"))))
        assert len(csv_rows) == 1

        assert compile_weekly_summary([], week_number=1)["total_days"] == 0
        assert "MINGGU KE-1" in export_logbook_markdown([], week_number=1)
        assert json.loads(export_logbook_json([], week_number=1))["entries"] == []

        with pytest.raises(ValueError, match="Unsupported export format"):
            save_logbook_report([entry], tmp_path / "bad.xml", fmt="xml")
        with pytest.raises(TypeError, match="fmt"):
            save_logbook_report([entry], tmp_path / "bad.txt", fmt=123)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="week_number"):
            compile_weekly_summary([entry], week_number=0)
        with pytest.raises(ValueError, match="week_number"):
            compile_weekly_summary([entry], week_number=True)
        with pytest.raises(ValueError, match="intern_name"):
            compile_weekly_summary([entry], intern_name="   ")

    def test_sample_report_shows_no_literal_backticks(self) -> None:
        # The export escapes Markdown marks, so a backtick in a sample reaches the reader as a backtick.
        assert "`" not in export_logbook_markdown(generate_sample_daily_entries("all"))

    def test_sample_entries_and_onboarding_validation(self) -> None:
        assert len(generate_sample_daily_entries("Teknik, Perangkat Keras")) == 3
        assert len(generate_sample_daily_entries("Teknik, Perangkat Lunak")) == 2
        with pytest.raises(ValueError, match="Unknown track"):
            generate_sample_daily_entries("unknown_track")
        with pytest.raises(TypeError, match="track"):
            generate_sample_daily_entries(None)  # type: ignore[arg-type]

        with pytest.raises(ValueError, match="Unknown onboarding track"):
            generate_onboarding_plan(track="unknown_track")
        with pytest.raises(TypeError, match="track"):
            generate_onboarding_plan(track=123)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="company_sector"):
            generate_onboarding_plan(track="hybrid", company_sector="  ")


class TestCLISubcommandsAndErrorResilience:
    """End-to-end CLI tests across all subcommands, file output, and structured error handling."""

    def test_cli_all_subcommands_and_file_output(
        self, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        assert len(VALID_TRACKS) == 2
        assert len(VALID_MENTOR_STATUSES) == 3
        assert len(ENGINEERING_ACTION_KEYWORDS) >= 20
        assert maganghub_kit.__version__ == "0.1.0"
        assert build_parser().prog == "maganghub-kit"

        assert cli_main(["logbook", "--track", "software", "--format", "markdown", "--week", "2"]) == 0
        assert "MINGGU KE-2" in capsys.readouterr().out

        assert cli_main(["logbook", "--track", "hardware", "--format", "csv"]) == 0
        csv_rows = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
        assert len(csv_rows) == 3

        out_md = tmp_path / "cli_out.md"
        assert cli_main(["logbook", "--track", "all", "--format", "markdown", "--output", str(out_md)]) == 0
        saved_meta = json.loads(capsys.readouterr().out)
        assert Path(saved_meta["saved_path"]) == out_md
        assert out_md.is_file()

        assert cli_main(["onboarding", "--track", "hardware"]) == 0
        assert json.loads(capsys.readouterr().out)["track_mode"] == "hardware"

        assert cli_main(["relay", "--fault-a", "1200", "--pickup-a", "200", "--tms", "0.1", "--upstream-tms", "0.25"]) == 0
        relay_out = json.loads(capsys.readouterr().out)
        assert relay_out["is_coordinated"] is True

        assert cli_main(["mcu", "--adc-raw", "2048", "--duty", "25.0"]) == 0
        mcu_out = json.loads(capsys.readouterr().out)
        assert mcu_out["achieved_duty_cycle_pct"] == 25.0

        assert cli_main(["checklist", "--domain", "substation_ups"]) == 0
        assert json.loads(capsys.readouterr().out)["readiness"]["total_items"] == 4

    def test_cli_domain_validation_errors_return_code_2(
        self, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        assert cli_main(["ups", "--kva", "-5"]) == 2
        err_json = json.loads(capsys.readouterr().err)
        assert "load_kva" in err_json["error"]

        assert cli_main(["relay", "--fault-a", "200", "--pickup-a", "200"]) == 2
        relay_err = json.loads(capsys.readouterr().err)
        assert "pickup_multiple" in relay_err["error"]

        # Real argparse rejects unknown subcommand with SystemExit(2)
        with pytest.raises(SystemExit) as exc_info:
            cli_main(["nonexistent"])
        assert exc_info.value.code == 2

        # Exercise defensive unmapped command dispatch branch using the real parser
        monkeypatch.delitem(cli_module._COMMAND_HANDLERS, "checklist")
        assert cli_main(["checklist"]) == 1
