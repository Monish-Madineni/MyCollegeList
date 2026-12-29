"""Ownership-checked exports from either kind of private list."""
import csv
from io import StringIO, BytesIO
from xml.sax.saxutils import escape
from fastapi import HTTPException, Response
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, LongTable, TableStyle
import catalog
import plans
from discussions import connection

COLUMNS=["No.","Code","Institution","Location","Branch","Branch name","Phase","Category","Seats","Closing rank","Fee INR"]
NOTE="Planning only. Historical ranks do not guarantee admission. Fees are undated historical figures. A dash means unavailable."


def safe(value):
    value=str(value)
    return "'"+value if value.lstrip().startswith(("=","+","-","@")) and value!="-" else value


def export_rows(uid,kind,pid):
    with connection() as db:
        if kind=="plans":
            plan,entries=plans.get_plan(db,uid,pid)
            rows=[]
            for n,item in enumerate(entries,1):
                r=plans.choices(item)
                cat="SC-I" if r["phase"]!=3 and r["caste"]=="SC" else r["caste"]
                rows.append([n,r["inst_code"],r["inst_name"],r["place"],r["branch"],r["branch_name"],
                             catalog.PHASES[r["phase"]],cat,r["gender"],r["rank"],r["fee"]])
        elif kind=="shortlists":
            plan=db.execute("SELECT name FROM counselling_lists WHERE account_id=? AND id=?",(uid,pid)).fetchone()
            if not plan:
                raise HTTPException(404,"List not found.")
            rows=[]
            for r in db.execute("SELECT * FROM counselling_choices WHERE list_id=? ORDER BY position",(pid,)).fetchall():
                c=catalog.directory().get(r["college"],{})
                rows.append([r["position"],r["college"],c.get("inst_name"),c.get("place")]+[None]*7)
        else:
            raise HTTPException(404,"Unknown list type.")
    return plan["name"],[[str(x) if x is not None else "-" for x in row] for row in rows]


def render(request,templates,kind,pid,fmt):
    name,rows=export_rows(plans.owner(request),kind,pid)
    headers={"Cache-Control":"private, no-store","X-Robots-Tag":"noindex"}
    if fmt=="print":
        return templates.TemplateResponse(request,"print.html",dict(title=name,cols=COLUMNS,rows=rows,note=NOTE),headers=headers)
    headers["Content-Disposition"]=f'attachment; filename="{kind}-{pid}.{fmt}"'
    if fmt=="csv":
        output=StringIO(newline="")
        writer=csv.writer(output)
        writer.writerow(COLUMNS)
        writer.writerows([safe(x) for x in row] for row in rows)
        writer.writerow([NOTE]+[""]*(len(COLUMNS)-1))
        return Response(output.getvalue().encode("utf-8-sig"),media_type="text/csv",headers=headers)
    output=BytesIO()
    doc=SimpleDocTemplate(output,pagesize=landscape(A4),leftMargin=26,rightMargin=26,topMargin=32,bottomMargin=32)
    styles=getSampleStyleSheet()
    data=[[Paragraph(escape(x),styles["BodyText"]) for x in row] for row in [COLUMNS]+rows]
    table=LongTable(data,colWidths=[34,60,144,83,55,117,81,54,50,55,45],repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),"#d5fa78"),("VALIGN",(0,0),(-1,-1),"TOP"),
                               ("LINEBELOW",(0,0),(-1,-1),0.4,"#b4c4ba")]))
    doc.build([Paragraph("MyCollegeList preferences",styles["Heading1"]),Paragraph(NOTE,styles["BodyText"]),table])
    return Response(output.getvalue(),media_type="application/pdf",headers=headers)
