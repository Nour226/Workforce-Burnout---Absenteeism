#!/usr/bin/env python3
"""Generate the dirty, multi-format raw data of Workshop #02.

Coherence with Workshop #01
---------------------------
Human Resources, Sales and R&D are the SAME 1,470 people as in Workshop #01: their
weekly hours and absences are read from workshop1/data and re-exported in the
Workshop #02 raw formats. Three departments are added (IT, Customer Support,
Operations), all synthetic and less overloaded than Sales.

The files keep the columns and types the KNIME workflow expects.

Designed synthetic assumptions (they create the patterns the dashboard shows):
  * employees with higher manager support / satisfaction / remote days also tend
    to have taken more annual leave (protective factors);
  * the number of projects and of Admin/Lead assignments grows with overtime;
  * Sales has more Juniors per Senior, and more Seniors who left.
Data-quality defects are ADDED as extra rows; valid rows are never overwritten.
"""
from __future__ import annotations

import argparse
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
W1_DATA = ROOT.parents[1] / "workshop1" / "data"

DEPARTMENTS = [
    (1, "Human Resources", "CC-HR-001", "Nadia Benali"),
    (2, "Sales", "CC-SAL-002", "Karim Haddad"),
    (3, "R&D", "CC-RND-003", "Samir Mansouri"),
    (4, "IT & Infrastructure", "CC-IT-004", "Lina Khelifa"),
    (5, "Customer Support", "CC-CS-005", "Yasmine Saidi"),
    (6, "Operations & Logistics", "CC-OPS-006", "Omar Rahmani"),
]
DEPT_NAME = {d[0]: d[1] for d in DEPARTMENTS}
W1_TO_W2_DEPT = {"Human Resources": 1, "Sales": 2, "Research & Development": 3}
NEW_DEPTS = {4: 180, 5: 220, 6: 130}          # department_id: headcount
NEW_DEPT_EXTRA_HOURS = {4: 4.4, 5: 4.0, 6: 3.2}

BASE_WEEK = datetime(2025, 1, 6)
FIRST_NAMES = ["Amine", "Nadia", "Karim", "Lina", "Yasmine", "Omar", "Sara", "Ilyes", "Meriem", "Samir", "Hichem", "Aya", "Rayan", "Salma"]
LAST_NAMES = ["Benali", "Haddad", "Mansouri", "Khelifa", "Saidi", "Rahmani", "Bouziane", "Cherif", "Meziane", "Amrani"]

# Same reason labels as Workshop #01
UNPLANNED_REASONS = ["Back pain / musculoskeletal", "Stress / fatigue", "Unjustified absence", "Illness (flu, cold)"]
UNPLANNED_WEIGHTS = [42, 33, 15, 10]

SUPPORT_BASE = {1: 6.8, 2: 5.0, 3: 6.6, 4: 6.2, 5: 5.8, 6: 6.0}
REMOTE_BASE = {1: 2.2, 2: 1.4, 3: 2.6, 4: 2.8, 5: 1.6, 6: 0.8}
# share of Junior, Mid, Senior, Lead
SENIORITY_MIX = {2: (0.36, 0.37, 0.22, 0.05)}
DEFAULT_MIX = (0.24, 0.45, 0.26, 0.05)
DEPARTED_SENIOR_SHARE = {2: 0.08}             # Sales
DEFAULT_DEPARTED_SHARE = 0.02


def date_text(value: datetime, style: int) -> str:
    """Return one of the three raw date conventions."""
    return value.strftime(("%Y-%m-%d", "%d/%m/%Y", "%m-%d-%Y")[style % 3])


def clip(value: float, low: float, high: float) -> int:
    return int(min(high, max(low, round(value))))


def season(month: int) -> float:
    return {3: 1.5, 6: 1.0, 11: 2.0, 12: 2.0}.get(month, 0.0)


def email_for(first: str, last: str, eid: int) -> str:
    return f"{first}.{last}{eid}@example-corp.com".replace(" ", "").lower()


