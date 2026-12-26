from typing import Annotated, Literal
from urllib.parse import quote, urlencode
from fastapi import Depends, FastAPI, HTTPException, Query, Request,Form
from sqlmodel import Field, Session, SQLModel, create_engine, select
from pydantic import BaseModel
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from rapidfuzz import fuzz, process
import os
import discussions
import counselling
import student_accounts
from fastapi.staticfiles import StaticFiles

app = FastAPI()
app.include_router(student_accounts.router)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def page_account(request: Request):
    if not hasattr(request.state, "account"):
        request.state.account = student_accounts.current_account(request)
    return request.state.account


def navigation_context(request: Request):
    path = request.url.path
    if request.method == "POST":
        path = "/smart_search/" if path == "/smart_search_results" else "/search/"
    elif request.url.query:
        path += "?" + request.url.query
    return {
        "account": page_account(request),
        "google_enabled": student_accounts.google_enabled(),
        "account_path": path,
    }


@app.middleware("http")
async def protect_account_pages(request: Request, call_next):
    response = await call_next(request)
    if response.headers.get("content-type", "").startswith("text/html"):
        response.headers.add_vary_header("Cookie")
        if student_accounts.SESSION_COOKIE in request.cookies:
            response.headers["Cache-Control"] = "private, no-store"
    return response


templates = Jinja2Templates(
    directory=os.path.join(BASE_DIR, "templates"),
    context_processors=[navigation_context],
)

course_types=["CSE", "ECE", "EEE", "MEC", "CIV", "INF", "CSM", "CSD", "CSO", "CSC", "CSA", "CSB", "CSG", "CSN", "AIM", "AI", "AID", "CSW", "ECM", "ECI", "EIE", "CHE", "MET", "CME", "MIN", "MTE", "MCT", "MMS", "BME", "BSE", "AGR", "BIO", "PHE", "AUT", "ANE", "DRG", "EVL", "CIC", "CIC", "FDT", "DTD", "PLG", "GEO", "TEX"]
caste_types=["OC","BC_A","BC_B","BC_C","BC_D","BC_E","ST","SC","EWS"]
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/search/")
def homepage(request: Request):

    return templates.TemplateResponse(
        request,
        "search.html",
        {
            "request": request,
            "course_types": course_types,
            "caste_types": caste_types,
            "results": []
        }
    )

@app.get("/smart_search/")
def homepage(request: Request):

    return templates.TemplateResponse(
        request,
        "smartsearch.html",
        {
            "request": request,
            "course_types": course_types,
            "caste_types": caste_types,
            "results": []
        }
    )
class Colleges(SQLModel, table=True):
    __tablename__='colleges'
    inst_code: str| None= Field(default=None,primary_key=True)
    inst_name: str| None= None
    place: str| None= None
    dist_code: str| None= None
    coed: str| None= None
    type: str| None = None
    estab: str| None= None
    affiliation: str| None
class Courses_LastRank(SQLModel, table=True):
    __tablename__='courses'
    inst_code: str| None = Field(default=None,primary_key=True)
    branch_code: str| None = Field(default= None,primary_key=True)
    branch_name: str| None= None
    ocb: int| None= None
    ocg: int| None= None
    bc_ab: int| None= None
    bc_ag: int| None= None
    bc_bb: int| None= None
    bc_bg: int| None= None
    bc_cb: int| None= None
    bc_cg: int| None= None
    bc_db: int| None= None
    bc_dg: int| None= None
    bc_eb: int| None= None
    bc_eg: int| None= None
    scb: int| None= None
    scg: int| None= None
    stb: int| None= None
    stg: int| None= None
    ewsb: int| None= None
    ewsg: int| None= None
    fee: int| None= None
class Courses_phase1(SQLModel, table=True):
    __tablename__='courses_phase1'
    inst_code: str| None = Field(default=None,primary_key=True)
    branch_code: str| None = Field(default= None,primary_key=True)
    branch_name: str| None= None
    ocb: int| None= None
    ocg: int| None= None
    bc_ab: int| None= None
    bc_ag: int| None= None
    bc_bb: int| None= None
    bc_bg: int| None= None
    bc_cb: int| None= None
    bc_cg: int| None= None
    bc_db: int| None= None
    bc_dg: int| None= None
    bc_eb: int| None= None
    bc_eg: int| None= None
    scb: int| None= None
    scg: int| None= None
    stb: int| None= None
    stg: int| None= None
    ewsb: int| None= None
    ewsg: int| None= None
    fee: int| None= None
