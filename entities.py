from dataclasses import dataclass


@dataclass
class Hive:
    id: int
    location: str = "Main Apiary"
    status: str = "Waiting"
    arrival_time: float = None


@dataclass
class Vehicle:
    id: int
    capacity: int
    status: str = "Available"
    trips: int = 0


@dataclass
class Worker:
    id: int
    status: str = "Available"