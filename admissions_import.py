"""Build a new admissions snapshot from official PDFs, never update the source."""
from pathlib import Path
import sqlite3
import hashlib
import re
import sys

FILES = ["TGEAPCET_2025_LASTRANKS_FirstPhase", "TGEAPCET_2025_LASTRANKS_SecondPhase",
         "TGEAPCET_2025_FINALPHASE_LASTRANKS"]
TABLES = ["courses_phase1", "courses_phase2", "courses_2025_final"]
TOTALS = [942, 960, 951]
EXTRA = set("ANUG AURC AURH AURK ESUT ESUTSF GKEM JNTSSF PUCE SKEC SUCE TUCE".split()) | {"JNTHM T","KUEWS F","MGUNS F"}

def parse(s):
    for page in s.split('Affiliated To')[1:]:
        body=page.split('TGEAPCET')[0]
        start=0
        for m in re.finditer(r'((?:(?:NA|\d+)\s+){22})([^\n]+)\n',body):
            raw=' '.join(body[start:m.start()].split())
            start=m.end()
            yield raw,m[1].split(),m[2].strip()

def records(s):
 for raw,ranks,aff in parse(s):
    left,sex,rest=re.split(' (COED|GIRLS) ',raw)
    typ,branch,name=rest.split(' ',2)
    code=left.split()[0]
    if code in ['JNTHM','KUEWS','MGUNS']:code=' '.join(left.split()[:2])
    yield (code,branch),[None if x=='NA' else int(x) for x in ranks],left[len(code)+1:],sex,typ,name,aff

def build(directory, target):
    from pypdf import PdfReader
    if target.exists():
        raise ValueError("Choose a new file")
    with sqlite3.connect("file:database.db?mode=ro", uri=True) as original, sqlite3.connect(target) as db:
        original.backup(db)
        db.execute("CREATE TABLE sources (phase TEXT PRIMARY KEY, digest TEXT, total INTEGER)")
        db.execute("CREATE TABLE courses_2025_final AS SELECT * FROM courses WHERE 0")
        db.execute("CREATE UNIQUE INDEX final_key ON courses_2025_final(inst_code,branch_code)")
        for i, (file,table,total) in enumerate(zip(FILES,TABLES,TOTALS)):
            pdf=directory/(file+".pdf")
            text="\n".join(page.extract_text() for page in PdfReader(pdf).pages)+"\n"
            ingest(db,i,text,hashlib.sha256(pdf.read_bytes()).hexdigest())
        audit(db)


def ingest(db,i,text,digest):
    table, total = TABLES[i], TOTALS[i]
    rows=list(records(text))
    if len(rows)!=total or len({r[0] for r in rows})!=total:
        raise ValueError("Unexpected row count or duplicates")
    db.execute("INSERT INTO sources VALUES (?,?,?)",(FILES[i],digest,total))
    for col in ["sc_iib","sc_iig","sc_iiib","sc_iiig"]:
        db.execute(f"ALTER TABLE {table} ADD COLUMN {col} INTEGER")
    for col in ["campus","university","kind"]:
        db.execute(f"ALTER TABLE {table} ADD COLUMN {col} TEXT")
    for (code,branch),ranks,left,sex,kind,name,aff in rows:
        if code in EXTRA:
            left=left.replace("MAHABUBNAG AR","MAHABUBNAGAR").replace("MAHABUBNAGA R","MAHABUBNAGAR")
            title,place,dist=left.rsplit(" ",2)
            db.execute("INSERT OR IGNORE INTO colleges VALUES (?,?,?,?,?,?,NULL,?)",
                       (code,title,place,dist,sex,kind,aff))
        base=ranks[:14]+ranks[18:]
        if i==2:
            values=[code,branch,name]+base+[None]+ranks[14:18]+[sex,aff,kind]
            db.execute(f"INSERT INTO {table} VALUES ("+",".join("?" for _ in values)+")",values)
        else:
            row=db.execute(f"SELECT * FROM {table} WHERE inst_code=? AND branch_code=?",(code,branch)).fetchone()
            if not row or list(row[3:21])!=base:
                raise ValueError((table,code,branch))
            db.execute(f"UPDATE {table} SET sc_iib=?,sc_iig=?,sc_iiib=?,sc_iiig=?,campus=?,university=?,kind=? WHERE inst_code=? AND branch_code=?",
                       (*ranks[14:18],sex,aff,kind,code,branch))
        if not db.execute("SELECT 1 FROM colleges WHERE inst_code=?",(code,)).fetchone():
            raise ValueError(code)
    db.execute(f"CREATE INDEX {table}_branch ON {table}(branch_code,inst_code)")


def audit(db):
    for table,total in zip(TABLES+["courses"],TOTALS+[961]):
        rows=db.execute(f"SELECT a.* FROM {table} a JOIN colleges USING(inst_code) WHERE branch_code!=''").fetchall()
        if len(rows)!=total or len({r[:2] for r in rows})!=total:
            raise ValueError(table)
        print(table,len(rows),"missing",sum(x is None for r in rows for x in r[3:21]+r[22:26]))
    print(db.execute("SELECT COUNT(*) FROM colleges").fetchone()[0],"institutions")


if __name__=="__main__":
    if len(sys.argv)==3:
        build(Path(sys.argv[1]),Path(sys.argv[2]))
    else:
        audit(sqlite3.connect("file:admissions.db?mode=ro",uri=True))