class Courses_phase2(SQLModel, table=True):
    __tablename__='courses_phase2'
    inst_code: str| None = Field(default=None,primary_key=True)
    branch_code: str| None = Field(default= None,primary_key=True)
    branch_name: str| None= None
    ocb: int| None= None
    ocg: int| None= None
    bc_ab: int| None= None
    bc_ag: int| None= None
    bc_bb: int| None= None
    bc_bg: int| None= None
    bc_cb: int| None= None
    bc_cg: int| None= None
    bc_db: int| None= None
    bc_dg: int| None= None
    bc_eb: int| None= None
    bc_eg: int| None= None
    scb: int| None= None
    scg: int| None= None
    stb: int| None= None
    stg: int| None= None
    ewsb: int| None= None
    ewsg: int| None= None
    fee: int| None= None

DATABASE_URL = "sqlite:///database.db"

engine = create_engine(
    DATABASE_URL,
    echo=True,
    connect_args={"check_same_thread": False}
)

SQLModel.metadata.create_all(engine)
student_accounts.initialize()
discussions.initialize()
counselling.initialize()
def get_session():
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]

def college_suggestion_items(session: Session, search_text: str, limit: int = 6):
    normalized_search = search_text.strip()
    if not normalized_search:
        return []

    colleges = session.exec(select(Colleges)).all()
    choices = {
        f"{college.inst_code or ''} {college.inst_name or ''}".strip(): college
        for college in colleges
    }

    direct_matches = [
        college for college in colleges
        if normalized_search.casefold() in (college.inst_code or "").casefold()
        or normalized_search.casefold() in (college.inst_name or "").casefold()
    ]
    fuzzy_matches = [
        choices[match_text]
        for match_text, score, _ in process.extract(
            normalized_search,
            choices.keys(),
            scorer=fuzz.WRatio,
            limit=limit * 3
        )
        if score >= 55
    ]

    suggestions = []
    seen_codes = set()
    for college in direct_matches + fuzzy_matches:
        if not college.inst_code or college.inst_code in seen_codes:
            continue
        seen_codes.add(college.inst_code)
        suggestions.append({
            "inst_code": college.inst_code,
            "inst_name": college.inst_name,
            "url": f"/colleges/{college.inst_code}"
        })
        if len(suggestions) == limit:
            break
    return suggestions

@app.get("/college_suggestions")
def college_suggestions(session: SessionDep, q: str = Query("")):
    return {"results": college_suggestion_items(session, q)}

@app.get("/college_search")
def college_search(session: SessionDep, q: str = Query("")):
    search_text = q.strip()
    if not search_text:
        return RedirectResponse(url="/", status_code=303)

    suggestions = college_suggestion_items(session, search_text, limit=1)
    if suggestions:
        return RedirectResponse(url=suggestions[0]["url"], status_code=303)

    return RedirectResponse(url="/search/", status_code=303)

class CollegeFilter(BaseModel):
    #colleges table
    include_places: list[str]| None=None
    exclude_places: list[str]| None=None
    coed: str| None=None
    include_dist_codes: list[str]| None=None
    exclude_dist_codes: list[str]| None=None
    include_college_types: list[str]| None=None
    exclude_college_types: list[str]| None=None
    
    #courses table
    caste: str| None=None
    courses: list[str]| None=None
    lower_rank: int| None= None
    upper_rank: int| None= None
    fee_lower: int| None= None
    fee_upper: int| None= None
    gender: str| None=None
    phase: int| None=None

