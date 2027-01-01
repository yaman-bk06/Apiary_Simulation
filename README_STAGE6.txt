APIARY OPERATIONS LAB | STAGE 6
ANNUAL CYCLE AND INVENTORY
====================================
Install over the working Stage 5 project:
1. Stop Streamlit (Ctrl+C) and back up the entire project.
2. Extract the ZIP into your Apiary_Simulation directory, merging folders
   and replacing app.py. Keep all Stage 5 modules and 3D assets.
3. Run:
   python -m streamlit run app.py
4. In the sidebar select "Annual operations", then choose an existing
   scenario, open the annual configuration if desired, and click
   "Run annual simulation".
5. Use Calendar & performance, Inventory, Rajib 3D replay, Detailed records.
6. Verification with your installed SimPy:
   python -m unittest test_annual -v

This update adds a 365-day illustrative reference-year calendar (2027),
12 sequential work stages x 15 batches = 180 batch-stage jobs (150 hives,
10 per batch), shared workers and vehicles, FIFO among eligible jobs,
precedence constraints, fixed deadlines and stock-controlled job starts.
Non-transport activities fit inside configurable daily work shifts.
Transportation holds a crew/truck until completion of the return trip
and may continue outside the normal shift. Spring and Rajib destinations
and all dates/durations are illustrative; no owner data has been supplied.
Staged transport advances selected Rajib batch release dates without
extending the common deadline. Weather factors affect the Rajib move only.

Inventory: continuous-review fixed order quantity with one outstanding
order per item, configurable lead time and reorder point, no negative
stock. Feed and frames are treated as consumed when installed/issued.
If a shortage prevents a job, it may delay its successors. Blocking time
is categorized in priority order stock > shift > resources; categories
partition waiting time and are not separable causal estimates.

The animated Rajib movement is derived from the annual run, not a
separate transport run. Other annual operations are not drawn in the 3D
replay; its resource counters describe Rajib trips only. It includes
preparation delays via actual job release times.

Yield/loss and cost are editable sensitivity estimates, not measured
production or verified invoices. Initial stock cost is excluded; annual
fixed allocation rates are charged once per available truck/worker.
Annual utilization is over the full calendar horizon, so monthly busy
resource-hours are provided separately for peak analysis.
Stage 5 comparison still runs repeated transport-only experiments.
Annual replications and calibration/validation against owner data remain
the next step.

Checks: all six scenarios, 180 completed jobs, no overlapping individual
resource assignments, stock conservation, precedence, shift constraints,
waiting-time identity, actual Rajib replay, inventory-delay sensitivity
and same-seed reproducibility. Locally verified with an independent
event-calendar adapter because SimPy/Streamlit were unavailable in the
development environment. Run the included tests on your installed SimPy.
