"""Illustrative, editable calendar for a non-leap reference year, not owner data."""
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from math import isfinite

EPOCH=datetime(2027,1,1)
YEAR_MIN=365*24*60
DAY=1440


def stamp(value):
    """Convert an ISO date/time into elapsed minutes from the reference year's start."""
    if isinstance(value,(int,float)):return float(value)
    result=(datetime.fromisoformat(str(value))-EPOCH).total_seconds()/60
    return result


def date_label(minutes):
    return (EPOCH+timedelta(minutes=float(minutes))).strftime("%Y-%m-%d %H:%M")


@dataclass(frozen=True)
class TaskSpec:
    key:str
    name:str
    release:str
    deadline:str
    kind:str="work"
    duration_min:float=30
    duration_mode:float=45
    duration_max:float=60
    crew:int=2
    feed_per_hive:float=0
    frames_per_hive:int=0
    origin:str="Main Apiary"
    destination:str="Main Apiary"
    potential_yield_per_hive:float=0

    def validate(self):
        r,d=stamp(self.release),stamp(self.deadline)
        if not 0<=r<=d<YEAR_MIN:raise ValueError(self.name+": dates must be in 2027 with release <= deadline.")
        if self.kind not in ("work","move","harvest"):raise ValueError("Invalid task kind")
        if not 0<self.duration_min<=self.duration_mode<=self.duration_max:raise ValueError(self.name+": invalid duration distribution")
        if self.crew<1 or self.feed_per_hive<0 or self.frames_per_hive<0 or self.potential_yield_per_hive<0:raise ValueError("Negative task inputs")
        if int(self.crew)!=self.crew or int(self.frames_per_hive)!=self.frames_per_hive:raise ValueError("Crew and frames must be integers")
        if not all(isfinite(x) for x in (self.duration_min,self.duration_mode,self.duration_max,self.feed_per_hive,self.potential_yield_per_hive)):
            raise ValueError("Invalid task input")
        return self


def default_plan():
    # All dates, task times, consumption and yield targets are placeholders.
    return [
        TaskSpec("winter_check","Winter inspection","2027-01-10 08:00","2027-01-15 18:00",duration_min=25,duration_mode=35,duration_max=50),
        TaskSpec("spring_build","Spring feeding and build-up","2027-02-15 08:00","2027-02-18 18:00",duration_min=45,duration_mode=65,duration_max=90,feed_per_hive=1.2),
        TaskSpec("spring_prep","Spring frame preparation","2027-03-03 08:00","2027-03-04 18:00",duration_min=55,duration_mode=80,duration_max=110,frames_per_hive=2),
        TaskSpec("spring_move","Spring distribution","2027-03-05 06:00","2027-03-05 18:00",kind="move",origin="Main Apiary",destination="Spring site"),
        TaskSpec("spring_harvest","Spring honey harvest","2027-05-15 08:00","2027-05-20 18:00",kind="harvest",duration_min=75,duration_mode=105,duration_max=150,origin="Spring site",destination="Spring site",potential_yield_per_hive=6),
        TaskSpec("spring_return","Return from spring site","2027-05-22 06:00","2027-05-23 18:00",kind="move",origin="Spring site",destination="Main Apiary"),
        TaskSpec("summer_feed","Summer feeding","2027-07-15 08:00","2027-07-18 18:00",duration_min=40,duration_mode=60,duration_max=90,feed_per_hive=1.5),
        TaskSpec("autumn_prep","Autumn preparation","2027-10-14 08:00","2027-10-14 18:00",duration_min=65,duration_mode=90,duration_max=125,feed_per_hive=.5,frames_per_hive=1),
        TaskSpec("rajib_move","Move to Rajib","2027-10-15 06:00","2027-10-15 18:00",kind="move",origin="Main Apiary",destination="Rajib"),
        TaskSpec("rajib_harvest","Autumn honey harvest","2027-11-20 08:00","2027-11-25 18:00",kind="harvest",duration_min=65,duration_mode=95,duration_max=145,origin="Rajib",destination="Rajib",potential_yield_per_hive=4),
        TaskSpec("rajib_return","Return from Rajib","2027-11-27 06:00","2027-11-28 18:00",kind="move",origin="Rajib",destination="Main Apiary"),
        TaskSpec("winter_prep","Winter preparation","2027-12-01 08:00","2027-12-07 18:00",duration_min=45,duration_mode=70,duration_max=100,feed_per_hive=2),
    ]


def plan_rows(plan):
    return [asdict(x) for x in plan]
