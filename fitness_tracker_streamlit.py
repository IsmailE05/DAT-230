import pandas as pd
import numpy as np

# --- 1. CONFIGURATION AND DATA LOADING ---

# Define file paths based on the uploaded names
EXERCISE_TRACKING_FILE = "gym_members_exercise_tracking_synthetic_data.csv"
EXERCISE_DB_FILE = "exercise_dataset.csv"

# Conversion factor for weight from kg to lb (used for lookup in the exercise DB)
KG_TO_LB = 2.20462

def load_and_prepare_data():
    """Loads and cleans the datasets, and calculates the average metrics."""
    try:
        # Load Gym Members Tracking Data
        df_tracking = pd.read_csv(EXERCISE_TRACKING_FILE)
        # Load Exercise Database
        df_db = pd.read_csv(EXERCISE_DB_FILE)
    except FileNotFoundError as e:
        print(f"Error: Could not find data file: {e.filename}")
        print("Please ensure both CSV files are in the same directory as this script.")
        return None, None, None

    # --- Data Cleaning (Tracking Data) ---
    df_tracking = df_tracking.dropna(subset=['Calories_Burned'])
    df_tracking = df_tracking[df_tracking['Calories_Burned'] > 0]

    # Calculate average daily metrics from the synthetic data
    # Assuming one session per row for daily average calculation
    average_calories_burned = df_tracking['Calories_Burned'].mean()
    average_workout_duration = df_tracking['Session_Duration (hours)'].mean() * 60 # Convert to minutes

    # --- Data Cleaning (Exercise DB) ---
    # Rename columns for easier access
    df_db.columns = ['Activity', '130 lb', '155 lb', '180 lb', '205 lb', 'Calories_per_kg']
    # Clean up Activity column (remove surrounding quotes if present)
    df_db['Activity'] = df_db['Activity'].str.strip('\"')

    print("Data loaded and processed successfully.")
    return df_tracking, df_db, average_calories_burned

# --- 2. USER INPUT FUNCTIONS ---

def get_user_metrics():
    """Gets the user's current weight and daily calorie intake/goal."""
    print("\n--- User Metrics Input ---")
    user_weight_kg = None
    user_calorie_goal = None

    while user_weight_kg is None:
        try:
            weight_str = input("Enter your current weight in kg (e.g., 75.5): ")
            user_weight_kg = float(weight_str)
            if user_weight_kg <= 20:
                print("Weight seems too low. Please enter a realistic weight in kg.")
                user_weight_kg = None
        except ValueError:
            print("Invalid input. Please enter a number for weight.")

    while user_calorie_goal is None:
        try:
            calorie_str = input("Enter your daily target/intake calories (e.g., 2000): ")
            user_calorie_goal = float(calorie_str)
            if user_calorie_goal < 500:
                 print("Calorie goal seems too low. Please enter a realistic number.")
                 user_calorie_goal = None
        except ValueError:
            print("Invalid input. Please enter a whole number for calories.")

    return user_weight_kg, user_calorie_goal

