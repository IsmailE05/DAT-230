import streamlit as st
import pandas as pd
from datetime import datetime, timedelta, date
import matplotlib.pyplot as plt
from pathlib import Path
import random

# -----------------------------------------
# Page Config
# -----------------------------------------
st.set_page_config(
    page_title="Habit & Mindfulness Tracker",
    layout="wide",
    initial_sidebar_state="expanded"
)

# -----------------------------------------
# Script Directory
# -----------------------------------------
try:
    SCRIPT_DIR = Path(__file__).resolve().parent
except NameError:
    SCRIPT_DIR = Path.cwd()

CSV_FILE = SCRIPT_DIR / "mental_health_activities.csv"

# -----------------------------------------
# Session State Initialization
# -----------------------------------------
if "log" not in st.session_state:
    st.session_state.log = []

if "skipped" not in st.session_state:
    st.session_state.skipped = []

if "last_reset" not in st.session_state:
    st.session_state.last_reset = date.today()

# Reset skipped list at midnight
if st.session_state.last_reset != date.today():
    st.session_state.skipped = []
    st.session_state.last_reset = date.today()

# -----------------------------------------
# Load & Clean CSV
# -----------------------------------------
@st.cache_data
def load_recommendations(path):
    if not path.exists():
        st.error(f"⚠ CSV not found: {path}")
        return pd.DataFrame()
    try:
        df = pd.read_csv(path)
        required_cols = {"Activity", "Category", "Description", "Recommended"}
        if not required_cols.issubset(df.columns):
            st.error(f"CSV must contain columns: {required_cols}")
            return pd.DataFrame()
        # Clean strings
        for col in ["Activity", "Category", "Description", "Recommended"]:
            df[col] = df[col].astype(str).str.strip().str.replace(r'[\r\n]+', ' ', regex=True)
        return df
    except Exception as e:
        st.error(f"Error loading CSV: {e}")
        return pd.DataFrame()

recommendation_df = load_recommendations(CSV_FILE)

# -----------------------------------------
# Log Activity
# -----------------------------------------
def log_activity(name, minutes, notes=""):
    if not name or minutes <= 0:
        st.warning("Enter activity name and minutes > 0")
        return False
    st.session_state.log.append({
        "date": datetime.now().date(),
        "activity": name.strip(),
        "time_spent_min": minutes,
        "notes": notes.strip()
    })
    st.success(f"Logged: {name} ({minutes} min)")
    return True

# -----------------------------------------
# Calculate Streak (not used for daily count)
# -----------------------------------------
def calculate_streak(activity):
    df = pd.DataFrame(st.session_state.log)
    df = df[df["activity"].str.lower() == activity.lower()]
    if df.empty:
        return 0, 0
    unique_days = sorted(df["date"].unique(), reverse=True)
    streak = 0
    today = datetime.now().date()
    expected_date = today
    for day in unique_days:
        if day == expected_date:
            streak += 1
            expected_date -= timedelta(days=1)
        else:
            break
    return streak, len(unique_days)

# -----------------------------------------
# Count All Activities Done Today
# -----------------------------------------
def total_activities_today():
    if not st.session_state.log:
        return 0
    today = datetime.now().date()
    df = pd.DataFrame(st.session_state.log)
    return len(df[df["date"] == today])

# -----------------------------------------
# Weekly Plot
# -----------------------------------------
def plot_weekly(activity):
    df = pd.DataFrame(st.session_state.log)
    df = df[df["activity"].str.lower() == activity.lower()]
    if df.empty:
        st.info("No logs for this activity")
        return
    today = datetime.now().date()
    dates = [today - timedelta(days=i) for i in range(6, -1, -1)]
    counts = df.groupby("date").size().reindex(dates, fill_value=0)
    fig, ax = plt.subplots(figsize=(8,4))
    ax.bar([d.strftime("%a %m/%d") for d in dates], counts.values, color="#4CAF50")
    ax.set_title(f"Weekly Activity: {activity.title()}")
    ax.set_ylabel("Count")
    plt.xticks(rotation=45)
    st.pyplot(fig)

# -----------------------------------------
# Get Recommendations
# -----------------------------------------
def get_recommendations(limit=5):
    today = datetime.now().date()
    done_today = []
    if st.session_state.log:
        df_log = pd.DataFrame(st.session_state.log)
        done_today = df_log[df_log["date"] == today]["activity"].str.lower().tolist()
    remaining = recommendation_df[~recommendation_df["Activity"].str.lower().isin(done_today + st.session_state.skipped)]
    if remaining.empty:
        return []
    sample = remaining.sample(min(limit, len(remaining)))
    return sample.to_dict("records")

# =====================================================================
# Streamlit Layout
# =====================================================================

st.title("Mindfulness & Habit Tracker")
st.write("Log activities, track streaks, count total activities today, and get personalized recommendations.")

# -------------------------
# 1. Log Activity
# -------------------------
st.header("1. Log an Activity")
with st.form("log_form"):
    c1, c2 = st.columns([3,1])
    activity_name = c1.text_input("Activity Name")
    minutes = c2.number_input("Minutes", min_value=1, value=20, step=5)
    notes = st.text_area("Notes (optional)", height=70)
    if st.form_submit_button("Log"):
        if log_activity(activity_name, minutes, notes):
            st.rerun()

st.divider()

# -------------------------
# 2. Progress + Daily Count
# -------------------------
st.header("2. Track Your Progress")
st.metric("Total Activities Completed Today", total_activities_today())

if st.session_state.log:
    df = pd.DataFrame(st.session_state.log)
    activities = sorted(df["activity"].str.title().unique())
    selected = st.selectbox("Choose an activity to plot streak and weekly chart:", activities)
    streak, total_days = calculate_streak(selected)
    c1, c2 = st.columns(2)
    c1.metric("Current Streak", f"{streak} days")
    c2.metric("Total Days Completed", f"{total_days}")
    st.subheader("Weekly Chart")
    plot_weekly(selected)
    st.subheader("Full Log")
    df_show = df.copy()
    df_show["date"] = df_show["date"].astype(str)
    st.dataframe(df_show, hide_index=True, use_container_width=True)
else:
    st.info("Log an activity to start tracking progress.")

st.divider()

# -------------------------
# 3. Daily Recommendations
# -------------------------
st.header("3. Today's Recommendations")
recommendations = get_recommendations(limit=5)

if not recommendations:
    st.info("No new recommendations left for today! Try logging or skipping activities tomorrow.")
else:
    for rec in recommendations:
        activity = rec["Activity"]
        tip = rec["Description"]
        
        st.markdown(f"**{activity}** — {tip}")
        col1, col2 = st.columns(2)
        
        if col1.button("Mark Done", key=f"done_{activity}"):
            log_activity(activity, minutes=10, notes="Completed from recommendation")
            st.experimental_rerun()
        
        if col2.button("Skip", key=f"skip_{activity}"):
            st.session_state.skipped.append(activity.lower())
            st.experimental_rerun()
        
        st.markdown("---")
