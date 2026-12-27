#!/usr/bin/env python3
"""Generate a reproducible, deliberately dirty enterprise HR data lake.

Workshop #02 - Building a Reliable Data Pipeline
The files are intentionally heterogeneous and contain a small number of
documented data-quality defects for KNIME profiling, quarantine and replay.
"""
from __future__ import annotations

import argparse
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd


DEPARTMENTS = [
    (1, "Human Resources", "CC-HR-001", "Nadia Benali", 67),
    (2, "Sales", "CC-SAL-002", "Karim Haddad", 439),
    (3, "R&D", "CC-RND-003", "Samir Mansouri", 964),
    (4, "IT & Infrastructure", "CC-IT-004", "Lina Khelifa", 180),
    (5, "Customer Support", "CC-CS-005", "Yasmine Saidi", 220),
    (6, "Operations & Logistics", "CC-OPS-006", "Omar Rahmani", 130),
]
TOTAL_INITIAL = 2000
BASE_WEEK = datetime(2025, 1, 6)
FIRST_NAMES = ["Amine", "Nadia", "Karim", "Lina", "Yasmine", "Omar", "Sara", "Ilyes", "Meriem", "Samir", "Hichem", "Aya", "Rayan", "Salma"]
LAST_NAMES = ["Benali", "Haddad", "Mansouri", "Khelifa", "Saidi", "Rahmani", "Bouziane", "Cherif", "Meziane", "Amrani"]
REASONS = ["Illness", "Medical consultation", "Family emergency", "Stress / fatigue", "Transport issue", "Annual leave"]
TASKS = ["Deep Work", "Meeting", "Support", "Admin"]


def date_text(value: datetime, style: int) -> str:
    """Return one of the three raw date conventions requested by the workshop."""
    return value.strftime(("%Y-%m-%d", "%d/%m/%Y", "%m-%d-%Y")[style % 3])


def employee_row(employee_id: int, department_id: int, rng: random.Random, updated_at: datetime) -> dict:
    first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
    seniority = rng.choices(["Junior", "Mid", "Senior", "Lead"], [25, 45, 25, 5])[0]
    return {
        "employee_id": employee_id, "first_name": first, "last_name": last,
        "email": f"{first}.{last}{employee_id}@example-corp.com".lower(),
        "department_id": department_id,
        "department_raw_name": next(d[1] for d in DEPARTMENTS if d[0] == department_id),
        "seniority_level": seniority, "contract_hours": rng.choice([35, 40]),
        "vacation_days_taken": rng.randint(0, 28), "is_active": True,
        "termination_date": "", "updated_at": updated_at.isoformat(sep=" "),
    }


# ---- Designed relationships (synthetic assumptions, to document in the report) ----
# department_id: (usual extra hours per week, manager support, remote days)
PROFILE = {1: (1.5, 7.2, 2.5), 2: (5.0, 5.6, 2.0), 3: (3.0, 6.4, 3.0),
           4: (6.5, 6.0, 3.5), 5: (4.0, 5.0, 1.5), 6: (6.0, 5.4, 0.8)}
_traits: dict[int, dict] = {}


def clip(value: float, low: int = 1, high: int = 10) -> int:
    return int(min(high, max(low, round(value))))


def traits(emp: dict) -> dict:
    """Stable personal traits, so the same person behaves consistently all year."""
    eid = emp["employee_id"]
    if eid not in _traits:
        local = random.Random(10_000 + eid)
        extra, support, remote = PROFILE[emp["department_id"]]
        _traits[eid] = {"extra": extra + local.gauss(0, 2.5), "remote": remote,
                        "support": clip(local.gauss(support, 1.8))}
    return _traits[eid]


def season(week_index: int) -> float:
    """Busy periods: end of Q1, end of Q2 and end of year."""
    return 2.0 if week_index in range(10, 14) or week_index in range(23, 27) or week_index >= 45 else 0.0


def week_hours(emp: dict, week_index: int, rng: random.Random) -> float:
    return round(max(0, rng.gauss(int(emp["contract_hours"]) + traits(emp)["extra"] + season(week_index), 2.5)), 1)


def remote_days(emp: dict, rng: random.Random) -> int:
    return clip(rng.gauss(traits(emp)["remote"], 1), 0, 5)


def absence_kind(emp: dict, rng: random.Random, week_index: int) -> tuple[str, str]:
    """Return (type, reason). Unplanned absence rises with workload and low support."""
    t = traits(emp)
    load = max(0.0, t["extra"] + season(week_index) / 2 - 2)
    unplanned = 0.0025 + 0.0011 * load + 0.0005 * max(0, 6 - t["support"])
    if rng.random() < unplanned / (unplanned + 0.006):
        reason = rng.choices(["Illness", "Stress / fatigue", "Family emergency", "Transport issue"],
                             [35, 10 + 6 * load, 12, 10])[0]
        return "Unplanned", reason
    return "Planned", rng.choices(["Annual leave", "Medical consultation"], [80, 20])[0]


