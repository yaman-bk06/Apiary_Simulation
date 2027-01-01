import streamlit as st
from config import RANDOM_SEED, TOTAL_HIVES
from simulation import ApiarySimulation
from visualization_3d import render_3d


st.set_page_config(page_title="Apiary 3D Simulation", layout="wide")
st.title("Apiary 3D Simulation")
st.caption("SimPy event replay • Operational durations and terrain are assumed.")

seed = st.sidebar.number_input(
    "Random seed", min_value=0, max_value=1_000_000,
    value=RANDOM_SEED, step=1,
)
if "replay_results" not in st.session_state or st.sidebar.button("Generate new simulation"):
    st.session_state["replay_results"] = ApiarySimulation(seed=int(seed)).run()
    st.session_state["replay_seed"] = int(seed)

r = st.session_state["replay_results"]
st.sidebar.caption(f"Active simulation seed: {st.session_state['replay_seed']}")
render_3d(results=r, height=760)

st.subheader("Results of this run")
a, b, c, d = st.columns(4)
a.metric("Delivered", f"{r['delivered_hives']} / {TOTAL_HIVES}")
b.metric("Trips", r["completed_trips"])
c.metric("Last delivery", f"{r['last_delivery']/60:.2f} h")
d.metric("On-time hives", r["on_time_hives"])