def log_exercise(df_db, user_weight_kg):
    """
    Allows the user to log a completed exercise session, implementing a selection
    mechanism to simulate autofill/autocomplete in the console.
    """
    print("\n--- Log Exercise Session (Type to Filter, Select by Index) ---")
    user_exercises = []
    
    # Determine the closest weight category for calorie lookup
    user_weight_lb = user_weight_kg * KG_TO_LB
    weight_categories = [130, 155, 180, 205]
    
    # Find the nearest standard weight category
    closest_category = min(weight_categories, key=lambda x: abs(x - user_weight_lb))
    
    # Map to the column name
    weight_col = f'{closest_category} lb'

    print(f"Your weight ({user_weight_kg:.1f} kg / {user_weight_lb:.1f} lb) maps to the '{weight_col}' category for calorie estimation.")

    total_calories_burned = 0
    
    while True:
        activity_input = input("\nEnter the name or part of the exercise (or type 'done' to finish): ").strip()
        
        if activity_input.lower() == 'done':
            break
            
        if not activity_input:
            print("Please enter something to search or type 'done'.")
            continue

        # Filter: Find activities containing the user's input, case-insensitively
        matches = df_db[df_db['Activity'].str.contains(activity_input, case=False, na=False)]
        
        if matches.empty:
            print(f"Could not find any activities matching '{activity_input}'. Try a broader search term.")
            continue

        # Sort matches by the starting letter/relevance (simple sorting by name)
        matches = matches.sort_values(by='Activity').reset_index(drop=True)

        # Show top 10 matches
        print(f"\nFound {len(matches)} activities. Showing top {min(10, len(matches))}:")
        
        # Create a dictionary to map displayed number to DataFrame row index
        selection_map = {}
        for i, row in matches.head(10).iterrows():
            selection_map[i + 1] = row.name # Store the original row index in the full DB
            print(f"  [{i + 1}] {row['Activity']}")
        
        # Get selection from user
        selection_valid = False
        selected_activity = None
        
        while not selection_valid:
            try:
                selection_num_str = input(f"Enter the index number [1-{min(10, len(matches))}] of the correct activity or (r) to re-search: ").strip().lower()
                
                if selection_num_str == 'r':
                    break # Go back to the main loop to re-search
                    
                selection_num = int(selection_num_str)
                
                if selection_num in selection_map:
                    # Retrieve the original row from the main df_db using the stored index
                    selected_activity = df_db.loc[selection_map[selection_num]]
                    selection_valid = True
                else:
                    print(f"Invalid number. Please enter a number between 1 and {min(10, len(matches))} or 'r'.")
            except ValueError:
                print("Invalid input. Please enter a number or 'r'.")
        
        if not selected_activity:
            continue # If user chose 'r' or selection failed

        print(f"Selected: {selected_activity['Activity']}")
        
        # --- Get Duration ---
        duration_minutes = None
        while duration_minutes is None:
            try:
                duration_str = input("Enter duration of this exercise in minutes (e.g., 30): ")
                duration_minutes = float(duration_str)
                if duration_minutes <= 0:
                    print("Duration must be positive.")
                    duration_minutes = None
            except ValueError:
                print("Invalid input. Please enter a number for duration.")

        # Calorie calculation: The DB data is for 1 hour (60 minutes)
        calories_per_hour = selected_activity[weight_col]
        
        if pd.isna(calories_per_hour):
            print(f"Warning: Calorie data for '{selected_activity['Activity']}' is missing for {weight_col}. Skipping log.")
            continue
            
        calories_burned = (calories_per_hour / 60) * duration_minutes
        
        # Store the logged exercise
        user_exercises.append({
            'activity': selected_activity['Activity'],
            'duration_minutes': duration_minutes,
            'calories_burned': calories_burned
        })
        total_calories_burned += calories_burned
        print(f"Logged {selected_activity['Activity']} for {duration_minutes:.0f} min. Burned {calories_burned:.0f} calories.")

    print(f"\nTotal calories burned in this session: {total_calories_burned:.0f}")
    return user_exercises, total_calories_burned

# --- 3. RECOMMENDATION AND ANALYSIS FUNCTIONS ---

