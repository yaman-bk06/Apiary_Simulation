import simpy

from config import *
from entities import Vehicle, Worker


class ApiaryResources:

    def __init__(self, env):

        self.env = env

        self.vehicles = simpy.Store(
            env,
            capacity=TOTAL_VEHICLES
        )

        self.workers = simpy.Container(
            env,
            capacity=TOTAL_WORKERS,
            init=TOTAL_WORKERS
        )

        self.worker_list = [
            Worker(i + 1)
            for i in range(TOTAL_WORKERS)
        ]

        self.available_workers = self.worker_list.copy()

        self.vehicle_list = []

        for i in range(TOTAL_VEHICLES):

            vehicle = Vehicle(
                id=i + 1,
                capacity=VEHICLE_CAPACITY
            )

            self.vehicle_list.append(vehicle)

            self.vehicles.put(vehicle)

    def assign_workers(self, count):

        selected_workers = self.available_workers[:count]

        if len(selected_workers) != count:
            raise RuntimeError("Not enough available workers")

        self.available_workers = self.available_workers[count:]

        for worker in selected_workers:
            worker.status = "Busy"

        return selected_workers

    def release_workers(self, workers):

        for worker in workers:

            worker.status = "Available"

            self.available_workers.append(worker)