# ------------------------------------------------------------------ source data
def load_workshop1():
    """Employees, weekly hours and absences of Workshop #01."""
    for name in ("departments", "employees", "weekly_workload", "absences"):
        if not (W1_DATA / f"{name}.csv").exists():
            raise SystemExit(f"Missing {W1_DATA / (name + '.csv')}: run this script inside the repository.")
    dept = pd.read_csv(W1_DATA / "departments.csv")
    emp = pd.read_csv(W1_DATA / "employees.csv").merge(dept, on="dept_id").sort_values("employee_id")

    people = []
    for r in emp.itertuples():
        first, _, last = r.full_name.partition(" ")
        people.append({"employee_id": int(r.employee_id), "first_name": first, "last_name": last,
                       "department_id": W1_TO_W2_DEPT[r.dept_name], "job_role": r.job_role,
                       "hire_date": r.hire_date})

    hours: dict[int, dict[datetime, float]] = {}
    for r in pd.read_csv(W1_DATA / "weekly_workload.csv").itertuples():
        hours.setdefault(int(r.employee_id), {})[datetime.fromisoformat(r.week_start)] = float(r.hours_worked)

    absences: dict[int, list[tuple]] = {}
    for r in pd.read_csv(W1_DATA / "absences.csv").itertuples():
        kind = "Planned" if r.absence_type == "Planned leave" else "Unplanned"
        absences.setdefault(int(r.employee_id), []).append(
            (datetime.fromisoformat(r.start_date), kind, r.reason, bool(r.is_justified)))
    return people, hours, absences


def add_new_departments(people, hours, absences, rng: random.Random):
    """Synthetic IT, Customer Support and Operations staff (less loaded than Sales)."""
    eid = max(p["employee_id"] for p in people)
    for dep, count in NEW_DEPTS.items():
        for _ in range(count):
            eid += 1
            people.append({"employee_id": eid, "first_name": rng.choice(FIRST_NAMES),
                           "last_name": rng.choice(LAST_NAMES), "department_id": dep,
                           "job_role": "", "hire_date": f"{rng.randint(2012, 2024)}-{rng.randint(1, 12):02d}-15"})
            mean = 40 + NEW_DEPT_EXTRA_HOURS[dep] + rng.gauss(0, 1.6)
            state = rng.gauss(0, 2.5)
            weeks = {}
            for w in range(52):
                week = BASE_WEEK + timedelta(weeks=w)
                state = 0.6 * state + rng.gauss(0, 2.0)
                weeks[week] = round(min(75, max(28, mean + season(week.month) + state)), 1)
            crunch = rng.random() < 0.05
            if crunch:
                for week in sorted(weeks)[-rng.randint(5, 8):]:
                    weeks[week] = round(rng.uniform(51.5, 62.0), 1)
            hours[eid] = weeks

            days = [BASE_WEEK + timedelta(weeks=w, days=d) for w in range(52) for d in range(5)]
            leave_target = clip(rng.gauss(17, 4), 8, 28)
            if crunch and rng.random() < 0.6:
                leave_target = rng.randint(3, 9)
            rng.shuffle(days)
            events = [(d, "Planned", "Annual Leave", True) for d in days[:leave_target]]
            # Monday and Friday are a little more frequent, as in Workshop #01
            candidates = days[leave_target:]
            weights = [1.15 if d.weekday() in (0, 4) else 1.0 for d in candidates]
            chosen = set()
            target = clip(rng.gauss(15, 4), 4, 30)
            while len(chosen) < target:
                chosen.add(rng.choices(candidates, weights)[0])
            for d in sorted(chosen):
                reason = rng.choices(UNPLANNED_REASONS, UNPLANNED_WEIGHTS)[0]
                events.append((d, "Unplanned", reason, reason != "Unjustified absence"))
            absences[eid] = events
    return people


def build_traits(people, hours, absences, rng: random.Random) -> dict:
    """Stable personal values used by surveys, remote days and projects."""
    traits = {}
    for p in people:
        eid, dep = p["employee_id"], p["department_id"]
        h = list(hours[eid].values())
        overtime = sum(max(0, x - 40) for x in h) / len(h)
        leave = sum(1 for e in absences.get(eid, []) if e[2] == "Annual Leave")
        leave_z = (leave - 14) / 5
        support = SUPPORT_BASE[dep] + 0.6 * leave_z + rng.gauss(0, 1.5)
        satisfaction = 7.0 - 0.22 * max(0, overtime - 3) + 0.35 * (support - 6) + 0.2 * leave_z + rng.gauss(0, 1.1)
        remote = REMOTE_BASE[dep] + 0.2 * (support - 6) + 0.25 * leave_z + rng.gauss(0, 0.7)
        traits[eid] = {"overtime": overtime, "leave": leave, "support": support,
                       "satisfaction": satisfaction, "remote": remote}
    return traits


