
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

# ==================================================
# 1. PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Smart Pipeline Corrosion Monitoring",
    page_icon="🏭",
    layout="wide"
)

st.title("🏭 Smart Pipeline Corrosion Monitoring System")
st.caption("Software Prototype | Simulated Sensor Data")

st.divider()

# ==================================================
# 2. SIDEBAR SETTINGS
# ==================================================

st.sidebar.title("Monitoring Settings")

scenario = st.sidebar.selectbox(
    "Select Pipeline Condition",
    ["Normal", "Slow Corrosion", "Rapid Corrosion"]
)

baseline = st.sidebar.number_input(
    "Initial ER Resistance (Ohms)",
    min_value=1.0,
    value=100.0,
    step=1.0
)

temperature_coefficient = st.sidebar.number_input(
    "Temperature Coefficient (/°C)",
    min_value=0.0,
    value=0.004,
    step=0.001,
    format="%.4f"
)

warning_limit = st.sidebar.number_input(
    "Warning Limit for Metal Loss (%)",
    min_value=0.1,
    value=2.0,
    step=0.5
)

critical_limit = st.sidebar.number_input(
    "Critical Limit for Metal Loss (%)",
    min_value=0.2,
    value=5.0,
    step=0.5
)

if critical_limit <= warning_limit:
    st.sidebar.error(
        "Critical limit must be greater than warning limit."
    )
    st.stop()

# ==================================================
# 3. SIMULATED SENSOR DATA
# ==================================================

np.random.seed(42)

n = 60
time = np.arange(n)

if scenario == "Normal":
    metal_loss = time * 0.001

elif scenario == "Slow Corrosion":
    metal_loss = time * 0.035

else:
    metal_loss = time * 0.12

# Simulated temperature readings
temperature = 25 + 3 * np.sin(time / 6)

# Small simulated measurement noise
noise = np.random.normal(0, 0.015, n)

# Ensure initial reading matches reference resistance
noise[0] = 0.0

# Calculate resistance based on simulated metal loss
true_resistance = baseline / (1 - metal_loss / 100)

# Add simulated temperature effect
measured_resistance = (
    true_resistance *
    (1 + temperature_coefficient * (temperature - 25))
    + noise
)

# ==================================================
# 4. TEMPERATURE COMPENSATION
# ==================================================

temperature_factor = (
    1 + temperature_coefficient * (temperature - 25)
)

corrected_resistance = (
    measured_resistance / temperature_factor
)

# ==================================================
# 5. CORROSION CALCULATION
# ==================================================

initial_resistance = corrected_resistance[0]

estimated_loss = (
    1 - initial_resistance / corrected_resistance
) * 100

estimated_loss = np.maximum(estimated_loss, 0)

# Current sensor values
current_temp = temperature[-1]
current_resistance = corrected_resistance[-1]
current_loss = estimated_loss[-1]

# Corrosion rate for every simulation step
corrosion_rate_series = np.concatenate((
    [0.0],
    np.diff(estimated_loss)
))

# Average corrosion rate
corrosion_rate = (
    estimated_loss[-1] - estimated_loss[0]
) / (n - 1)

# ==================================================
# 6. PIPELINE STATUS
# ==================================================

if current_loss >= critical_limit:
    status = "CRITICAL"

elif current_loss >= warning_limit:
    status = "WARNING"

else:
    status = "NORMAL"

# Determine pipeline status at every simulation step
pipeline_status = np.where(
    estimated_loss >= critical_limit,
    "CRITICAL",
    np.where(
        estimated_loss >= warning_limit,
        "WARNING",
        "NORMAL"
    )
)

# ==================================================
# 7. CREATE SENSOR DATA TABLE
# ==================================================

df = pd.DataFrame({
    "Time Step": time,
    "Temperature (°C)": temperature,
    "Measured Resistance (Ohms)": measured_resistance,
    "Corrected Resistance (Ohms)": corrected_resistance,
    "Estimated Metal Loss (%)": estimated_loss,
    "Corrosion Rate (%/step)": corrosion_rate_series,
    "Pipeline Status": pipeline_status
})

# ==================================================
# 8. MAIN DASHBOARD
# ==================================================

