"""Deterministic Field Engineering Calculators for Day-1 MagangHub Internship Use.

Includes:
1. UPS & Battery Bank Autonomy Calculator (grounded in PT Angkasa Pura Indonesia UPS/converter exposure)
2. Industrial Serial / Modbus RTU CRC-16, CRC-32 & UART Frame Timing Calculator (grounded in STM32/ESP32 telemetry work)
3. Preventive Maintenance & Inspection Checklist Generator (Substation/UPS, IoT Sensor Node, Software Deployment QA)
"""

from __future__ import annotations

import math
import zlib
from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class UPSCalculationResult:
    """Result of deterministic UPS & Battery Bank Sizing / Autonomy calculation."""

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
    """Calculate UPS active/DC load, battery discharge current, usable energy, and backup autonomy.

    Parameters
    ----------
    load_kva : float
        Apparent power load in kVA (> 0).
    power_factor : float
        Load power factor (0.1 to 1.0).
    inverter_efficiency : float
        DC-to-AC inverter efficiency (0.5 to 1.0).
    dc_bus_voltage : float
        Nominal DC link voltage in Volts (> 0, e.g., 384 V for 32 x 12 V VRLA blocks).
    battery_ah : float
        Rated capacity of a single battery string in Ampere-hours (> 0) at `reference_hour_rate`.
    parallel_strings : int
        Number of identical parallel strings (>= 1).
    target_backup_minutes : float
        Required backup duration in minutes (> 0).
    dod_limit : float
        Maximum allowable Depth of Discharge (0.3 to 1.0, default 0.80).
    aging_factor : float
        IEEE 485 aging multiplier for end-of-life sizing (1.0 to 1.5, default 1.25).
    peukert_exponent : float
        Peukert exponent for high-rate discharge adjustment (1.00 to 1.30, default 1.10).
    reference_hour_rate : float
        Standard C-rate hour basis for `battery_ah` rating (default 10.0 hours for C10 VRLA).
    """
    if load_kva <= 0:
        raise ValueError("load_kva must be > 0")
    if not (0.1 <= power_factor <= 1.0):
        raise ValueError("power_factor must be between 0.1 and 1.0")
    if not (0.5 <= inverter_efficiency <= 1.0):
        raise ValueError("inverter_efficiency must be between 0.5 and 1.0")
    if dc_bus_voltage <= 0:
        raise ValueError("dc_bus_voltage must be > 0")
    if battery_ah <= 0:
        raise ValueError("battery_ah must be > 0")
    if parallel_strings < 1:
        raise ValueError("parallel_strings must be >= 1")
    if target_backup_minutes <= 0:
        raise ValueError("target_backup_minutes must be > 0")
    if not (0.3 <= dod_limit <= 1.0):
        raise ValueError("dod_limit must be between 0.3 and 1.0")

    active_power_kw = round(load_kva * power_factor, 3)
    dc_input_power_kw = round(active_power_kw / inverter_efficiency, 3)
    dc_discharge_current_a = round((dc_input_power_kw * 1000.0) / dc_bus_voltage, 2)

    total_installed_ah = round(battery_ah * parallel_strings, 2)
    num_12v_blocks_per_string = max(1, round(dc_bus_voltage / 12.0))
    total_12v_blocks = num_12v_blocks_per_string * parallel_strings

    usable_energy_kwh = round((total_installed_ah * dc_bus_voltage * dod_limit) / 1000.0, 3)

    # Peukert-adjusted autonomy calculation based on C-rate reference_hour_rate:
    # Nominal reference current I_ref = (total_installed_ah * dod_limit) / reference_hour_rate
    usable_ah = total_installed_ah * dod_limit
    i_ref = usable_ah / reference_hour_rate
    if peukert_exponent <= 1.0001:
        autonomy_hours = usable_ah / dc_discharge_current_a
    else:
        autonomy_hours = reference_hour_rate * ((i_ref / dc_discharge_current_a) ** peukert_exponent)

    estimated_autonomy_minutes = round(autonomy_hours * 60.0, 2)

    # Recommended Ah sizing to meet target_backup_minutes including DoD and IEEE 485 aging factor
    target_hours = target_backup_minutes / 60.0
    if peukert_exponent <= 1.0001:
        raw_required_usable_ah = dc_discharge_current_a * target_hours
    else:
        raw_required_usable_ah = (
            dc_discharge_current_a
            * reference_hour_rate
            * ((target_hours / reference_hour_rate) ** (1.0 / peukert_exponent))
        )

    recommended_ah_for_target = round((raw_required_usable_ah / dod_limit) * aging_factor, 2)
    meets_target = estimated_autonomy_minutes >= target_backup_minutes
    status = "ADEQUATE" if meets_target else "UNDERSIZED"

    return UPSCalculationResult(
        load_kva=round(load_kva, 2),
        power_factor=round(power_factor, 3),
        active_power_kw=active_power_kw,
        inverter_efficiency=round(inverter_efficiency, 3),
        dc_input_power_kw=dc_input_power_kw,
        dc_bus_voltage=round(dc_bus_voltage, 2),
        dc_discharge_current_a=dc_discharge_current_a,
        battery_ah_per_string=round(battery_ah, 2),
        parallel_strings=parallel_strings,
        total_installed_ah=total_installed_ah,
        num_12v_blocks_per_string=num_12v_blocks_per_string,
        total_12v_blocks=total_12v_blocks,
        dod_limit=round(dod_limit, 2),
        aging_factor=round(aging_factor, 2),
        peukert_exponent=round(peukert_exponent, 3),
        usable_energy_kwh=usable_energy_kwh,
        estimated_autonomy_minutes=estimated_autonomy_minutes,
        target_backup_minutes=round(target_backup_minutes, 2),
        recommended_ah_for_target=recommended_ah_for_target,
        meets_target=meets_target,
        status=status,
    )


