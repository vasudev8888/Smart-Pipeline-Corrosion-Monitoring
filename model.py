import numpy as np
import pandas as pd

T, TEMP, RAW, CORR, LOSS, RATE, STATUS = (
    "Time Step", "Temperature (°C)", "Measured Resistance (Ω)",
    "Corrected Resistance (Ω)", "Estimated Metal Loss (%)",
    "Corrosion Rate (%/step)", "Pipeline Status")
TRUE, FILTER, FAULT = "True loss (%)", "Filtered resistance (Ω)", "Sensor fault"
BASE, ECO = "Continuous (mJ)", "Duty cycled (mJ)"
SLOPES = {"Normal": .001, "Slow Corrosion": .035, "Rapid Corrosion": .12}


def simulate(scenario, r0, alpha, warning, critical, fault):
    t = np.arange(60)
    truth = t * SLOPES[scenario]
    temp = 25 + 3 * np.sin(t / 6)
    factor = 1 + alpha * (temp - 25)
    noise = np.random.RandomState(42).normal(0, .015, len(t))
    noise[0] = 0
    raw = r0 * factor / (1 - truth / 100) + noise
    if fault == "Dropout":
        raw[15:20] = np.nan
    elif fault == "Overrange":
        raw[15:20] = 3 * r0
    invalid = ~np.isfinite(raw) | (raw <= 0) | (raw > 2 * r0)
    corrected = pd.Series(np.where(invalid, np.nan, raw / factor))
    filtered = corrected.rolling(3, min_periods=1).mean().mask(invalid)
    loss = ((1 - r0 / filtered) * 100).clip(lower=0)
    status = np.select([invalid, loss >= critical, loss >= warning],
                       ["FAULT", "CRITICAL", "WARNING"], default="NORMAL")
    # One simulated second per sample. Power in mW, energy in mJ.
    return pd.DataFrame({T:t, TEMP:temp, RAW:raw, CORR:corrected, FILTER:filtered,
                         TRUE:truth, LOSS:loss, RATE:loss.diff(), STATUS:status,
                         FAULT:invalid, BASE:50*(t+1), ECO:(.1*50+.9*2)*(t+1),
                         "Scenario":scenario, "Simulated":True, "R0 (Ω)":r0,
                         "Alpha (/°C)":alpha, "Warning (%)":warning, "Critical (%)":critical})


def latency(data, limit):
    def crossing(key):
        hits = data.loc[data[key] >= limit, T]
        return None if hits.empty else int(hits.iloc[0])
    actual, detected = crossing(TRUE), crossing(LOSS)
    if actual is None:
        return "Early alert" if detected is not None else "Not reached"
    if detected is None:
        return "Pending"
    return f"{detected-actual} s"


def report(data, scenario, r0, alpha, warning, critical, fault):
    from io import BytesIO
    from reportlab.pdfgen.canvas import Canvas
    buf = BytesIO()
    pdf = Canvas(buf, pagesize=(595,842))
    pdf.setTitle("Smart Pipeline | Simulated ER report")
    def line(y, value, size=12, bold=False):
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        pdf.drawString(40,y,value)
    pdf.setFillColorRGB(.03,.11,.2)
    pdf.rect(0,720,595,122,fill=1,stroke=0)
    pdf.setFillColorRGB(.2,.88,.96)
    line(800,"SMART PIPELINE    /    SIMULATED SENSOR DATA",11,True)
    pdf.setFillColorRGB(1,1,1)
    line(756,"Corrosion monitoring report",25,True)
    pdf.setFillColorRGB(.05,.17,.29)
    last = data.iloc[-1]
    line(680,f"{scenario}    /    Full 60-step run    /    Final status: {last[STATUS]}",15,True)
    line(650,f"Reference: {r0:g} ohm at 25 C     |     Coefficient: {alpha:g} / C     |     Fault test: {fault}")
    line(620,f"Final estimated loss: {last[LOSS]:.3f}%     |     Rejected samples: {data[FAULT].sum()}")
    line(575,"Estimated metal loss (%) by simulation step",15,True)
    top = max(critical, data[LOSS].max()) * 1.1
    for v,color in [(0,(.5,.6,.7)),(warning,(.87,.55,.1)),(critical,(.9,.2,.3))]:
        y = 380+160*v/top
        pdf.setStrokeColorRGB(*color)
        pdf.line(40,y,555,y)
    pdf.setStrokeColorRGB(0,.55,.68)
    pdf.setLineWidth(2)
    for i in range(1,len(data)):
        a,b = data[LOSS].iloc[i-1:i+1]
        if np.isfinite(a+b):
            pdf.line(40+515*(i-1)/59,380+160*a/top,40+515*i/59,380+160*b/top)
    line(357,f"0 to 59 steps   |   Scale 0 to {top:.2f}%   |   Amber warning {warning:g}%   |   Red critical {critical:g}%",10)
    line(310,"First alert latency",15,True)
    line(285,f"Warning: {latency(data,warning)}     |     Critical: {latency(data,critical)}")
    line(262,"First estimated crossing minus first true crossing. One simulated second per step.",11)
    line(218,"Modelled energy consumption",15,True)
    line(192,f"Continuous: {last[BASE]:g} mJ     |     Duty cycled: {last[ECO]:g} mJ     |     Saving: 86.4%")
    line(170,"Assumed 50 mW active, 2 mW asleep, 10% active duty over 60 seconds.",11)
    line(124,"ER correction uses a linear temperature coefficient and a trailing three-sample mean.",11)
    line(100,"Loss (%) = 100 x (1 - reference resistance / filtered resistance), floored at zero.",11)
    line(50,"B.Tech software prototype   /   For demonstration only. No physical measurements.",10,True)
    pdf.save()
    return buf.getvalue()
