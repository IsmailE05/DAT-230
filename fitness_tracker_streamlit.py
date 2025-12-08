# fitness_tracker_streamlit.py
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from datetime import datetime, timedelta, date
import json
import os

# ------------------- CONFIG -------------------
EXERCISE_TRACKING_FILE = "gym_members_exercise_tracking_synthetic_data.csv"
EXERCISE_DB_FILE = "exercise_dataset.csv"  # comma-separated (CSV)
NUTRIENTS_DB_FILE = "nutrients_csvfile.csv"
MENTAL_HEALTH_DB_FILE = "mental_health_activities.csv"
WATER_LOG_FILE = "water_log.csv"
META_FILE = "meta.json"

CALORIE_GOAL = 2000
DEFAULT_WATER_GOAL_OZ = 80
WEIGHT_GOAL_KG_KEY = "weight_goal_kg"

# ------------------- UTILITIES -------------------
def ensure_files():
    """Ensure simple local files exist (water log and meta)."""
    if not os.path.exists(WATER_LOG_FILE):
        pd.DataFrame(columns=["date", "amount"]).to_csv(WATER_LOG_FILE, index=False)
    if not os.path.exists(META_FILE):
        meta = {"water_goal_oz": DEFAULT_WATER_GOAL_OZ, WEIGHT_GOAL_KG_KEY: 80.0}
        with open(META_FILE, "w") as f:
            json.dump(meta, f)
    if 'meta_data' not in st.session_state:
        try:
            with open(META_FILE, "r") as f:
                st.session_state.meta_data = json.load(f)
        except Exception:
            st.session_state.meta_data = {"water_goal_oz": DEFAULT_WATER_GOAL_OZ, WEIGHT_GOAL_KG_KEY: 80.0}

def load_meta():
    if 'meta_data' in st.session_state:
        return st.session_state.meta_data
    ensure_files()
    with open(META_FILE, "r") as f:
        st.session_state.meta_data = json.load(f)
    return st.session_state.meta_data

def save_meta(meta):
    st.session_state.meta_data = meta
    with open(META_FILE, "w") as f:
        json.dump(meta, f)

# ------------------- EXERCISE DATA LOADING -------------------
def load_exercise_data():
    """Return (tracking_df, exercise_db_df). Tracking may be empty if file missing."""
    try:
        df_tracking = pd.read_csv(EXERCISE_TRACKING_FILE)
    except Exception:
        df_tracking = pd.DataFrame()
    try:
        # CSV with header like: Activity,130 lb,155 lb,180 lb,205 lb,Calories per kg
        df_db = pd.read_csv(EXERCISE_DB_FILE)
        # Normalize column names
        df_db.columns = [c.strip() for c in df_db.columns]
        if 'Activity' not in df_db.columns:
            # try first column as Activity
            df_db = df_db.rename(columns={df_db.columns[0]: 'Activity'})
        for col in ['130 lb','155 lb','180 lb','205 lb','Calories per kg']:
            if col in df_db.columns:
                df_db[col] = pd.to_numeric(df_db[col], errors='coerce').fillna(0.0)
            else:
                df_db[col] = 0.0
        df_db['Activity'] = df_db['Activity'].astype(str).str.strip().str.replace('"','')
    except Exception:
        df_db = pd.DataFrame(columns=['Activity','130 lb','155 lb','180 lb','205 lb','Calories per kg'])
    return df_tracking, df_db

# ------------------- WEIGHT LOG -------------------
PROGRESS_DATA = {'Day':[1,7,14,21,28,35],'Weight_kg':[85,84.5,84.1,83.5,83.0,82.5]}

def initialize_weight_log(meta):
    if 'weight_log_df' not in st.session_state:
        df_init = pd.DataFrame(PROGRESS_DATA)
        df_init['Date'] = [date.today() - timedelta(days=35) + timedelta(days=d) for d in df_init['Day']]
        df_init = df_init.set_index('Date')[['Weight_kg']]
        st.session_state.weight_log_df = df_init
    if 'current_weight' not in st.session_state:
        st.session_state.current_weight = st.session_state.weight_log_df['Weight_kg'].iloc[-1] if not st.session_state.weight_log_df.empty else meta.get(WEIGHT_GOAL_KG_KEY,80.0)