def _parse_hex_or_bytes(data: bytes | str) -> bytes:
    """Parse either raw bytes or a hex string like '01 03 00 00 00 02' into bytes."""
    if isinstance(data, bytes):
        if len(data) == 0:
            raise ValueError("Payload data cannot be empty.")
        return data
    if isinstance(data, str):
        cleaned = data.replace("0x", "").replace("0X", "").replace(",", " ").replace("-", " ")
        hex_Compact = "".join(cleaned.split())
        if not hex_Compact:
            raise ValueError("Hex string cannot be empty.")
        if len(hex_Compact) % 2 != 0:
            raise ValueError("Hex string must have an even number of hexadecimal digits.")
        return bytes.fromhex(hex_Compact)
    raise TypeError("data must be bytes or hex str")


def calculate_modbus_crc16(data: bytes | str) -> dict[str, Any]:
    """Calculate standard Modbus RTU CRC-16 (polynomial 0xA001 reflected, init 0xFFFF) and IEEE CRC-32.

    Note: In Modbus RTU wire transmission, the Low Byte of the CRC-16 is sent first,
    followed by the High Byte (Little-Endian byte order on the wire).
    """
    payload = _parse_hex_or_bytes(data)
    crc = 0xFFFF
    for byte in payload:
        crc ^= byte
        for _ in range(8):
            if crc & 0x0001:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1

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


def verify_modbus_frame(frame_hex: bytes | str) -> dict[str, Any]:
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
    is_valid = received_crc == expected_crc

    return {
        "is_valid": is_valid,
        "frame_hex": " ".join(f"{b:02X}" for b in raw),
        "payload_hex": calc["payload_hex"],
        "received_crc_wire_hex": f"{received_low:02X} {received_high:02X}",
        "expected_crc_wire_hex": calc["crc16_wire_order_hex"],
        "received_crc_int": received_crc,
        "expected_crc_int": expected_crc,
        "crc32_payload_hex": calc["crc32_hex"],
    }


