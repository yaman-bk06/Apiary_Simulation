"""Conservative trial calibration on observed full-load, clear-weather Rajib trips.
Chronological day-level train/holdout split; no synthetic observation data.
"""
import csv,io,hashlib
from datetime import datetime
from math import isfinite,sqrt
from statistics import mean,pstdev
from random import Random
from dataclasses import replace
from transport_engine import TransportConfig
from annual_plan import stamp

PHASES={"loading_min":"loading","travel_min":"driving","unloading_min":"unloading","return_min":"returning"}
TRIP_COLUMNS=["trip_id","date","route","hives","weather",*PHASES]
OUTCOME_COLUMNS=["stage_key","actual_finish_minus_deadline_hours","actual_on_time_hives"]


def csv_rows(content,required):
    if not isinstance(content,bytes):raise ValueError("Expected CSV bytes.")
    try:text=content.decode("utf-8-sig")
    except UnicodeDecodeError as e:raise ValueError("Save the CSV using UTF-8 encoding.") from e
    reader=csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None or not set(required)<=set(reader.fieldnames):
        raise ValueError("Missing required columns: "+", ".join(sorted(set(required)-set(reader.fieldnames or []))))
    if len(reader.fieldnames)!=len(set(reader.fieldnames)):raise ValueError("Duplicate column names in CSV.")
    return list(reader)


def number(value,field,line):
    try:v=float(value)
    except (ValueError,TypeError) as e:raise ValueError(f"Row {line}: invalid {field}.") from e
    if not isfinite(v):raise ValueError(f"Row {line}: nonfinite {field}.")
    return v


def parse_trips(content):
    rows=csv_rows(content,TRIP_COLUMNS);out=[];ids=set()
    for line,row in enumerate(rows,2):
        if not any(str(row.get(k) or "").strip() for k in TRIP_COLUMNS):continue
        trip_id=str(row.get("trip_id") or "").strip()
        if not trip_id or trip_id in ids:raise ValueError(f"Row {line}: missing or duplicate trip_id.")
        ids.add(trip_id)
        try:dt=datetime.fromisoformat(row["date"].strip())
        except (ValueError,AttributeError) as e:raise ValueError(f"Row {line}: use ISO date or local date/time.") from e
        if dt.tzinfo is not None:raise ValueError(f"Row {line}: use local date/time without a UTC offset.")
        h=number(row["hives"],"hives",line)
        if h<1 or h!=int(h):raise ValueError(f"Row {line}: hives must be a positive integer.")
        route=str(row.get("route") or "").strip().lower()
        weather=str(row.get("weather") or "").strip().lower()
        if not route or not weather:raise ValueError(f"Row {line}: route and weather are required.")
        r={"trip_id":trip_id,"date":dt,"route":route,"hives":int(h),"weather":weather}
        for phase in PHASES:
            r[phase]=number(row[phase],phase,line)
            if r[phase]<=0:raise ValueError(f"Row {line}: {phase} must be positive minutes.")
        out.append(r)
    return out


def fit_triangle(values):
    lo=min(values);hi=max(values)
    # Method-of-moments mode approximation with empirical endpoints.
    # It is a trial input, not a maximum-likelihood or tail fit.
    mode=min(hi,max(lo,3*mean(values)-lo-hi))
    return (lo,mode,hi)


def triangle_mean(triple):return sum(triple)/3


def percentile(values,p):
    x=sorted(values)
    if not x:raise ValueError("No values for percentile")
    t=(len(x)-1)*p;i=int(t);j=min(i+1,len(x)-1)
    return x[i]+(x[j]-x[i])*(t-i)


