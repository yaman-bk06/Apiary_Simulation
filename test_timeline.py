import json

from simulation import ApiarySimulation


simulation = ApiarySimulation(seed=42)

results = simulation.run()

events = results["timeline"]

print("=" * 50)

print("SIMULATION TIMELINE TEST")

print("=" * 50)

print("Delivered Hives:", results["delivered_hives"])

print("Completed Trips:", results["completed_trips"])

print("Total Events:", len(events))

print("Total Time:", round(results["total_time"], 2))

print("=" * 50)

for event in events[:20]:

    print(
        json.dumps(
            event,
            indent=4
        )
    )

with open(
    "simulation_timeline.json",
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        events,
        file,
        indent=4
    )

print("=" * 50)

print("Timeline exported successfully")