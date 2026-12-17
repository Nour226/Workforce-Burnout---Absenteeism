# Workforce Burnout & Absenteeism

Workshop #01 analytical solution for workforce planning, burnout prevention and absence management.
Audience: IT Head and General Executive.

## Architecture

```
PostgreSQL tables (departments, employees, weekly_workload, absences)
        |
Analytical SQL queries R1 to R8   (sql/scripts.sql, used unchanged)
        |
Result tables returned by PostgreSQL (executed on every Streamlit refresh through dashboard/db.py)
        |
Plotly / Streamlit      (presentation only)
```

- The dashboard has **no CSV fallback**. If PostgreSQL is down it shows a connection error.
- Each dashboard section has a **"SQL behind this section"** expander showing the exact queries it ran.
- Files in `data/` are used only once, to populate the database.
- `dashboard/ai_dashboard.py` is the AI-generated prototype kept as workshop evidence (static, hard-coded numbers).

| Query | Business question | Used in dashboard section |
|---|---|---|
| R1 | Annual overtime ranking and status by department | KPI card, 02 Overtime |
| R2 | Quarterly overtime by department | 02 Overtime |
| R3 | Number of employees in the critical burnout zone | KPI card, 03 Burnout |
| R4 | List of critical-risk employees | 03 Burnout |
| R5 | Burnout risk distribution by department | 03 Burnout |
| R6 | Absence summary and unplanned rate by department | KPI card, 01 Overview |
| R7 | Unplanned absences by weekday | KPI card, 04 Absence patterns |
| R8 | Unplanned absences by department and reason | 04 Absence patterns |

All analytical queries R1 to R8 live in `sql/scripts.sql` (used by the dashboard).  
Additional optional stand-alone files remain available: `department_overtime_ranking.sql`, `employees_critical_risk_zones.sql`, `abtenteeism_patterns.sql`.

## Project structure

```text
README.md
.env.example
.gitignore
data/                       CSV source files (used only to populate the database)
database/
    absenteeism_dump.sql    full dump: schema + data (fast restore)
sql/
    01_schema.sql                      schema creation
    scripts.sql                        analytical queries R1 to R8 (run by the dashboard)
    department_overtime_ranking.sql    optional stand-alone
    employees_critical_risk_zones.sql  optional stand-alone
    abtenteeism_patterns.sql           optional stand-alone
scripts/
    generate_data.py        (optional) regenerates the CSV files
    load_data.py            creates the schema and loads the CSV files with COPY
dashboard/
    dashboard.py            executive dashboard (Streamlit)
    db.py                   runs queries R1 to R8 from sql/scripts.sql against PostgreSQL
    ai_dashboard.py         AI-generated prototype (evidence)
    requirements.txt
ai_comparison/
    comparison.md, prompt_used.txt
```

## Guide
## 1. Prerequisites

- PostgreSQL 14 or newer (with `psql` and `createdb` in the PATH)
- Python 3.10 or newer

## 2. Configure the connection

Copy `.env.example` to `.env` in the project root and set your PostgreSQL password:

```env
PGHOST=localhost
PGPORT=5432
PGUSER=postgres
PGPASSWORD=YOUR_PASSWORD
PGDATABASE=workforce_burnout
```

(`DATABASE_URL=postgresql://user:password@host:5432/dbname` also works and takes priority if set.)

## 3. Create and populate the database

Run all commands from the project root. Create the empty database first:

```powershell
createdb -U postgres -h localhost -p 5432 workforce_burnout
```

### schema + CSV load

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r dashboard/requirements.txt
python scripts/load_data.py
```

`load_data.py` runs `sql/01_schema.sql` and loads the four CSV files with `COPY`.
Optional(not to be done): To regenerate the CSV files first: `python scripts/generate_data.py`.

Expected row counts: departments 3, employees 1,470, weekly_workload 76,093, absences 49,190.

## 4. Run the analytical SQL

Run all eight queries (R1–R8) at once:

```powershell
psql -U postgres -h localhost -d workforce_burnout -v ON_ERROR_STOP=1 -f sql/scripts.sql
```

To verify that the database and KPIs are correct after loading the data, run:

```powershell
python scripts/verify_kpis.py
```
## 5. Run the dashboard

If the virtual environment is not already activated, activate it:
```powershell
.venv\Scripts\Activate.ps1
```
Navigate to the dashboard directory and launch the application:
```powershell
cd dashboard
streamlit run dashboard.py
```
Open http://localhost:8501. The queries R1 to R8 run on every page load; the "Refresh from database" button re-runs them.
Open "SQL behind this section" under any section to see the queries behind the charts.
The dashboard has no department or date filters because the analytical queries are company-wide and unparameterised.

AI-generated prototype (evidence only): `streamlit run ai_dashboard.py`

## 6. Business decisions supported

| Business decision | Supporting analytics |
|---|---|
| How should workload be distributed across departments? | Annual overtime ranking (R1) and unplanned absence rate by department (R6) |
| When are additional staffing resources needed? | Quarterly overtime by department (R2) and weekday pattern (R7) |
| Which employees and departments need intervention? | Critical burnout list (R3, R4) and department risk rates (R5) |
| What wellbeing measures could help? | Weekday pattern (R7) and absence reasons by department (R8) |

## 7. AI comparison evidence

- `ai_comparison/prompt_used.txt`: exact prompt submitted to the AI tool
- `ai_comparison/comparison.md`: critical comparison with our dashboard