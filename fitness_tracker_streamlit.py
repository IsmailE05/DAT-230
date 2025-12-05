import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import customtkinter as ctk
from tkinter import messagebox
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# --- 1. CONFIGURATION AND DATA LOADING ---

# Define file paths based on the uploaded names (Assumed to be in the same directory)
EXERCISE_TRACKING_FILE = "gym_members_exercise_tracking_synthetic_data.csv"
EXERCISE_DB_FILE = "exercise_dataset.csv"

# Conversion factor for weight from kg to lb
KG_TO_LB = 2.20462

# Sample Progress Data for Graphing
# We'll use this sample data for the initial graph, but the user's input will override the current weight
PROGRESS_DATA = {
    'Day': [1, 7, 14, 21, 28, 35],
    'Weight_kg': [85.0, 84.5, 84.1, 83.5, 83.0, 82.5],
    'Weight_Goal_kg': 80.0
}

def load_and_prepare_data():
    """Loads and cleans the datasets, and calculates the average metrics."""
    try:
        df_tracking = pd.read_csv(EXERCISE_TRACKING_FILE)
        df_db = pd.read_csv(EXERCISE_DB_FILE)
    except FileNotFoundError as e:
        messagebox.showerror("Data Error", f"Could not find data file: {e.filename}. Please check your files.")
        return None, None, None, None

    # --- Tracking Data Cleaning ---
    df_tracking = df_tracking.dropna(subset=['Calories_Burned'])
    df_tracking = df_tracking[df_tracking['Calories_Burned'] > 0]
    average_calories_burned = df_tracking['Calories_Burned'].mean()

    # --- Exercise DB Cleaning (Unchanged) ---
    if 'Unnamed: 0' in df_db.columns:
        df_db = df_db.drop('Unnamed: 0', axis=1)

    weight_cols_names = ['130 lb', '155 lb', '180 lb', '205 lb']
    df_db.columns = ['Activity'] + weight_cols_names + ['Calories_per_kg']
    
    for col in weight_cols_names:
        df_db[col] = pd.to_numeric(df_db[col], errors='coerce')

    df_db['Activity'] = df_db['Activity'].str.strip('\"')

    return df_tracking, df_db, average_calories_burned, df_db['Activity'].unique().tolist()

# --- 2. CUSTOMTKINTER GUI APPLICATION CLASS ---

