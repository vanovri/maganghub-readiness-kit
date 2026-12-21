# MagangHub Readiness Kit — Day-1 Electrical & Software Engineering Field Kit

[![CI](https://github.com/vanovri/maganghub-readiness-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/vanovri/maganghub-readiness-kit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](pyproject.toml)

Deterministic Day-1 electrical & software engineering field toolkit, CLI, and offline-first web workbench authored by **Ardhya Novri Ramadhan, S.T.** (B.Eng. in Electrical Engineering, Universitas Diponegoro — GPA 3.43/4.00) across his two verified **SIAPkerja Kemnaker (MagangHub)** competency tracks:

1. **`Teknik, Perangkat Keras`**: Electrical Power Systems, IEEE 485 UPS & VRLA Battery Bank Autonomy Sizing, Protection Relay Coordination (OCR/GFR), SCADA/PLC & RS-485 Modbus RTU Telemetry, and Embedded Systems (`STM32` / `ESP32`).
2. **`Teknik, Perangkat Lunak`**: Python/Node.js Engineering Automation, Digital Signal Processing, Telemetry Frame Integrity Validation (`CRC-16` / `CRC-32`), and Offline-First Web Engineering.

---

## Core Engineering Capabilities

### 1. IEEE 485 & Peukert-Corrected UPS Battery Autonomy Calculator (`field_calculators.py`)
Grounded in critical airport & substation power backup operations:
- Computes active load ($P_{\text{AC}} = S \times \text{PF}$), inverter DC link input power ($P_{\text{DC}} = P_{\text{AC}} / \eta_{\text{inv}}$), and DC bus discharge current ($I_{\text{DC}} = P_{\text{DC}} / V_{\text{DC}}$).
- Models series/parallel 12 V VRLA block topology (e.g., 32 blocks per string for a 384 VDC bus), usable energy ($\text{kWh}$), Depth of Discharge ($\text{DoD} = 80\%$), **Peukert exponent** ($k = 1.10$) high-rate discharge adjustment, and **IEEE 485 aging factor** ($1.25\times$) for target backup duration sizing (`ADEQUATE` vs `UNDERSIZED`).

### 2. Industrial RS-485 Modbus RTU CRC-16 / IEEE 802.3 CRC-32 & UART DMA Calculator (`field_calculators.py`)
Grounded in embedded `STM32` / `ESP32` industrial sensor acquisition:
- **Modbus RTU CRC-16 (`0xA001` reflected polynomial, init `0xFFFF`)**: Computes register value, Little-Endian wire transmission byte order (`Low Byte` first, `High Byte` second), full frame hex assembly, and end-to-end frame verification (`verify_modbus_frame`).
- **IEEE 802.3 CRC-32**: Computes 32-bit payload integrity checksums (`calculate_crc32`).
- **Modbus over Serial Line V1.02 UART Timing & DMA Sizing**: Calculates bit time ($\mu\text{s}$), character time ($\text{ms}$), inter-character `T1.5` and inter-frame silent interval `T3.5` (character-proportional for $\le 19200\text{ bps}$; fixed $0.75\text{ ms} / 1.75\text{ ms}$ for $> 19200\text{ bps}$), multi-slave RS-485 polling cycle time, maximum bus cycles/sec, and recommended power-of-2 `STM32`/`ESP32` UART DMA ring buffer size.

### 3. SIAPkerja Kemnaker MagangHub Logbook Generator, 100-Point Rubric Validator & 30-60-90 Day Planner (`logbook.py`)
- **100-Point Rubric Validator (`validate_logbook_entry`)**: Evaluates ISO-8601 date & shift duration (15 pts), verified SIAPkerja track & technical competencies (20 pts), engineering action verbs & method description (25 pts), measurable deliverable artifacts (20 pts), root-cause & mitigation notes (10 pts), and mentor verification status (10 pts).
- **Multi-Format Export**: Generates ready-to-submit weekly recaps in **Markdown**, **CSV**, and **JSON**, plus a structured **30-60-90 Day Engineering Onboarding Milestone Plan**.

### 4. Preventive Maintenance & QA Readiness Checklists (`field_calculators.py`)
- Standardized inspection items and critical readiness evaluation (`evaluate_checklist_readiness`) across three operational domains:
  - `substation_ups` (IEEE 485 / PUIL 2020 / IEEE 1188 / IEC 62040-3 / IEC 60255)
  - `iot_sensor_node` (IPC-A-610 / TIA/EIA-485-A / Modbus V1.02 / ISO/IEC 17025)
  - `software_deployment_qa` (IEEE 829 / OWASP Input Validation / Offline-First SOP)

### 5. Offline-First Web Workbench & Printable Day-1 Engineering Playbook
- **`web/index.html`**: Zero-dependency, single-file interactive HTML/CSS/JS engineering workbench that runs 100% offline inside substation/panel rooms without internet access.
- **`MAGANGHUB_DAY1_PLAYBOOK.pdf`**: 2-page executive engineering playbook & quick-reference sheet (also included in the GitHub Release assets).

---

## Repository Structure

```text
maganghub-readiness-kit/
├── .github/workflows/ci.yml      # GitHub Actions CI running pytest on Ubuntu (Python 3.12)
├── LICENSE                       # MIT License
├── pyproject.toml                # Package metadata & CLI script entrypoint
├── README.md                     # Documentation & quick-start guide
├── MAGANGHUB_DAY1_PLAYBOOK.html  # Printable HTML source for Day-1 Playbook
├── MAGANGHUB_DAY1_PLAYBOOK.pdf   # Compiled 2-page PDF Day-1 Engineering Playbook
├── src/
│   └── maganghub_kit/
│       ├── __init__.py           # Public Python API exports
│       ├── logbook.py            # Daily/Weekly SIAPkerja Logbook Generator, 100-Pt Validator & 30-60-90 Planner
│       ├── field_calculators.py  # IEEE 485 UPS Sizing, Modbus RTU CRC-16/32 & UART Timing, and PM Checklists
│       └── cli.py                # Unified CLI entrypoint (`maganghub-kit`)
├── tests/                        # Unit, edge-case, CLI and property-based tests
│   ├── test_maganghub_kit.py
│   ├── test_characterization_and_edges.py
│   └── test_properties.py
└── web/
    └── index.html                # Offline-first interactive HTML/CSS/JS Engineering Workbench
```

---

## Quick Start & CLI Usage

### 1. Install & Run Automated Tests
```bash
pip install -e ".[dev]"
pytest -q
```

Or run directly with `PYTHONPATH=src`:
```powershell
$env:PYTHONPATH = "src"
python -m pytest -q
```

### 2. CLI Commands (`maganghub-kit` / `python -m maganghub_kit.cli`)

```bash
# 1. IEEE 485 & Peukert UPS Battery Autonomy Calculator
python -m maganghub_kit.cli ups --kva 30 --pf 0.85 --eff 0.92 --vdc 384 --ah 100 --strings 2 --target-min 60

# 2. Industrial Modbus RTU CRC-16/CRC-32 & UART DMA Timing Calculator
python -m maganghub_kit.cli modbus --hex "01 03 00 00 00 02" --verify-frame "01 03 00 00 00 02 C4 0B" --baud 19200 --slaves 4

# 3. Export Weekly SIAPkerja MagangHub Logbook (Markdown / CSV / JSON)
python -m maganghub_kit.cli logbook --track all --format markdown --week 1
python -m maganghub_kit.cli logbook --track all --format csv --week 1

# 4. Generate 30-60-90 Day Engineering Onboarding Plan
python -m maganghub_kit.cli onboarding --track hybrid

# 5. Generate Preventive Maintenance & QA Readiness Checklist
python -m maganghub_kit.cli checklist --domain all
```

---

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 Ardhya Novri Ramadhan, S.T.
