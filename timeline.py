class SimulationTimeline:

    def __init__(self):

        self.events = []
        self.event_id = 0

    def add(
        self,
        time,
        event_type,
        vehicle_id=None,
        worker_ids=None,
        hive_ids=None,
        duration=0,
        origin=None,
        destination=None
    ):

        self.event_id += 1

        event = {
            "id": self.event_id,
            "time": float(time),
            "type": event_type,
            "vehicle_id": vehicle_id,
            "worker_ids": list(worker_ids or []),
            "hive_ids": list(hive_ids or []),
            "duration": float(duration),
            "origin": origin,
            "destination": destination
        }

        self.events.append(event)

        return event

    def export(self):

        return sorted(
            self.events,
            key=lambda event: (
                event["time"],
                event["id"]
            )
        )