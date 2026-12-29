from typing import Annotated, Literal
from urllib.parse import quote, urlencode, urlsplit, parse_qsl
from fastapi import Depends, FastAPI, HTTPException, Query, Request,Form
from sqlmodel import Field, Session, SQLModel, create_engine, select
from pydantic import BaseModel
from fastapi.templating import Jinja2Templates

from fastapi.responses import RedirectResponse, PlainTextResponse, Response, JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as HTTPError
from functools import lru_cache
from xml.sax.saxutils import escape
from rapidfuzz import fuzz, process
import os
import discussions
import counselling
import catalog
import plans
import moderation
import logging
import time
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
    if path.startswith("/auth/"):
        path = "/"
    elif request.method == "POST":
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
    if request.url.path.startswith("/static/") and response.status_code == 200:
        response.headers["Cache-Control"] = "public, max-age=3600"
    if response.headers.get("content-type", "").startswith("text/html"):
        response.headers.add_vary_header("Cookie")
        if student_accounts.SESSION_COOKIE in request.cookies or request.url.query:
            response.headers["Cache-Control"] = "private, no-store"
    return response


templates = Jinja2Templates(
    directory=os.path.join(BASE_DIR, "templates"),
    context_processors=[navigation_context],
)

caste_types=catalog.CATEGORIES
app.mount("/static", StaticFiles(directory="static"), name="static")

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
class VerifiedCourse(SQLModel):
    sc_iib: int | None = None
    sc_iig: int | None = None
    sc_iiib: int | None = None
    sc_iiig: int | None = None
    campus: str
    kind: str
    university: str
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

class Courses_phase1(VerifiedCourse, table=True):
    __tablename__ = "courses_phase1"


class Courses_phase2(VerifiedCourse, table=True):
    __tablename__ = "courses_phase2"


class Final2025(VerifiedCourse, table=True):
    __tablename__ = "courses_2025_final"


MODELS = {1: Courses_phase1, 2: Courses_phase2, 3: Courses_LastRank, 4: Final2025}
DATABASE_URL = "sqlite:///admissions.db"

engine = create_engine(
    DATABASE_URL,
    echo=False,
    connect_args={"check_same_thread": False}
)


def initialize_storage():
    started = time.perf_counter()
    with discussions.connection() as db:
        for module in (student_accounts, discussions, counselling, plans, moderation):
            module.initialize(db)
    logging.getLogger("uvicorn.error").info(
        "event=storage_ready elapsed_ms=%d", (time.perf_counter()-started)*1000)


initialize_storage()



def get_session():
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]

@lru_cache(maxsize=1)
def directory():
    # Immutable admissions snapshot, replaced on deploy. Never cache account data.
    with Session(engine) as db:
        return db.exec(select(Colleges.inst_code, Colleges.inst_name)).all()


@lru_cache(maxsize=1)
def branches():
    with Session(engine) as db:
        result = {}
        for model in MODELS.values():
            for code, name in db.exec(select(model.branch_code, model.branch_name).distinct()):
                if code and name:
                    result.setdefault(code, name.strip())
        return dict(sorted(result.items()))


PHASES = catalog.PHASES
SITE = "https://www.mycollegelist.xyz"
@lru_cache(maxsize=256)
def display_name(name):
    return " ".join(word if len(word)<=3 or word in {"JNTUH","JNTU","IIIT","NIT","MGU"} else word.title() for word in name.split())


templates.env.filters["display_name"] = display_name
templates.env.globals.update(categories=catalog.CATEGORIES, seats=catalog.SEATS, phases=PHASES, site=SITE)


def college_suggestion_items(session: Session, search_text: str, limit: int = 6):
    normalized_search = search_text.strip()
    if not normalized_search:
        return []

    colleges = directory()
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
            scorer=fuzz.WRatio, processor=str.casefold,
            limit=limit * 3
        )
        if score >= 55
    ]

    direct_matches.sort(key=lambda c: c.inst_code.casefold() != normalized_search.casefold())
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
def college_suggestions(session: SessionDep, q: str = Query("", max_length=120)):
    return {"results": college_suggestion_items(session, q)}