def assign_seniority(people, traits, rng: random.Random) -> None:
    """Longest-serving staff become Lead/Senior; some Seniors left at year end."""
    by_dept: dict[int, list] = {}
    for p in people:
        by_dept.setdefault(p["department_id"], []).append(p)
    for dep, members in by_dept.items():
        junior, mid, senior, lead = SENIORITY_MIX.get(dep, DEFAULT_MIX)
        # ordered by hire date, with noise so that seniority is not only tenure
        ordered = sorted(members, key=lambda p: datetime.fromisoformat(p["hire_date"]).toordinal() + rng.gauss(0, 900))
        n = len(ordered)
        n_lead, n_senior, n_mid = round(n * lead), round(n * senior), round(n * mid)
        for i, p in enumerate(ordered):
            p["seniority_level"] = ("Lead" if i < n_lead else "Senior" if i < n_lead + n_senior
                                    else "Mid" if i < n_lead + n_senior + n_mid else "Junior")
            p["termination_date"] = ""
        seniors = [p for p in ordered if p["seniority_level"] in ("Senior", "Lead")]
        share = DEPARTED_SENIOR_SHARE.get(dep, DEFAULT_DEPARTED_SHARE)
        for p in rng.sample(seniors, round(len(seniors) * share)):
            p["termination_date"] = "2025-12-31"


def build_projects(people, traits, rng: random.Random) -> dict:
    """Project codes per employee. The assignment role is the code suffix."""
    projects = {}
    for p in people:
        overtime = traits[p["employee_id"]]["overtime"]
        n = clip(1.3 + 0.27 * overtime + rng.gauss(0, 0.8), 1, 8)
        p_role = 0.05 + 0.025 * overtime + (0.15 if p["seniority_level"] == "Lead" else 0)
        codes = []
        for number in rng.sample(range(100, 130), n):
            role = rng.choice(["LEAD", "ADMIN"]) if rng.random() < p_role else "MEMBER"
            codes.append(f"PRJ-{number}-{role}")
        projects[p["employee_id"]] = codes
    return projects


# ------------------------------------------------------------------ raw exports
def employee_record(p, traits, updated_at: str) -> dict:
    eid = p["employee_id"]
    return {
        "employee_id": eid, "first_name": p["first_name"], "last_name": p["last_name"],
        "email": email_for(p["first_name"], p["last_name"], eid),
        "department_id": p["department_id"], "department_raw_name": DEPT_NAME[p["department_id"]],
        "seniority_level": p["seniority_level"], "contract_hours": 40,
        "vacation_days_taken": traits[eid]["leave"], "is_active": not p["termination_date"],
        "termination_date": p["termination_date"], "updated_at": updated_at,
    }


def workload_record(workload_id, eid, week, hours, traits, rng, source, ingested_at) -> dict:
    return {"workload_id": workload_id, "employee_id": eid, "week_start": date_text(week, eid + week.isocalendar()[1]),
            "hours_worked": hours, "overtime_hours": round(max(0, hours - 40), 1),
            "remote_days": clip(traits[eid]["remote"] + rng.gauss(0, 0.7), 0, 5),
            "source_system": source, "ingested_at": ingested_at}


def absence_record(absence_id, eid, day, kind, reason, justified) -> dict:
    return {"absence_id": absence_id, "employee_id": eid, "absence_type": kind, "reason": reason,
            "absence_date": date_text(day, eid + day.weekday()), "duration_days": 1,
            "medical_certificate": "Yes" if justified else "No", "source_system": "LeavePortal"}