def db_querying(session: Session, filters: CollegeFilter):
    if filters.phase==1:
        course_table=Courses_phase1
    elif filters.phase==2:
        course_table=Courses_phase2
    else:
        course_table=Courses_LastRank

    statement=(select(Colleges,course_table).join(course_table,Colleges.inst_code==course_table.inst_code))

    if filters.caste:
        caste_type=filters.caste
    else:
        caste_type="ocb"

    caste_column=getattr(course_table,caste_type)

    if filters.upper_rank==112345678:
        safe_statement = statement.where(caste_column < filters.lower_rank).order_by(caste_column.desc()).limit(5)
        if filters.courses:
            safe_statement=safe_statement.where(course_table.branch_code.in_(filters.courses))
        if caste_type[-1]=='b':
            safe_statement=safe_statement.where(Colleges.coed=='COED')
        safe_results = session.exec(safe_statement).all()

        safe_results.reverse()
        normal_statement = statement.where(caste_column >= filters.lower_rank)
        if filters.courses:
            normal_statement=normal_statement.where(course_table.branch_code.in_(filters.courses))

        if filters.upper_rank is not None:
            normal_statement = normal_statement.where(caste_column <= filters.upper_rank)
        if caste_type[-1]=='b':
            normal_statement=normal_statement.where(Colleges.coed=='COED')
        normal_statement = normal_statement.order_by(caste_column.asc())
        normal_results = session.exec(normal_statement).all()

        results = safe_results + normal_results

        response=[]
        
        for college, course in results:
            response.append({
                "college": college.inst_name,
                "course": course.branch_name,
                "last_rank": getattr(course,caste_type),
                "inst_code": college.inst_code
            })
        return response
    else:

        # COURSE FILTERS
        if filters.lower_rank==None:
            filters.lower_rank=0
        if filters.upper_rank==None:
            filters.upper_rank=10000

        if filters.courses:
            statement=statement.where(course_table.branch_code.in_(filters.courses))

        if filters.lower_rank is not None:
            statement=statement.where(caste_column>=filters.lower_rank)
        if filters.upper_rank is not None:
            statement=statement.where(caste_column<=filters.upper_rank)
        if caste_type[-1]=='b':
            statement=statement.where(Colleges.coed=='COED')
        
        #   COLLEGE FILTERS

        if filters.include_dist_codes:
            statement=statement.where(Colleges.dist_code.in_(filters.include_dist_codes))
        if filters.exclude_dist_codes:
            statement=statement.where(Colleges.dist_code.notin_(filters.exclude_dist_codes))
        if filters.include_places:
            statement=statement.where(Colleges.place.in_(filters.include_places))
        if filters.exclude_places:
            statement=statement.where(Colleges.place.notin_(filters.exclude_places))
        if filters.coed:
            statement=statement.where(Colleges.coed==filters.coed)
        if filters.include_college_types:
            statement=statement.where(Colleges.type.in_(filters.include_college_types))
        if filters.exclude_college_types:
            statement=statement.where(Colleges.type.notin_(filters.exclude_college_types))
        statement = statement.order_by(caste_column.asc())

        results=session.exec(statement).all()
        response = []

        
        for college, course in results:
            response.append({
                "college": college.inst_name,
                "course": course.branch_name,
                "last_rank": getattr(course,caste_type),
                "inst_code": college.inst_code
            })
        return response
@app.get("/")
def homepage(request: Request ):
    return templates.TemplateResponse(
        request,
        "home.html",
        {"request": request}
    )

@app.post("/search_results")
def read_colleges( session: SessionDep,request: Request,courses: list[str] = Form(None),caste: str = Form(None),lower_rank: int = Form(None),upper_rank: int = Form(None),gender: str=Form(None),phase: int = Form(None)):
    caste=caste or "OC"
    gender=gender or "BOYS"
    lower_rank=lower_rank or 0
    upper_rank=upper_rank or 10000
    courses=courses or ["CSE"]
    phase=phase or 3
    filters = CollegeFilter(
        courses=courses,
        caste=(caste+gender[0]).lower(),
        lower_rank=lower_rank,
        upper_rank=upper_rank,
        phase=phase
    )

    response=db_querying(session,filters)

    return templates.TemplateResponse(
        request,
        "search.html",
        {"request": request, "course_types": course_types, "caste_types": caste_types,"selected_courses":courses,"selected_caste":caste,"selected_gender":gender,"selected_lowerrank":lower_rank,"selected_upperrank":upper_rank,"selected_phase":phase, "results": response }
    )

@app.post("/smart_search_results")
def read_colleges( session: SessionDep,request: Request,courses: list[str] = Form(None),caste: str = Form(None),user_rank: int = Form(None),gender: str=Form(None),phase: int = Form(None)):
    caste=caste or "OC"
    gender=gender or "BOYS"
    user_rank=user_rank or 0
    courses=courses or ["CSE"]
    phase=phase or 3
    filters = CollegeFilter(
        courses=courses,
        caste=(caste+gender[0]).lower(),
        lower_rank=user_rank,
        upper_rank=112345678,
        phase=phase
    )

    response=db_querying(session,filters)

    return templates.TemplateResponse(
        request,
        "smartsearch.html",
        {"request": request, "course_types": course_types, "caste_types": caste_types,"selected_courses":courses,"selected_caste":caste,"selected_gender":gender,"selected_userrank":user_rank,"selected_phase":phase, "results": response }
    )

