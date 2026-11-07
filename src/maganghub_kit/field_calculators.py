"""Deterministic Field Engineering Calculators for Day-1 MagangHub Internship Use.

Includes:
1. UPS & Battery Bank Autonomy Calculator (IEEE 485 & Peukert C-rate adjustment)
2. IEC 60255 Inverse-Time Overcurrent Relay (IDMT) Grading & Coordination Margin Calculator
3. Embedded STM32/ESP32 ADC Linear Scaling & Timer PWM Duty-Cycle Calculator
4. Industrial Serial / Modbus RTU CRC-16, CRC-32 & UART Frame Timing Calculator
5. Preventive Maintenance & Inspection Checklist Generator (Substation/UPS, IoT Node, Software QA)
"""

from __future__ import annotations

import logging
import math
import zlib
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from typing import Any, Final, TypedDict

logger = logging.getLogger(__name__)


class ModbusCRCResult(TypedDict):
    """Typed contract for Modbus RTU CRC-16 & IEEE 802.3 CRC-32 calculation results."""

    payload_bytes: int
    payload_hex: str
    crc16_int: int
    crc16_hex_register: str
    crc16_low_byte_hex: str
    crc16_high_byte_hex: str
    crc16_wire_order_hex: str
    complete_frame_hex: str
    crc32_int: int
    crc32_hex: str


class ModbusFrameVerificationResult(TypedDict):
    """Typed contract for Modbus RTU complete wire-frame verification."""

    is_valid: bool
    frame_hex: str
    payload_hex: str
    received_crc_wire_hex: str
    expected_crc_wire_hex: str
    received_crc_int: int
    expected_crc_int: int
    crc32_payload_hex: str


class ModbusUARTTimingResult(TypedDict):
    """Typed contract for Modbus over Serial Line V1.02 UART timing & DMA sizing."""

    baud_rate: int
    bits_per_char: int
    bit_time_us: float
    char_time_ms: float
    timer_mode: str
    t1_5_interchar_max_ms: float
    t3_5_silent_interval_ms: float
    request_bytes: int
    response_bytes: int
    tx_frame_time_ms: float
    rx_frame_time_ms: float
    slave_turnaround_ms: float
    single_transaction_ms: float
    num_slaves: int
    bus_cycle_all_slaves_ms: float
    max_bus_cycles_per_second: float
    recommended_dma_ring_buffer_bytes: int


class PMChecklistItem(TypedDict):
    """Typed contract for a Preventive Maintenance / QA inspection item."""

    id: str
    domain: str
    category: str
    item: str
    standard_reference: str
    acceptance_criteria: str
    severity: str
    status: str


class ChecklistReadinessResult(TypedDict):
    """Typed contract for Preventive Maintenance readiness gate evaluation."""

    total_items: int
    passed_items: int
    critical_failures: int
    readiness_pct: float
    ready_for_operation: bool


@dataclass(frozen=True)
class UPSCalculationResult:
    """Immutable result of deterministic UPS & Battery Bank Sizing / Autonomy calculation."""

    load_kva: float
    power_factor: float
    active_power_kw: float
    inverter_efficiency: float
    dc_input_power_kw: float
    dc_bus_voltage: float
    dc_discharge_current_a: float
    battery_ah_per_string: float
    parallel_strings: int
    total_installed_ah: float
    num_12v_blocks_per_string: int
    total_12v_blocks: int
    dod_limit: float
    aging_factor: float
    peukert_exponent: float
    usable_energy_kwh: float
    estimated_autonomy_minutes: float
    target_backup_minutes: float
    recommended_ah_for_target: float
    meets_target: bool
    status: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class IDMTRelayResult:
    """Immutable result of IEC 60255 IDMT overcurrent relay trip & coordination calculation."""

    curve_key: str
    curve_label: str
    fault_current_a: float
    pickup_current_a: float
    pickup_multiple: float
    tms: float
    downstream_trip_time_s: float
    upstream_trip_time_s: float | None
    grading_margin_s: float | None
    min_grading_margin_s: float
    is_coordinated: bool | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class MCUAdcPwmResult:
    """Immutable result of STM32/ESP32 ADC scaling and PWM timer register calculation."""

    adc_raw: int
    adc_resolution_bits: int
    adc_max_code: int
    vref_v: float
    adc_pin_voltage_v: float
    scaled_engineering_value: float
    pwm_arr_period: int
    pwm_ccr_compare: int
    requested_duty_cycle_pct: float
    achieved_duty_cycle_pct: float
    achieved_pwm_frequency_hz: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


