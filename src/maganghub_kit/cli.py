"""Command-line interface for the MagangHub Kemnaker / SIAPkerja Day-1 Engineering Kit."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from .field_calculators import (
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
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="maganghub-kit",
        description="MagangHub Kemnaker / SIAPkerja Day-1 Engineering & Onboarding CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # 1. logbook subcommand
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
    p_log.add_argument("--week", type=int, default=1, help="Week number")

    # 2. onboarding subcommand
    p_onb = sub.add_parser("onboarding", help="Generate 30-60-90 day engineering onboarding plan")
    p_onb.add_argument("--track", default="hybrid", help="Track mode (hybrid, hardware, software)")

    # 3. ups subcommand
    p_ups = sub.add_parser("ups", help="Run UPS & Battery Bank Autonomy Calculator")
    p_ups.add_argument("--kva", type=float, default=30.0, help="Apparent load in kVA (default: 30.0)")
    p_ups.add_argument("--pf", type=float, default=0.85, help="Power factor (default: 0.85)")
    p_ups.add_argument("--eff", type=float, default=0.92, help="Inverter efficiency (default: 0.92)")
    p_ups.add_argument("--vdc", type=float, default=384.0, help="Nominal DC bus voltage in V (default: 384.0)")
    p_ups.add_argument("--ah", type=float, default=100.0, help="Battery Ah per string (default: 100.0)")
    p_ups.add_argument("--strings", type=int, default=1, help="Parallel battery strings (default: 1)")
    p_ups.add_argument("--target-min", type=float, default=30.0, help="Target backup minutes (default: 30.0)")

    # 4. modbus subcommand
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

    # 5. checklist subcommand
    p_chk = sub.add_parser("checklist", help="Generate Preventive Maintenance & Inspection Checklist")
    p_chk.add_argument(
        "--domain",
        choices=["all", "substation_ups", "iot_sensor_node", "software_deployment_qa"],
        default="all",
        help="Checklist domain",
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "logbook":
        entries = generate_sample_daily_entries(args.track)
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

    if args.command == "onboarding":
        plan = generate_onboarding_plan(track=args.track)
        print(json.dumps(plan, indent=2, ensure_ascii=False))
        return 0

    if args.command == "ups":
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

    if args.command == "modbus":
        crc_info = calculate_modbus_crc16(args.hex)
        timing_info = calculate_modbus_uart_timing(
            baud_rate=args.baud,
            request_bytes=args.req_bytes,
            response_bytes=args.resp_bytes,
            num_slaves=args.slaves,
        )
        out = {
            "crc": crc_info,
            "timing": timing_info,
        }
        if args.verify_frame:
            out["verification"] = verify_modbus_frame(args.verify_frame)
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0

    if args.command == "checklist":
        items = generate_pm_checklist(domain=args.domain)
        readiness = evaluate_checklist_readiness(items)
        print(json.dumps({"readiness": readiness, "items": items}, indent=2, ensure_ascii=False))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