# ------------------- EXERCISE & CALORIE FEATURE -------------------
def calculate_calories_from_db(activity, minutes, weight_lb, df_db):
    """Estimate calories burned for an activity using DB or fallback MET formula."""
    if df_db.empty:
        # fallback MET estimate (approx)
        weight_kg = weight_lb / 2.2046226218
        mets = 6.0
        # kcal fallback: MET * 3.5 * weight_kg / 200 * minutes * scale
        kcal = (mets * 3.5 * weight_kg / 200.0) * 5.0 * minutes
        return float(kcal)
    # exact match
    row = df_db[df_db['Activity'].str.lower() == str(activity).lower()]
    if row.empty:
        row = df_db[df_db['Activity'].str.lower().str.contains(str(activity).lower())]
    if row.empty:
        return 0.0
    row = row.iloc[0]
    # choose weight column
    if weight_lb <= 142:
        col = '130 lb'
    elif weight_lb <= 172:
        col = '155 lb'
    elif weight_lb <= 198:
        col = '180 lb'
    else:
        col = '205 lb'
    cal_per_hour = float(row.get(col, 0.0) or 0.0)
    if cal_per_hour <= 0:
        # fallback to average of weight cols if available
        candidates = [row.get(c,0.0) for c in ['130 lb','155 lb','180 lb','205 lb'] if c in row.index]
        candidates = [float(x) for x in candidates if x and float(x)>0]
        cal_per_hour = float(np.mean(candidates)) if candidates else 0.0
    calories = (minutes/60.0) * cal_per_hour
    return float(calories)

# ------------------- WATER -------------------
def load_water_data():
    ensure_files()
    df = pd.read_csv(WATER_LOG_FILE)
    if not df.empty:
        df['date'] = pd.to_datetime(df['date']).dt.date
    return df

def save_water_data(df):
    df.to_csv(WATER_LOG_FILE, index=False)

def log_water(amount):
    df = load_water_data()
    new = pd.DataFrame([{'date':date.today(),'amount':amount}])
    df = pd.concat([df,new], ignore_index=True)
    save_water_data(df)

# ------------------- NUTRITION -------------------
def load_nutrition_data():
    try:
        df = pd.read_csv(NUTRIENTS_DB_FILE)
        return df
    except Exception:
        return pd.DataFrame()

def calculate_meal_nutrients(meal_input, nutrition_df):
    total_cal=total_protein=total_fat=total_carbs=0.0
    lines = [l.strip() for l in meal_input.splitlines() if l.strip()]
    for line in lines:
        parts = [p.strip() for p in line.split(',',1)]
        if len(parts)<2:
            continue
        food, measure = parts
        match = nutrition_df[nutrition_df['Food'].str.contains(food, case=False, na=False)] if not nutrition_df.empty else pd.DataFrame()
        if not match.empty:
            entry = match.iloc[0]
            total_cal += float(entry.get('Calories',0))
            total_protein += float(entry.get('Protein',0))
            total_fat += float(entry.get('Fat',0))
            total_carbs += float(entry.get('Carbs',0))
    return total_cal, total_protein, total_fat, total_carbs

# ------------------- MENTAL HEALTH -------------------
def load_mental_health_data():
    try:
        df = pd.read_csv(MENTAL_HEALTH_DB_FILE)
        return df.drop_duplicates(subset=['Activity'])
    except Exception:
        return pd.DataFrame()

