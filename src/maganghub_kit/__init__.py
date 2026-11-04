"""MagangHub Kemnaker / SIAPkerja Day-1 Engineering & Onboarding Kit.

Tailored for Ardhya Novri Ramadhan, S.T. (S1 Teknik Elektro UNDIP, GPA 3.43/4.00)
Tracks:
- Teknik, Perangkat Keras (Electrical Power/UPS/Protection Relay/SCADA, Embedded STM32/ESP32 IoT)
- Teknik, Perangkat Lunak (Python/Node.js Automation, Signal Processing, Web Engineering)
"""

from .logbook import (
    VALID_TRACKS,
    VALID_MENTOR_STATUSES,
    LogbookEntry,
    validate_logbook_entry,
    generate_sample_daily_entries,
    compile_weekly_summary,
    export_logbook_markdown,
    export_logbook_csv,
    generate_onboarding_plan,
)
from .field_calculators import (
    UPSCalculationResult,
    calculate_ups_autonomy,
    calculate_modbus_crc16,
    calculate_crc32,
    verify_modbus_frame,
    calculate_modbus_uart_timing,
    generate_pm_checklist,
    evaluate_checklist_readiness,
)

__all__ = [
    "VALID_TRACKS",
    "VALID_MENTOR_STATUSES",
    "LogbookEntry",
    "validate_logbook_entry",
    "generate_sample_daily_entries",
    "compile_weekly_summary",
    "export_logbook_markdown",
    "export_logbook_csv",
    "generate_onboarding_plan",
    "UPSCalculationResult",
    "calculate_ups_autonomy",
    "calculate_modbus_crc16",
    "calculate_crc32",
    "verify_modbus_frame",
    "calculate_modbus_uart_timing",
    "generate_pm_checklist",
    "evaluate_checklist_readiness",
]

__version__ = "0.1.0"
