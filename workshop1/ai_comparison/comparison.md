# AI-Generated Dashboard vs Our Custom Solution

## AI Tool Used
**Claude 3.5 Sonnet** (Anthropic) – November 2025

## Exact Prompt
See `prompt_used.txt` in this folder.

## What the AI Produced
A functional Streamlit + Plotly dashboard (`dashboard/ai_dashboard.py`) with a completely different visual identity:

- Dark theme (slate + purple/cyan accents)
- Different typography (Space Grotesk + IBM Plex Sans)
- Vertical accent bars on cards and insight boxes
- KPI cards, department charts, critical risk table, absence patterns, and recommendations

Typical AI limitations remain:
- All numbers are hardcoded from the prompt (the app itself states it is not connected to live data)
- The date filter is present but does not drive the data
- The critical employee list uses invented names and values
- Recommendations are sensible but lack quantified expected benefits
- No SQL layer or full data lineage
- Design is modern but still generic compared to a purpose-built executive interface

## Important numerical difference: AI prototype versus live dashboard

The AI prototype shows the figures that were typed into the prompt: 9 critical employees, unplanned absence of 25% (Sales) and average overtime of 3.40 h (Sales). Those figures came from an earlier version of the dataset (about 39,000 absence events). The prototype is not connected to PostgreSQL and never recalculates them.

Our dashboard runs the analytical queries R1 to R8 on the current PostgreSQL database (49,190 absence events), so its figures differ:

- **120 critical-risk employees** (query R3: average weekly hours above 48 or a peak week above 58, and fewer than 10 annual leave days)
- 59.2% unplanned absence in Sales (query R6)
- 10.22 h average weekly overtime in Sales (query R1)

This gap shows why an AI-generated dashboard must be connected to the real database and validated before it is used for management decisions.

## Critical Comparison

**Executable & reproducible**  
AI version: Working app, but only with its hardcoded values  
Our version: Working app + requirements + README + database dump  
→ Winner: Ours

**Data fidelity**  
AI version: Hardcoded values from the prompt  
Our version: Live results of the analytical queries R1 to R8 on PostgreSQL, no CSV involved  
→ Winner: Ours

**Interactivity**  
AI version: Department filter works; date filter is decorative  
Our version: No filters (the analytical queries are company-wide); data is re-queried live from PostgreSQL through a refresh button  
→ Winner: AI on filters, ours on live data. Improvement: parameterise the queries by department and period

**Visual identity**  
AI version: Dark theme, different fonts, accent bars  
Our version: Light professional system designed for executives  
→ Different by design

**Decision linkage**  
AI version: Clear insights + actions  
Our version: Evidence → Action → Expected benefit structure (expected benefits are targets, not forecasts)  
→ Winner: Ours

**Speed of creation**  
AI version: Minutes  
Our version: Several hours  
→ Winner: AI

**Maintainability**  
AI version: Hardcoded numbers in the code  
Our version: Data-driven; changing the data or a query updates the dashboard with no code change  
→ Winner: Ours

**Auditability**  
AI version: No link to underlying queries  
Our version: Every KPI and chart comes from a query of `sql/scripts.sql`, displayed under each section  
→ Winner: Ours

**Executive readiness**  
AI version: Good modern prototype  
Our version: Ready for IT Head & General Executive  
→ Winner: Ours

## Key Take-away for the Jury
AI can rapidly produce a modern-looking dashboard with a coherent visual language and solid analytical structure.  
It remains limited on data connectivity, filters that really drive the data, quantified recommendations, and long-term maintainability.

Our solution keeps the analytical clarity while adding data fidelity (live PostgreSQL queries), full auditability of every figure, and an executive-ready design system. Its main limitation is the absence of filters.

## Recommendation
Use generative AI for fast visual and narrative prototyping.  
Always follow with proper data engineering, validation, and design refinement before presenting to decision-makers.