# ------------------- RENDERING TABS -------------------
def render_exercise_tab(meta):
    st.header("Weight Loss & Activity Overview")
    initialize_weight_log(meta)
    df_tracking, df_db = load_exercise_data()

    st.subheader("Weight Tracking")
    col_input, col_goal, col_chart = st.columns([1,1,2])
    with col_input:
        new_weight = st.number_input("Log Current Weight (kg)", min_value=1.0, max_value=300.0, value=st.session_state.current_weight, step=0.1, key="weight_input")
        log_date = st.date_input("Date", date.today(), key="weight_date_input")
        if st.button("Log Weight"):
            new_row = pd.DataFrame({'Weight_kg':[new_weight]}, index=[log_date])
            st.session_state.weight_log_df = st.session_state.weight_log_df.drop(index=log_date, errors='ignore')
            st.session_state.weight_log_df = pd.concat([st.session_state.weight_log_df, new_row]).sort_index()
            st.session_state.current_weight = new_weight
            st.success(f"Weight of {new_weight} kg logged for {log_date}!")
            st.rerun()
    with col_goal:
        current_goal_kg = meta.get(WEIGHT_GOAL_KG_KEY,80.0)
        new_goal = st.number_input("Set Goal Weight (kg)", min_value=1.0, max_value=300.0, value=current_goal_kg, step=0.1, key="goal_input")
        if st.button("Save Goal Weight"):
            meta[WEIGHT_GOAL_KG_KEY]=new_goal
            save_meta(meta)
            st.success("New goal saved.")
            st.rerun()
    with col_chart:
        df_plot = st.session_state.weight_log_df.reset_index().rename(columns={'index':'Date'})
        df_plot['Goal'] = meta.get(WEIGHT_GOAL_KG_KEY)
        fig, ax = plt.subplots(figsize=(8,4))
        ax.plot(df_plot['Date'], df_plot['Weight_kg'], marker='o', label='Weight (kg)')
        ax.axhline(meta.get(WEIGHT_GOAL_KG_KEY), linestyle='--', color='r', label='Goal')
        ax.set_ylabel("Weight (kg)"); ax.set_xlabel("Date"); ax.legend(); ax.grid(True)
        st.pyplot(fig)

    st.markdown("---")
    st.subheader("Personal Calorie Burn (New)")
    gender = st.radio("Gender:", ["Male","Female"], horizontal=True)
    default_lb = round(st.session_state.current_weight * 2.2046226218,1)
    user_weight_lb = st.number_input("Your weight for exercise calculations (lb):", min_value=66.0, max_value=660.0, value=default_lb, step=0.1, key="user_weight_lb")
    if gender=="Male":
        avg_daily_burn = 2600 + (user_weight_lb - 154) * 9
    else:
        avg_daily_burn = 2000 + (user_weight_lb - 132) * 7
    st.metric("Estimated Average Daily Burn", f"{avg_daily_burn:.0f} kcal")
    st.markdown("Log exercises you completed today (select activity & duration).")

    if "daily_exercise" not in st.session_state:
        st.session_state.daily_exercise = []

    exercise_options = df_db['Activity'].tolist() if not df_db.empty else []
    col_a, col_b, col_c = st.columns([2,1,1])
    with col_a:
        exercise_selected = st.selectbox("Select Exercise:", exercise_options, key="exercise_select") if exercise_options else st.text_input("Exercise name:", key="exercise_text")
    with col_b:
        duration_min = st.number_input("Duration (minutes):", min_value=1, max_value=600, value=30, key="exercise_duration")
    with col_c:
        add_btn = st.button("Add Exercise to Today's Log", key="add_exercise_btn")

    if add_btn:
        name = exercise_selected if exercise_options else st.session_state.get("exercise_text","Custom Exercise")
        calories = calculate_calories_from_db(name, int(duration_min), user_weight_lb, df_db)
        st.session_state.daily_exercise.append({"exercise":name,"minutes":int(duration_min),"calories":float(calories)})
        st.success(f"Logged {name} — {int(duration_min)} min — {calories:.0f} kcal")
        st.rerun()

    st.markdown("---")
    st.subheader("Today's Burn Summary")
    if st.session_state.daily_exercise:
        df_today = pd.DataFrame(st.session_state.daily_exercise)
        total_burned = df_today['calories'].sum()
        c1,c2,c3 = st.columns(3)
        c1.metric("Total Calories Burned Today", f"{total_burned:.0f} kcal")
        c2.metric("Estimated Average Daily Burn", f"{avg_daily_burn:.0f} kcal")
        diff = total_burned - avg_daily_burn
        c3.metric("Difference (today - avg)", f"{diff:.0f} kcal", delta=f"{diff:.0f} kcal")
        st.dataframe(df_today, use_container_width=True)
        pct = min(max(total_burned / max(avg_daily_burn,1),0.0),2.0)
        st.progress(min(pct,1.0))
        if total_burned >= avg_daily_burn:
            st.success("You've met or exceeded your estimated average burn today!")
        else:
            st.info("Below average burn today. Keep moving!")
    else:
        st.info("No exercises logged yet today.")