IEC_IDMT_CURVES: Final[dict[str, tuple[float, float, str]]] = {
    "standard_inverse": (0.14, 0.02, "IEC Standard Inverse (SI)"),
    "very_inverse": (13.5, 1.0, "IEC Very Inverse (VI)"),
    "extremely_inverse": (80.0, 2.0, "IEC Extremely Inverse (EI)"),
    "long_time_inverse": (120.0, 1.0, "IEC Long-Time Inverse (LTI)"),
}


def _require_finite_float(value: float, name: str) -> float:
    """Reject booleans, non-numbers, NaN, and +/-Inf, returning a clean float."""
    if type(value) is bool:
        raise ValueError(f"{name} must be a finite numeric value, not bool")
    if not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a real number, got {type(value).__name__}")
    as_float = float(value)
    if not math.isfinite(as_float):
        raise ValueError(f"{name} must be finite (not NaN or Inf)")
    return as_float


def _require_strict_int(value: int, name: str) -> int:
    """Reject booleans and non-integers, returning a strict int."""
    if type(value) is bool:
        raise ValueError(f"{name} must be an integer, not bool")
    if not isinstance(value, int):
        raise TypeError(f"{name} must be an integer, got {type(value).__name__}")
    return value


def _require_positive(value: float, name: str) -> float:
    """Require a strictly positive (> 0) finite float."""
    num = _require_finite_float(value, name)
    if num <= 0.0:
        raise ValueError(f"{name} must be > 0")
    return num


def _require_closed_range(value: float, name: str, low: float, high: float) -> float:
    """Require a finite float within inclusive bounds [low, high]."""
    num = _require_finite_float(value, name)
    if not (low <= num <= high):
        raise ValueError(f"{name} must be between {low} and {high}")
    return num


def _validate_ups_parameters(
    load_kva: float,
    power_factor: float,
    inverter_efficiency: float,
    dc_bus_voltage: float,
    battery_ah: float,
    parallel_strings: int,
    target_backup_minutes: float,
    dod_limit: float,
    aging_factor: float,
    peukert_exponent: float,
    reference_hour_rate: float,
) -> tuple[float, float, float, float, float, int, float, float, float, float, float]:
    """Validate all physical and IEEE 485 parameters for UPS battery sizing."""
    v_kva = _require_positive(load_kva, "load_kva")
    v_pf = _require_closed_range(power_factor, "power_factor", 0.1, 1.0)
    v_eff = _require_closed_range(inverter_efficiency, "inverter_efficiency", 0.5, 1.0)
    v_vdc = _require_positive(dc_bus_voltage, "dc_bus_voltage")
    v_ah = _require_positive(battery_ah, "battery_ah")
    v_strings = _require_strict_int(parallel_strings, "parallel_strings")
    if v_strings < 1:
        raise ValueError("parallel_strings must be >= 1")
    v_target = _require_positive(target_backup_minutes, "target_backup_minutes")
    v_dod = _require_closed_range(dod_limit, "dod_limit", 0.3, 1.0)
    v_aging = _require_closed_range(aging_factor, "aging_factor", 1.0, 1.5)
    v_peukert = _require_closed_range(peukert_exponent, "peukert_exponent", 1.0, 1.3)
    v_ref_h = _require_positive(reference_hour_rate, "reference_hour_rate")
    return v_kva, v_pf, v_eff, v_vdc, v_ah, v_strings, v_target, v_dod, v_aging, v_peukert, v_ref_h


def _compute_peukert_autonomy_hours(
    usable_ah: float,
    discharge_current_a: float,
    peukert_exponent: float,
    reference_hour_rate: float,
) -> float:
    """Compute battery runtime in hours with Peukert high-rate discharge adjustment."""
    i_ref = usable_ah / reference_hour_rate
    if peukert_exponent <= 1.0001:
        return usable_ah / discharge_current_a
    return reference_hour_rate * ((i_ref / discharge_current_a) ** peukert_exponent)


def _compute_recommended_ah(
    discharge_current_a: float,
    target_backup_minutes: float,
    dod_limit: float,
    aging_factor: float,
    peukert_exponent: float,
    reference_hour_rate: float,
) -> float:
    """Compute IEEE 485 recommended total battery Ah for target duration including DoD & aging."""
    target_hours = target_backup_minutes / 60.0
    if peukert_exponent <= 1.0001:
        raw_usable_ah = discharge_current_a * target_hours
    else:
        raw_usable_ah = (
            discharge_current_a
            * reference_hour_rate
            * ((target_hours / reference_hour_rate) ** (1.0 / peukert_exponent))
        )
    return round((raw_usable_ah / dod_limit) * aging_factor, 2)


