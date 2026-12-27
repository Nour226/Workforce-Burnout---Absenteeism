# Workforce Burnout & Absenteeism

A two-part data project on how workload, overtime and absence affect employees, built to support HR and management decisions.

## The subject

Sustained overload and repeated absence hurt both employees and the organisation, and are often noticed late. This project turns HR data into indicators that help answer questions such as:

- Which departments carry the heaviest workload and overtime?
- Who has been overloaded for several weeks in a row?
- How often are absences unplanned, and for what reasons?
- How do stress and manager support compare across employees and departments?
- Can the data behind these answers be trusted?

The indicators point to situations worth a closer look. They do not diagnose anyone, and an association between two measures does not prove that one causes the other.

All data in this repository is **synthetic**: it does not describe real people or a real company.

## Workshop 1: Analytics and decision support

*From SQL to insight.* A first analysis on a simple dataset: about 1,470 employees, 3 departments and 52 weeks of data.

- A PostgreSQL database with departments, employees, weekly workload and absences.
- Analytical SQL queries covering overtime, burnout risk and absence patterns.
- An executive Streamlit dashboard with key findings and recommendations.

**Technologies:** PostgreSQL, SQL, Python, Streamlit, Plotly.

[Open Workshop 1](workshop1/README.md)

## Workshop 2: Building a reliable data pipeline

*From raw data to trusted, analysis-ready data.* The project is extended to a richer and deliberately dirty dataset: 6 departments, about 2,000 employees, several file formats and incremental batches.

- **KNIME** integrates, cleans and validates the raw files, and sends rejected rows to quarantine.
- **PostgreSQL** stores staging, core and governance data, with stored procedures, transactions and UPSERT loading.
- **Apache Airflow** runs the loading steps in order and fails the run when a load fails.
- **Streamlit** shows workforce, workload, absence, wellbeing and data health indicators.

```
Raw files -> KNIME -> staging -> stored procedures -> core -> views -> dashboard
                   -> quarantine                (orchestrated by Airflow)
```

[Open Workshop 2](workshop2/readme.md)

## What changes between the two workshops

| | Workshop 1 | Workshop 2 |
|---|---|---|
| Focus | Analysis and visualisation | Data engineering and reliability |
| Sources | CSV files | CSV, Excel, TSV and JSON |
| Data quality | Clean dataset | Validation rules and quarantine |
| Loading | Full load | Initial and incremental loads |
| Execution | Manual | Orchestrated with Airflow |
| Traceability | Not included | Execution logs and data health |

## Getting started

Each workshop has its own setup guide and uses its own database. Follow the README inside the folder you want to run.

```
.
├── workshop1/    # analytics and dashboard
└── workshop2/    # data pipeline
```