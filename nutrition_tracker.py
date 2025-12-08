import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st
from datetime import datetime, timedelta
from pathlib import Path

# -----------------------
# Configuration
# -----------------------
st.set_page_config(page_title="Nutrition Tracker", layout="wide")

# File path
SCRIPT_DIR = Path(__file__).resolve().parent
CSV_PATH = SCRIPT_DIR / "nutrients_csvfile.csv"

# Default goal
DEFAULT_GOAL = 2000

# -----------------------
# Data loading and cleaning
# -----------------------
def clean_data_for_display(df):
    numeric_cols = ['Grams', 'Calories', 'Protein', 'Fat', 'Sat.Fat', 'Fiber', 'Carbs']
    for col in numeric_cols:
        df[col] = df[col].astype(str).str.lower().str.strip()
        df[col] = df[col].str.replace('t', '0', regex=False)
        df[col] = df[col].str.replace('a', '0', regex=False)
        df[col] = df[col].str.replace(',', '', regex=False)
        df[col] = df[col].apply(lambda x: x.split('-')[0] if '-' in x else x)
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
    df['Food'] = df['Food'].str.strip(' "')
    df['Measure'] = df['Measure'].str.strip()
    return df

@st.cache_data
def load_nutrition_data(file_path):
    if not file_path.exists():
        st.error(f"CSV file '{file_path}' not found!")
        return pd.DataFrame()
    df = pd.read_csv(file_path)
    return clean_data_for_display(df)

nutrition_df = load_nutrition_data(CSV_PATH)
if nutrition_df.empty:
    st.stop()

# -----------------------
# Session state initialization
# -----------------------
if 'daily_log' not in st.session_state:
    st.session_state.daily_log = []
if 'current_day_intake' not in st.session_state:
    st.session_state.current_day_intake = 0
if 'current_day_macros' not in st.session_state:
    st.session_state.current_day_macros = {'P': 0, 'F': 0, 'C': 0}
if 'last_tracked_date' not in st.session_state:
    st.session_state.last_tracked_date = datetime.now().date()

# -----------------------
# Sidebar: adjustable goal
# -----------------------
st.sidebar.header("Settings")
CALORIE_GOAL = st.sidebar.number_input(
    "Daily Calorie Goal (Cal)",
    min_value=1000,
    max_value=5000,
    value=DEFAULT_GOAL,
    step=100
)

# -----------------------
# Daily reset logic
# -----------------------
today = datetime.now().date()
if today != st.session_state.last_tracked_date:
    # Log previous day if any intake
    if st.session_state.current_day_intake > 0:
        st.session_state.daily_log.append({
            'Date': st.session_state.last_tracked_date,
            'Intake': st.session_state.current_day_intake
        })
    # Reset for new day
    st.session_state.current_day_intake = 0
    st.session_state.current_day_macros = {'P': 0, 'F': 0, 'C': 0}
    st.session_state.last_tracked_date = today

# -----------------------
# Utility functions
# -----------------------
def calculate_meal_nutrients(meal_input, df):
    total_cal, total_p, total_f, total_c = 0,0,0,0
    breakdown = []

    lines = [line.strip() for line in meal_input.split('\n') if line.strip()]
    for line in lines:
        try:
            food, measure = [s.strip() for s in line.rsplit(',', 1)]
        except ValueError:
            st.warning(f"Skipping line '{line}'. Use format: Food, Measure")
            continue

        match = df[(df['Food'].str.contains(food, case=False, na=False)) &
                   (df['Measure'].str.contains(measure, case=False, na=False))]

        if match.empty:
            st.warning(f"No data for '{food}' with measure '{measure}'")
            continue

        data = match.iloc[0]
        total_cal += data['Calories']
        total_p += data['Protein']
        total_f += data['Fat']
        total_c += data['Carbs']

        breakdown.append({
            'Food': data['Food'],
            'Measure': data['Measure'],
            'Calories': f"{data['Calories']:.0f}",
            'Protein (g)': f"{data['Protein']:.1f}",
            'Fat (g)': f"{data['Fat']:.1f}",
            'Carbs (g)': f"{data['Carbs']:.1f}"
        })

    if breakdown:
        st.subheader("Meal Breakdown")
        st.dataframe(pd.DataFrame(breakdown), use_container_width=True, hide_index=True)

    return total_cal, total_p, total_f, total_c