def calculate_ups_autonomy(
    load_kva: float,
    power_factor: float = 0.85,
    inverter_efficiency: float = 0.92,
    dc_bus_voltage: float = 384.0,
    battery_ah: float = 100.0,
    parallel_strings: int = 1,
    target_backup_minutes: float = 30.0,
    dod_limit: float = 0.80,
    aging_factor: float = 1.25,
    peukert_exponent: float = 1.10,
    reference_hour_rate: float = 10.0,
) -> UPSCalculationResult:
    """Calculate UPS active/DC load, battery discharge current, usable energy, and backup autonomy."""
    v_kva, v_pf, v_eff, v_vdc, v_ah, v_strings, v_target, v_dod, v_aging, v_peukert, v_ref_h = (
        _validate_ups_parameters(
            load_kva, power_factor, inverter_efficiency, dc_bus_voltage, battery_ah,
            parallel_strings, target_backup_minutes, dod_limit, aging_factor,
            peukert_exponent, reference_hour_rate,
        )
    )
    active_power_kw = round(v_kva * v_pf, 3)
    dc_input_power_kw = round((v_kva * v_pf) / v_eff, 3)
    raw_dc_current_a = ((v_kva * v_pf / v_eff) * 1000.0) / v_vdc
    dc_discharge_current_a = round((dc_input_power_kw * 1000.0) / v_vdc, 2)
    eff_current_a = dc_discharge_current_a if dc_discharge_current_a > 0.0 else raw_dc_current_a

    total_installed_ah = round(v_ah * v_strings, 2)
    blocks_per_str = max(1, round(v_vdc / 12.0))
    usable_kwh = round((total_installed_ah * v_vdc * v_dod) / 1000.0, 3)
    autonomy_h = _compute_peukert_autonomy_hours(
        total_installed_ah * v_dod, eff_current_a, v_peukert, v_ref_h
    )
    est_min = round(autonomy_h * 60.0, 2)
    rec_ah = _compute_recommended_ah(eff_current_a, v_target, v_dod, v_aging, v_peukert, v_ref_h)
    meets = est_min >= v_target

    return UPSCalculationResult(
        load_kva=round(v_kva, 2), power_factor=round(v_pf, 3), active_power_kw=active_power_kw,
        inverter_efficiency=round(v_eff, 3), dc_input_power_kw=dc_input_power_kw,
        dc_bus_voltage=round(v_vdc, 2), dc_discharge_current_a=dc_discharge_current_a,
        battery_ah_per_string=round(v_ah, 2), parallel_strings=v_strings,
        total_installed_ah=total_installed_ah, num_12v_blocks_per_string=blocks_per_str,
        total_12v_blocks=blocks_per_str * v_strings, dod_limit=round(v_dod, 2),
        aging_factor=round(v_aging, 2), peukert_exponent=round(v_peukert, 3),
        usable_energy_kwh=usable_kwh, estimated_autonomy_minutes=est_min,
        target_backup_minutes=round(v_target, 2), recommended_ah_for_target=rec_ah,
        meets_target=meets, status="ADEQUATE" if meets else "UNDERSIZED",
    )


def calculate_idmt_trip_time_s(
    pickup_multiple: float,
    tms: float = 0.10,
    curve: str = "standard_inverse",
) -> float:
    """Compute IEC 60255-151 IDMT overcurrent relay operating time in seconds.

    Rejects `pickup_multiple <= 1.0` explicitly to guard against the non-tripping
    asymptote / division-by-zero singularity at I_fault == I_pickup.
    """
    psm = _require_finite_float(pickup_multiple, "pickup_multiple")
    if psm <= 1.0:
        raise ValueError(
            "pickup_multiple must be > 1.0 (relay asymptote: does not trip at or below pickup)"
        )
    v_tms = _require_closed_range(tms, "tms", 0.01, 10.0)
    if not isinstance(curve, str):
        raise TypeError("curve must be a string")
    curve_key = curve.strip().lower()
    if curve_key not in IEC_IDMT_CURVES:
        valid_curves = ", ".join(sorted(IEC_IDMT_CURVES))
        raise ValueError(f"Unknown IEC IDMT curve '{curve}'. Choose from: {valid_curves}")

    k_const, alpha, _ = IEC_IDMT_CURVES[curve_key]
    denominator = (psm**alpha) - 1.0
    if denominator <= 0.0:
        raise ValueError("pickup_multiple too close to 1.0 asymptote for numerical precision")
    return round(v_tms * (k_const / denominator), 4)


