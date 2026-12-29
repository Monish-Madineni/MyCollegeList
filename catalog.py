"""Read-only admissions repository shared by comparisons and private planning."""
from functools import lru_cache
from contextlib import closing
from pathlib import Path
import sqlite3
from fastapi import HTTPException

TABLES = {1:"courses_phase1",2:"courses_phase2",3:"courses",4:"courses_2025_final"}
PHASES = {1:"Phase 1 · 2025",2:"Phase 2 · 2025",4:"Final · 2025",3:"Final · year unconfirmed"}
CATEGORIES = ["OC","BC_A","BC_B","BC_C","BC_D","BC_E","SC","SC_II","SC_III","ST","EWS"]
SEATS = {"BOY":"Boys","GIRL":"Girls"}


@lru_cache(maxsize=1)
def directory():
    with closing(sqlite3.connect(Path(__file__).with_name("admissions.db").as_uri()+"?mode=ro",uri=True)) as db:
        db.row_factory = sqlite3.Row
        return {r["inst_code"]:dict(r) for r in db.execute("SELECT * FROM colleges ORDER BY inst_code")}


@lru_cache(maxsize=4)
def snapshot(phase):
    if phase not in TABLES:
        raise HTTPException(422,"Select an available phase.")
    with closing(sqlite3.connect(Path(__file__).with_name("admissions.db").as_uri()+"?mode=ro",uri=True)) as db:
        db.row_factory = sqlite3.Row
        data={}
        for r in db.execute("SELECT * FROM "+TABLES[phase]+" WHERE branch_code != '' ORDER BY branch_code"):
            data.setdefault(r["inst_code"],{})[r["branch_code"]]=dict(r)
        return data


def lookup(code,branch,phase,caste,gender):
    if code not in directory() or caste not in CATEGORIES or gender not in SEATS:
        raise HTTPException(422,"Check the college, category and seat group.")
    courses=snapshot(phase).get(code,{})
    row=courses.get(branch,{})
    info=directory()[code].copy()
    if courses and phase!=3:
        meta=next(iter(courses.values()))
        info.update(coed=meta["campus"],type=meta["kind"],affiliation=meta["university"])
    return dict(info, available=list(courses),branch=branch,branch_name=row.get("branch_name"),
                rank=row.get(caste.lower()+gender[0].lower()),fee=row.get("fee"),
                phase=phase,caste=caste,gender=gender)
