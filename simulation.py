import simpy
import random
import statistics

from config import *
from entities import Hive
from resources import ApiaryResources
from timeline import SimulationTimeline


class ApiarySimulation:

    def __init__(self, seed=RANDOM_SEED):

        self.env = simpy.Environment()

        self.rng = random.Random(seed)

        self.resources = ApiaryResources(self.env)

        self.timeline = SimulationTimeline()

        self.hives = [
            Hive(i + 1)
            for i in range(TOTAL_HIVES)
        ]

        self.delivered_hives = 0
        self.completed_trips = 0

        self.logs = []

        self.waiting_times = []
        self.trip_times = []

        self.vehicle_busy_time = 0
        self.worker_busy_time = 0

        self.queue_length = 0
        self.max_queue_length = 0
        self.queue_area = 0
        self.last_queue_update = 0

        self.queue_history = []
        self.delivery_history = []

    def random_time(self, values):

        minimum, mode, maximum = values

        return self.rng.triangular(
            minimum,
            maximum,
            mode
        )

    def log(self, message):

        self.logs.append({
            "Time": round(self.env.now, 2),
            "Event": message
        })

    def add_event(
        self,
        event_type,
        vehicle=None,
        workers=None,
        batch=None,
        duration=0,
        origin=None,
        destination=None
    ):

        self.timeline.add(
            time=self.env.now,

            event_type=event_type,

            vehicle_id=(
                vehicle.id if vehicle else None
            ),

            worker_ids=[
                worker.id
                for worker in (workers or [])
            ],

            hive_ids=[
                hive.id
                for hive in (batch or [])
            ],

            duration=duration,

            origin=origin,

            destination=destination
        )

    def update_queue(self, change):

        now = self.env.now

        self.queue_area += (
            self.queue_length *
            (now - self.last_queue_update)
        )

        self.queue_length += change

        self.last_queue_update = now

        self.max_queue_length = max(
            self.max_queue_length,
            self.queue_length
        )

        self.queue_history.append({
            "Time": now,
            "Queue": self.queue_length
        })

    def transport_batch(self, batch):

        arrival_time = self.env.now

        # Waiting

        self.update_queue(1)

        self.add_event(
            "WAITING",
            batch=batch,
            origin=ORIGIN
        )

        vehicle = yield self.resources.vehicles.get()

        vehicle_start = self.env.now

        yield self.resources.workers.get(
            WORKERS_PER_TRIP
        )

        workers = self.resources.assign_workers(
            WORKERS_PER_TRIP
        )

        service_start = self.env.now

        self.update_queue(-1)

        self.waiting_times.append(
            service_start - arrival_time
        )

        # Random operation durations

        loading = self.random_time(LOADING_TIME)

        transport = self.random_time(TRANSPORT_TIME)

        unloading = self.random_time(UNLOADING_TIME)

        returning = self.random_time(RETURN_TIME)

        # Loading

        vehicle.status = "Loading"

        for hive in batch:

            hive.status = "Loading"

        self.log(
            f"Vehicle {vehicle.id} loading "
            f"{len(batch)} hives"
        )

        self.add_event(
            "LOADING_START",
            vehicle=vehicle,
            workers=workers,
            batch=batch,
            duration=loading,
            origin=ORIGIN
        )

        yield self.env.timeout(loading)

        self.add_event(
            "LOADING_END",
            vehicle=vehicle,
            workers=workers,
            batch=batch,
            origin=ORIGIN
        )

        # Transportation

        vehicle.status = "Transporting"

        for hive in batch:

            hive.status = "Transporting"

        self.log(
            f"Vehicle {vehicle.id} moving to Rajib"
        )

        self.add_event(
            "TRANSPORT_START",
            vehicle=vehicle,
            workers=workers,
            batch=batch,
            duration=transport,
            origin=ORIGIN,
            destination=DESTINATION
        )

        yield self.env.timeout(transport)

        self.add_event(
            "TRANSPORT_END",
            vehicle=vehicle,
            workers=workers,
            batch=batch,
            destination=DESTINATION
        )

        # Unloading

        vehicle.status = "Unloading"

        for hive in batch:

            hive.status = "Unloading"

        self.log(
            f"Vehicle {vehicle.id} unloading"
        )

        self.add_event(
            "UNLOADING_START",
            vehicle=vehicle,
            workers=workers,
            batch=batch,
            duration=unloading,
            destination=DESTINATION
        )

        yield self.env.timeout(unloading)

        for hive in batch:

            hive.location = DESTINATION

            hive.status = "Delivered"

            hive.arrival_time = self.env.now

        self.delivered_hives += len(batch)

        self.delivery_history.append({
            "Time": self.env.now,
            "Delivered": self.delivered_hives
        })

        self.log(
            f"Vehicle {vehicle.id} delivered "
            f"{len(batch)} hives"
        )

        self.add_event(
            "UNLOADING_END",
            vehicle=vehicle,
            workers=workers,
            batch=batch,
            destination=DESTINATION
        )

        # Returning

        vehicle.status = "Returning"

        self.add_event(
            "RETURN_START",
            vehicle=vehicle,
            workers=workers,
            duration=returning,
            origin=DESTINATION,
            destination=ORIGIN
        )

        yield self.env.timeout(returning)

        trip_end = self.env.now

        self.vehicle_busy_time += (
            trip_end - vehicle_start
        )

        self.worker_busy_time += (
            (trip_end - service_start)
            * WORKERS_PER_TRIP
        )

        self.trip_times.append(
            trip_end - service_start
        )

        vehicle.trips += 1

        self.completed_trips += 1

        vehicle.status = "Available"

        self.add_event(
            "RETURN_END",
            vehicle=vehicle,
            workers=workers,
            destination=ORIGIN
        )

        self.resources.release_workers(workers)

        yield self.resources.workers.put(
            WORKERS_PER_TRIP
        )

        yield self.resources.vehicles.put(vehicle)

        self.log(
            f"Vehicle {vehicle.id} available again"
        )

    def run(self):

        if WORKERS_PER_TRIP > TOTAL_WORKERS:
            raise ValueError("Insufficient workers")

        if TOTAL_HIVES <= 0 or TOTAL_VEHICLES <= 0:
            raise ValueError("Invalid simulation settings")

        self.log("Simulation started")

        self.add_event("SIMULATION_START")

        self.delivery_history.append({
            "Time": 0,
            "Delivered": 0
        })

        for i in range(
            0,
            TOTAL_HIVES,
            VEHICLE_CAPACITY
        ):

            batch = self.hives[
                i:i + VEHICLE_CAPACITY
            ]

            self.env.process(
                self.transport_batch(batch)
            )

        self.env.run()

        total_time = self.env.now

        self.update_queue(0)

        vehicle_utilization = (
            self.vehicle_busy_time /
            (TOTAL_VEHICLES * total_time)
        ) * 100

        worker_utilization = (
            self.worker_busy_time /
            (TOTAL_WORKERS * total_time)
        ) * 100

        average_queue = (
            self.queue_area / total_time
        )

        on_time_hives = sum(
            hive.arrival_time is not None
            and hive.arrival_time <= DEADLINE
            for hive in self.hives
        )

        last_delivery = max(
            hive.arrival_time
            for hive in self.hives
        )

        self.log("Simulation completed")

        self.add_event("SIMULATION_END")

        return {

            "total_hives": TOTAL_HIVES,

            "delivered_hives": self.delivered_hives,

            "completed_trips": self.completed_trips,

            "total_time": total_time,

            "last_delivery": last_delivery,

            "on_time_hives": on_time_hives,

            "late_hives": TOTAL_HIVES - on_time_hives,

            "average_waiting": statistics.mean(
                self.waiting_times
            ),

            "max_waiting": max(
                self.waiting_times
            ),

            "average_trip_time": statistics.mean(
                self.trip_times
            ),

            "trip_std": statistics.pstdev(
                self.trip_times
            ),

            "average_queue": average_queue,

            "max_queue": self.max_queue_length,

            "vehicle_utilization": vehicle_utilization,

            "worker_utilization": worker_utilization,

            "queue_history": self.queue_history,

            "delivery_history": self.delivery_history,

            "logs": self.logs,

            "timeline": self.timeline.export()
        }