def calculate_idmt_relay_grading(
    fault_current_a: float,
    pickup_current_a: float,
    tms: float = 0.10,
    curve: str = "standard_inverse",
    upstream_tms: float | None = None,
    upstream_pickup_current_a: float | None = None,
    min_grading_margin_s: float = 0.30,
) -> IDMTRelayResult:
    """Evaluate IEC 60255 IDMT downstream trip time and optional upstream coordination margin."""
    i_fault = _require_positive(fault_current_a, "fault_current_a")
    i_pickup = _require_positive(pickup_current_a, "pickup_current_a")
    margin_req = _require_closed_range(min_grading_margin_s, "min_grading_margin_s", 0.05, 2.0)

    psm_down = i_fault / i_pickup
    down_trip_s = calculate_idmt_trip_time_s(psm_down, tms=tms, curve=curve)
    curve_key = curve.strip().lower()
    _, _, curve_label = IEC_IDMT_CURVES[curve_key]

    up_trip_s: float | None = None
    grading_margin: float | None = None
    coordinated: bool | None = None

    if upstream_tms is not None:
        up_pickup = (
            _require_positive(upstream_pickup_current_a, "upstream_pickup_current_a")
            if upstream_pickup_current_a is not None
            else i_pickup
        )
        psm_up = i_fault / up_pickup
        up_trip_s = calculate_idmt_trip_time_s(psm_up, tms=upstream_tms, curve=curve_key)
        grading_margin = round(up_trip_s - down_trip_s, 4)
        coordinated = grading_margin >= margin_req

    return IDMTRelayResult(
        curve_key=curve_key,
        curve_label=curve_label,
        fault_current_a=round(i_fault, 2),
        pickup_current_a=round(i_pickup, 2),
        pickup_multiple=round(psm_down, 4),
        tms=round(float(tms), 4),
        downstream_trip_time_s=down_trip_s,
        upstream_trip_time_s=up_trip_s,
        grading_margin_s=grading_margin,
        min_grading_margin_s=round(margin_req, 4),
        is_coordinated=coordinated,
    )


def _validate_mcu_adc_pwm_inputs(
    adc_raw: int,
    adc_resolution_bits: int,
    vref_v: float,
    sensor_gain: float,
    sensor_offset: float,
    duty_cycle_pct: float,
    pwm_frequency_hz: float,
    timer_clock_hz: int,
    prescaler: int,
) -> tuple[int, int, int, float, float, float, float, float, int, int]:
    """Validate STM32/ESP32 ADC and hardware PWM timer inputs."""
    raw_code = _require_strict_int(adc_raw, "adc_raw")
    res_bits = _require_strict_int(adc_resolution_bits, "adc_resolution_bits")
    if not (8 <= res_bits <= 24):
        raise ValueError("adc_resolution_bits must be between 8 and 24")
    max_code = (1 << res_bits) - 1
    if not (0 <= raw_code <= max_code):
        raise ValueError(f"adc_raw must be between 0 and {max_code} for {res_bits}-bit ADC")
    v_ref = _require_positive(vref_v, "vref_v")
    gain = _require_finite_float(sensor_gain, "sensor_gain")
    if gain == 0.0:
        raise ValueError("sensor_gain cannot be 0")
    offset = _require_finite_float(sensor_offset, "sensor_offset")
    duty = _require_closed_range(duty_cycle_pct, "duty_cycle_pct", 0.0, 100.0)
    pwm_hz = _require_positive(pwm_frequency_hz, "pwm_frequency_hz")
    clk_hz = _require_strict_int(timer_clock_hz, "timer_clock_hz")
    psc = _require_strict_int(prescaler, "prescaler")
    if clk_hz < 1_000:
        raise ValueError("timer_clock_hz must be >= 1000 Hz")
    if psc < 1:
        raise ValueError("prescaler must be >= 1")
    return raw_code, res_bits, max_code, v_ref, gain, offset, duty, pwm_hz, clk_hz, psc


