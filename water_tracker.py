import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import matplotlib.pyplot as plt
import os
import json

# -----------------------
# File paths
# -----------------------
FILE = "water_log.csv"
META = "meta.json"

# -----------------------
# Ensure CSV + META exist
# -----------------------
def ensure_files():
    if not os.path.exists(FILE):
        df = pd.DataFrame(columns=["date", "amount"])
        df.to_csv(FILE, index=False)

    if not os.path.exists(META):
        # default goal = 80 oz
        with open(META, "w") as f:
            json.dump({"goal": 80}, f)

# -----------------------
# Load & save meta
# -----------------------
def load_meta():
    ensure_files()
    with open(META, "r") as f:
        return json.load(f)

def save_meta(meta):
    with open(META, "w") as f:
        json.dump(meta, f)

# -----------------------
# Load & save water data
# -----------------------
def load_data():
    df = pd.read_csv(FILE)
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"]).dt.date
    return df

def save_data(df):
    df.to_csv(FILE, index=False)

# -----------------------
# Log water intake
# -----------------------
def log_water(amount):
    df = load_data()
    today = datetime.now().date()
    new_row = pd.DataFrame([[today, amount]], columns=["date", "amount"])
    df = pd.concat([df, new_row], ignore_index=True)
    save_data(df)

# -----------------------
# Helper calculations
# -----------------------
def get_today_total(df):
    today = datetime.now().date()
    return df[df["date"] == today]["amount"].sum()

def get_weekly_average(df):
    last_7_days = datetime.now().date() - timedelta(days=6)
    recent = df[df["date"] >= last_7_days]
    totals = recent.groupby("date")["amount"].sum()
    return totals.mean() if not totals.empty else 0

def calculate_streak(df, goal):
    if df.empty:
        return 0

    totals = df.groupby("date")["amount"].sum()
    streak = 0
    today = datetime.now().date()
    day = today

    while day in totals.index and totals[day] >= goal:
        streak += 1
        day -= timedelta(days=1)

    return streak

# -----------------------
# Weekly plotting function
# -----------------------
def plot_weekly_water(df, goal):
    last_7_days = [datetime.now().date() - timedelta(days=i) for i in reversed(range(7))]
    totals = [df[df["date"] == day]["amount"].sum() for day in last_7_days]

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar([d.strftime("%a") for d in last_7_days], totals,
           color=['green' if i >= goal else 'skyblue' for i in totals])
    ax.axhline(goal, color='blue', linestyle='--', label=f'Goal: {goal} oz')
    ax.set_ylabel("Ounces")
    ax.set_title("Water Intake for the Week")
    ax.legend()
    ax.grid(True, axis='y', linestyle='--')
    st.pyplot(fig)

# -----------------------
# Streamlit UI
# -----------------------
def main():
    ensure_files()
    meta = load_meta()
    df = load_data()
    today = datetime.now().date()

    st.set_page_config(page_title="Water Tracker", layout="centered")
    st.title("Water Intake Tracker")
    st.write(f"Today is {today.strftime('%A, %B %d, %Y')}")

    # Sidebar: Editable Goal
    st.sidebar.header("Settings")
    goal = st.sidebar.number_input(
        "Daily Hydration Goal (oz)", 
        min_value=10, 
        max_value=300, 
        value=meta.get("goal", 80)
    )
    if st.sidebar.button("Save Goal"):
        meta["goal"] = goal
        save_meta(meta)
        st.sidebar.success("Goal updated!")

    # Log water intake
    st.subheader("Log Water Intake")
    amount = st.number_input("Amount (oz)", min_value=1, max_value=64, value=8)
    if st.button("Add Entry"):
        log_water(amount)
        st.success(f"Logged {amount} oz!")
        df = load_data()  # refresh

    # Today's hydration
    st.subheader("Today's Hydration")
    today_total = get_today_total(df)
    st.metric("Total intake today", f"{today_total} oz")
    if today_total >= goal:
        st.success("Goal reached today!")
    else:
        st.info(f"{goal - today_total} oz left to reach your goal.")

    # Weekly stats
    st.subheader("Weekly Intake Stats")
    weekly_avg = get_weekly_average(df)
    st.metric("7-day average", f"{weekly_avg:.1f} oz")

    # Weekly chart
    st.subheader("Weekly Intake Chart")
    plot_weekly_water(df, goal)

    # Streak
    st.subheader("Hydration Streak")
    streak = calculate_streak(df, goal)
    st.metric("Current streak", f"{streak} days")

    # Log view
    st.subheader("Water Log")
    st.dataframe(df.sort_values("date", ascending=False))

# -----------------------
# Run app
# -----------------------
if __name__ == "__main__":
    main()