st.header("Live Monitoring Dashboard")

# First row: Three indicators
col1, col2, col3 = st.columns(3)

col1.metric(
    "Temperature",
    f"{current_temp:.2f} °C"
)

col2.metric(
    "ER Resistance",
    f"{current_resistance:.3f} Ω"
)

col3.metric(
    "Estimated Metal Loss",
    f"{current_loss:.2f}%"
)

# Second row: Two indicators
col4, col5 = st.columns(2)

col4.metric(
    "Corrosion Rate",
    f"{corrosion_rate:.4f} %/step"
)

col5.metric(
    "Pipeline Status",
    status
)

# ==================================================
# 9. ALERT SYSTEM
# ==================================================

st.subheader("Pipeline Condition Alert")

if status == "CRITICAL":

    st.error(
        "CRITICAL ALERT: Estimated metal loss has "
        "crossed the critical limit!"
    )

elif status == "WARNING":

    st.warning(
        "WARNING: Estimated metal loss has "
        "crossed the warning limit."
    )

else:

    st.success(
        "NORMAL: Pipeline condition is normal "
        "in this simulation."
    )

# ==================================================
# 10. RESISTANCE GRAPH
# ==================================================

st.divider()
st.header("Sensor Monitoring Graphs")

fig1 = px.line(
    df,
    x="Time Step",
    y="Measured Resistance (Ohms)",
    title="ER Sensor Resistance vs Time",
    markers=True
)

fig1.update_layout(
    xaxis_title="Simulation Time Step",
    yaxis_title="Resistance (Ohms)"
)

st.plotly_chart(fig1, width="stretch")

# ==================================================
# 11. TEMPERATURE GRAPH
# ==================================================

fig2 = px.line(
    df,
    x="Time Step",
    y="Temperature (°C)",
    title="Pipeline Temperature vs Time",
    markers=True
)

fig2.update_layout(
    xaxis_title="Simulation Time Step",
    yaxis_title="Temperature (°C)"
)

st.plotly_chart(fig2, width="stretch")

# ==================================================
# 12. METAL LOSS GRAPH
# ==================================================

fig3 = px.line(
    df,
    x="Time Step",
    y="Estimated Metal Loss (%)",
    title="Estimated Metal Loss vs Time",
    markers=True
)

# Warning threshold
fig3.add_hline(
    y=warning_limit,
    line_dash="dash",
    annotation_text="Warning Limit"
)

# Critical threshold
fig3.add_hline(
    y=critical_limit,
    line_dash="dash",
    annotation_text="Critical Limit"
)

fig3.update_layout(
    xaxis_title="Simulation Time Step",
    yaxis_title="Estimated Metal Loss (%)"
)

st.plotly_chart(fig3, width="stretch")

# ==================================================
# 13. SENSOR DATA TABLE
# ==================================================

st.divider()

st.header("Simulated Sensor Data")

st.dataframe(
    df.tail(10),
    width="stretch",
    hide_index=True
)

# ==================================================
# 14. DOWNLOAD SENSOR DATA
# ==================================================

st.subheader("Download Monitoring Data")

csv_data = df.to_csv(index=False)

st.download_button(
    label="📥 Download Sensor Data (CSV)",
    data=csv_data,
    file_name="pipeline_corrosion_data.csv",
    mime="text/csv"
)

# ==================================================
# 15. PROJECT INFORMATION
# ==================================================

st.divider()

st.header("About This Project")

st.write("""
The Smart Pipeline Corrosion Monitoring System is a
software prototype designed to demonstrate pipeline
corrosion monitoring using simulated ER sensor and
temperature readings.

The software demonstrates:

1. Simulated sensor data generation.
2. Temperature compensation.
3. Estimated metal loss calculation.
4. Corrosion rate estimation.
5. Pipeline condition monitoring.
6. Warning and critical alerts.
7. Graphical data visualization.
8. Sensor data export.
9. Historical simulation data table.
""")

st.info("""
IMPORTANT:

All readings in this prototype are simulated.
The temperature coefficient, corrosion model and
alert thresholds are illustrative assumptions.

Actual pipeline monitoring requires a suitable
ER sensor, calibration, validated measurement
methods and experimental testing.
""")