@app.get("/college_search")
def college_search(session: SessionDep, q: str = Query("", max_length=120)):
    search_text = q.strip()
    if not search_text:
        return RedirectResponse(url="/", status_code=303)

    suggestions = college_suggestion_items(session, search_text, limit=1)
    if suggestions:
        return RedirectResponse(url=suggestions[0]["url"], status_code=303)

    raise HTTPException(404, "No college matched. Try a different name or code.")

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
    affiliation: str | None=None

FINDER_LIMIT = 112345678  # Existing API sentinel for nearby-rank search.


def db_querying(session: Session, filters: CollegeFilter):
    course = MODELS.get(filters.phase, Courses_LastRank)
    column = filters.caste or "ocb"
    if column not in {c.lower() + g for c in caste_types for g in "bg"}:
        raise HTTPException(422, "Choose a valid category and seat group.")
    if not hasattr(course,column):
        raise HTTPException(422,"SC-II and SC-III are available for 2025 only.")
    rank = getattr(course, column)
    # Fetch only the requested cutoff column and visible metadata.
    query = select(
        Colleges.inst_name.label("college"), course.branch_name.label("course"),
        course.branch_code.label("branch"), Colleges.place, course.fee,
        rank.label("last_rank"), Colleges.inst_code,
    ).join_from(Colleges, course, Colleges.inst_code == course.inst_code)
    if filters.courses:
        query = query.where(course.branch_code.in_(filters.courses))
    if column.endswith("b"):
        query = query.where((course.campus if course != Courses_LastRank else Colleges.coed) == "COED")

    for col, values in [(Colleges.dist_code,filters.include_dist_codes),(Colleges.place,filters.include_places),
                        (course.kind if course != Courses_LastRank else Colleges.type,filters.include_college_types)]:
        if values:
            query=query.where(col.in_(values))
    if filters.coed:
        query=query.where((course.campus if course != Courses_LastRank else Colleges.coed)==filters.coed)
    if filters.affiliation:
        query=query.where((course.university if course != Courses_LastRank else Colleges.affiliation)==filters.affiliation)
    if filters.fee_lower is not None:
        query=query.where(course.fee>=filters.fee_lower)
    if filters.fee_upper is not None:
        query=query.where(course.fee<=filters.fee_upper)
    lower = filters.lower_rank or 0
    upper = filters.upper_rank if filters.upper_rank is not None else 10000
    nearby = []
    if upper == FINDER_LIMIT:
        below = query.where(rank < lower).order_by(rank.desc()).limit(5)
        nearby = list(reversed(session.exec(below).all()))
    else:
        for field, exclude in [(Colleges.dist_code,filters.exclude_dist_codes),(Colleges.place,filters.exclude_places),
                               (Colleges.type,filters.exclude_college_types)]:
            if exclude:
                query=query.where(field.notin_(exclude))
    matches = session.exec(query.where(rank >= lower, rank <= upper).order_by(rank.asc())).all()
    return [dict(row._mapping) for row in nearby + matches]


@app.get("/")
def homepage(request: Request ):
    return templates.TemplateResponse(
        request,
        "home.html",
        {"total": len(directory()), "branch_count": len(branches())}
    )

@lru_cache(maxsize=1)
def facets():
    options = {}
    for key, source, override in [("district","dist_code",None),("place","place",None),
                                  ("kind","type","kind"),("campus","coed","campus"),
                                  ("affiliation","affiliation","university")]:
        values={c[source] for c in catalog.directory().values()}
        if override:
            for p in (1,2,4):
                values.update(next(iter(rows.values()))[override] for rows in catalog.snapshot(p).values())
        options[key]=sorted(filter(None,values))
    return options


@lru_cache(maxsize=256)
def facet_options(key, selected):
    from markupsafe import Markup
    labels={"GOV":"Government","PVT":"Private","UNIV":"University","SF":"Self-financed",
            "GIRLS":"Women","COED":"Co-ed"}
    # Only pre-render escaped directory values. No accounts or search ranks.
    return Markup("").join(
        Markup('<option value="{}"{}>{}</option>').format(value," selected" if value==selected else "",
                                                       labels.get(value,value))
        for value in facets()[key])


templates.env.globals.update(facets=facets,facet_options=facet_options)


