import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import pytz
import re
from datetime import datetime, timedelta

slt = pytz.timezone('Asia/Colombo')

# === Load and process data ===
@st.cache_data
def load_data():
    df = pd.read_csv("combined_DAMR_2024-2025.csv")
    df['Date'] = pd.to_datetime(df['Date'], dayfirst=True, errors='coerce')

    def parse_custom_time(row):
        raw_time = str(row['Time']).strip().upper()
        base_date = row['Date']

        if raw_time.startswith('P') or raw_time.startswith('N'):
            if raw_time.startswith('P'):
                base_date -= timedelta(days=1)
            elif raw_time.startswith('N'):
                base_date += timedelta(days=1)
            match = re.search(r'[\\/](\d{2,4})', raw_time)
            if match:
                time_part = match.group(1).zfill(4)
                hour = int(time_part[:2])
                minute = int(time_part[-2:])
                return base_date + timedelta(hours=hour, minutes=minute)
            else:
                return pd.NaT
        else:
            time_digits = re.sub(r'\D', '', raw_time).zfill(4)
            try:
                hour = int(time_digits[:2])
                minute = int(time_digits[2:])
                return base_date + timedelta(hours=hour, minutes=minute)
            except:
                return pd.NaT

    df['Timestamp_UTC'] = df.apply(parse_custom_time, axis=1)
    df['Timestamp'] = pd.to_datetime(df['Timestamp_UTC']).dt.tz_localize('UTC').dt.tz_convert(slt)
    df.drop(columns=['Time', 'Timestamp_UTC'], inplace=True)
    df.dropna(subset=['Timestamp'], inplace=True)
    df['Local Date'] = df['Timestamp'].dt.normalize()
    df['Movt. Type'] = df['Movt. Type'].astype(str).str.strip().str.upper()
    df = df[df['Movt. Type'].isin(['A', 'D'])]
    df = df.sort_values(by=['Local Date', 'Timestamp'])
    return df

df = load_data()

# === Streamlit UI ===
st.title("Runway Occupancy Visualization")
mode = st.radio("Choose Date Selection Mode", ["Single Day", "Date Range"])

if mode == "Single Day":
    date = st.date_input("Select a Date")
    start = slt.localize(datetime.combine(date, datetime.min.time()))
    end = start + timedelta(days=1)
    selection_df = df[(df['Timestamp'] >= start) & (df['Timestamp'] < end)].copy()
else:
    start_date = st.date_input("Start Date")
    end_date = st.date_input("End Date")
    start = slt.localize(datetime.combine(start_date, datetime.min.time()))
    end = slt.localize(datetime.combine(end_date, datetime.max.time()))
    selection_df = df[(df['Timestamp'] >= start) & (df['Timestamp'] <= end)].copy()

# === Calculate Runway Occupancy ===
def compute_occ_times(row):
    ts = row['Timestamp']
    if row['Movt. Type'] == 'A':
        return ts - timedelta(minutes=3), ts + timedelta(minutes=1)
    else:
        return ts - timedelta(minutes=2), ts

selection_df[['Rwy_Occ_Start', 'Rwy_Occ_End']] = selection_df.apply(compute_occ_times, axis=1, result_type='expand')
selection_df['Rwy_Occ_Start'] = selection_df['Rwy_Occ_Start'].dt.tz_localize(None)
selection_df['Rwy_Occ_End'] = selection_df['Rwy_Occ_End'].dt.tz_localize(None)

# === Minute-level occupancy matrix ===
minute_columns = [(datetime(2000, 1, 1) + timedelta(minutes=i)).strftime('%H:%M') for i in range(1440)]
selection_df['Date'] = selection_df['Rwy_Occ_Start'].dt.date
all_dates = pd.date_range(selection_df['Rwy_Occ_Start'].min().date(), selection_df['Rwy_Occ_End'].max().date(), freq='D')
occupancy_dict = {d.date(): np.zeros(1440, dtype=int) for d in all_dates}

for _, r in selection_df.iterrows():
    start = r['Rwy_Occ_Start']
    end = r['Rwy_Occ_End']
    current = start
    while current.date() <= end.date():
        date_key = current.date()
        start_minute = start.hour * 60 + start.minute if current.date() == start.date() else 0
        end_minute = end.hour * 60 + end.minute if current.date() == end.date() else 1439
        occupancy_dict[date_key][start_minute:end_minute + 1] = 1
        current += timedelta(days=1)

occupancy_matrix = pd.DataFrame.from_dict(occupancy_dict, orient='index', columns=minute_columns)
occupancy_matrix.index.name = 'Date'

# === Plot ===
fig, ax = plt.subplots(figsize=(24, 6))
row_spacing = 1.5

for i, (date, row) in enumerate(occupancy_matrix.iterrows()):
    for j, occupied in enumerate(row.values):
        color = 'red' if occupied == 1 else 'green'
        ax.add_patch(plt.Rectangle((j, i * row_spacing), 1, 1, color=color))

ax.set_yticks([i * row_spacing + 0.5 for i in range(len(occupancy_matrix))])
ax.set_yticklabels([pd.to_datetime(d).strftime('%a %d') for d in occupancy_matrix.index], fontsize=10)
ax.set_xticks(np.arange(0, 1440, 60))
ax.set_xticklabels([(datetime(2000, 1, 1) + timedelta(minutes=m)).strftime('%H:%M') for m in range(0, 1440, 60)], fontsize=10, rotation=45)
ax.set_xlabel("Time of Day")
ax.set_ylabel("Date")
ax.set_title(f"Runway Occupancy: {occupancy_matrix.index.min()} to {occupancy_matrix.index.max()}")
ax.set_xlim(0, 1440)
ax.set_ylim(0, len(occupancy_matrix) * row_spacing)
ax.invert_yaxis()

st.pyplot(fig)
