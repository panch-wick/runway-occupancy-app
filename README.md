# Runway Occupancy App

A **Streamlit** app that visualises runway occupancy from aerodrome movement records.

## Features
- Choose a single day or a date range
- Converts movement times (UTC) to local time (Asia/Colombo)
- Plots arrival and departure runway occupancy over time

## Run
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Data
The app reads movement records from a CSV file (`combined_DAMR_2024-2025.csv`).

## Author
Panchani Wickramarachchi