@app.get("/profile")
def student_profile(request: Request):
    account = page_account(request)
    if account is None:
        return RedirectResponse("/auth/google?next_path=/profile" if student_accounts.google_enabled() else "/", status_code=303)
    posts, replies = discussions.profile_activity(account["id"])
    return templates.TemplateResponse(request, "profile.html", {"posts": posts, "replies": replies})


@app.get("/counselling")
def counselling_page(request: Request, session: SessionDep, list_id: int | None = None,
                     notice: str = ""):
    account = page_account(request)
    if account is None:
        return RedirectResponse("/auth/google?next_path=/counselling" if student_accounts.google_enabled() else "/", status_code=303)
    lists = counselling.lists_for(account["id"])
    selected = next((item for item in lists if item["id"] == list_id), None) if list_id is not None else next(iter(lists), None)
    if list_id is not None and selected is None:
        raise HTTPException(404, "Counselling list not found.")
    codes = counselling.choices_for(account["id"], selected["id"]) if selected else []
    colleges = session.exec(select(Colleges).order_by(Colleges.inst_name)).all() if selected else []
    directory = {item.inst_code: item for item in colleges}
    return templates.TemplateResponse(request, "counselling.html", {
        "lists": lists, "selected": selected, "codes": codes, "directory": directory, "notice": notice,
    })


def list_redirect(list_id: int, notice: str = "", anchor: str = ""):
    query = urlencode({"list_id": list_id, "notice": notice})
    return RedirectResponse(f"/counselling?{query}{anchor}", status_code=303)


def valid_college_code(session, code: str):
    college = session.get(Colleges, code.strip().upper())
    if college is None:
        raise HTTPException(404, "College not found.")
    return college.inst_code


@app.post("/counselling")
def new_list(request: Request, session: SessionDep, token: Annotated[str, Form(max_length=64)],
             name: Annotated[str, Form(max_length=60)], college: Annotated[str, Form()] = ""):
    account = student_accounts.require_account(request, token)
    code = valid_college_code(session, college) if college else None
    return list_redirect(counselling.create_list(account["id"], name, code), "created")


@app.post("/counselling/{list_id}")
def update_list(request: Request, session: SessionDep, list_id: int,
                token: Annotated[str, Form(max_length=64)],
                action: Annotated[Literal["rename", "delete", "add", "up", "down", "move", "remove"], Form()],
                name: Annotated[str, Form(max_length=60)] = "", college: Annotated[str, Form()] = "",
                position: Annotated[int | None, Form()] = None):
    owner = student_accounts.require_account(request, token)["id"]
    if action == "delete":
        with counselling.edit_list(owner, list_id) as db:
            db.execute("DELETE FROM counselling_lists WHERE id = ?", (list_id,))
        return RedirectResponse("/counselling?notice=deleted", status_code=303)
    if action == "rename":
        with counselling.edit_list(owner, list_id) as db:
            db.execute("UPDATE counselling_lists SET name = ? WHERE id = ?",
                       (discussions.required_text(name, "a list name"), list_id))
        return list_redirect(list_id, "renamed")
    if action == "add":
        code = valid_college_code(session, college)
        added = counselling.add_college(owner, list_id, code)
        return list_redirect(list_id, "added" if added else "duplicate", "#choice-" + quote(code, safe=""))
    counselling.change_choice(owner, list_id, college, action, position)
    return list_redirect(list_id, "removed" if action == "remove" else "moved",
                         "" if action == "remove" else "#choice-" + quote(college, safe=""))