def daily_absence_chance(emp: dict, week_index: int) -> float:
    t = traits(emp)
    load = max(0.0, t["extra"] + season(week_index) / 2 - 2)
    return 0.0085 + 0.0011 * load + 0.0005 * max(0, 6 - t["support"])


def survey_metrics(emp: dict, week_index: int, rng: random.Random) -> dict:
    t = traits(emp)
    stress = clip(4.8 + 0.55 * (t["extra"] + season(week_index) - 4) - 0.45 * (t["support"] - 6) + rng.gauss(0, 1.8))
    support = clip(t["support"] + rng.gauss(0, 0.7))
    satisfaction = clip(8.8 - 0.6 * stress + 0.3 * (support - 6) + rng.gauss(0, 1.6))
    return {"stress_score": stress, "satisfaction_score": satisfaction, "manager_support_score": support}


def write_csv(rows: list[dict], path: Path, sep: str = ",") -> None:
    pd.DataFrame(rows).to_csv(path, index=False, sep=sep)


def generate_batch_1(root: Path, rng: random.Random) -> tuple[list[dict], list[dict]]:
    out = root / "batch_1_initial"
    out.mkdir(parents=True, exist_ok=True)
    departments = [{"department_id": d[0], "department_name": d[1], "cost_center": d[2], "manager_name": d[3]} for d in DEPARTMENTS]
    departments[1]["department_name"] = "  Sales "  # dirty whitespace
    departments[2]["department_name"] = "RnD"  # dirty alias
    write_csv(departments, out / "departments.csv")

    employees = []
    for dep_id, _, _, _, count in DEPARTMENTS:
        employees.extend(employee_row(i, dep_id, rng, datetime(2025, 1, 2)) for i in range(len(employees) + 1, len(employees) + count + 1))
    employees[10]["email"] = "invalid-email-without-at"
    employees[25]["department_raw_name"] = "IT_Infra"
    employees[50]["updated_at"] = "15/01/2025 08:00:00"
    pd.DataFrame(employees).to_excel(out / "employees_master.xlsx", index=False, engine="openpyxl")

    workload, absences, surveys, project_logs = [], [], [], []
    for week_index in range(1, 53):
        week = BASE_WEEK + timedelta(days=7 * (week_index - 1))
        for emp in employees:
            eid, contract = emp["employee_id"], emp["contract_hours"]
            hours = week_hours(emp, week_index, rng)
            overtime = round(max(0, hours - contract), 1)
            row = {"workload_id": f"WL-{week_index:02d}-{eid:05d}", "employee_id": eid,
                   "week_start": date_text(week, eid + week_index), "hours_worked": hours,
                   "overtime_hours": overtime, "remote_days": remote_days(emp, rng),
                   "source_system": rng.choice(["Workday", "TimeTrack", "LegacyHR"]),
                   "ingested_at": (week + timedelta(days=7)).isoformat(sep=" ")}
            workload.append(row)
            for day in range(5):
                if rng.random() < daily_absence_chance(emp, week_index):
                    absence_date = week + timedelta(days=day)
                    kind, reason = absence_kind(emp, rng, week_index)
                    absences.append({"absence_id": f"ABS-{week_index:02d}-{eid:05d}-{day}", "employee_id": eid,
                                     "absence_type": kind, "reason": reason,
                                     "absence_date": date_text(absence_date, eid + day), "duration_days": rng.choices([1, 2, 0, -1], [65, 33, 1, 1])[0],
                                     "medical_certificate": rng.choice(["Yes", "No"]), "source_system": "LeavePortal"})
            for quarter, q_start in enumerate([0, 13, 26, 39], 1):
                if week_index == q_start + 1:
                    surveys.append({"survey_id": f"SUR-{eid:05d}-Q{quarter}", "employee_id": eid, "quarter": f"2025-Q{quarter}",
                                    "metrics": survey_metrics(emp, week_index, rng),
                                    "submitted_at": date_text(week + timedelta(days=2), eid + quarter)})
            # One project log per employee per week, intended for downstream aggregation.
            project_logs.append({"log_id": f"LOG-{week_index:02d}-{eid:05d}", "employee_id": eid,
                                 "project_code": f"PRJ-{rng.randint(100, 129)}", "log_date": date_text(week + timedelta(days=rng.randint(0, 4)), eid),
                                 "logged_hours": round(rng.uniform(2, 10), 1), "task_category": rng.choice(TASKS)})

    # Explicit defects: around 2% overall, plus referential and duplicate cases.
    workload[100]["hours_worked"], workload[100]["overtime_hours"] = -8.0, 0.0
    workload[101]["hours_worked"], workload[101]["overtime_hours"] = 175.0, 2.0  # inconsistent with contract hours
    workload.append(dict(workload[102], workload_id="WL-DUP-00001"))
    absences.append(dict(absences[0], absence_id="ABS-DUP-00001"))
    absences.append({"absence_id": "ABS-BROKEN-99999", "employee_id": 99999, "absence_type": "", "reason": "Unknown", "absence_date": "31/02/2025", "duration_days": 0, "medical_certificate": "No", "source_system": "LegacyHR"})
    surveys[0]["metrics"]["stress_score"] = 15
    surveys.append({"survey_id": "SUR-BROKEN-99999", "employee_id": 99999, "quarter": "2025-Q1", "metrics": {"stress_score": 8, "satisfaction_score": 7, "manager_support_score": 6}, "submitted_at": "2025-03-31"})
    write_csv(workload, out / "weekly_workload_w1_w52.csv", sep=";")
    pd.DataFrame(absences).to_csv(out / "absences_w1_w52.tsv", index=False, sep="\t")
    (out / "employee_surveys_q1_q4.json").write_text(json.dumps(surveys, indent=2), encoding="utf-8")
    (out / "project_timesheet_logs_w52.json").write_text(json.dumps(project_logs, indent=2), encoding="utf-8")
    return employees, workload