def get_caloric_status(intake, goal):
    diff = intake - goal
    buffer = goal*0.05
    if intake <= goal:
        return "On Track", f"Intake {intake:.0f} Cal is under goal {goal:.0f} Cal"
    elif diff <= buffer:
        return "On Track (Slightly Above)", f"Intake {intake:.0f} Cal is slightly above goal"
    else:
        return "Abundance", f"Intake {intake:.0f} Cal is above goal by {diff:.0f} Cal"

def plot_weekly_intake(log, goal):
    if len(log)<2: 
        st.info("Log at least 2 days to plot weekly intake")
        return
    df = pd.DataFrame(log).tail(7)
    dates = df['Date'].dt.strftime('%m/%d')
    intakes = df['Intake']
    fig, ax = plt.subplots(figsize=(10,5))
    ax.bar(dates, intakes, color=['green' if i<=goal else 'red' for i in intakes])
    ax.axhline(goal, color='blue', linestyle='--', label=f'Goal: {goal} Cal')
    ax.set_title("Weekly Calorie Intake")
    ax.set_ylabel("Calories")
    ax.set_xlabel("Date")
    ax.legend()
    ax.grid(True, axis='y', linestyle='--')
    st.pyplot(fig)

def calculate_streak(log, goal):
    if not log:
        return
    df = pd.DataFrame(log)
    df['On_Track'] = df['Intake'] <= goal
    streak = 0
    for val in df['On_Track'][::-1]:
        if val: streak+=1
        else: break
    st.subheader("Streak")
    col1,col2 = st.columns(2)
    col1.metric("Current Streak", f"{streak} days")
    col2.metric("Total On/Under Goal", f"{df['On_Track'].sum()} days")

# -----------------------
# Main App
# -----------------------
st.title("Daily Nutrition Tracker")
st.write(f"Today is {today.strftime('%A, %B %d, %Y')}")

meal_input = st.text_area(
    "Enter Food and Measure (one per line):",
    placeholder="Example:\nCows' milk, 1 cup\nAlmonds, 1/2 cup"
)

if st.button("Log Meal"):
    if meal_input:
        cal, p, f, c = calculate_meal_nutrients(meal_input, nutrition_df)
        st.session_state.current_day_intake += cal
        st.session_state.current_day_macros['P'] += p
        st.session_state.current_day_macros['F'] += f
        st.session_state.current_day_macros['C'] += c
        st.success("Meal logged!")
        st.rerun()
    else:
        st.warning("Enter at least one food item.")

st.markdown("---")

# Daily Summary
col1,col2,col3,col4,col5 = st.columns(5)
col1.metric("Goal", f"{CALORIE_GOAL} Cal")
col2.metric("Total Intake", f"{st.session_state.current_day_intake:.0f} Cal")
col3.metric("Protein (g)", f"{st.session_state.current_day_macros['P']:.1f}")
col4.metric("Fat (g)", f"{st.session_state.current_day_macros['F']:.1f}")
col5.metric("Carbs (g)", f"{st.session_state.current_day_macros['C']:.1f}")

status,msg = get_caloric_status(st.session_state.current_day_intake, CALORIE_GOAL)
st.info(f"Status: {status}. {msg}")

st.markdown("---")

# Weekly Plot
plot_log = st.session_state.daily_log + [{'Date': today,'Intake': st.session_state.current_day_intake}]
plot_weekly_intake(plot_log, CALORIE_GOAL)

st.markdown("---")

# Streak
calculate_streak(st.session_state.daily_log, CALORIE_GOAL)