def generate_batch_1(people, hours, absences, traits, projects, rng: random.Random) -> None:
    out = ROOT / "batch_1_initial"
    out.mkdir(parents=True, exist_ok=True)

    departments = [{"department_id": d[0], "department_name": d[1], "cost_center": d[2], "manager_name": d[3]} for d in DEPARTMENTS]
    departments[1]["department_name"] = "  Sales "  # dirty whitespace
    departments[2]["department_name"] = "RnD"  # dirty alias
    pd.DataFrame(departments).to_csv(out / "departments.csv", index=False)

    employees = [employee_record(p, traits, "2025-01-02 00:00:00") for p in people]
    # one IT employee arrives with a non-standard label
    next(e for e in employees if e["department_id"] == 4)["department_raw_name"] = "IT_Infra"
    employees[50]["updated_at"] = "15/01/2025 08:00:00"
    for n in range(1, 6):  # rejected by the e-mail rule
        employees.append(dict(employees[0], employee_id=90000 + n, email="invalid-email-without-at"))
    pd.DataFrame(employees).to_excel(out / "employees_master.xlsx", index=False, engine="openpyxl")

    workload, absence_rows, surveys, logs = [], [], [], []
    for p in people:
        eid = p["employee_id"]
        for week, value in sorted(hours[eid].items()):
            w = (week - BASE_WEEK).days // 7 + 1
            workload.append(workload_record(f"WL-{w:02d}-{eid:05d}", eid, week, value, traits, rng,
                                            rng.choice(["Workday", "TimeTrack", "LegacyHR"]),
                                            (week + timedelta(days=7)).isoformat(sep=" ")))
        for i, (day, kind, reason, justified) in enumerate(sorted(absences.get(eid, []))):
            absence_rows.append(absence_record(f"ABS-{eid:05d}-{i:03d}", eid, day, kind, reason, justified))

        t = traits[eid]
        for quarter, start in enumerate([0, 13, 26, 39], 1):
            weeks = [hours[eid].get(BASE_WEEK + timedelta(weeks=w)) for w in range(start, start + 13)]
            weeks = [x for x in weeks if x is not None]
            q_overtime = sum(max(0, x - 40) for x in weeks) / max(1, len(weeks))
            support = clip(t["support"] + rng.gauss(0, 0.6), 1, 10)
            surveys.append({"survey_id": f"SUR-{eid:05d}-Q{quarter}", "employee_id": eid, "quarter": f"2025-Q{quarter}",
                            "metrics": {"stress_score": clip(4.6 + 0.35 * (q_overtime - 4) - 0.35 * (t["support"] - 6) + rng.gauss(0, 1.0), 1, 10),
                                        "satisfaction_score": clip(t["satisfaction"] + rng.gauss(0, 0.6), 1, 10),
                                        "manager_support_score": support},
                            "submitted_at": date_text(BASE_WEEK + timedelta(weeks=start, days=2), eid + quarter)})

        codes = projects[eid]
        for w in range(52):  # one log per employee per week, rotating over his projects
            week = BASE_WEEK + timedelta(weeks=w)
            code = codes[w % len(codes)]
            logs.append({"log_id": f"LOG-{w + 1:02d}-{eid:05d}", "employee_id": eid, "project_code": code,
                         "log_date": date_text(week + timedelta(days=rng.randint(0, 4)), eid),
                         "logged_hours": round(rng.uniform(2, 10), 1),
                         "task_category": "Admin" if code.endswith("ADMIN") else rng.choice(["Deep Work", "Meeting", "Support"])})

    # ---- defects: extra rows only, so that valid data stays identical to Workshop #01
    for n, row in enumerate(rng.sample(workload, 400)):
        bad = dict(row, workload_id=f"WL-BAD-{n:05d}")
        bad["hours_worked"] = rng.choice([-8.0, 175.0])
        workload.append(bad)
    workload.append(dict(workload[102], workload_id="WL-DUP-00001"))
    for n, row in enumerate(rng.sample(absence_rows, 600)):
        bad = dict(row, absence_id=f"ABS-BAD-{n:05d}", duration_days=rng.choice([0, -1]))
        absence_rows.append(bad)
    absence_rows.append(dict(absence_rows[0], absence_id="ABS-DUP-00001"))
    absence_rows.append({"absence_id": "ABS-BROKEN-99999", "employee_id": 99999, "absence_type": "", "reason": "Unknown", "absence_date": "31/02/2025", "duration_days": 0, "medical_certificate": "No", "source_system": "LegacyHR"})
    for n, row in enumerate(rng.sample(surveys, 40)):
        bad = dict(row, survey_id=f"SUR-BAD-{n:05d}", metrics=dict(row["metrics"], stress_score=15))
        surveys.append(bad)
    for n, row in enumerate(rng.sample(logs, 200)):
        logs.append(dict(row, log_id=f"LOG-BAD-{n:05d}", logged_hours=0.0))

    pd.DataFrame(workload).to_csv(out / "weekly_workload_w1_w52.csv", index=False, sep=";")
    pd.DataFrame(absence_rows).to_csv(out / "absences_w1_w52.tsv", index=False, sep="\t")
    (out / "employee_surveys_q1_q4.json").write_text(json.dumps(surveys, indent=2), encoding="utf-8")
    (out / "project_timesheet_logs_w52.json").write_text(json.dumps(logs, indent=2), encoding="utf-8")


def recent_hours(hours, eid, rng) -> float:
    last = [hours[eid][w] for w in sorted(hours[eid])[-8:]]
    return round(max(28, min(75, sum(last) / len(last) + rng.gauss(0, 2))), 1)


