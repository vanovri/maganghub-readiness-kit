"""Command-line interface for the MagangHub Kemnaker / SIAPkerja Day-1 Engineering Kit."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Callable, Sequence
from typing import Final

from .field_calculators import (
    IEC_IDMT_CURVES,
    calculate_idmt_relay_grading,
    calculate_mcu_adc_pwm,
    calculate_modbus_crc16,
    calculate_modbus_uart_timing,
    calculate_ups_autonomy,
    evaluate_checklist_readiness,
    generate_pm_checklist,
    verify_modbus_frame,
)
from .logbook import (
    compile_weekly_summary,
    export_logbook_csv,
    export_logbook_markdown,
    generate_onboarding_plan,
    generate_sample_daily_entries,
    save_logbook_report,
)

logger = logging.getLogger(__name__)


def _configure_logbook_and_onboarding(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register `logbook` and `onboarding` CLI subparsers."""
    p_log = sub.add_parser("logbook", help="Generate or export MagangHub daily/weekly logbooks")
    p_log.add_argument(
        "--track",
        choices=["all", "hardware", "software"],
        default="all",
        help="Track filter (all, hardware, software)",
    )
    p_log.add_argument(
        "--format",
        choices=["markdown", "csv", "json"],
        default="markdown",
        help="Output format (markdown, csv, json)",
    )
    p_log.add_argument("--week", type=int, default=1, help="Week number (>= 1)")
    p_log.add_argument("--output", default="", help="Optional UTF-8 file path to write report")

    p_onb = sub.add_parser("onboarding", help="Generate 30-60-90 day engineering onboarding plan")
    p_onb.add_argument(
        "--track",
        choices=["hybrid", "hardware", "software"],
        default="hybrid",
        help="Track mode (hybrid, hardware, software)",
    )