def calculate_mcu_adc_pwm(
    adc_raw: int,
    adc_resolution_bits: int = 12,
    vref_v: float = 3.3,
    sensor_gain: float = 1.0,
    sensor_offset: float = 0.0,
    duty_cycle_pct: float = 50.0,
    pwm_frequency_hz: float = 20_000.0,
    timer_clock_hz: int = 80_000_000,
    prescaler: int = 1,
) -> MCUAdcPwmResult:
    """Compute STM32/ESP32 ADC voltage/sensor scaling and hardware timer PWM ARR/CCR registers."""
    raw_code, res_bits, max_code, v_ref, gain, offset, duty, pwm_hz, clk_hz, psc = (
        _validate_mcu_adc_pwm_inputs(
            adc_raw, adc_resolution_bits, vref_v, sensor_gain, sensor_offset,
            duty_cycle_pct, pwm_frequency_hz, timer_clock_hz, prescaler,
        )
    )
    ticks_per_period = round(clk_hz / (psc * pwm_hz))
    if ticks_per_period < 2:
        raise ValueError("pwm_frequency_hz is too high for the given timer_clock_hz and prescaler")

    arr_period = ticks_per_period - 1
    ccr_compare = min(ticks_per_period, max(0, round((ticks_per_period * duty) / 100.0)))
    pin_voltage = (raw_code / max_code) * v_ref
    scaled_val = pin_voltage * gain + offset

    return MCUAdcPwmResult(
        adc_raw=raw_code, adc_resolution_bits=res_bits, adc_max_code=max_code,
        vref_v=round(v_ref, 4), adc_pin_voltage_v=round(pin_voltage, 6),
        scaled_engineering_value=round(scaled_val, 6), pwm_arr_period=arr_period,
        pwm_ccr_compare=ccr_compare, requested_duty_cycle_pct=round(duty, 4),
        achieved_duty_cycle_pct=round((ccr_compare / ticks_per_period) * 100.0, 4),
        achieved_pwm_frequency_hz=round(clk_hz / (psc * ticks_per_period), 3),
    )


def _parse_hex_or_bytes(data: bytes | str) -> bytes:
    """Parse either raw bytes or a hex string like '01 03 00 00 00 02' into bytes."""
    if isinstance(data, bytes):
        if len(data) == 0:
            raise ValueError("Payload data cannot be empty.")
        return data
    if isinstance(data, str):
        cleaned = data.replace("0x", "").replace("0X", "").replace(",", " ").replace("-", " ")
        hex_compact = "".join(cleaned.split())
        if not hex_compact:
            raise ValueError("Hex string cannot be empty.")
        if len(hex_compact) % 2 != 0:
            raise ValueError("Hex string must have an even number of hexadecimal digits.")
        try:
            return bytes.fromhex(hex_compact)
        except ValueError as exc:
            logger.debug("Invalid hexadecimal payload %r: %s", data, exc)
            raise ValueError(f"Invalid hexadecimal digits in payload: {exc}") from exc
    raise TypeError("data must be bytes or hex str")


def _compute_crc16_modbus_register(payload: bytes) -> int:
    """Compute standard Modbus RTU 16-bit CRC register (polynomial 0xA001 reflected, init 0xFFFF)."""
    crc = 0xFFFF
    for byte in payload:
        crc ^= byte
        for _ in range(8):
            crc = ((crc >> 1) ^ 0xA001) if (crc & 0x0001) else (crc >> 1)
    return crc


def calculate_modbus_crc16(data: bytes | str) -> ModbusCRCResult:
    """Calculate standard Modbus RTU CRC-16 (wire order Low-Byte first) and IEEE CRC-32."""
    payload = _parse_hex_or_bytes(data)
    crc = _compute_crc16_modbus_register(payload)
    low_byte = crc & 0xFF
    high_byte = (crc >> 8) & 0xFF
    complete_frame = payload + bytes([low_byte, high_byte])
    crc32_val = zlib.crc32(payload) & 0xFFFFFFFF

    return {
        "payload_bytes": len(payload),
        "payload_hex": " ".join(f"{b:02X}" for b in payload),
        "crc16_int": crc,
        "crc16_hex_register": f"0x{crc:04X}",
        "crc16_low_byte_hex": f"0x{low_byte:02X}",
        "crc16_high_byte_hex": f"0x{high_byte:02X}",
        "crc16_wire_order_hex": f"{low_byte:02X} {high_byte:02X}",
        "complete_frame_hex": " ".join(f"{b:02X}" for b in complete_frame),
        "crc32_int": crc32_val,
        "crc32_hex": f"0x{crc32_val:08X}",
    }


def calculate_crc32(data: bytes | str) -> str:
    """Compute IEEE 802.3 CRC-32 hexadecimal string (e.g. '0x12345678') for payload integrity."""
    payload = _parse_hex_or_bytes(data)
    val = zlib.crc32(payload) & 0xFFFFFFFF
    return f"0x{val:08X}"


