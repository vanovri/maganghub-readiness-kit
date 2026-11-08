"""Property-based testing suite (Hypothesis) for maganghub-readiness-kit with independent oracles."""

from __future__ import annotations

import zlib

import pytest

hypothesis = pytest.importorskip("hypothesis")
from hypothesis import given, settings, strategies as st

from maganghub_kit.field_calculators import (
    IEC_IDMT_CURVES,
    calculate_crc32,
    calculate_idmt_trip_time_s,
    calculate_mcu_adc_pwm,
    calculate_modbus_crc16,
    calculate_ups_autonomy,
    verify_modbus_frame,
)
from maganghub_kit.logbook import LogbookEntry, export_logbook_markdown


def _independent_crc16_ibm_residue(data: bytes) -> int:
    """Independent reference implementation of CRC-16/MODBUS via polynomial division."""
    reg = 0xFFFF
    for b in data:
        reg ^= b
        for _ in range(8):
            reg = (reg >> 1) ^ 0xA001 if (reg & 1) else (reg >> 1)
    return reg & 0xFFFF


@settings(max_examples=200, deadline=None)
@given(
    payload=st.binary(min_size=2, max_size=96),
    flip_idx=st.integers(0, 95),
    flip_bit=st.integers(0, 7),
)
def test_prop_modbus_crc16_zero_residue_theorem_and_single_bit_error_detection(
    payload: bytes, flip_idx: int, flip_bit: int
) -> None:
    crc_info = calculate_modbus_crc16(payload)
    crc_val = crc_info["crc16_int"]
    lo, hi = crc_val & 0xFF, (crc_val >> 8) & 0xFF
    frame = payload + bytes([lo, hi])

    # Algebraic CRC property: running CRC-16 over (payload || crc_le) always yields residue 0x0000
    assert _independent_crc16_ibm_residue(frame) == 0x0000
    assert verify_modbus_frame(frame)["is_valid"] is True

    # Flipping any single bit anywhere in the frame must invalidate the frame
    pos = flip_idx % len(frame)
    corrupted = bytearray(frame)
    corrupted[pos] ^= 1 << flip_bit
    assert verify_modbus_frame(bytes(corrupted))["is_valid"] is False


@settings(max_examples=200, deadline=None)
@given(payload=st.binary(min_size=1, max_size=256))
def test_prop_crc32_matches_stdlib_zlib_oracle(payload: bytes) -> None:
    got_hex = calculate_crc32(payload)
    expected = zlib.crc32(payload) & 0xFFFFFFFF
    assert int(got_hex, 16) == expected


@settings(max_examples=150, deadline=None)
@given(
    curve=st.sampled_from(list(IEC_IDMT_CURVES.keys())),
    psm1=st.floats(1.1, 20.0, allow_nan=False, allow_infinity=False),
    psm_delta=st.floats(0.5, 20.0, allow_nan=False, allow_infinity=False),
    tms=st.floats(0.05, 1.0, allow_nan=False, allow_infinity=False),
    scale=st.floats(1.2, 3.0, allow_nan=False, allow_infinity=False),
)
def test_prop_idmt_strict_inverse_monotonicity_and_tms_homogeneity(
    curve: str, psm1: float, psm_delta: float, tms: float, scale: float
) -> None:
    psm2 = psm1 + psm_delta
    t1 = calculate_idmt_trip_time_s(psm1, tms=tms, curve=curve)
    t2 = calculate_idmt_trip_time_s(psm2, tms=tms, curve=curve)

    # Higher fault multiple must strictly trip faster
    assert t2 < t1

    # Linear homogeneity in TMS: t(M, k * TMS) == k * t(M, TMS) within rounding tolerance
    t_scaled = calculate_idmt_trip_time_s(psm1, tms=tms * scale, curve=curve)
    assert t_scaled == pytest.approx(t1 * scale, abs=1e-3)


@settings(max_examples=120, deadline=None)
@given(
    kva1=st.floats(5.0, 50.0, allow_nan=False, allow_infinity=False),
    kva_delta=st.floats(2.0, 50.0, allow_nan=False, allow_infinity=False),
    ah1=st.floats(40.0, 200.0, allow_nan=False, allow_infinity=False),
    ah_delta=st.floats(20.0, 200.0, allow_nan=False, allow_infinity=False),
)
def test_prop_ups_autonomy_monotonic_in_load_and_capacity(
    kva1: float, kva_delta: float, ah1: float, ah_delta: float
) -> None:
    r_base = calculate_ups_autonomy(load_kva=kva1, battery_ah=ah1)
    r_heavier = calculate_ups_autonomy(load_kva=kva1 + kva_delta, battery_ah=ah1)
    r_bigger_batt = calculate_ups_autonomy(load_kva=kva1, battery_ah=ah1 + ah_delta)

    assert r_heavier.dc_discharge_current_a > r_base.dc_discharge_current_a
    assert r_heavier.estimated_autonomy_minutes < r_base.estimated_autonomy_minutes
    assert r_bigger_batt.estimated_autonomy_minutes > r_base.estimated_autonomy_minutes


@settings(max_examples=120, deadline=None)
@given(
    bits=st.integers(8, 16),
    frac=st.floats(0.0, 1.0, allow_nan=False, allow_infinity=False),
    duty=st.floats(0.0, 100.0, allow_nan=False, allow_infinity=False),
)
def test_prop_mcu_adc_pwm_bounds_and_register_invariants(
    bits: int, frac: float, duty: float
) -> None:
    max_code = (1 << bits) - 1
    raw = int(round(frac * max_code))
    res = calculate_mcu_adc_pwm(adc_raw=raw, adc_resolution_bits=bits, duty_cycle_pct=duty)

    assert 0.0 <= res.adc_pin_voltage_v <= res.vref_v + 1e-4
    assert 0 <= res.pwm_ccr_compare <= res.pwm_arr_period + 1
    assert res.achieved_duty_cycle_pct == pytest.approx(duty, abs=0.1)


@settings(max_examples=100, deadline=None)
@given(
    noisy_text=st.text(
        alphabet=st.sampled_from(["a", "b", " ", "|", "\n", "\r", "\\", "-"]),
        min_size=25,
        max_size=80,
    )
)
def test_prop_markdown_table_pipe_and_newline_escaping_preserves_columns(
    noisy_text: str,
) -> None:
    entry = LogbookEntry(
        tanggal="2026-11-16",
        hari_ke=1,
        jalur_kompetensi="Teknik, Perangkat Lunak",
        uraian_kegiatan=f"Melakukan verifikasi {noisy_text}",
        kompetensi_teknis=[f"Komp1 {noisy_text[:10]}", "Komp2 | Uji"],
        output_bukti_kerja=f"Bukti {noisy_text[:15]}",
        kendala_solusi=f"Solusi {noisy_text[:15]}",
    )
    md = export_logbook_markdown([entry], week_number=1)
    rows = [line for line in md.splitlines() if line.startswith("| H-")]
    assert len(rows) == 1
    clean_row = rows[0].replace("\\|", "")
    assert clean_row.count("|") == 9