def calculate_modbus_uart_timing(
    baud_rate: int = 19200,
    request_bytes: int = 8,
    response_bytes: int = 9,
    bits_per_char: int = 11,
    slave_turnaround_ms: float = 5.0,
    num_slaves: int = 4,
) -> dict[str, Any]:
    """Calculate Modbus RTU / UART frame transmission timing, silent intervals (T1.5 / T3.5), and DMA buffer size.

    Follows Modbus over Serial Line Specification V1.02:
    - Each RTU character typically consists of 11 bits (1 start + 8 data + 1 parity + 1 stop, or 8N2).
    - For baud rates <= 19200 bps, strict character timing applies: T1.5 = 1.5 * T_char, T3.5 = 3.5 * T_char.
    - For baud rates > 19200 bps, Modbus specification recommends fixed timers: T1.5 = 0.750 ms, T3.5 = 1.750 ms.
    """
    if baud_rate <= 0:
        raise ValueError("baud_rate must be > 0")
    if request_bytes < 1 or response_bytes < 1:
        raise ValueError("request_bytes and response_bytes must be >= 1")
    if bits_per_char not in (10, 11, 12):
        raise ValueError("bits_per_char must be 10, 11, or 12")
    if slave_turnaround_ms < 0:
        raise ValueError("slave_turnaround_ms must be >= 0")
    if num_slaves < 1:
        raise ValueError("num_slaves must be >= 1")

    bit_time_us = round(1_000_000.0 / baud_rate, 3)
    char_time_ms = (bits_per_char * 1000.0) / baud_rate

    if baud_rate <= 19200:
        t1_5_ms = 1.5 * char_time_ms
        t3_5_ms = 3.5 * char_time_ms
        timer_mode = "Char-Proportional (<= 19200 bps)"
    else:
        t1_5_ms = 0.750
        t3_5_ms = 1.750
        timer_mode = "Fixed High-Speed Timer (> 19200 bps)"

    tx_frame_time_ms = request_bytes * char_time_ms
    rx_frame_time_ms = response_bytes * char_time_ms

    # Total transaction time for 1 poll cycle: Request TX + T3.5 + Slave turnaround + Response RX + T3.5
    single_transaction_ms = tx_frame_time_ms + t3_5_ms + slave_turnaround_ms + rx_frame_time_ms + t3_5_ms
    bus_cycle_all_slaves_ms = single_transaction_ms * num_slaves
    max_polls_per_sec = 1000.0 / bus_cycle_all_slaves_ms

    # Recommended STM32/ESP32 UART DMA ring buffer size (power of 2, >= 4x largest frame, min 64 bytes)
    min_buf = max(64, 4 * max(request_bytes, response_bytes))
    dma_ring_buffer_bytes = 1 << (min_buf - 1).bit_length()

    return {
        "baud_rate": baud_rate,
        "bits_per_char": bits_per_char,
        "bit_time_us": bit_time_us,
        "char_time_ms": round(char_time_ms, 4),
        "timer_mode": timer_mode,
        "t1_5_interchar_max_ms": round(t1_5_ms, 4),
        "t3_5_silent_interval_ms": round(t3_5_ms, 4),
        "request_bytes": request_bytes,
        "response_bytes": response_bytes,
        "tx_frame_time_ms": round(tx_frame_time_ms, 3),
        "rx_frame_time_ms": round(rx_frame_time_ms, 3),
        "slave_turnaround_ms": round(slave_turnaround_ms, 3),
        "single_transaction_ms": round(single_transaction_ms, 3),
        "num_slaves": num_slaves,
        "bus_cycle_all_slaves_ms": round(bus_cycle_all_slaves_ms, 3),
        "max_bus_cycles_per_second": round(max_polls_per_sec, 2),
        "recommended_dma_ring_buffer_bytes": dma_ring_buffer_bytes,
    }


def generate_pm_checklist(domain: str = "all") -> list[dict[str, Any]]:
    """Generate deterministic Preventive Maintenance & Inspection Checklists for Day-1 engineering use.

    Domains:
    - 'substation_ups': Substation / UPS & Battery Bank Visual & Electrical Inspection
    - 'iot_sensor_node': Embedded STM32/ESP32 IoT Sensor Node & RS-485 Telemetry Health Check
    - 'software_deployment_qa': Python/Node.js Automation & Web Service Deployment QA
    - 'all': All three domains combined
    """
    substation_ups_items = [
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
    ]

    iot_sensor_items = [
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
    ]

    software_qa_items = [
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
    ]

    norm = domain.strip().lower()
    if norm == "substation_ups":
        return substation_ups_items
    if norm == "iot_sensor_node":
        return iot_sensor_items
    if norm == "software_deployment_qa":
        return software_qa_items
    if norm == "all":
        return substation_ups_items + iot_sensor_items + software_qa_items
    raise ValueError(
        f"Unknown checklist domain '{domain}'. Choose from: 'substation_ups', 'iot_sensor_node', 'software_deployment_qa', 'all'."
    )


def evaluate_checklist_readiness(items: list[dict[str, Any]]) -> dict[str, Any]:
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
