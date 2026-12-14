from base64 import b64encode
from pathlib import Path
import time
import streamlit as st
from model import (simulate, report, latency, SLOPES, T, RAW, TEMP, CORR, FILTER,
                   TRUE, LOSS, RATE, STATUS, BASE, ECO, FAULT)

st.set_page_config(page_title="Smart Pipeline Corrosion Monitoring", page_icon="💠", layout="wide")
logo = b64encode(Path(__file__).with_name("logo.svg").read_bytes()).decode()
st.html("""
<style>
.stMainBlockContainer{max-width:1460px;padding-top:4rem}
[data-testid=stSidebar]{border-right:1px solid #1c3750}
button[kind="primary"] p{color:#042139;font-weight:700}
.brand,.strip{display:flex;align-items:center;gap:16px;flex-wrap:wrap}
.brand strong{font-size:clamp(21px,3vw,32px);letter-spacing:-1px;line-height:1.15}
.brand small,.signal{color:#50dfef;font:600 11px monospace;letter-spacing:1.6px}
.brand img{width:54px}
.signal{margin-left:auto;border:1px solid #1b6275;background:#083041;padding:8px 12px;border-radius:24px}
.tiles{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px}
.tile,.strip{background:linear-gradient(125deg,#102841,#0a192d);border:1px solid #203b54;padding:16px;border-radius:13px}
.tile{color:#acc5dc;font-size:13px}
.tile b{display:block;font-size:clamp(19px,2vw,28px);color:#edf8ff;letter-spacing:-.6px;font-variant-numeric:tabular-nums}
.strip{border-left:4px solid var(--tone);font-size:14px}
.strip b{color:var(--tone);letter-spacing:1px}
@media(max-width:1100px){.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}.tile:first-child{grid-column:span 2}}
@media(max-width:640px){.tile{padding:10px}.signal{margin:0}.brand img{width:38px}.strip{gap:6px}}
</style>
<div class="brand">
<img alt="ER" src="data:image/svg+xml;base64,LOGO">
<div><small>ER SYSTEMS &nbsp; / &nbsp; CORROSION MONITORING</small><br><strong>Smart Pipeline</strong></div>
<span class="signal">● SIMULATED SENSOR DATA</span></div>
""".replace("LOGO", logo))
with st.sidebar:
    st.header("Simulation settings")
    scenario = st.selectbox("Corrosion scenario", list(SLOPES))
    speed = st.selectbox("Simulation speed", ["1x","2x","5x"])
    fault = st.selectbox("Sensor fault at steps 15–19", ["None","Dropout","Overrange"])
    st.subheader("ER probe")
    r0 = st.number_input("Initial ER resistance (Ω)",10.,500.,100.,5.)
    alpha = st.number_input("Temperature coefficient (/°C)",.001,.020,.004,.001,format="%.3f")
    st.subheader("Alert limits")
    warning = st.number_input("Warning (%)",.1,20.,2.,.5)
    critical = st.number_input("Critical (%)",.2,50.,5.,.5)
    if critical <= warning:
        st.error("Critical must exceed warning.")
        st.stop()
    st.caption("Changing the model resets playback. Speed can change during a run.")

@st.cache_data(max_entries=32, show_spinner=False)
def prepare(config):
    data = simulate(*config)
    return data, data.to_csv(index=False).encode("utf-8-sig"), report(data,*config)

config = scenario,r0,alpha,warning,critical,fault
data,csv,pdf = prepare(config)
state = st.session_state
if state.get("config") != config:
    state.update(config=config, index_step=0, running=False)

def control(action):
    state.running = action == "Start"
    state.tick = time.monotonic()
    if action == "Reset":
        state.index_step = 0

buttons = st.columns(3)
for col, name in zip(buttons, ["Start","Pause","Reset"]):
    col.button(name, on_click=control, args=(name,), width="stretch",
               type="primary" if name=="Start" else "secondary",
               disabled=(name=="Start" and (state.running or state.index_step==59))
               or (name=="Pause" and not state.running))

def chart(frame,title,series,limits=False):
    traces = []
    for (key,label),color in zip(series,["#34dced","#a996ff","#ffbf66"]):
        traces.append(dict(type="scatter",mode="lines+markers",name=label,
                           x=frame[T].tolist(),y=frame[key].tolist(),
                           line=dict(color=color,width=2.5),marker=dict(size=5)))
    if limits:
        for value,label,color in [(warning,"Warning","#ffc05b"),(critical,"Critical","#ff6882")]:
            traces.append(dict(type="scatter",mode="lines",name=label,x=[0,59],y=[value]*2,
                               line=dict(color=color,width=1.5,dash="dash"),hoverinfo="skip"))
    layout = dict(title=dict(text=title,x=.04,font=dict(size=16)),height=315,
                  margin=dict(l=54,r=20,b=45,t=95),paper_bgcolor="#0c1d32",plot_bgcolor="#0c1d32",
                  font=dict(color="#bfd6ea"),legend=dict(orientation="h",y=1.01,yanchor="bottom",font=dict(size=10)),
                  xaxis=dict(title="Simulation step",range=[-.5,59.5],gridcolor="#1a334b"),
                  yaxis=dict(gridcolor="#1a334b",zeroline=False),hovermode="x unified",uirevision=str(config))
    st.plotly_chart(dict(data=traces,layout=layout),theme=None,key=title,config={"displaylogo":False})

