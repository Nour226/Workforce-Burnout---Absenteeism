#!/usr/bin/env python3
"""
verify_kpis.py | Database and analytical validation

Checks the current four-table PostgreSQL model:
departments, employees, weekly_workload, and absences.

The script validates:
- required tables and non-empty data
- foreign-key integrity
- valid workload and absence dates
- generated overtime values
- department absence and overtime queries
- critical-risk employee SQL
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from dotenv import load_dotenv
from pathlib import Path
import psycopg


@dataclass
class Check:
    name: str
    ok: bool
    detail: str = ""


checks: list[Check] = []


def record(name: str, ok: bool, detail: str = "") -> None:
    checks.append(Check(name, bool(ok), detail))


def connect():
    """Connect using DATABASE_URL or standard PG* variables."""
    dsn = os.getenv("DATABASE_URL", "")
    return psycopg.connect(dsn)


def scalar(cur, sql: str, params: tuple = ()):
    cur.execute(sql, params)
    return cur.fetchone()[0]

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=True)

def main() -> int:
    try:
        with connect() as conn:
            with conn.cursor() as cur:
                required_tables = {
                    "departments",
                    "employees",
                    "weekly_workload",
                    "absences",
                }
                actual_tables = set()
                cur.execute(
                    """
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                    """
                )
                actual_tables.update(row[0] for row in cur.fetchall())
                record(
                    "Required project tables exist",
                    required_tables.issubset(actual_tables),
                    ", ".join(sorted(required_tables & actual_tables)),
                )

                counts = {}
                for table in sorted(required_tables):
                    counts[table] = scalar(cur, f"SELECT COUNT(*) FROM {table}")
                    record(
                        f"{table} contains data",
                        counts[table] > 0,
                        f"{counts[table]:,} rows",
                    )

                fk_count = scalar(
                    cur,
                    """
                    SELECT COUNT(*)
                    FROM information_schema.table_constraints
                    WHERE table_schema = 'public'
                      AND constraint_type = 'FOREIGN KEY'
                    """,
                )
                record("Foreign keys connect the project tables", fk_count >= 3, f"{fk_count} foreign keys")

                orphan_employees = scalar(
                    cur,
                    """
                    SELECT COUNT(*)
                    FROM employees e
                    LEFT JOIN departments d ON d.dept_id = e.dept_id
                    WHERE d.dept_id IS NULL
                    """,
                )
                record("Every employee has a valid department", orphan_employees == 0, f"{orphan_employees} orphan rows")

                orphan_workload = scalar(
                    cur,
                    """
                    SELECT COUNT(*)
                    FROM weekly_workload w
                    LEFT JOIN employees e ON e.employee_id = w.employee_id
                    WHERE e.employee_id IS NULL
                    """,
                )
                record("Every workload row has a valid employee", orphan_workload == 0, f"{orphan_workload} orphan rows")

                orphan_absences = scalar(
                    cur,
                    """
                    SELECT COUNT(*)
                    FROM absences a
                    LEFT JOIN employees e ON e.employee_id = a.employee_id
                    WHERE e.employee_id IS NULL
                    """,
                )
                record("Every absence row has a valid employee", orphan_absences == 0, f"{orphan_absences} orphan rows")

                invalid_weeks = scalar(
                    cur,
                    """
                    SELECT COUNT(*)
                    FROM weekly_workload
                    WHERE EXTRACT(ISODOW FROM week_start) <> 1
                    """,
                )
                record("Workload weeks start on Monday", invalid_weeks == 0, f"{invalid_weeks} invalid rows")

                invalid_absence_dates = scalar(
                    cur,
                    """
                    SELECT COUNT(*)
                    FROM absences
                    WHERE end_date < start_date
                       OR EXTRACT(ISODOW FROM start_date) NOT BETWEEN 1 AND 5
                    """,
                )
                record("Absence dates are valid working-day ranges", invalid_absence_dates == 0, f"{invalid_absence_dates} invalid rows")

                overtime_mismatches = scalar(
                    cur,
                    """
                    SELECT COUNT(*)
                    FROM weekly_workload
                    WHERE overtime_hours <> GREATEST(hours_worked - 40, 0)
                    """,
                )
                record("Generated overtime values are correct", overtime_mismatches == 0, f"{overtime_mismatches} mismatches")

                cur.execute(
                    """
                    SELECT d.dept_name,
                           COUNT(DISTINCT e.employee_id) AS employees,
                           COALESCE(SUM(a.end_date - a.start_date + 1), 0) AS absence_days,
                           COALESCE(SUM(CASE WHEN a.absence_type = 'Unplanned'
                                             THEN a.end_date - a.start_date + 1 ELSE 0 END), 0) AS unplanned_days
                    FROM departments d
                    JOIN employees e ON e.dept_id = d.dept_id
                    LEFT JOIN absences a ON a.employee_id = e.employee_id
                    GROUP BY d.dept_id, d.dept_name
                    ORDER BY d.dept_name
                    """
                )
                department_rows = cur.fetchall()
                record(
                    "Absence-by-department analytical query returns results",
                    len(department_rows) > 0,
                    f"{len(department_rows)} departments",
                )

                cur.execute(
                    """
                    SELECT d.dept_name,
                           ROUND(AVG(w.overtime_hours), 2) AS avg_overtime_hours
                    FROM departments d
                    JOIN employees e ON e.dept_id = d.dept_id
                    JOIN weekly_workload w ON w.employee_id = e.employee_id
                    GROUP BY d.dept_id, d.dept_name
                    ORDER BY avg_overtime_hours DESC
                    """
                )
                overtime_rows = cur.fetchall()
                record(
                    "Overtime-by-department analytical query returns results",
                    len(overtime_rows) > 0 and all(row[1] is not None for row in overtime_rows),
                    f"{len(overtime_rows)} departments",
                )

                critical_count = scalar(
                    cur,
                    """
                    WITH work AS (
                        SELECT employee_id, AVG(hours_worked) AS avg_hours,
                               MAX(hours_worked) AS max_hours
                        FROM weekly_workload
                        GROUP BY employee_id
                    ), leave AS (
                        SELECT employee_id,
                               COALESCE(SUM(end_date - start_date + 1), 0) AS leave_days
                        FROM absences
                        WHERE absence_type = 'Planned leave'
                          AND reason = 'Annual Leave'
                        GROUP BY employee_id
                    )
                    SELECT COUNT(*)
                    FROM employees e
                    JOIN work w ON w.employee_id = e.employee_id
                    LEFT JOIN leave l ON l.employee_id = e.employee_id
                    WHERE (w.avg_hours > 48 OR w.max_hours > 58)
                      AND COALESCE(l.leave_days, 0) < 10
                    """,
                )
                record(
                    "Critical-risk analytical query executes",
                    critical_count >= 0,
                    f"{critical_count} critical employees",
                )

    except Exception as exc:  # provide a useful setup error without a traceback
        print(f"ERROR: database verification could not run: {exc}", file=sys.stderr)
        return 1

    for check in checks:
        status = "PASS" if check.ok else "FAIL"
        suffix = f" — {check.detail}" if check.detail else ""
        print(f"{status}: {check.name}{suffix}")

    passed = sum(check.ok for check in checks)
    print(f"\n{passed}/{len(checks)} checks passed")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