def render_water_tab(meta):
    st.header("Daily Hydration Tracker 💧")
    df = load_water_data()
    current_goal = meta.get("water_goal_oz", DEFAULT_WATER_GOAL_OZ)
    with st.expander("Update Hydration Goal"):
        new_goal = st.number_input("Daily Hydration Goal (oz)", min_value=10, max_value=300, value=current_goal, key="water_goal_input")
        if st.button("Save Water Goal"):
            meta["water_goal_oz"] = new_goal
            save_meta(meta)
            st.success("Water goal updated!")
            st.rerun()
    st.subheader("Log Water Intake")
    c1,c2 = st.columns([2,1])
    with c1:
        amount = st.number_input("Amount (oz)", min_value=1, max_value=128, value=8, key="water_amount_input")
    with c2:
        if st.button("Add Entry"):
            log_water(amount)
            st.success(f"Logged {amount} oz")
            st.rerun()
    st.markdown("---")
    df_current = load_water_data()
    today_total = df_current[df_current['date']==date.today()]['amount'].sum() if not df_current.empty else 0
    weekly_avg = (df_current.groupby('date')['amount'].sum()[-7:].mean() if not df_current.empty else 0)
    k1,k2,k3 = st.columns(3)
    k1.metric("Goal", f"{current_goal} oz")
    k2.metric("Total Intake Today", f"{today_total} oz", delta=f"{current_goal - today_total} oz left" if today_total < current_goal else "Goal reached!")
    k3.metric("7-day average", f"{weekly_avg:.1f} oz")
    # Weekly bar chart
    if not df_current.empty:
        last7 = [date.today() - timedelta(days=i) for i in range(6,-1,-1)]
        totals = [df_current[df_current['date']==d]['amount'].sum() for d in last7]
        fig, ax = plt.subplots(figsize=(8,3))
        ax.bar([d.strftime('%a') for d in last7], totals)
        ax.axhline(current_goal, color='r', linestyle='--', label='Goal')
        ax.set_title("Last 7 days water intake (oz)")
        st.pyplot(fig)

def render_nutrition_tab():
    st.header("Nutrition & Calorie Tracker 🍎")
    nutrition_df = load_nutrition_data()
    today_str = date.today().isoformat()
    if 'nutrition_date' not in st.session_state or st.session_state.nutrition_date != today_str:
        st.session_state.nutrition_date = today_str
        st.session_state.current_day_intake = 0.0
        st.session_state.current_day_macros = {'P':0.0,'F':0.0,'C':0.0}
    st.write(f"Today is **{datetime.now().strftime('%A, %B %d, %Y')}**")
    meal_input = st.text_area("Enter Food and Measure (one per line):", placeholder="Example:\nCows' milk, 1 qt.\nAlmonds, 1/2 cup", key="meal_input_area")
    if st.button("Log Meal"):
        if meal_input and not nutrition_df.empty:
            cal,p,f,c = calculate_meal_nutrients(meal_input, nutrition_df)
            st.session_state.current_day_intake += cal
            st.session_state.current_day_macros['P'] += p
            st.session_state.current_day_macros['F'] += f
            st.session_state.current_day_macros['C'] += c
            st.success(f"Logged {cal:.0f} calories.")
            st.rerun()
        elif nutrition_df.empty:
            st.error("Nutrition DB missing.")
        else:
            st.warning("Enter at least one food item.")
    st.markdown("---")
    calories_remaining = CALORIE_GOAL - st.session_state.current_day_intake
    a1,a2,a3,a4,a5 = st.columns(5)
    a1.metric("Goal", f"{CALORIE_GOAL} Cal")
    a2.metric("Total Intake", f"{st.session_state.current_day_intake:.0f} Cal", delta=f"{calories_remaining:.0f} Cal left" if calories_remaining>0 else "Goal reached!")
    a3.metric("Protein (g)", f"{st.session_state.current_day_macros['P']:.1f}")
    a4.metric("Fat (g)", f"{st.session_state.current_day_macros['F']:.1f}")
    a5.metric("Carbs (g)", f"{st.session_state.current_day_macros['C']:.1f}")
    if not nutrition_df.empty:
        st.subheader("Nutrition DB preview")
        st.dataframe(nutrition_df.head(5), use_container_width=True)