def verify_modbus_frame(frame_hex: bytes | str) -> ModbusFrameVerificationResult:
    """Verify a complete Modbus RTU frame (including 2-byte trailing CRC-16 in wire order)."""
    raw = _parse_hex_or_bytes(frame_hex)
    if len(raw) < 4:
        raise ValueError("Complete Modbus RTU frame must be at least 4 bytes (2 payload + 2 CRC).")

    payload = raw[:-2]
    received_low = raw[-2]
    received_high = raw[-1]
    received_crc = (received_high << 8) | received_low

    calc = calculate_modbus_crc16(payload)
    expected_crc = calc["crc16_int"]

    return {
        "is_valid": received_crc == expected_crc,
        "frame_hex": " ".join(f"{b:02X}" for b in raw),
        "payload_hex": calc["payload_hex"],
        "received_crc_wire_hex": f"{received_low:02X} {received_high:02X}",
        "expected_crc_wire_hex": calc["crc16_wire_order_hex"],
        "received_crc_int": received_crc,
        "expected_crc_int": expected_crc,
        "crc32_payload_hex": calc["crc32_hex"],
    }


def _validate_uart_timing_inputs(
    baud_rate: int,
    request_bytes: int,
    response_bytes: int,
    bits_per_char: int,
    slave_turnaround_ms: float,
    num_slaves: int,
) -> tuple[int, int, int, int, float, int]:
    """Validate Modbus RTU UART timing and DMA buffer calculation parameters."""
    v_baud = _require_strict_int(baud_rate, "baud_rate")
    v_req = _require_strict_int(request_bytes, "request_bytes")
    v_resp = _require_strict_int(response_bytes, "response_bytes")
    v_bits = _require_strict_int(bits_per_char, "bits_per_char")
    v_turn = _require_finite_float(slave_turnaround_ms, "slave_turnaround_ms")
    v_slaves = _require_strict_int(num_slaves, "num_slaves")

    if v_baud <= 0:
        raise ValueError("baud_rate must be > 0")
    if v_req < 1 or v_resp < 1:
        raise ValueError("request_bytes and response_bytes must be >= 1")
    if v_bits not in (10, 11, 12):
        raise ValueError("bits_per_char must be 10, 11, or 12")
    if v_turn < 0.0:
        raise ValueError("slave_turnaround_ms must be >= 0")
    if v_slaves < 1:
        raise ValueError("num_slaves must be >= 1")
    return v_baud, v_req, v_resp, v_bits, v_turn, v_slaves


def _compute_modbus_char_timers(baud_rate: int, char_time_ms: float) -> tuple[float, float, str]:
    """Compute Modbus V1.02 T1.5 inter-character and T3.5 silent interval timers."""
    if baud_rate <= 19200:
        return 1.5 * char_time_ms, 3.5 * char_time_ms, "Char-Proportional (<= 19200 bps)"
    return 0.750, 1.750, "Fixed High-Speed Timer (> 19200 bps)"


def calculate_modbus_uart_timing(
    baud_rate: int = 19200,
    request_bytes: int = 8,
    response_bytes: int = 9,
    bits_per_char: int = 11,
    slave_turnaround_ms: float = 5.0,
    num_slaves: int = 4,
) -> ModbusUARTTimingResult:
    """Calculate Modbus RTU / UART frame transmission timing, T1.5/T3.5 intervals, and DMA buffer size."""
    v_baud, v_req, v_resp, v_bits, v_turn, v_slaves = _validate_uart_timing_inputs(
        baud_rate, request_bytes, response_bytes, bits_per_char, slave_turnaround_ms, num_slaves
    )
    bit_time_us = round(1_000_000.0 / v_baud, 3)
    char_time_ms = (v_bits * 1000.0) / v_baud
    t1_5_ms, t3_5_ms, timer_mode = _compute_modbus_char_timers(v_baud, char_time_ms)

    tx_frame_time_ms = v_req * char_time_ms
    rx_frame_time_ms = v_resp * char_time_ms
    single_transaction_ms = tx_frame_time_ms + t3_5_ms + v_turn + rx_frame_time_ms + t3_5_ms
    bus_cycle_all_slaves_ms = single_transaction_ms * v_slaves
    max_polls_per_sec = 1000.0 / bus_cycle_all_slaves_ms

    min_buf = max(64, 4 * max(v_req, v_resp))
    dma_ring_buffer_bytes = 1 << (min_buf - 1).bit_length()

    return {
        "baud_rate": v_baud,
        "bits_per_char": v_bits,
        "bit_time_us": bit_time_us,
        "char_time_ms": round(char_time_ms, 4),
        "timer_mode": timer_mode,
        "t1_5_interchar_max_ms": round(t1_5_ms, 4),
        "t3_5_silent_interval_ms": round(t3_5_ms, 4),
        "request_bytes": v_req,
        "response_bytes": v_resp,
        "tx_frame_time_ms": round(tx_frame_time_ms, 3),
        "rx_frame_time_ms": round(rx_frame_time_ms, 3),
        "slave_turnaround_ms": round(v_turn, 3),
        "single_transaction_ms": round(single_transaction_ms, 3),
        "num_slaves": v_slaves,
        "bus_cycle_all_slaves_ms": round(bus_cycle_all_slaves_ms, 3),
        "max_bus_cycles_per_second": round(max_polls_per_sec, 2),
        "recommended_dma_ring_buffer_bytes": dma_ring_buffer_bytes,
    }


