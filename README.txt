APIARY OPERATIONS LAB | STAGE 5
Transport scenarios and repeated experiments
=============================================
Install over working Stage 4.3:
1. Stop Streamlit with Ctrl+C.
2. Back up the existing project folder.
3. Extract this ZIP and copy its contents into Apiary_Simulation.
   Merge the visualization directory; replace same-name files only.
   Keep config.py, simulation.py, resources.py, entities.py, timeline.py,
   test_3d.py and all existing 3D model files that are not in this ZIP.
4. Ensure your virtual environment is active. Existing required packages:
   simpy, streamlit, pandas, plotly.
5. Run: python -m streamlit run app.py
6. Use the sidebar to select a scenario and click Run selected scenario.
   Select Run analysis for event/queue metrics, or Scenario comparison
   and Run scenario experiments for 200 or more replications per plan.
7. Independently verify using: python -m unittest test_transport -v

NEW FULL FILES
app.py, transport_engine.py, transport_scenarios.py, transport_experiments.py,
test_transport.py, visualization_3d.py and updated visualization files.

SCIENTIFIC SCOPE
The new engine allocates one truck and two workers together per trip,
uses FIFO, triangular timings, random seeds, resource utilization and
time-weighted waiting queues. Six plans include a combined resource
expansion. Staged transport starts selected batches earlier; the shared
calendar deadline remains unchanged. Weather changes actual model
durations (and rain is selected by default in the visual replay).
The visual weather selector itself does not modify simulation outcomes.

Confidence interval: Wilson 95% interval on the Bernoulli success indicator
(all 150 hives unloaded by the deadline); each independent replication uses
a unique seed, matched across scenarios for common random numbers.

Costs and loss rates are editable illustrative assumptions. The lost
production result is a late-hive-hour proxy, not observed honey production.
This is NOT the entire annual model, and no owner data has been validated.
The assumption of two crew members staying with each truck affects the
structural bottleneck; increasing only one resource may not help.

Verification: deterministic manual case, queue-area identity, conservation,
no overlapping use by individual resource, valid Wilson bounds, 1,200
replications, and 3D replay compatibility. Locally these tests were run on
an independent event-calendar adapter because SimPy was unavailable in the
development workspace. Run the included unittest with your installed SimPy.
The Streamlit visual interface needs verification on your machine.
