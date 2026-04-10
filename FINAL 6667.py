# ============================================================
# SMART APPLIANCE SCHEDULING SYSTEM (PRO GRAPH VERSION)
# ============================================================

import streamlit as st
import numpy as np
import matplotlib.pyplot as plt
import os
import random
import pandas as pd
import joblib
import datetime
import serial  # Added for Arduino
import time  # Added for Arduino


# ------------------------
# NEW: ARDUINO CONNECTION
# ------------------------
@st.cache_resource
def get_arduino():
    try:
        # Change 'COM7' to your actual Arduino port
        ser = serial.Serial('COM7', 9600, timeout=1)
        time.sleep(2)
        return ser
    except:
        return None


arduino = get_arduino()

# ------------------------
# 1. SETUP & CATEGORIES
# ------------------------
appliance_cats = {
    'heavy': ['ac', 'washing_machine'],
    'light': ['fridge', 'lights', 'fans', 'tv']
}

wattage = {
    'fridge': 200,
    'ac': 1500,
    'lights': 60,
    'fans': 75,
    'washing_machine': 500,
    'tv': 100
}

appliance_columns = list(wattage.keys())
hourly_price = np.array([5.0] * 24)
hourly_price[17:22] = 10.0


# ------------------------
# 2. CORE SCHEDULER LOGIC
# ------------------------

def create_random_schedule(hours_dict):
    schedule = {}
    for app, hrs in hours_dict.items():
        day = np.zeros(24)
        if hrs > 0:
            slots = random.sample(range(24), k=min(hrs, 24))
            day[slots] = 1
        schedule[app] = day
    return schedule


def create_smart_schedule(hours_dict, start_prefs, custom_price=None, max_load=2500):
    price_to_use = custom_price if custom_price is not None else hourly_price
    schedule = {app: np.zeros(24) for app in hours_dict}
    total_load = np.zeros(24)

    sorted_apps = appliance_cats['heavy'] + appliance_cats['light']

    for app in sorted_apps:
        total_hrs = hours_dict.get(app, 0)
        if total_hrs <= 0: continue

        pref_start = start_prefs.get(app)

        if pref_start is not None:
            for i in range(total_hrs):
                slot = (int(pref_start) + i) % 24
                schedule[app][slot] = 1
                total_load[slot] += wattage.get(app, 500)
        else:
            for _ in range(total_hrs):
                effective_cost = price_to_use + (total_load / max_load) * 20
                available = np.where(schedule[app] == 0)[0]
                if len(available) > 0:
                    best_slot = available[np.argmin(effective_cost[available])]
                    schedule[app][best_slot] = 1
                    total_load[best_slot] += wattage.get(app, 500)
    return schedule


# ------------------------
# 3. NEW UPDATED PLOT FUNCTION
# ------------------------

def plot_schedule(schedule, title="Schedule"):
    hours = np.arange(24)
    fig, ax = plt.subplots(figsize=(12, 7))
    total_load = np.zeros(24)

    # 1. Plot individual appliance lines with markers
    for app in schedule:
        load = schedule[app] * wattage.get(app, 500)
        total_load += load
        ax.plot(hours, load, '-o', label=app, markersize=6)

    # 2. Plot the Total Load as a thick dashed black line
    ax.plot(hours, total_load, 'k--', linewidth=3, label="Total Load")

    # 3. Add the Peak Price Window (Hours 17 to 22)
    ax.axvspan(17, 22, color='red', alpha=0.1, label="Peak Price Window")

    # 4. Styling
    ax.set_title(title, fontsize=14)
    ax.set_xlabel("Hour of Day", fontsize=11)
    ax.set_ylabel("Load (Watts)", fontsize=11)
    ax.set_xticks(np.arange(0, 25, 5))  # Major ticks every 5 hours
    ax.set_xticks(np.arange(0, 24, 1), minor=True)  # Minor ticks every hour
    ax.grid(True, which='both', linestyle='-', alpha=0.2)
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, 1), ncol=3)

    plt.tight_layout()
    return fig


# ------------------------
# 4. REMAINING ANALYTICS
# ------------------------

def calculate_cost(schedule):
    total = 0
    for app, day in schedule.items():
        total += sum(day[h] * wattage[app] / 1000 * hourly_price[h] for h in range(24))
    return total


def calculate_total_energy(schedule):
    total = 0
    for app, day in schedule.items():
        total += (np.sum(day) * wattage[app]) / 1000
    return total


def get_load_windows(schedule):
    total_load = np.zeros(24)
    for app in schedule:
        total_load += schedule[app] * wattage[app]
    heavy_h = [h for h, load in enumerate(total_load) if load >= 1000]
    light_h = [h for h, load in enumerate(total_load) if 0 < load < 1000]
    return heavy_h, light_h


def format_hours(hours_list):
    if not hours_list: return "None"
    return ", ".join([f"{h:02d}:00" for h in sorted(hours_list)])


# ------------------------
# 5. STREAMLIT UI
# ------------------------
st.set_page_config(page_title="AI Energy Scheduler", layout="wide")
st.title("⚡ AI-Powered Smart Appliance Scheduler")