@st.fragment(run_every=1 if state.running else None)
def dashboard():
    if state.running:
        elapsed = int(time.monotonic()-state.tick)
        state.tick += elapsed
        state.index_step = min(59,state.index_step+elapsed*int(speed[0]))
        if state.index_step == 59:
            state.running = False
            st.rerun()
    i = state.index_step
    frame = data.iloc[:i+1]
    row = frame.iloc[-1]
    mode = "Complete · Reset to replay" if i==59 else "Running" if state.running else "Paused"
    st.progress((i+1)/60,text=f"{scenario}   ·   {mode}   ·   Sample {i+1} / 60   ·   {speed}")
    status = row[STATUS]
    tone,message = {
        "NORMAL":("#49e7b6","Estimated loss is below the warning limit."),
        "WARNING":("#ffc05b","Warning threshold reached. Review the loss trend."),
        "CRITICAL":("#ff6882","Critical threshold reached in the simulation."),
        "FAULT":("#ff9d62","Invalid ER signal. Loss and health estimates suspended.")
    }[status]
    st.html(f'<div class="strip" style="--tone:{tone}"><b>● {status}</b>{message}</div>')
    values = [("Probe area remaining",100-row[LOSS],2,"%"),("Metal loss",row[LOSS],3,"%"),
              ("ER resistance",row[RAW],3," Ω"),("Temperature",row[TEMP],2," °C"),
              ("Rate (%/step)",row[RATE],4,"")]
    cards = ""
    for label,value,digits,unit in values:
        display = "—" if value != value else f"{value:.{digits}f}{unit}"
        cards += f'<div class="tile">{label}<b>{display}</b></div>'
    st.html(f'<div class="tiles">{cards}</div>')
    left,right = st.columns(2)
    with left:
        chart(frame,"Metal loss (%)",[(LOSS,"Estimate"),(TRUE,"Model")],True)
    with right:
        chart(frame,"ER resistance (Ω)",[(RAW,"Measured"),(CORR,"Corrected"),(FILTER,"Filtered")])
    with left:
        chart(frame,"Temperature (°C)",[(TEMP,"Probe")])
    with right:
        chart(frame,"Cumulative energy (mJ)",[(BASE,"Continuous"),(ECO,"Duty cycled")])
    st.subheader("Response & efficiency")
    st.write(f"Warning latency **{latency(frame,warning)}** · Critical latency **{latency(frame,critical)}** · "
             f"Rejected readings **{frame[FAULT].sum()}** · Modelled saving **{100*(1-row[ECO]/row[BASE]):.1f}%**")
    st.caption("Latency compares first estimated and true threshold crossings in simulated seconds. "
               "Energy assumes 50 mW active and 2 mW asleep with 10% active time. Playback speed only affects display.")
    st.subheader("Latest 10 readings")
    st.dataframe(frame.iloc[-10:,:12],hide_index=True,width="stretch")

dashboard()
st.subheader("Simulation reports")
st.caption("Both files cover all 60 simulated samples, including steps ahead of playback.")
left,right = st.columns(2)
left.download_button("Download PDF report",pdf,"pipeline_simulation.pdf","application/pdf",width="stretch",on_click="ignore")
right.download_button("Download full CSV",csv,"pipeline_corrosion_simulation.csv","text/csv",width="stretch",on_click="ignore")
st.divider()
st.subheader("Engineering experiments")
st.caption("Seven fixed graphs from pipeline_simulation. These separate simulated experiments use their own settings and power assumptions.")
graphs = sorted(Path(__file__).with_name("engineering").glob("*.png"))
selected = st.selectbox("Reference graph",graphs,format_func=lambda p:p.stem.replace("_"," ").title().replace("Er ","ER "))
st.image(str(selected),width="stretch")
with st.expander("About this B.Tech prototype"):
    st.write("""Smart Pipeline Corrosion Monitoring System uses simulated electrical resistance (ER) readings only.
    Each sample represents one second. The temperature correction divides measured resistance by
    1 + α(T − 25 °C). A trailing three-sample mean excludes missing, nonpositive and above-2R₀ readings.
    Estimated loss is 100 × (1 − R₀ / filtered resistance), bounded below by zero.
    Rate is the change between consecutive valid steps. Gaps indicate unavailable estimates.
    Remaining probe area is a health proxy under fixed length and resistivity.
    These demonstration thresholds and estimates cannot establish actual pipeline wall thickness or safety.""")