@app.get("/smart_search/")
@app.get("/search/")
def search_page(request: Request):
    finder = request.url.path == "/smart_search/"
    return templates.TemplateResponse(request, "smartsearch.html" if finder else "search.html",
                                      {"course_types": branches(), "caste_types": caste_types, "results": []})


@app.get("/smart_search_results")
@app.get("/search_results")
def search_results(request: Request, session: SessionDep, courses: list[str] = Query([]),
                   caste: str = "OC", gender: str = "BOY", phase: int = 3,
                   user_rank: int | None = None, lower_rank: int = 0, upper_rank: int = 10000,
                   match: str = Query("", max_length=80), order: str = "rank", page: int = 1):
    finder = request.url.path == "/smart_search_results"
    courses = list(dict.fromkeys(courses))
    error = None
    if not courses or any(c not in branches() for c in courses):
        error = "Select at least one listed branch."
    elif phase not in PHASES or caste not in caste_types or gender not in ("BOY", "GIRL"):
        error = "Choose a listed phase, category and seat group."
    elif phase==3 and caste in ("SC_II","SC_III"):
        error="Choose a 2025 phase for SC-II or SC-III."
    elif finder and (not user_rank or not 1 <= user_rank <= 99999999):
        error = "Enter a positive rank of up to eight digits."
    elif not finder and not (0 <= lower_rank <= upper_rank <= 99999999 and upper_rank):
        error = "Enter a positive ending rank at least as high as the starting rank (up to eight digits)."
    extra={k:request.query_params.get(k) for k in [*facets(),"min_fee","max_fee"] if request.query_params.get(k)}
    if any(k in facets() and v not in facets()[k] for k,v in extra.items()):
        error="Choose a listed filter value."
    fees=[extra.get(k,"") for k in ("min_fee","max_fee")]
    if any(fees) and (phase!=3 or any(x and (not x.isdecimal() or len(x)>8) for x in fees)
                      or int(fees[0] or 0)>int(fees[1] or 99999999)):
        error="Fee ranges require the undated Final archive and a minimum no higher than the maximum."
    rows = []
    if not error:
        rows = db_querying(session, CollegeFilter(
            include_places=[extra["place"]] if "place" in extra else None,
            include_dist_codes=[extra["district"]] if "district" in extra else None,
            include_college_types=[extra["kind"]] if "kind" in extra else None,
            coed=extra.get("campus"),affiliation=extra.get("affiliation"),
            fee_lower=fees[0] or None,fee_upper=fees[1] or None,
            courses=courses, caste=(caste + gender[0]).lower(), phase=phase,
            lower_rank=user_rank if finder else lower_rank, upper_rank=FINDER_LIMIT if finder else upper_rank))
    if match.strip():
        rows = [r for r in rows if match.strip().casefold() in " ".join(
            str(r[k]) for k in ("college", "inst_code", "place", "branch", "course")).casefold()]
    if order == "college":
        rows.sort(key=lambda r: r["college"])
    elif order == "reverse":
        rows.sort(key=lambda r: -r["last_rank"])
    elif order == "nearest" and finder and user_rank:
        rows.sort(key=lambda r: abs(r["last_rank"] - user_rank))
    pages = max(1, (len(rows)+19)//20)
    page = max(1, min(page, pages))
    query = dict(courses=courses, caste=caste, gender=gender, phase=phase, **extra)
    if finder:
        query.update(user_rank=user_rank)
    else:
        query.update(lower_rank=lower_rank, upper_rank=upper_rank)
    def page_url(number):
        return request.url.path + "?" + urlencode(dict(query, match=match, order=order, page=number), doseq=True)
    return templates.TemplateResponse(request, "smartsearch.html" if finder else "search.html", {
        "course_types": branches(), "caste_types": caste_types, "selected_courses": courses,
        "selected_caste": caste, "selected_gender": gender, "selected_phase": phase,
        "selected_userrank": user_rank or "", "selected_lowerrank": lower_rank,
        "selected_upperrank": upper_rank, "results": rows[(page-1)*20:page*20],
        "total": len(rows), "error": error, "page": page, "pages": pages, "page_url": page_url,
        "order": order, "match": match, "params": query, "extra":extra,
        "without":lambda k: request.url.path+"?"+urlencode(dict({a:b for a,b in query.items() if a!=k},match=match,order=order),doseq=True),
    }, status_code=422 if error else 200)


# Keep older clients working while making browser history safe to revisit.
@app.post("/search_results")
@app.post("/smart_search_results")
async def legacy_results(request: Request):
    data = await request.form()
    keys = {"courses", "phase", "user_rank", "lower_rank", "upper_rank", "caste", "gender"}
    values = [(k, v.rstrip("S") if k == "gender" else v)
              for k, v in data.multi_items() if k in keys and isinstance(v, str)]
    if "courses" not in data:
        values.append(("courses","CSE"))
    return RedirectResponse(request.url.path + "?" + urlencode(values), status_code=303)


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


def search_context(request):
    params = request.query_params
    back = student_accounts.safe_next_path(params.get("back", ""))
    parts = urlsplit(back)
    if parts.path not in ("/search_results", "/smart_search_results") or not parts.query:
        return {}
    result = {"back": parts.path + "?" + urlencode(parse_qsl(parts.query))}
    for key in ("branch", "category", "seat"):
        if params.get(key):
            result[key] = params[key]
    return result


@app.get("/colleges/{inst_code}")
def particular_college(
    session: SessionDep, request: Request, inst_code: str, phase: int = 3,
    tab: Literal["cutoffs", "discussions"] = "cutoffs", thread: int | None = None,
    sort: Literal["new", "top", "active"] = "new",
):
    if "phase" not in request.query_params and inst_code not in catalog.snapshot(3):
        phase=next((k for k in (4,2,1) if inst_code in catalog.snapshot(k)),3)
    course_table = MODELS.get(phase)
    college = session.get(Colleges, inst_code)
    if not college:
        raise HTTPException(404, "College not found.")
    if phase not in PHASES:
        raise HTTPException(422, "Choose a listed counselling phase.")
    back = search_context(request).get("back", "")
    college_fee = None
    results = session.exec(
        select(course_table).where(course_table.inst_code == inst_code)
    ).all()
    if results and phase != 3:
        college = college.model_copy(update=dict(coed=results[0].campus, affiliation=results[0].university, type=results[0].kind))
    fee_courses = results if phase == 3 else []
    branch_fees = {course.branch_code: course.fee for course in fee_courses}
    fee_values = set(branch_fees.values())
    if len(fee_values) == 1 and None not in fee_values and all(
        course.branch_code in branch_fees for course in results
    ):
        college_fee = next(iter(fee_values))

    context = {
        "college": college,
        "back": back if back.startswith(("/smart_search_results?", "/search_results?")) else "",
        "branch": request.query_params.get("branch"),
        "category": request.query_params.get("category", "").replace("_","-"),
        "seat": request.query_params.get("seat"),
        "results": results,
        "selected_phase": phase,
        "college_fee": college_fee,
        "branch_fees": branch_fees,
        "college_tab": tab,
        "carry": "&" + urlencode(search_context(request)) if back else "",
    }
    if page_account(request):
        context["saved_lists"] = counselling.lists_for(page_account(request)["id"], inst_code)
    if tab == "discussions":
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


def discussion_redirect(request, inst_code: str, phase: int, thread: int | None, anchor: str = "", sort: str = "new"):
    query = {"phase": phase, "tab": "discussions", "sort": sort, **search_context(request)}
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
    return discussion_redirect(request, inst_code, phase, question_id, sort=request.query_params.get("sort", "new") if request.query_params.get("sort") in discussions.FEED_ORDER else "new")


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
    return discussion_redirect(request, inst_code, phase, question_id, f"#reply-{reply_id}", sort)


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
    return discussion_redirect(request, inst_code, phase, None if feed else question_id, anchor, sort)


@app.post("/colleges/{inst_code}/discussions/{question_id}/replies/{reply_id}/helpful")
def mark_reply_helpful(
    request: Request, inst_code: str, question_id: int, reply_id: int,
    token: Annotated[str, Form(max_length=64)],
    helpful: Annotated[bool, Form()],
    phase: int = 3,
):
    account = student_accounts.require_account(request, token)
    discussions.set_helpful(inst_code, question_id, reply_id, account["id"], helpful)
    return discussion_redirect(request, inst_code, phase, question_id, f"#reply-{reply_id}")

@app.get("/api/colleges/")
def api_read_colleges( session: SessionDep, filters: CollegeFilter):
    
    response=db_querying(session,filters)

    return {"count": len(response), "results": [
        {key: item[key] for key in ("college", "course", "last_rank", "inst_code")} for item in response
    ]}


@app.get("/about")
def about(request: Request):
    return templates.TemplateResponse(request, "about.html", {})


@app.get("/robots.txt")
def robots():
    return PlainTextResponse(f"User-agent: *\nDisallow: /auth/\nSitemap: {SITE}/sitemap.xml\n")


@app.get("/sitemap.xml")
def sitemap():
    paths = ["/", "/about", "/search/", "/smart_search/"] + [
        "/colleges/" + quote(c.inst_code, safe="") for c in directory()]
    urls = "".join(f"<url><loc>{SITE}{escape(path)}</loc></url>" for path in paths)
    return Response(f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
                    media_type="application/xml")


@app.exception_handler(HTTPError)
@app.exception_handler(RequestValidationError)
@app.exception_handler(Exception)
async def handle_error(request: Request, exc):
    status = 422 if isinstance(exc, RequestValidationError) else getattr(exc, "status_code", 500)
    message = "Please check the fields and try again." if status == 422 else "Something went wrong. Please try again later."
    if isinstance(exc, HTTPError) and status < 500 and isinstance(exc.detail, str):
        message = exc.detail
    headers = {"Cache-Control": "private, no-store", "X-Robots-Tag": "noindex"}
    if "text/html" not in request.headers.get("accept", ""):
        return JSONResponse({"detail": message}, status_code=status, headers=headers)
    request.state.account = None
    return templates.TemplateResponse(request, "error.html", {"status": status, "message": message},
                                      status_code=status, headers=headers)


@app.get("/compare")
def compare(request: Request, codes: list[str] = Query([]), branch: str = "CSE", phase: int = 4,
            caste: str = "OC", gender: str = "BOY", rank: str = ""):
    codes = list(filter(None,codes))
    if len(codes)>4 or len(set(codes))!=len(codes) or branch not in branches():
        raise HTTPException(422,"Select up to four distinct colleges and a listed branch.")
    if rank and (not rank.isdecimal() or len(rank)>8 or int(rank)<1):
        raise HTTPException(422,"Enter a positive rank of up to eight digits.")
    if phase not in MODELS or caste not in caste_types or gender not in catalog.SEATS or (phase==3 and caste in ("SC_II","SC_III")):
        raise HTTPException(422,"Invalid comparison filters.")
    params=dict(codes=codes,branch=branch,phase=phase,caste=caste,gender=gender)
    rows=[catalog.lookup(c,branch,phase,caste,gender) for c in codes]
    for row in rows:
        row["difference"]=f"{row['rank']-int(rank):+,}" if rank and row["rank"] is not None else None
    series=[(c,p,catalog.lookup(c,branch,p,caste,gender)["rank"]) for c in codes for p in (1,2,4)]
    maximum=max([v or 0 for _,_,v in series]+[1])
    return templates.TemplateResponse(request,"compare.html",dict(params,rank=rank,rows=rows,series=series,maximum=maximum,
        colleges=catalog.directory(),course_types=branches(),share="/compare?"+urlencode(params,doseq=True)))

plans.install(app,templates,branches)


@app.get("/export/{kind}/{pid}/{fmt}")
def export_list(request:Request,kind:str,pid:int,fmt:Literal["pdf","csv","print"]):
    from exports import render
    return render(request,templates,kind,pid,fmt)

moderation.install(app,templates)


@app.get("/updates")
def updates(request: Request):
    import json
    from pathlib import Path
    notices = json.loads(Path(BASE_DIR,"announcements.json").read_text(encoding="utf8"))
    approved = [entry for entry in notices if all(entry.get(k) for k in ("title","details","year","source"))
                and str(entry["year"]).isdigit() and len(str(entry["year"]))==4
                and entry["source"].startswith("https://tgeapcet.nic.in/")]
    return templates.TemplateResponse(request,"updates.html",{"notices":approved})
