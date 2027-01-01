APIARY OPERATIONS LAB | STAGE 7
REPLICATED ANNUAL EXPERIMENTS & DECISION SUPPORT
================================================
Install over the working Stage 6 project:
1. Stop Streamlit (Ctrl+C); back up your project.
2. Extract the ZIP into Apiary_Simulation, replacing the matching files.
   Keep all Stage 5/6 engines, plan and inventory modules, and 3D assets.
3. Run:
   python -m streamlit run app.py
4. Select Annual operations in the sidebar.
5. Click Run annual simulation once so the application stores the
   applied calendar, inventory, cost, weather and staging assumptions.
6. In Annual view select Annual experiments.
7. Choose >=200 replications per plan, then Run annual scenario experiments.
   Default: 8 plans x 200 replications = 1,600 modeled years.
   Uncheck the added inventory alternatives for 6 plans x 200 = 1,200.
8. Inspect the probability estimates, uncertainty, cost/loss comparison,
   stage reliability heatmap, fixed March/October windows, waiting reasons,
   paired differences, convergence diagnostic and downloadable evidence.

Verification using installed SimPy:
  python -m unittest test_transport test_annual test_annual_experiments -v
The annual experiment test runs 1,600 years, so allow it time to finish.

EXPERIMENT DESIGN
* 6 existing plans: Current plan, Extra workers, Extra vehicle, Staged
  transport, Weather delay, Extra vehicle + workers.
* Optional Inventory readiness: preserve initial feed/frame stock, but
  raise each reorder point and order quantity to at least the largest
  assumed single-stage material demand. Earlier replenishment may help
  because purchasing is a discrete event with a lead time.
* Optional Integrated plan: readiness policy + 4 trucks/8 workers +
  early Rajib releases. Normal weather; it is not a weather-robust proof.
* Weather delay is a stress test and is not offered as a selectable
  action by the decision rule.
* A distinct RNG seed per annual replication; matched seeds across
  scenarios use the same underlying duration variates (common random numbers).
* Bernoulli outputs: all hives meet October/Rajib deadline; all hives
  meet spring transport deadline; all 12 stage deadlines met; all
  jobs completed by year-end. Wilson 95% pointwise confidence intervals.
* Paired cost/loss and late-hive differences compare matched seeds to
  Current plan. Approximate large-sample normal 95% intervals for
  continuous-outcome mean differences are exported, not exact intervals.
* Fixed peak windows are from preparation release (or earlier movement
  release) through movement deadline. Clip actual resource busy intervals
  and integrate the right-continuous waiting-job queue. Denominator is
  elapsed calendar time, not nominal shift hours. All plans use the
  same window boundaries.
* Decision rule: among controllable plans whose lower Wilson bound
  reaches the user-selected target, select the lowest modeled mean cost
  (tie: lowest modeled loss, then higher lower bound).
* Confidence intervals quantify simulation sampling variability only.
  They do not validate the calendar, model, costs or biological yield.
  A simulation run is not a real historical year or field measurement.

OUTPUT EVIDENCE
- annual_experiment_summary.csv
- annual_replications.csv
- annual_stage_statistics.csv
- annual_paired_differences.csv
- annual_scenario_policies.csv
- annual_experiment_inputs.json

All original Stage 6 features remain: annual calendar, inventory,
individual jobs and actual October Rajib 3D replay. Stage 5 transport-only
comparisons remain available separately.

Local verification used an independent event-calendar adapter because
SimPy and Streamlit were unavailable in the development workspace.
Verify the real SimPy backend and the visual UI on your machine.