st.sidebar.header("📋 Appliance Controls")
user_hours = {}
start_preferences = {}

for app in appliance_columns:
    label = "🔴 HEAVY" if app in appliance_cats['heavy'] else "🟢 LIGHT"
    with st.sidebar.expander(f"{app.upper()} ({label})"):
        user_hours[app] = st.slider("Hours Needed", 0, 24, 0, key=f"h_{app}")
        use_pref = st.checkbox("Force Start Time?", value=False, key=f"p_{app}")
        if use_pref:
            start_preferences[app] = st.slider("Start Hour", 0, 23, 12, key=f"s_{app}")
        else:
            start_preferences[app] = None

mode = st.selectbox("Select Mode", ["Normal Optimization", "AI Predictive Mode"])

# AI logic
ai_price = hourly_price.copy()
total_predicted_kwh = 0.0

if mode == "AI Predictive Mode":
    st.subheader("🤖 AI Grid Forecast")
    target_date = st.date_input("Prediction Date", datetime.date.today())
    preds = []
    try:
        model_path = os.path.join(os.path.dirname(__file__), "energy_model.pkl")
        if os.path.exists(model_path):
            model = joblib.load(model_path)
            for h in range(24):
                X = pd.DataFrame([[h, target_date.weekday(), target_date.month]],
                                 columns=['hour', 'day_of_week', 'month'])
                preds.append(model.predict(X)[0])
        else:
            for h in range(24):
                base = 1.2 + np.sin((h - 6) * np.pi / 12)
                preds.append(max(0.4, base + random.uniform(-0.1, 0.1)))
        preds = np.array(preds)
        total_predicted_kwh = np.sum(preds)
        st.metric(label=f"📅 Total Predicted Grid Usage", value=f"{round(total_predicted_kwh, 2)} kWh")
        st.line_chart(preds)
        norm_load = (preds - np.min(preds)) / (np.max(preds) - np.min(preds) + 1e-6)
        ai_price = hourly_price + (norm_load * 15)
    except Exception as e:
        st.error(f"AI Error: {e}")

# Results
schedule_opt = create_smart_schedule(user_hours, start_preferences, custom_price=ai_price)
schedule_base = create_random_schedule(user_hours)

st.divider()
heavy_h, light_h = get_load_windows(schedule_opt)
col_a, col_b = st.columns(2)
with col_a: st.error(f"🔴 **Heavy Load Time (>1kW):** \n{format_hours(heavy_h)}")
with col_b: st.success(f"🟢 **Light Load Time (<1kW):** \n{format_hours(light_h)}")

st.divider()
c1, c2, c3, c4 = st.columns(4)
cost_base = calculate_cost(schedule_base)
cost_opt = calculate_cost(schedule_opt)
energy_opt = calculate_total_energy(schedule_opt)
savings = cost_base - cost_opt

c1.metric("Unoptimized Cost", f"₹{round(cost_base, 2)}")
c2.metric("AI Optimized Cost", f"₹{round(cost_opt, 2)}")
c3.metric("Savings", f"₹{round(savings, 2)}",
          delta=f"{round((savings / cost_base * 100), 1)}%" if cost_base > 0 else "0%")
c4.metric("Your Daily Load", f"{round(energy_opt, 2)} kWh")

# --- DISPLAY THE GRAPHS
st.subheader("📊 Visual Schedules")
st.pyplot(plot_schedule(schedule_base, "UNOPTIMIZED BASELINE"))
st.pyplot(plot_schedule(schedule_opt, "AI-DRIVEN OPTIMIZED SCHEDULE"))

# ------------------------------------------------------------
# NEW FEATURE: ARDUINO HARDWARE SYNC
# ------------------------------------------------------------
st.divider()
st.subheader("🔌 Hardware Control (Arduino Sync)")

c_sync1, c_sync2 = st.columns([1, 2])

with c_sync1:
    # This allows you to select which hour's schedule you want to send to the Arduino
    test_hour = st.number_input("Select Hour to Sync (0-23)", 0, 23, value=datetime.datetime.now().hour)

    if st.button("Update Arduino LEDs"):
        # Map the optimized schedule to a string of bits (0 or 1)
        # Order: fridge, ac, lights, fans, washing_machine, tv
        bit_string = ""
        for app in ['fridge', 'ac', 'lights', 'fans', 'washing_machine', 'tv']:
            bit_string += str(int(schedule_opt[app][test_hour]))

        if arduino:
            arduino.write((bit_string + "\n").encode())
            st.success(f"Signal '{bit_string}' sent to Arduino for hour {test_hour:02d}:00")
        else:
            st.error("Arduino not detected. Check port in code.")

with c_sync2:
    st.write(f"**Live Status for Hour {test_hour:02d}:00**")
    status_data = []
    for app in ['fridge', 'ac', 'lights', 'fans', 'washing_machine', 'tv']:
        state = "ON" if schedule_opt[app][test_hour] == 1 else "OFF"
        status_data.append({"Appliance": app.upper(), "Status": state})
    st.table(status_data)