def generate_batch_2(root: Path, employees: list[dict], rng: random.Random) -> list[dict]:
    out = root / "batch_2_week53"
    out.mkdir(parents=True, exist_ok=True)
    delta = []
    for eid in range(2001, 2026):
        delta.append(employee_row(eid, rng.randint(1, 6), rng, datetime(2026, 1, 5)))
    for emp in rng.sample(employees, 15):
        changed = dict(emp)
        changed["department_id"] = rng.randint(1, 6)
        changed["department_raw_name"] = next(d[1] for d in DEPARTMENTS if d[0] == changed["department_id"])
        changed["vacation_days_taken"] = min(30, int(changed["vacation_days_taken"]) + rng.randint(1, 5))
        changed["updated_at"] = "2026-01-05 09:00:00"
        delta.append(changed)
    pd.DataFrame(delta).to_excel(out / "employees_w53_delta.xlsx", index=False, engine="openpyxl")
    all_employees = employees + delta[:25]
    rows = []
    week = BASE_WEEK + timedelta(days=7 * 52)
    for emp in all_employees:
        hours = week_hours(emp, 53, rng)
        rows.append({"workload_id": f"WL-53-{emp['employee_id']:05d}", "employee_id": emp["employee_id"], "week_start": date_text(week, emp["employee_id"]), "hours_worked": hours, "overtime_hours": round(max(0, hours - int(emp["contract_hours"])), 1), "remote_days": remote_days(emp, rng), "source_system": "Workday", "ingested_at": "2026-01-12 08:00:00"})
    write_csv(rows, out / "weekly_workload_w53.csv")
    absences = []
    for e in all_employees:
        if rng.random() < 5 * daily_absence_chance(e, 53):
            kind, reason = absence_kind(e, rng, 53)
            absences.append({"absence_id": f"ABS-53-{e['employee_id']:05d}", "employee_id": e["employee_id"], "absence_type": kind, "reason": reason, "absence_date": date_text(week + timedelta(days=rng.randint(0, 4)), e["employee_id"]), "duration_days": 1, "medical_certificate": rng.choice(["Yes", "No"]), "source_system": "LeavePortal"})
    pd.DataFrame(absences).to_csv(out / "absences_w53.tsv", index=False, sep="\t")
    return all_employees


def generate_batch_3(root: Path, employees: list[dict], rng: random.Random) -> None:
    out = root / "batch_3_week54_corrections"
    out.mkdir(parents=True, exist_ok=True)
    week = BASE_WEEK + timedelta(days=7 * 53)
    rows = []
    for emp in employees:
        hours = week_hours(emp, 54, rng)
        rows.append({"workload_id": f"WL-54-{emp['employee_id']:05d}", "employee_id": emp["employee_id"], "week_start": date_text(week, emp["employee_id"]), "hours_worked": hours, "overtime_hours": round(max(0, hours - int(emp["contract_hours"])), 1), "remote_days": remote_days(emp, rng), "source_system": "TimeTrack", "ingested_at": "2026-01-19 08:00:00"})
    # Same business keys as week 52, changed values: exercises ON CONFLICT DO UPDATE.
    for n in range(20):
        emp = employees[n]
        rows.append({"workload_id": f"WL-52-CORR-{emp['employee_id']:05d}", "employee_id": emp["employee_id"], "week_start": date_text(BASE_WEEK + timedelta(days=7 * 51), emp["employee_id"]), "hours_worked": 40.0 + n / 10, "overtime_hours": 0.0, "remote_days": 2, "source_system": "CorrectionDesk", "ingested_at": "2026-01-20 10:00:00"})
    for n in range(10):
        rows.append({"workload_id": f"WL-BAD-{n:02d}", "employee_id": 99999, "week_start": "not-a-date", "hours_worked": -5.0, "overtime_hours": 999.0, "remote_days": 9, "source_system": "CorruptedFeed", "ingested_at": "bad-timestamp"})
    write_csv(rows, out / "weekly_workload_w54.csv")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate dirty enterprise HR raw data for Workshop #02")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    random.seed(args.seed)
    rng = random.Random(args.seed)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    employees, _ = generate_batch_1(args.output_dir, rng)
    employees = generate_batch_2(args.output_dir, employees, rng)
    generate_batch_3(args.output_dir, employees, rng)
    print(f"Generated raw HR batches in {args.output_dir} (seed={args.seed}).")


if __name__ == "__main__":
    main()