_SUBSTATION_UPS_CHECKLIST: Final[tuple[PMChecklistItem, ...]] = (
    {
        "id": "PM-UPS-01",
        "domain": "substation_ups",
        "category": "K3 & Lingkungan Ruang Panel/Baterai",
        "item": "Verifikasi suhu ruangan baterai (20–25 °C), ventilasi/exhaust fan aktif, dan ketersediaan APD/LOTO.",
        "standard_reference": "IEEE 485 / PUIL 2020",
        "acceptance_criteria": "Suhu <= 25 °C, kelembaban < 70% RH, tidak ada bau asam/kondensasi.",
        "severity": "CRITICAL",
        "status": "PASS",
    },
    {
        "id": "PM-UPS-02",
        "domain": "substation_ups",
        "category": "Inspeksi Visual & Termal Bank Baterai VRLA",
        "item": "Periksa fisik blok baterai dari keretakan, kebocoran elektrolit, korosi terminal, dan titik panas (thermal camera).",
        "standard_reference": "IEEE 1188",
        "acceptance_criteria": "Tidak ada pembengkakan casing; delta suhu antar-konektor < 3 °C terhadap ambient.",
        "severity": "CRITICAL",
        "status": "PASS",
    },
    {
        "id": "PM-UPS-03",
        "domain": "substation_ups",
        "category": "Parameter Kelistrikan Rectifier & Inverter UPS",
        "item": "Catat tegangan float bus DC, arus ripple DC, persentase beban kVA/kW per fasa, dan status log alarm pada HMI.",
        "standard_reference": "IEC 62040-3",
        "acceptance_criteria": "Tegangan sel float 2.25–2.27 V/sel (13.5–13.65 V/blok 12V); beban < 80% kapasitas terpasang.",
        "severity": "MAJOR",
        "status": "PASS",
    },
    {
        "id": "PM-UPS-04",
        "domain": "substation_ups",
        "category": "Rele Proteksi & Panel Distribusi",
        "item": "Verifikasi indikator sehat (healthy LED) rele proteksi OCR/GFR dan catu daya DC tripping coil.",
        "standard_reference": "SPLN / IEC 60255",
        "acceptance_criteria": "Lampu sehat menyala normal, tegangan suplai kontrol 110/24 VDC dalam toleransi +/- 5%.",
        "severity": "CRITICAL",
        "status": "PASS",
    },
)

_IOT_SENSOR_CHECKLIST: Final[tuple[PMChecklistItem, ...]] = (
    {
        "id": "PM-IOT-01",
        "domain": "iot_sensor_node",
        "category": "Catu Daya & Regulasi Node Mikrokontroler (STM32/ESP32)",
        "item": "Ukur tegangan rail 3.3V / 5.0V dan ripple buck converter pada board akuisisi data.",
        "standard_reference": "IPC-A-610 / Datasheet MCU",
        "acceptance_criteria": "Tegangan 3.30V +/- 2% (3.23–3.36 V), ripple peak-to-peak < 50 mV.",
        "severity": "CRITICAL",
        "status": "PASS",
    },
    {
        "id": "PM-IOT-02",
        "domain": "iot_sensor_node",
        "category": "Integritas Bus Serial RS-485 & Modbus RTU",
        "item": "Periksa tegangan diferensial jalur A-B, resistor terminasi 120 Ohm di ujung bus, dan tingkat CRC-16 error.",
        "standard_reference": "TIA/EIA-485-A & Modbus V1.02",
        "acceptance_criteria": "|V_AB| >= 200 mV saat aktif; CRC-16 error rate < 0.1% dari 1.000 frame.",
        "severity": "MAJOR",
        "status": "PASS",
    },
    {
        "id": "PM-IOT-03",
        "domain": "iot_sensor_node",
        "category": "Kalibrasi Sensor & Watchdog Timer",
        "item": "Bandingkan pembacaan ADC sensor terhadap alat ukur referensi terkalibrasi dan uji fungsi auto-recovery WDT.",
        "standard_reference": "ISO/IEC 17025 Internal QA",
        "acceptance_criteria": "Deviasi pembacaan < 1.5% FS; perangkat otomatis pulih < 5 detik pasca gangguan simulasi.",
        "severity": "MAJOR",
        "status": "PASS",
    },
)