@app.get("/colleges/{inst_code}")
def particular_college(
    session: SessionDep, request: Request, inst_code: str, phase: int = 3,
    tab: Literal["cutoffs", "discussions"] = "cutoffs", thread: int | None = None,
    sort: Literal["new", "top", "active"] = "new",
):
    if phase == 1:
        course_table = Courses_phase1
    elif phase == 2:
        course_table = Courses_phase2
    else:
        course_table = Courses_LastRank

    college = session.get(Colleges, inst_code)
    results = []
    branch_fees = {}
    college_fee = None
    if college:
        results = session.exec(
            select(course_table).where(course_table.inst_code == inst_code)
        ).all()
        fee_courses = results if course_table is Courses_LastRank else session.exec(
            select(Courses_LastRank).where(Courses_LastRank.inst_code == inst_code)
        ).all()
        branch_fees = {course.branch_code: course.fee for course in fee_courses}
        fee_values = set(branch_fees.values())
        if len(fee_values) == 1 and None not in fee_values and all(
            course.branch_code in branch_fees for course in results
        ):
            college_fee = next(iter(fee_values))

    context = {
        "college": college,
        "results": results,
        "selected_phase": phase,
        "college_fee": college_fee,
        "branch_fees": branch_fees,
        "college_tab": tab,
    }
    if college and page_account(request):
        context["saved_lists"] = counselling.lists_for(page_account(request)["id"], inst_code)
    if tab == "discussions":
        if college is None:
            raise HTTPException(404, "College not found.")
        account = page_account(request)
        context["discussion_sort"] = sort
        account_id = account["id"] if account else None
        if thread is None:
            context["questions"] = discussions.questions_for(inst_code, account_id, sort)
        else:
            context["question"], context["replies"] = discussions.read_question(inst_code, thread, account_id)

    response = templates.TemplateResponse(
        request,
        "college.html",
        context,
    )
    if tab == "discussions":
        response.headers["Cache-Control"] = "private, no-store"
    return response


def discussion_redirect(inst_code: str, phase: int, thread: int | None, anchor: str = "", sort: str = "new"):
    query = {"phase": phase, "tab": "discussions", "sort": sort}
    if thread is not None:
        query["thread"] = thread
    return RedirectResponse(f"/colleges/{quote(inst_code, safe='')}?{urlencode(query)}{anchor}", status_code=303)


@app.post("/colleges/{inst_code}/discussions")
def create_question(
    session: SessionDep, request: Request, inst_code: str,
    title: Annotated[str, Form(max_length=140)],
    body: Annotated[str, Form(max_length=4000)],
    token: Annotated[str, Form(max_length=64)],
    phase: int = 3,
):
    account = student_accounts.require_account(request, token)
    if session.get(Colleges, inst_code) is None:
        raise HTTPException(404, "College not found.")
    question_id = discussions.add_question(inst_code, account, title, body)
    return discussion_redirect(inst_code, phase, question_id)


@app.post("/colleges/{inst_code}/discussions/{question_id}/replies")
def create_reply(
    request: Request, inst_code: str, question_id: int,
    body: Annotated[str, Form(max_length=4000)],
    token: Annotated[str, Form(max_length=64)],
    phase: int = 3,
    parent_id: Annotated[int | None, Form(gt=0)] = None,
    sort: Literal["new", "top", "active"] = "new",
):
    account = student_accounts.require_account(request, token)
    reply_id = discussions.add_reply(inst_code, question_id, account, body, parent_id)
    return discussion_redirect(inst_code, phase, question_id, f"#reply-{reply_id}", sort)


@app.post("/colleges/{inst_code}/discussions/{question_id}/vote")
def vote_on_discussion(
    request: Request, inst_code: str, question_id: int,
    token: Annotated[str, Form(max_length=64)],
    value: Annotated[int, Form(ge=-1, le=1)],
    phase: int = 3,
    sort: Literal["new", "top", "active"] = "new",
    reply_id: int | None = None,
    feed: bool = False,
):
    account = student_accounts.require_account(request, token)
    discussions.set_vote(inst_code, question_id, account["id"], value, reply_id)
    anchor = f"#reply-{reply_id}" if reply_id is not None else (f"#post-{question_id}" if feed else "")
    return discussion_redirect(inst_code, phase, None if feed else question_id, anchor, sort)


@app.post("/colleges/{inst_code}/discussions/{question_id}/replies/{reply_id}/helpful")
def mark_reply_helpful(
    request: Request, inst_code: str, question_id: int, reply_id: int,
    token: Annotated[str, Form(max_length=64)],
    helpful: Annotated[bool, Form()],
    phase: int = 3,
):
    account = student_accounts.require_account(request, token)
    discussions.set_helpful(inst_code, question_id, reply_id, account["id"], helpful)
    return discussion_redirect(inst_code, phase, question_id, f"#reply-{reply_id}")

@app.get("/api/colleges/")
def api_read_colleges( session: SessionDep, filters: CollegeFilter):
    
    response=db_querying(session,filters)

    return {"count":len(response),"results":response}
