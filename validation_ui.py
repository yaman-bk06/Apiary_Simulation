"""Verification and field-data calibration/validation workspace."""
from pathlib import Path
import json
import hashlib
import pandas as pd
import plotly.express as px
import streamlit as st
from transport_engine import TransportConfig
from calibration import evaluate_trips,parse_stage_outcomes,compare_stage_outcomes
from verification import quick_verify

DATA_DIR=Path(__file__).resolve().parent/"data"


def download_template(name,label):
    st.download_button(label,(DATA_DIR/name).read_bytes(),name,"text/csv")


def validation_dashboard():
    st.title("Verification & field validation")
    st.info("Verification asks whether the computer model is implemented correctly. Validation asks whether the model represents the actual apiary. Passing code tests alone is not field validation.")
    view=st.radio("Validation workspace",["Verification","Trip calibration","Annual observations","Data collection"],horizontal=True,key="validation_view")
    if view=="Verification":
        st.subheader("Executable model verification")
        st.caption("Checks use the installed SimPy backend and the original reference assumptions. The 1,600-run test suite is available separately in the terminal.")
        if st.button("Run model verification",type="primary"):
            try:
                with st.spinner("Running deterministic and invariant checks..."):
                    st.session_state["verification_checks"]=quick_verify()
            except Exception as e:st.error("Verification could not run: "+str(e))
        if "verification_checks" in st.session_state:
            checks=st.session_state["verification_checks"];passed=sum(c["status"]=="PASS" for c in checks)
            st.metric("Checks passed",f"{passed} / {len(checks)}")
            st.dataframe(pd.DataFrame(checks),hide_index=True)
            st.download_button("Export verification evidence",json.dumps(checks,indent=2),"verification_evidence.json","application/json")
            if passed==len(checks):st.success("Reference implementation checks passed on this backend. Field validity remains unestablished.")
        st.code("python -m unittest test_transport test_annual test_annual_experiments test_calibration -v",language="powershell")
    elif view=="Trip calibration":
        st.subheader("Calibrate the critical Rajib transport durations")
        st.write("Use full-load trips of 10 hives on the main-to-Rajib route in clear weather. Minimum 20 comparable observations across multiple dates; earlier dates fit the distributions and later dates remain held out.")
        download_template("observed_trip_times_template.csv","Download trip-observation CSV template")
        st.caption("Enter real measurements only. Required route code: main_to_rajib; clear-weather code: clear. Durations in minutes. Use local ISO dates or date-times without UTC offset.")
        upload=st.file_uploader("Upload completed trip-observation CSV",type=["csv"],key="observed_trips")
        if upload is not None and st.button("Fit trial duration distributions",type="primary"):
            try:
                report=evaluate_trips(upload.getvalue())
                st.session_state["trip_calibration"]=report
            except ValueError as e:
                st.session_state.pop("trip_calibration",None);st.error(str(e))
        report=st.session_state.get("trip_calibration")
        if report:
            upload_matches=upload is None or hashlib.sha256(upload.getvalue()).hexdigest()==report["data_sha256"]
            if not upload_matches:st.warning("The displayed trial fit uses a different upload. Fit the new file first.")
            a,b,c,d=st.columns(4)
            a.metric("Eligible trips",report["eligible"])
            b.metric("Training",report["training_count"])
            c.metric("Held out",report["holdout_count"])
            d.metric("Excluded",report["excluded"])
            st.caption(f"Training: {report['training_first']} – {report['training_last']}; holdout: {report['holdout_first']} – {report['holdout_last']}.")
            st.dataframe(pd.DataFrame(report["phase_metrics"]).round(3),hide_index=True)
            a,b,c=st.columns(3)
            a.metric("Holdout mean round trip",f"{report['total_holdout_mean']:.2f} min")
            b.metric("Fitted expected round trip",f"{report['total_model_mean']:.2f} min")
            c.metric("Holdout within modeled 90% range",f"{report['total_holdout_within_model_90pct']:.1f}%")
            frame=pd.DataFrame({"minutes":report["synthetic_totals"]+report["observed_totals"],
                                "source":["Simulated fitted distribution"]*len(report["synthetic_totals"])+["Held-out observed trips"]*len(report["observed_totals"])})
            f=px.histogram(frame,x="minutes",color="source",histnorm="probability",barmode="overlay",opacity=.6,title="Round-trip distribution vs independent holdout sample")
            st.plotly_chart(f)
            st.caption("The fitted triangular endpoints are observed training extremes; the mode is a clipped method-of-moments approximation. Support coverage and held-out errors are diagnostics, not a statistical validation pass threshold.")
            st.warning("A small holdout sample and independent duration draws do not validate all routes or weather conditions. A fitted clear-weather Rajib profile will be applied only to the October Rajib movement in the annual model.")
            activation=st.session_state.get("active_calibration")
            if st.button("Apply trial Rajib profile to model",type="primary",disabled=not upload_matches):
                st.session_state["active_calibration"]=report;st.rerun()
            if activation and activation["data_sha256"]==report["data_sha256"]:st.success("This trial profile is active. Re-run the transport/annual simulations and experiments.")
            compact={k:v for k,v in report.items() if k not in ("synthetic_totals","observed_totals")}
            st.download_button("Export calibration diagnostics",json.dumps(compact,indent=2),"trial_calibration.json","application/json")
        if "active_calibration" in st.session_state:
            if st.button("Restore assumed durations"):
                st.session_state.pop("active_calibration",None);st.rerun()
        else:
            st.caption("No trial field-calibrated profile is active. The original duration distributions remain illustrative assumptions.")
    elif view=="Annual observations":
        st.subheader("Compare annual stage outcomes against field observations")
        download_template("observed_annual_outcomes_template.csv","Download annual observations CSV")
        st.write("Enter the observed last-completion time minus the actual stage deadline in hours (negative means early), and the observed number of hives meeting the deadline. Leave unobserved rows empty. Compare only a genuinely comparable calendar and current plan.")
        store=st.session_state.get("annual_run")
        if store is None:
            st.info("Run Annual operations using the current plan before comparing field outcomes.");return
        r=store["result"];active=store["inputs"]
        exp=st.session_state.get("annual_experiment")
        exp_rows=None
        if exp:
            i=exp["inputs"]
            if (i.get("base")==active.get("base") and i.get("calendar")==r["plan"] and
                i.get("feed")==active.get("feed") and i.get("frames")==active.get("frames") and
                i.get("shift_start")==active.get("shift_start") and i.get("shift_end")==active.get("shift_end") and
                i.get("options")==active.get("scenario_options")):
                rows=[s for s in exp["data"]["stages"] if s["scenario"]=="Current plan"]
                if rows and "finish_delay_mean_hours" in rows[0]:exp_rows=rows
        if exp_rows:st.caption("Comparable current-plan annual replications available, including a modeled central 90% finish-delay range.")
        elif active["scenario"]=="Current plan":st.caption("Only a single comparable annual run is available. This comparison is descriptive.")
        else:st.warning("Run the current plan or a matching annual experiment before uploading observations.");return
        upload=st.file_uploader("Upload completed annual observations CSV",type=["csv"],key="observed_annual")
        if upload is not None:
            try:
                rows=parse_stage_outcomes(upload.getvalue(),{s["key"] for s in r["summary"]},r["total_hives"])
                if not rows:st.info("No completed observation rows.");return
                comparison=compare_stage_outcomes(rows,r["summary"],r["settings"],exp_rows)
                st.dataframe(pd.DataFrame(comparison).round(3),hide_index=True)
                st.download_button("Export observed/model comparison",pd.DataFrame(comparison).to_csv(index=False).encode("utf-8-sig"),"field_outcome_comparison.csv","text/csv")
                st.warning("The central 90% range is an empirical model outcome range, not a confidence interval or an automatic field-validation decision. Check calendar and input comparability with the owner.")
            except ValueError as e:st.error(str(e))
    else:
        st.subheader("Required field measurements")
        st.write("Ask the owner for actual operating calendar, deadlines, routes, capacity, trip durations, shift and crew rules, inventory quantities and lead times, procurement/resource costs, and observed harvest output. Record sources, dates and units.")
        download_template("observed_trip_times_template.csv","Trip measurements CSV")
        download_template("observed_annual_outcomes_template.csv","Annual outcome measurements CSV")
        st.download_button("Data collection checklist",(DATA_DIR/"owner_data_checklist.txt").read_bytes(),"owner_data_checklist.txt","text/plain")
        st.warning("The supplied templates are intentionally blank. Missing field observations must not be reported as measured data.")