_SOFTWARE_QA_CHECKLIST: Final[tuple[PMChecklistItem, ...]] = (
    {
        "id": "PM-SW-01",
        "domain": "software_deployment_qa",
        "category": "Automated Test Suite & Determinisme Kalkulasi",
        "item": "Jalankan seluruh unit test (`pytest`) dan verifikasi akurasi fungsi kalkulator teknis & validator logbook.",
        "standard_reference": "IEEE 829 / Clean Code QA",
        "acceptance_criteria": "100% unit tests lulus tanpa warning kritis; hasil perhitungan identik terhadap benchmark.",
        "severity": "CRITICAL",
        "status": "PASS",
    },
    {
        "id": "PM-SW-02",
        "domain": "software_deployment_qa",
        "category": "Validasi Skema Data & Sanitasi Input",
        "item": "Pastikan parser telemetri dan form input menangani nilai ekstrem, byte korup, serta zona waktu ISO-8601.",
        "standard_reference": "OWASP Input Validation",
        "acceptance_criteria": "Input tidak valid ditolak dengan pesan error terstruktur tanpa menghentikan proses utama.",
        "severity": "MAJOR",
        "status": "PASS",
    },
    {
        "id": "PM-SW-03",
        "domain": "software_deployment_qa",
        "category": "Kesiapan Operasional Offline-First & Backup Log",
        "item": "Verifikasi dashboard/workbench berfungsi penuh tanpa internet publik dan ekspor laporan (MD/CSV) berjalan mulus.",
        "standard_reference": "Internal SOP Rekayasa Perangkat Lunak",
        "acceptance_criteria": "Waktu muat halaman < 100 ms luring; file ekspor terbaca rapi di Excel & Markdown viewer.",
        "severity": "MINOR",
        "status": "PASS",
    },
)

_CHECKLIST_BY_DOMAIN: Final[dict[str, tuple[PMChecklistItem, ...]]] = {
    "substation_ups": _SUBSTATION_UPS_CHECKLIST,
    "iot_sensor_node": _IOT_SENSOR_CHECKLIST,
    "software_deployment_qa": _SOFTWARE_QA_CHECKLIST,
    "all": _SUBSTATION_UPS_CHECKLIST + _IOT_SENSOR_CHECKLIST + _SOFTWARE_QA_CHECKLIST,
}


def generate_pm_checklist(domain: str = "all") -> list[PMChecklistItem]:
    """Generate deterministic Preventive Maintenance & Inspection Checklists for Day-1 engineering use."""
    if not isinstance(domain, str):
        raise TypeError("domain must be a string")
    norm = domain.strip().lower()
    if norm not in _CHECKLIST_BY_DOMAIN:
        raise ValueError(
            f"Unknown checklist domain '{domain}'. Choose from: "
            "'substation_ups', 'iot_sensor_node', 'software_deployment_qa', 'all'."
        )
    return [PMChecklistItem(**item) for item in _CHECKLIST_BY_DOMAIN[norm]]


def evaluate_checklist_readiness(items: Sequence[dict[str, Any] | PMChecklistItem]) -> ChecklistReadinessResult:
    """Evaluate overall readiness score and critical pass status of a PM checklist."""
    if not items:
        return {
            "total_items": 0,
            "passed_items": 0,
            "critical_failures": 0,
            "readiness_pct": 0.0,
            "ready_for_operation": False,
        }

    total = len(items)
    passed = sum(1 for item in items if str(item.get("status", "")).upper() == "PASS")
    critical_failures = sum(
        1
        for item in items
        if str(item.get("severity", "")).upper() == "CRITICAL"
        and str(item.get("status", "")).upper() != "PASS"
    )
    readiness_pct = round((passed / total) * 100.0, 1)

    return {
        "total_items": total,
        "passed_items": passed,
        "critical_failures": critical_failures,
        "readiness_pct": readiness_pct,
        "ready_for_operation": critical_failures == 0 and readiness_pct >= 80.0,
    }
