# Architecture: maganghub-readiness-kit

Reviewed on 2026-11-08 against the local working tree (`.`). `graphify-out/graph.json` provides the local AST symbol graph.

## 1. System Context & Data Flow

Deterministic Day-1 electrical & software engineering field toolkit, CLI (`maganghub-kit`), offline-first web workbench (`web/index.html`), and printable A4 playbook (`MAGANGHUB_DAY1_PLAYBOOK.html` / `.pdf`) across SIAPkerja Kemnaker tracks `Teknik, Perangkat Keras` and `Teknik, Perangkat Lunak`.

```mermaid
graph TD
Engineer["Field Engineer / Intern (CLI or Browser)"] --> CLI["Unified CLI (src/maganghub_kit/cli.py)"]
    Engineer --> PkgAPI["Public API (src/maganghub_kit/__init__.py)"]
    Engineer --> WebUI["Offline Web Workbench (web/index.html)"]
    CLI --> FieldCalc["Field Calculators (field_calculators.py)"]
    CLI --> LogbookMod["Logbook, Claim Auditor & Onboarding (logbook.py)"]
    PkgAPI --> FieldCalc
    PkgAPI --> LogbookMod
    FieldCalc --> Power["UPS planning and IDMT relay calculations"]
    FieldCalc --> Embedded["Modbus RTU CRC-16/32, UART T1.5/T3.5 & STM32/ESP32 ADC/PWM"]
    FieldCalc --> PM["3-Domain PM Checklists & Readiness Gate"]
    LogbookMod --> Rubric["100-Point SIAPkerja Rubric + K3 Claim-Boundary Auditor"]
    LogbookMod --> Exporters["Markdown / CSV / JSON Exporters & 30-60-90 Plan"]
```

## 2. Execution & Pipeline Sequence

```mermaid
sequenceDiagram
participant U as Engineer / CI
    participant CLI as cli.main(argv)
    participant Calc as field_calculators.py
    participant Log as logbook.py
    participant Out as stdout / UTF-8 File
    U->>CLI: maganghub-kit (ups | relay | modbus | mcu | checklist | logbook | onboarding)
    alt Power / Embedded / PM Calculator
      CLI->>Calc: Validate finite bounds & compute frozen dataclass / TypedDict
      Calc-->>CLI: Deterministic engineering result
      CLI->>Out: Emit formatted JSON
    else Logbook & Onboarding
      CLI->>Log: generate_sample_daily_entries(track)
      Log->>Log: validate_logbook_entry() + audit_logbook_claims()
      Log-->>CLI: Sanitized Markdown / CSV / JSON or 30-60-90 plan
      CLI->>Out: Stream or save UTF-8 report
    end
```

## 3. Module Breakdown

| Path | Responsibility |
| :--- | :--- |
| `pyproject.toml` | PEP 621 package manifest (`maganghub-kit`), CLI script entrypoint, and `pytest` config (`pythonpath = ['src']`). |
| `src/maganghub_kit/field_calculators.py` | Peukert UPS planning model with an aging design margin, IEC 60255-151 IDMT overcurrent relay grading, STM32/ESP32 ADC linear scaling & hardware PWM ARR/CCR calculator, Modbus RTU CRC-16/CRC-32 + UART T1.5/T3.5 DMA sizing, and PM readiness gates. |
| `src/maganghub_kit/logbook.py` | Frozen `LogbookEntry`, safe mapping coercion, 100-point SIAPkerja rubric validator, K3/authority `audit_logbook_claims()`, single-pass weekly aggregator (O(N) entries), sanitized Markdown/CSV/JSON exporters, and 30-60-90 onboarding planner. |
| `src/maganghub_kit/cli.py` | 7-subcommand `argparse` router (`logbook`, `onboarding`, `ups`, `relay`, `modbus`, `mcu`, `checklist`) with structured JSON stderr diagnostics and exit codes. |
| `web/index.html` | Zero-CDN offline-first single-file web workbench with dark/light `localStorage` theme sync, live UPS/Modbus calculators, PM checklist tracker, and `.md`/`.csv` Blob exports. |
| `tests/` | Unit and CLI checks cover domain math, claim boundaries and edge inputs. `test_properties.py` uses Hypothesis with independent CRC oracles, monotonicity and export-escaping properties. |

## 4. State Management & Failure Handling

Python calculators and validators are pure and stateless, returning `frozen=True` dataclasses (`UPSCalculationResult`, `IDMTRelayResult`, `MCUAdcPwmResult`, `LogbookEntry`, `ClaimAuditResult`) or `TypedDict` payloads. `web/index.html` holds interactive state in memory (`logbookEntries`, `pmItems`) and persists only color-scheme preference in `localStorage`.

## 5. Verification Commands

```powershell
python -m pip install -e ".[dev]"
python -m pytest -q -p no:cacheprovider tests
```

## 6. Integration Boundaries

The application runtime uses Python's standard library and standalone HTML/CSS/JS. Development tests add pytest, Hypothesis and optional document tooling. The 9 November audit passed 112 tests, including the property suite. Tests do not submit a live portal form.

The calculations are planning aids. Source labels referencing IEEE/IEC methods do not establish certified field validation or standards compliance. Browser scoring currently differs from the Python rubric; see TECH_DEBT.md.
