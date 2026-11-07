"""MagangHub Kemnaker / SIAPkerja Day-1 Engineering & Onboarding Kit.

Tailored for Ardhya Novri Ramadhan, S.T. (S1 Teknik Elektro UNDIP, GPA 3.43/4.00)
Tracks:
- Teknik, Perangkat Keras (Electrical Power/UPS/Protection Relay/SCADA, Embedded STM32/ESP32 IoT)
- Teknik, Perangkat Lunak (Python/Node.js Automation, Signal Processing, Web Engineering)
"""

from __future__ import annotations

from .field_calculators import (
    IEC_IDMT_CURVES,
    ChecklistReadinessResult,
    IDMTRelayResult,
    MCUAdcPwmResult,
    ModbusCRCResult,
    ModbusFrameVerificationResult,
    ModbusUARTTimingResult,
    PMChecklistItem,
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
from .logbook import (
    ENGINEERING_ACTION_KEYWORDS,
    VALID_MENTOR_STATUSES,
    VALID_TRACKS,
    ClaimAuditResult,
    LogbookEntry,
    LogbookValidationResult,
    OnboardingPhase,
    OnboardingPlanResult,
    RubricBreakdown,
    WeeklySummaryResult,
    audit_logbook_claims,
    compile_weekly_summary,
    export_logbook_csv,
    export_logbook_json,
    export_logbook_markdown,
    generate_onboarding_plan,
    generate_sample_daily_entries,
    save_logbook_report,
    validate_logbook_entry,
)

__all__ = [
    "ENGINEERING_ACTION_KEYWORDS",
    "IEC_IDMT_CURVES",
    "VALID_MENTOR_STATUSES",
    "VALID_TRACKS",
    "ChecklistReadinessResult",
    "ClaimAuditResult",
    "IDMTRelayResult",
    "LogbookEntry",
    "LogbookValidationResult",
    "MCUAdcPwmResult",
    "ModbusCRCResult",
    "ModbusFrameVerificationResult",
    "ModbusUARTTimingResult",
    "OnboardingPhase",
    "OnboardingPlanResult",
    "PMChecklistItem",
    "RubricBreakdown",
    "UPSCalculationResult",
    "WeeklySummaryResult",
    "audit_logbook_claims",
    "calculate_crc32",
    "calculate_idmt_relay_grading",
    "calculate_idmt_trip_time_s",
    "calculate_mcu_adc_pwm",
    "calculate_modbus_crc16",
    "calculate_modbus_uart_timing",
    "calculate_ups_autonomy",
    "compile_weekly_summary",
    "evaluate_checklist_readiness",
    "export_logbook_csv",
    "export_logbook_json",
    "export_logbook_markdown",
    "generate_onboarding_plan",
    "generate_pm_checklist",
    "generate_sample_daily_entries",
    "save_logbook_report",
    "validate_logbook_entry",
    "verify_modbus_frame",
]

__version__ = "0.1.0"