class FitnessApp(ctk.CTk):
    def __init__(self, master_data):
        super().__init__()
        
        # --- App Setup ---
        self.title("Modern Fitness Tracker")
        self.geometry("900x680")
        ctk.set_appearance_mode("System")  # Use the system default appearance (Light or Dark)
        
        # --- Data Loading ---
        self.df_tracking, self.df_db, self.avg_calories_burned, self.activities_list = master_data
        
        if self.df_db is None:
            self.destroy()
            return
            
        # --- State Variables ---
        self.current_weight_kg = PROGRESS_DATA['Weight_kg'][-1]
        self.goal_weight_kg = PROGRESS_DATA['Weight_Goal_kg']
        self.user_calorie_goal = 2000 
        self.logged_calories = 0
        self.user_exercises = []

        # Initialize UI Components
        self.grid_columnconfigure(0, weight=1) # Makes the column expandable
        self.grid_rowconfigure(0, weight=1)
        self.create_widgets()
        self.update_results_display()
        self.draw_progress_graph() # Initial draw

    def create_widgets(self):
        """Sets up the main structure of the GUI using ctk components."""
        
        # Configure Tabs (CTkTabview is the CustomTkinter equivalent of ttk.Notebook)
        self.tabview = ctk.CTkTabview(self, width=850)
        self.tabview.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")

        # Add Tabs
        self.input_frame = self.tabview.add("Log Activity & Set Goals")
        self.results_frame = self.tabview.add("Summary & Progress")
        
        # Configure tab frames (make them expandable)
        self.tabview.tab("Log Activity & Set Goals").grid_columnconfigure(0, weight=1)
        self.tabview.tab("Summary & Progress").grid_columnconfigure(0, weight=1)
        self.tabview.tab("Summary & Progress").grid_rowconfigure(1, weight=1)


        # 1. Input/Goal Frame Setup
        self.setup_goals_frame(self.input_frame)
        self.setup_input_frame(self.input_frame)

        # 2. Results Frame Setup
        self.setup_results_frame(self.results_frame)

    # --- SETUP FRAME FUNCTIONS ---

    def setup_goals_frame(self, parent_frame):
        """Widgets for setting Weight and Calorie Goals."""
        goal_frame = ctk.CTkFrame(parent_frame)
        goal_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")
        
        goal_frame.grid_columnconfigure((0, 2), weight=1) # Make entry columns take up space

        # Current Weight
        ctk.CTkLabel(goal_frame, text="Current Weight (kg):").grid(row=0, column=0, padx=10, pady=10, sticky="w")
        self.current_weight_var = ctk.DoubleVar(value=self.current_weight_kg)
        ctk.CTkEntry(goal_frame, textvariable=self.current_weight_var, width=120).grid(row=0, column=1, padx=10, pady=10, sticky="w")

        # Goal Weight
        ctk.CTkLabel(goal_frame, text="Goal Weight (kg):").grid(row=0, column=2, padx=10, pady=10, sticky="w")
        self.goal_weight_var = ctk.DoubleVar(value=self.goal_weight_kg)
        ctk.CTkEntry(goal_frame, textvariable=self.goal_weight_var, width=120).grid(row=0, column=3, padx=10, pady=10, sticky="w")

        # Daily Calorie Target
        ctk.CTkLabel(goal_frame, text="Calorie Target:").grid(row=1, column=0, padx=10, pady=10, sticky="w")
        self.calorie_goal_var = ctk.DoubleVar(value=self.user_calorie_goal)
        ctk.CTkEntry(goal_frame, textvariable=self.calorie_goal_var, width=120).grid(row=1, column=1, padx=10, pady=10, sticky="w")

        # Set Goals Button
        ctk.CTkButton(goal_frame, text="Set All Goals", command=self.set_goals).grid(row=0, column=4, rowspan=2, padx=20, pady=10)


    def setup_input_frame(self, parent_frame):
        """Widgets for Exercise Logging."""
        log_frame = ctk.CTkFrame(parent_frame)
        log_frame.grid(row=1, column=0, padx=20, pady=10, sticky="ew")
        
        log_frame.grid_columnconfigure(1, weight=1) # Make activity combo box expandable

        ctk.CTkLabel(log_frame, text="Activity:").grid(row=0, column=0, padx=10, pady=10, sticky="w")
        self.activity_var = ctk.StringVar()
        # Use CTkComboBox for a better look and functionality
        self.activity_combo = ctk.CTkComboBox(log_frame, variable=self.activity_var, values=self.activities_list, width=300)
        self.activity_combo.grid(row=0, column=1, padx=10, pady=10, sticky="ew")
        self.activity_combo.set("Select or Type Activity...")

        ctk.CTkLabel(log_frame, text="Duration (min):").grid(row=1, column=0, padx=10, pady=10, sticky="w")
        self.duration_var = ctk.DoubleVar(value=30.0)
        ctk.CTkEntry(log_frame, textvariable=self.duration_var, width=100).grid(row=1, column=1, padx=10, pady=10, sticky="w")
        
        ctk.CTkButton(log_frame, text="Log Exercise", command=self.log_exercise_gui, fg_color="#4CAF50", hover_color="#45A049").grid(row=2, column=0, columnspan=2, pady=15)


    def setup_results_frame(self, parent_frame):
        """Widgets for displaying Summary and Graphs."""
        
        # Summary Section
        summary_frame = ctk.CTkFrame(parent_frame)
        summary_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")
        
        self.summary_text = ctk.StringVar(value="Set your goals and log an activity to see results.")
        ctk.CTkLabel(summary_frame, textvariable=self.summary_text, justify="left").pack(padx=15, pady=15, fill="x")

        # Progress Graph Section
        graph_frame = ctk.CTkFrame(parent_frame)
        graph_frame.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")

        # Matplotlib canvas
        self.fig, self.ax = plt.subplots(figsize=(8, 4))
        self.canvas = FigureCanvasTkAgg(self.fig, master=graph_frame)
        self.canvas_widget = self.canvas.get_tk_widget()
        self.canvas_widget.pack(fill="both", expand=True, padx=10, pady=10)


    # --- ACTION HANDLER FUNCTIONS ---
    
    def set_goals(self):
        """Updates the user's weight and calorie goals."""
        try:
            new_current_weight = self.current_weight_var.get()
            new_goal_weight = self.goal_weight_var.get()
            new_calorie_goal = self.calorie_goal_var.get()
            
            if new_current_weight <= 20 or new_calorie_goal < 500:
                 raise ValueError("Weights must be > 20kg and Calorie Goal > 500.")

            # Update state
            self.current_weight_kg = new_current_weight
            self.goal_weight_kg = new_goal_weight
            self.user_calorie_goal = new_calorie_goal
            
            messagebox.showinfo("Success", f"Goals updated!\nCurrent Weight: {self.current_weight_kg:.1f} kg\nGoal Weight: {self.goal_weight_kg:.1f} kg")
            self.update_results_display()
            self.draw_progress_graph()
            
        except (ctk.TclError, ValueError):
            messagebox.showerror("Input Error", "Please enter valid numeric values for all goals.")

    def log_exercise_gui(self):
        """Handles the logging of an exercise session via the GUI."""
        activity_name = self.activity_var.get()
        try:
            duration_minutes = self.duration_var.get()
        except ctk.TclError:
            messagebox.showerror("Input Error", "Please enter a valid number for duration.")
            return

        if not activity_name or activity_name == "Select or Type Activity...":
            messagebox.showerror("Input Error", "Please select or enter an activity.")
            return
        if duration_minutes <= 0:
            messagebox.showerror("Input Error", "Duration must be positive.")
            return

        # 1. Find Activity and Calorie Rate
        match = self.df_db[self.df_db['Activity'].str.lower() == activity_name.lower()]
        calories_per_hour = None
        
        # Determine weight column based on current weight
        user_weight_lb = self.current_weight_kg * KG_TO_LB
        weight_categories = [130, 155, 180, 205]
        closest_category = min(weight_categories, key=lambda x: abs(x - user_weight_lb))
        weight_col = f'{closest_category} lb'
        
        if not match.empty:
            calories_per_hour = match.iloc[0][weight_col]

        # Fallback if activity not found or data is NaN
        if pd.isna(calories_per_hour) or match.empty:
            fallback_cph = self.df_db['155 lb'].mean(skipna=True)
            calories_per_hour = fallback_cph if not pd.isna(fallback_cph) else 300
            if match.empty:
                 messagebox.showwarning("Activity Not Found", f"'{activity_name}' not in DB. Using fallback estimation.")
            else:
                 messagebox.showwarning("Missing Data", f"Calorie data for '{activity_name}' is missing for the {weight_col} category. Using fallback estimation.")

        # 2. Calculate and Log
        calories_burned = (calories_per_hour / 60) * duration_minutes
        
        self.logged_calories += calories_burned
        self.user_exercises.append({
            'activity': activity_name,
            'duration_minutes': duration_minutes,
            'calories_burned': calories_burned
        })
        
        messagebox.showinfo("Log Success", 
                            f"Logged {activity_name} for {duration_minutes:.0f} min.\nBurned **{calories_burned:.0f} calories**.")
        
        # 3. Reset and Update
        self.activity_var.set("Select or Type Activity...")
        self.duration_var.set(30.0)
        self.update_results_display()

    # --- DISPLAY UPDATE FUNCTIONS ---

    def update_results_display(self):
        """Updates the text summary on the results tab."""
        
        net_calories = self.user_calorie_goal - self.logged_calories
        
        if net_calories > 0:
            net_result_msg = f"Net Result: You have a net **surplus** of {net_calories:.0f} calories today."
        elif net_calories < 0:
            net_result_msg = f"Net Result: You have a net **deficit** of {abs(net_calories):.0f} calories today. Good work!"
        else:
            net_result_msg = "Net Result: You are perfectly balanced today!"
            
        # Comparison vs Average
        if self.logged_calories > self.avg_calories_burned:
            avg_result_msg = f"You burned {self.logged_calories - self.avg_calories_burned:.0f} cal more than the dataset average."
        else:
            avg_result_msg = f"You are {self.avg_calories_burned - self.logged_calories:.0f} cal below the dataset average."
        
        summary = (
            f"**Current Weight:** {self.current_weight_kg:.1f} kg\n"
            f"**Goal Weight:** {self.goal_weight_kg:.1f} kg\n"
            f"**Calorie Target/Intake:** {self.user_calorie_goal:.0f} cal\n"
            f"**Calories Burned Today:** {self.logged_calories:.0f} cal\n"
            "--------------------------------------------------\n"
            f"{net_result_msg}\n"
            f"Comparison vs. Gym Members: {avg_result_msg}"
        )
        
        self.summary_text.set(summary)

    def draw_progress_graph(self):
        """Draws the weight progress graph using Matplotlib, including the new goal."""
        
        self.ax.clear()
        
        days = PROGRESS_DATA['Day']
        weights = PROGRESS_DATA['Weight_kg']
        goal = self.goal_weight_kg # Use the new user-defined goal
        
        # Plot the actual weight progress
        self.ax.plot(days, weights, marker='o', linestyle='-', color='b', label='Actual Weight (kg)')
        
        # Plot the weight goal
        self.ax.axhline(y=goal, color='r', linestyle='--', label=f'Goal Weight ({goal:.1f} kg)')
        
        # Plot the current weight (if it's different from the last logged weight)
        if self.current_weight_kg != weights[-1]:
             self.ax.scatter(days[-1] + 1, self.current_weight_kg, color='g', marker='X', s=150, label='Updated Current Weight')

        # Configure the plot
        self.ax.set_title('Weight Loss Progress Over Time')
        self.ax.set_xlabel('Day')
        self.ax.set_ylabel('Weight (kg)')
        self.ax.legend()
        self.ax.grid(True)
        self.ax.invert_yaxis() # Invert Y-axis for weight loss
        
        # Update the canvas
        self.canvas.draw()


# --- 3. MAIN EXECUTION ---

if __name__ == "__main__":
    # Load data once
    data_tuple = load_and_prepare_data()
    
    # Initialize the CustomTkinter application
    if data_tuple[0] is not None:
        app = FitnessApp(data_tuple)
        app.mainloop()