def evaluate_trips(content,capacity=10,seed=42):
    all_rows=parse_trips(content)
    rows=sorted([r for r in all_rows if r["route"]=="main_to_rajib" and r["weather"]=="clear" and r["hives"]==capacity],key=lambda r:(r["date"],r["trip_id"]))
    n=len(rows)
    if n<20:raise ValueError(f"Need at least 20 comparable full-load clear-weather main_to_rajib trips; found {n}.")
    # Hold out whole calendar days, not random records from the same day.
    boundaries=[i for i in range(12,n-4) if rows[i-1]["date"].date()!=rows[i]["date"].date()]
    if not boundaries:raise ValueError("Need observations from separate dates with at least 12 earlier training trips and 5 later holdout trips.")
    split=min(boundaries,key=lambda i:abs(i/n-.7))
    train,test=rows[:split],rows[split:]
    baseline=TransportConfig()
    fitted={field:fit_triangle([r[column] for r in train]) for column,field in PHASES.items()}
    summaries=[]
    for phase,field in PHASES.items():
        val=[r[phase] for r in test];lo,mode,hi=fitted[field];mu=triangle_mean((lo,mode,hi));base_mu=triangle_mean(getattr(baseline,field))
        summaries.append({"phase":field,"train_n":len(train),"holdout_n":len(test),
            "fitted_min":lo,"fitted_mode":mode,"fitted_max":hi,
            "holdout_mean":mean(val),"model_mean":mu,"holdout_SD":pstdev(val),
            "mean_bias_model_minus_observed":mu-mean(val),
            "holdout_MAE_vs_model_mean":mean(abs(v-mu) for v in val),
            "holdout_RMSE_vs_model_mean":sqrt(mean((v-mu)**2 for v in val)),
            "default_MAE_vs_model_mean":mean(abs(v-base_mu) for v in val),
            "holdout_within_fitted_support_pct":100*sum(lo<=v<=hi for v in val)/len(val)})
    rng=Random(seed);predictions=[]
    for _ in range(2000):
        predictions.append(sum(rng.triangular(lo,hi,mode) for lo,mode,hi in fitted.values()))
    observed=[sum(r[k] for k in PHASES) for r in test]
    pred_lo,pred_hi=percentile(predictions,.05),percentile(predictions,.95)
    return {"data_sha256":hashlib.sha256(content).hexdigest(),"eligible":n,"excluded":len(all_rows)-n,
            "training_count":len(train),"holdout_count":len(test),
            "training_first":train[0]["date"].isoformat(),"training_last":train[-1]["date"].isoformat(),
            "holdout_first":test[0]["date"].isoformat(),"holdout_last":test[-1]["date"].isoformat(),
            "fitted":fitted,"phase_metrics":summaries,
            "total_holdout_mean":mean(observed),"total_model_mean":sum(triangle_mean(t) for t in fitted.values()),
            "total_holdout_MAE_vs_model_mean":mean(abs(v-sum(triangle_mean(t) for t in fitted.values())) for v in observed),
            "total_model_p05":pred_lo,"total_model_p95":pred_hi,
            "total_holdout_within_model_90pct":100*sum(pred_lo<=v<=pred_hi for v in observed)/len(observed),
            "observed_totals":observed,"synthetic_totals":predictions,
            "status":"Trial calibration; independent validation and owner review required."}


def apply_calibration(config,report):
    return replace(config,**{k:tuple(v) for k,v in report["fitted"].items()},
        duration_profile_scope="rajib_move_only",
        duration_profile_source="Trial observed Rajib fit "+report["data_sha256"][:12]).validate()


def parse_stage_outcomes(content,valid_keys,hives):
    out=[];seen=set()
    for line,row in enumerate(csv_rows(content,OUTCOME_COLUMNS),2):
        key=str(row.get("stage_key") or "").strip()
        delay=str(row.get("actual_finish_minus_deadline_hours") or "").strip()
        count=str(row.get("actual_on_time_hives") or "").strip()
        if not delay and not count:continue
        if key not in valid_keys or key in seen:raise ValueError(f"Row {line}: unknown or duplicate stage key.")
        seen.add(key);d=number(delay,"actual finish minus deadline hours",line)
        n=number(count,"actual on-time hives",line)
        if n!=int(n) or not 0<=n<=hives:raise ValueError(f"Row {line}: invalid on-time hive count.")
        if (d>0 and n==hives) or (d<=0 and n<hives):raise ValueError(f"Row {line}: completion delay and on-time count are inconsistent.")
        out.append({"stage_key":key,"actual_finish_minus_deadline_hours":d,"actual_on_time_hives":int(n)})
    return out


def compare_stage_outcomes(observed,stage_summary,model_settings,experiment_stage_rows=None):
    by={s["key"]:s for s in stage_summary}
    distributions={s["stage_key"]:s for s in (experiment_stage_rows or [])}
    out=[]
    for o in observed:
        s=by[o["stage_key"]];d=distributions.get(o["stage_key"])
        if d and "finish_delay_mean_hours" in d:
            mu=d["finish_delay_mean_hours"]
            lo=d["finish_delay_p05_hours"];hi=d["finish_delay_p95_hours"]
            modeled_hives=model_settings["hives"]-d["mean_late_hives"]
            row={**o,"stage":s["task"],"model_reference":"Replicated current plan",
                "model_finish_delay_hours":mu,"model_delay_p05_hours":lo,"model_delay_p95_hours":hi,
                "within_modeled_90pct_delay_range":lo<=o["actual_finish_minus_deadline_hours"]<=hi,
                "model_on_time_hives":modeled_hives}
        else:
            mu=(s["finish_min"]-stamp(s["deadline"]))/60
            row={**o,"stage":s["task"],"model_reference":"Single current-plan simulation",
                "model_finish_delay_hours":mu,"model_on_time_hives":s["on_time_hives"]}
        row["finish_delay_error_hours"]=mu-o["actual_finish_minus_deadline_hours"]
        out.append(row)
    return out