def render_habits_tab(mh_df):
    st.header("Habits & Mental Health Tracker 🧘")
    st.subheader("1. Log Activity")
    activities = sorted(mh_df['Activity'].tolist()) if not mh_df.empty else []
    c1,c2,c3 = st.columns([2,1,1])
    with c1:
        selected_activity = st.selectbox("Activity", activities, key="log_select_activity") if activities else st.text_input("Activity name", key="activity_text")
    with c2:
        duration = st.number_input("Duration (minutes)", min_value=1, value=10, key="log_duration")
    notes = st.text_input("Notes (Optional)", key="log_notes")
    if st.button("Log Completion"):
        name = selected_activity if activities else st.session_state.get("activity_text","Custom")
        if 'log' not in st.session_state: st.session_state.log=[]
        st.session_state.log.append({'date':date.today().isoformat(),'time':datetime.now().strftime('%H:%M:%S'),'activity':name,'minutes':duration,'notes':notes})
        st.success(f"Logged {name} for {duration} minutes.")
        st.rerun()
    st.divider()
    st.subheader("2. Progress & Streak")
    logged_activities = sorted(list({log['activity'] for log in st.session_state.get('log',[])}))
    if logged_activities:
        selected_plot = st.selectbox("Choose activity to plot", logged_activities, key="plot_select_activity")
        streak, total_days = calculate_streak(selected_plot)
        c1,c2 = st.columns(2)
        c1.metric("Current Streak", f"{streak} days")
        c2.metric("Total Days Completed", f"{total_days} days")
        plot_weekly_habit(selected_plot)
        st.subheader("Full Log")
        df_show = pd.DataFrame(st.session_state.log)
        df_show['date']=df_show['date'].astype(str)
        st.dataframe(df_show,use_container_width=True)
    else:
        st.info("Log an activity to start tracking progress.")
    st.divider()
    st.subheader("3. Today's Recommendations")
    recommendations = get_recommendations(mh_df, limit=5)
    if not recommendations:
        st.info("No recommendations available.")
    else:
        for i, rec in enumerate(recommendations):
            activity = rec.get('Activity','Unknown')
            desc = rec.get('Description','')
            st.markdown(f"**{i+1}. {activity}** — *{desc}*")
            col1,col2 = st.columns(2)
            if col1.button("Mark Done", key=f"done_{i}"):
                log_activity(activity,10,"From recommendation")
                st.success(f"Completed {activity}")
                st.rerun()
            if col2.button("Skip Today", key=f"skip_{i}"):
                skip_activity(activity)
                st.info(f"Skipped {activity} for today.")
                st.rerun()

# ------------------- HABIT HELPERS -------------------
def log_activity(activity, minutes, notes):
    today = date.today().isoformat()
    if 'log' not in st.session_state: st.session_state.log=[]
    st.session_state.log.append({'date':today,'time':datetime.now().strftime('%H:%M:%S'),'activity':activity,'minutes':minutes,'notes':notes})
    if activity in st.session_state.get('skipped',[]): st.session_state.skipped.remove(activity)