def generate_batch_2(people, hours, traits, rng: random.Random) -> list:
    out = ROOT / "batch_2_week53"
    out.mkdir(parents=True, exist_ok=True)
    week = BASE_WEEK + timedelta(weeks=52)

    delta, hires = [], []
    for eid in range(2001, 2026):
        p = {"employee_id": eid, "first_name": rng.choice(FIRST_NAMES), "last_name": rng.choice(LAST_NAMES),
             "department_id": rng.randint(1, 6), "seniority_level": "Junior", "termination_date": ""}
        traits[eid] = {"leave": 0, "remote": REMOTE_BASE[p["department_id"]]}
        hires.append(p)
        delta.append(employee_record(p, traits, "2026-01-05 00:00:00"))
    # transfers only between the three added departments, so HR / Sales / R&D stay as in Workshop #01
    movable = [p for p in people if p["department_id"] >= 4 and not p["termination_date"]]
    for p in rng.sample(movable, 15):
        moved = dict(p, department_id=rng.choice([d for d in NEW_DEPTS if d != p["department_id"]]))
        delta.append(employee_record(moved, traits, "2026-01-05 09:00:00"))
    pd.DataFrame(delta).to_excel(out / "employees_w53_delta.xlsx", index=False, engine="openpyxl")

    everyone = [p for p in people if not p["termination_date"]] + hires
    rows, absences = [], []
    for p in everyone:
        eid = p["employee_id"]
        value = recent_hours(hours, eid, rng) if eid in hours else round(rng.gauss(41, 2), 1)
        rows.append(workload_record(f"WL-53-{eid:05d}", eid, week, value, traits, rng, "Workday", "2026-01-12 08:00:00"))
        if rng.random() < 0.10:
            reason = rng.choices(UNPLANNED_REASONS, UNPLANNED_WEIGHTS)[0]
            day = week + timedelta(days=rng.randint(0, 4))
            absences.append(absence_record(f"ABS-53-{eid:05d}", eid, day, "Unplanned", reason, reason != "Unjustified absence"))
    pd.DataFrame(rows).to_csv(out / "weekly_workload_w53.csv", index=False)
    pd.DataFrame(absences).to_csv(out / "absences_w53.tsv", index=False, sep="\t")
    return everyone


def generate_batch_3(everyone, hours, traits, rng: random.Random) -> None:
    out = ROOT / "batch_3_week54_corrections"
    out.mkdir(parents=True, exist_ok=True)
    week = BASE_WEEK + timedelta(weeks=53)
    rows = []
    for p in everyone:
        eid = p["employee_id"]
        value = recent_hours(hours, eid, rng) if eid in hours else round(rng.gauss(41, 2), 1)
        rows.append(workload_record(f"WL-54-{eid:05d}", eid, week, value, traits, rng, "TimeTrack", "2026-01-19 08:00:00"))
    # corrections of week 52 (same business key, new values): exercises ON CONFLICT DO UPDATE
    last_week = BASE_WEEK + timedelta(weeks=51)
    for p in [p for p in everyone if p["department_id"] >= 4 and p["employee_id"] in hours][:20]:
        eid = p["employee_id"]
        value = round(hours[eid][last_week] - 0.5, 1)
        rows.append(workload_record(f"WL-52-CORR-{eid:05d}", eid, last_week, value, traits, rng, "CorrectionDesk", "2026-01-20 10:00:00"))
    for n in range(10):
        rows.append({"workload_id": f"WL-BAD-{n:02d}", "employee_id": 99999, "week_start": "not-a-date", "hours_worked": -5.0, "overtime_hours": 999.0, "remote_days": 9, "source_system": "CorruptedFeed", "ingested_at": "bad-timestamp"})
    pd.DataFrame(rows).to_csv(out / "weekly_workload_w54.csv", index=False)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate dirty HR raw data for Workshop #02")
    parser.add_argument("--seed", type=int, default=42)
    rng = random.Random(parser.parse_args().seed)

    people, hours, absences = load_workshop1()
    add_new_departments(people, hours, absences, rng)
    traits = build_traits(people, hours, absences, rng)
    assign_seniority(people, traits, rng)
    projects = build_projects(people, traits, rng)

    generate_batch_1(people, hours, absences, traits, projects, rng)
    everyone = generate_batch_2(people, hours, traits, rng)
    generate_batch_3(everyone, hours, traits, rng)
    print(f"Generated raw HR batches in {ROOT}")


if __name__ == "__main__":
    main()