def _configure_power_calculators(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register `ups` and `relay` power engineering CLI subparsers."""
    p_ups = sub.add_parser("ups", help="Run UPS & Battery Bank Autonomy Calculator")
    p_ups.add_argument("--kva", type=float, default=30.0, help="Apparent load in kVA (default: 30.0)")
    p_ups.add_argument("--pf", type=float, default=0.85, help="Power factor (default: 0.85)")
    p_ups.add_argument("--eff", type=float, default=0.92, help="Inverter efficiency (default: 0.92)")
    p_ups.add_argument("--vdc", type=float, default=384.0, help="Nominal DC bus voltage in V (default: 384.0)")
    p_ups.add_argument("--ah", type=float, default=100.0, help="Battery Ah per string (default: 100.0)")
    p_ups.add_argument("--strings", type=int, default=1, help="Parallel battery strings (default: 1)")
    p_ups.add_argument("--target-min", type=float, default=30.0, help="Target backup minutes (default: 30.0)")

    p_rel = sub.add_parser("relay", help="Run IEC 60255 IDMT overcurrent relay grading calculator")
    p_rel.add_argument("--fault-a", type=float, default=1200.0, help="Fault current in Amperes")
    p_rel.add_argument("--pickup-a", type=float, default=200.0, help="Relay pickup current in Amperes")
    p_rel.add_argument("--tms", type=float, default=0.15, help="Downstream Time Multiplier Setting")
    p_rel.add_argument(
        "--curve",
        choices=sorted(IEC_IDMT_CURVES),
        default="standard_inverse",
        help="IEC 60255 IDMT curve type",
    )
    p_rel.add_argument("--upstream-tms", type=float, default=None, help="Optional upstream relay TMS")
    p_rel.add_argument("--upstream-pickup-a", type=float, default=None, help="Optional upstream pickup current")
    p_rel.add_argument("--margin-s", type=float, default=0.30, help="Minimum coordination margin in seconds")


def _configure_embedded_and_pm(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register `modbus`, `mcu`, and `checklist` CLI subparsers."""
    p_mod = sub.add_parser("modbus", help="Run Modbus RTU CRC-16/CRC-32 & UART frame timing calculator")
    p_mod.add_argument(
        "--hex",
        default="01 03 00 00 00 02",
        help="Hex payload to compute CRC-16/CRC-32 (default: '01 03 00 00 00 02')",
    )
    p_mod.add_argument("--verify-frame", default="", help="Optional complete frame hex to verify CRC-16")
    p_mod.add_argument("--baud", type=int, default=19200, help="UART baud rate (default: 19200)")
    p_mod.add_argument("--req-bytes", type=int, default=8, help="Request frame size in bytes (default: 8)")
    p_mod.add_argument("--resp-bytes", type=int, default=9, help="Response frame size in bytes (default: 9)")
    p_mod.add_argument("--slaves", type=int, default=4, help="Number of RS-485 slave nodes (default: 4)")

    p_mcu = sub.add_parser("mcu", help="Run STM32/ESP32 ADC scaling & hardware PWM timer calculator")
    p_mcu.add_argument("--adc-raw", type=int, default=2048, help="Raw ADC integer count")
    p_mcu.add_argument("--bits", type=int, default=12, help="ADC resolution bits (default: 12)")
    p_mcu.add_argument("--vref", type=float, default=3.3, help="ADC reference voltage in V (default: 3.3)")
    p_mcu.add_argument("--gain", type=float, default=1.0, help="Sensor linear gain")
    p_mcu.add_argument("--offset", type=float, default=0.0, help="Sensor linear offset")
    p_mcu.add_argument("--duty", type=float, default=50.0, help="PWM duty cycle percentage (0..100)")
    p_mcu.add_argument("--pwm-hz", type=float, default=20000.0, help="Target PWM frequency in Hz")
    p_mcu.add_argument("--clk-hz", type=int, default=80000000, help="MCU timer clock in Hz")
    p_mcu.add_argument("--prescaler", type=int, default=1, help="Timer prescaler (>= 1)")

    p_chk = sub.add_parser("checklist", help="Generate Preventive Maintenance & Inspection Checklist")
    p_chk.add_argument(
        "--domain",
        choices=["all", "substation_ups", "iot_sensor_node", "software_deployment_qa"],
        default="all",
        help="Checklist domain",
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the unified `maganghub-kit` CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="maganghub-kit",
        description="MagangHub Kemnaker / SIAPkerja Day-1 Engineering & Onboarding CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    _configure_logbook_and_onboarding(sub)
    _configure_power_calculators(sub)
    _configure_embedded_and_pm(sub)
    return parser


def _handle_logbook(args: argparse.Namespace) -> int:
    entries = generate_sample_daily_entries(args.track)
    if args.output:
        saved = save_logbook_report(entries, args.output, fmt=args.format, week_number=args.week)
        print(json.dumps({"saved_path": str(saved), "format": args.format}, ensure_ascii=False))
        return 0
    if args.format == "markdown":
        print(export_logbook_markdown(entries, week_number=args.week), end="")
    elif args.format == "csv":
        print(export_logbook_csv(entries), end="")
    else:
        payload = {
            "summary": compile_weekly_summary(entries, week_number=args.week),
            "entries": [e.to_dict() for e in entries],
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def _handle_onboarding(args: argparse.Namespace) -> int:
    plan = generate_onboarding_plan(track=args.track)
    print(json.dumps(plan, indent=2, ensure_ascii=False))
    return 0


def _handle_ups(args: argparse.Namespace) -> int:
    res = calculate_ups_autonomy(
        load_kva=args.kva,
        power_factor=args.pf,
        inverter_efficiency=args.eff,
        dc_bus_voltage=args.vdc,
        battery_ah=args.ah,
        parallel_strings=args.strings,
        target_backup_minutes=args.target_min,
    )
    print(json.dumps(res.to_dict(), indent=2, ensure_ascii=False))
    return 0


def _handle_relay(args: argparse.Namespace) -> int:
    res = calculate_idmt_relay_grading(
        fault_current_a=args.fault_a,
        pickup_current_a=args.pickup_a,
        tms=args.tms,
        curve=args.curve,
        upstream_tms=args.upstream_tms,
        upstream_pickup_current_a=args.upstream_pickup_a,
        min_grading_margin_s=args.margin_s,
    )
    print(json.dumps(res.to_dict(), indent=2, ensure_ascii=False))
    return 0


def _handle_modbus(args: argparse.Namespace) -> int:
    crc_info = calculate_modbus_crc16(args.hex)
    timing_info = calculate_modbus_uart_timing(
        baud_rate=args.baud,
        request_bytes=args.req_bytes,
        response_bytes=args.resp_bytes,
        num_slaves=args.slaves,
    )
    out: dict[str, object] = {"crc": crc_info, "timing": timing_info}
    if args.verify_frame:
        out["verification"] = verify_modbus_frame(args.verify_frame)
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def _handle_mcu(args: argparse.Namespace) -> int:
    res = calculate_mcu_adc_pwm(
        adc_raw=args.adc_raw,
        adc_resolution_bits=args.bits,
        vref_v=args.vref,
        sensor_gain=args.gain,
        sensor_offset=args.offset,
        duty_cycle_pct=args.duty,
        pwm_frequency_hz=args.pwm_hz,
        timer_clock_hz=args.clk_hz,
        prescaler=args.prescaler,
    )
    print(json.dumps(res.to_dict(), indent=2, ensure_ascii=False))
    return 0


def _handle_checklist(args: argparse.Namespace) -> int:
    items = generate_pm_checklist(domain=args.domain)
    readiness = evaluate_checklist_readiness(items)
    print(json.dumps({"readiness": readiness, "items": items}, indent=2, ensure_ascii=False))
    return 0


_COMMAND_HANDLERS: Final[dict[str, Callable[[argparse.Namespace], int]]] = {
    "logbook": _handle_logbook,
    "onboarding": _handle_onboarding,
    "ups": _handle_ups,
    "relay": _handle_relay,
    "modbus": _handle_modbus,
    "mcu": _handle_mcu,
    "checklist": _handle_checklist,
}


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the `maganghub-kit` CLI command and return an integer exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    handler = _COMMAND_HANDLERS.get(str(args.command))
    if handler is None:
        logger.error("Unknown CLI subcommand: %s", args.command)
        return 1
    try:
        return handler(args)
    except (ValueError, TypeError, OSError) as exc:
        logger.error("CLI execution failed for subcommand '%s': %s", args.command, exc)
        print(json.dumps({"error": str(exc), "command": args.command}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