def skip_activity(activity):
    if 'skipped' not in st.session_state: st.session_state.skipped=[]
    today = date.today()
    if "last_reset" not in st.session_state or st.session_state.last_reset != today:
        st.session_state.skipped=[]
        st.session_state.last_reset = today
    if activity not in st.session_state.skipped: st.session_state.skipped.append(activity)

def calculate_streak(activity):
    if 'log' not in st.session_state or not st.session_state.log: return 0,0
    df = pd.DataFrame(st.session_state.log)
    df['date'] = pd.to_datetime(df['date']).dt.date
    activity_log = df[df['activity']==activity].sort_values('date')
    completed_dates = sorted(activity_log['date'].unique())
    total_days = len(completed_dates)
    if not completed_dates: return 0,0
    streak = 0
    check = date.today()
    while check in completed_dates:
        streak += 1
        check -= timedelta(days=1)
    return streak, total_days

def plot_weekly_habit(activity):
    if 'log' not in st.session_state or not st.session_state.log:
        st.info("No data to plot yet.")
        return
    df = pd.DataFrame(st.session_state.log)
    df['date'] = pd.to_datetime(df['date']).dt.date
    last7 = [date.today() - timedelta(days=i) for i in range(6,-1,-1)]
    completed = [int(d in df[df['activity']==activity]['date'].unique()) for d in last7]
    fig, ax = plt.subplots(figsize=(8,3))
    ax.bar([d.strftime('%a') for d in last7], completed)
    ax.set_ylim(0,1)
    ax.set_title(f"Weekly completion for {activity}")
    st.pyplot(fig)

def get_recommendations(mh_df, limit=5):
    today = date.today()
    if "last_reset" not in st.session_state or st.session_state.last_reset != today:
        st.session_state.skipped = []
        st.session_state.last_reset = today
    if mh_df.empty: return []
    logged = {log['activity'] for log in st.session_state.get('log',[]) if log['date']==date.today().isoformat()}
    excluded = logged.union(set(st.session_state.get('skipped',[])))
    available = mh_df[~mh_df['Activity'].isin(excluded)]
    if available.empty: return []
    return available.sample(min(limit,len(available))).to_dict('records')

# ------------------- MAIN -------------------
def main_app():
    st.set_page_config(page_title="All-in-One Wellness Tracker", layout="wide")
    ensure_files()
    meta = load_meta()
    mh_df = load_mental_health_data()
    st.title("💪 All-in-One Wellness Dashboard")
    tab_exercise, tab_water, tab_nutrition, tab_habits = st.tabs(["🏋️ Exercise & Weight","💧 Water Hydration","🍎 Nutrition & Macros","🧘 Habits & Mental Health"])
    with tab_exercise: render_exercise_tab(meta)
    with tab_water: render_water_tab(meta)
    with tab_nutrition: render_nutrition_tab()
    with tab_habits: render_habits_tab(mh_df)
    st.sidebar.title("Goals Summary")
    st.sidebar.markdown(f"**Weight Goal:** {meta.get(WEIGHT_GOAL_KG_KEY,80.0)} kg")
    st.sidebar.markdown(f"**Water Goal:** {meta.get('water_goal_oz',DEFAULT_WATER_GOAL_OZ)} oz")
    st.sidebar.markdown(f"**Calorie Goal:** {CALORIE_GOAL} Cal")

if __name__ == "__main__":
    # session defaults
    if 'log' not in st.session_state: st.session_state.log=[]
    if 'skipped' not in st.session_state: st.session_state.skipped=[]
    if 'last_reset' not in st.session_state: st.session_state.last_reset = date.today()
    if 'meta_data' not in st.session_state: ensure_files(); load_meta()
    if 'weight_log_df' not in st.session_state: initialize_weight_log(load_meta())
    if 'current_weight' not in st.session_state: st.session_state.current_weight = st.session_state.weight_log_df['Weight_kg'].iloc[-1] if not st.session_state.weight_log_df.empty else load_meta().get(WEIGHT_GOAL_KG_KEY,80.0)
    if 'daily_exercise' not in st.session_state: st.session_state.daily_exercise = []
    main_app()