def recommend_workout(df_tracking, df_db, user_weight_kg, goal="general"):
    """
    Provides a workout recommendation based on the user's weight and a goal.
    For simplicity, we use the Workout_Type frequency from the tracking data.
    """
    print("\n--- Recommended Workout ---")

    # 1. Goal-based recommendation
    if goal.lower() == 'strength':
        recommended_type = 'Strength'
        description = "Focus on resistance training to build muscle mass. Example: Bodyweight exercises, weight lifting."
    elif goal.lower() == 'cardio' or goal.lower() == 'endurance':
        recommended_type = 'Cardio'
        description = "Focus on elevating your heart rate. Example: Running, cycling, swimming."
    elif goal.lower() == 'flexibility' or goal.lower() == 'recovery':
        recommended_type = 'Yoga'
        description = "Focus on movement and stretching for recovery and flexibility. Example: Yoga, Pilates."
    else: # General goal (use frequency from dataset)
        recommended_type = df_tracking['Workout_Type'].mode()[0]
        description = f"Based on common trends in our dataset, '{recommended_type}' is a popular and effective type for overall fitness."

    print(f"Goal: {goal.capitalize()}")
    print(f"Recommended Type: {recommended_type}")
    print(f"Tip: {description}")

    # 2. Activity Suggestion (Example Activities from Exercise DB)
    print("\nSuggested High-Calorie Activities (for 30 minutes):")
    
    # Filter the database for the recommended type (simplistic mapping, could be improved)
    if recommended_type == 'Strength':
        search_terms = ['weight lifting', 'resistance', 'calisthenics']
    elif recommended_type == 'Cardio':
        search_terms = ['running', 'cycling', 'swimming', 'aerobics', 'elliptical']
    elif recommended_type == 'Yoga':
        search_terms = ['yoga', 'pilates', 'stretching']
    else: # Default/HIIT
        search_terms = ['HIIT', 'jump rope', 'running']

    # Select the relevant weight column
    user_weight_lb = user_weight_kg * KG_TO_LB
    weight_categories = [130, 155, 180, 205]
    closest_category = min(weight_categories, key=lambda x: abs(x - user_weight_lb))
    weight_col = f'{closest_category} lb'
    
    # Filter DB for relevant activities
    suggested_activities = pd.DataFrame()
    for term in search_terms:
        matches = df_db[df_db['Activity'].str.contains(term, case=False, na=False)].head(2)
        suggested_activities = pd.concat([suggested_activities, matches])
    
    # Calculate 30-min burn for display
    if not suggested_activities.empty:
        # Drop duplicates and select top 3
        suggested_activities = suggested_activities.drop_duplicates(subset=['Activity']).head(3)
        suggested_activities['30_min_calories'] = suggested_activities[weight_col] / 2
        
        for _, row in suggested_activities.iterrows():
            print(f"- {row['Activity']:<30} (Est. {row['30_min_calories']:.0f} calories / 30 min)")
    else:
        print("No specific activities suggested for this type.")


def check_calories_vs_average(total_calories_burned, average_calories_burned):
    """Compares the user's burned calories to the dataset average."""
    print("\n--- Calorie Comparison ---")
    
    # Use the median or mean from the tracking dataset
    avg = average_calories_burned
    
    print(f"Your Calories Burned: {total_calories_burned:.0f} cal")
    print(f"Average Calories Burned (from Dataset): {avg:.0f} cal")

    if total_calories_burned > avg:
        difference = total_calories_burned - avg
        print(f"Result: Excellent! You burned {difference:.0f} calories more than the dataset average.")
    elif total_calories_burned < avg:
        difference = avg - total_calories_burned
        print(f"Result: You are {difference:.0f} calories below the dataset average. Consider increasing duration or intensity.")
    else:
        print("Result: You matched the dataset average exactly!")

# --- 4. MAIN PROGRAM LOGIC ---

def main():
    """Main function to run the Fitness Tracker application."""
    print("=======================================")
    print("       Python Fitness Tracker v1.0     ")
    print("=======================================")

    # Load data once at the start
    df_tracking, df_db, average_calories_burned = load_and_prepare_data()

    if df_tracking is None or df_db is None:
        return # Exit if data loading failed

    # --- Step 1: Get User Metrics ---
    user_weight_kg, user_calorie_goal = get_user_metrics()

    # --- Step 2: Log Exercises ---
    user_exercises, total_calories_burned = log_exercise(df_db, user_weight_kg)

    # --- Step 3: Calorie Goal Check ---
    print("\n--- Daily Calorie Goal Check ---")
    net_calories = user_calorie_goal - total_calories_burned
    print(f"Your Calorie Target/Intake: {user_calorie_goal:.0f} cal")
    print(f"Calories Burned Today:     {total_calories_burned:.0f} cal")
    
    if net_calories > 0:
        print(f"Net Result: You have a net surplus of {net_calories:.0f} calories today.")
    elif net_calories < 0:
        print(f"Net Result: You have a net deficit of {abs(net_calories):.0f} calories today. Good work!")
    else:
        print("Net Result: You are perfectly balanced today!")

    # --- Step 4: Recommended Workouts ---
    # Ask the user for their goal to give a tailored recommendation
    goal_input = input("\nWhat is your current fitness goal (e.g., 'strength', 'cardio', 'flexibility', or 'general')? ").strip()
    recommend_workout(df_tracking, df_db, user_weight_kg, goal=goal_input)

    # --- Step 5: Compare vs Average ---
    check_calories_vs_average(total_calories_burned, average_calories_burned)
    
    print("\n=======================================")
    print("            Session Complete           ")
    print("=======================================")

if __name__ == "__main__":
    main()