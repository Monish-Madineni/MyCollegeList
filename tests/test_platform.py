"""Run from the project root in a fresh Python process."""
import csv
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs
import xml.etree.ElementTree as ET

from fastapi.testclient import TestClient

sandbox = tempfile.TemporaryDirectory()
os.environ.update(MCL_MODERATORS="", DATABASE_URL="", MCL_DISCUSSIONS_DB=sandbox.name + "/qa.db",
                  GOOGLE_CLIENT_ID="demo", GOOGLE_CLIENT_SECRET="demo",
                  GOOGLE_REDIRECT_URI="https://testserver/auth/google/callback")
import main
import student_accounts as auth


class Snapshot(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect("file:database.db?mode=ro", uri=True)
        self.addCleanup(self.db.close)

    def test_coverage_and_ranks(self):
        colleges = {row[0] for row in self.db.execute("select inst_code from colleges")}
        self.assertEqual(len(colleges), 159)
        codes = set()
        for table, total, missing, blanks, source in [
            ("courses_phase1", 942, 35, 810, "First"),
            ("courses_phase2", 960, 40, 801, "Second"),
            ("courses", 961, 0, 828, None)
        ]:
            rows = [r for r in self.db.execute(f"select * from {table}") if r[0] and r[1]]
            ranks = {r[:2]: r[3:21] for r in rows}
            self.assertEqual(len(rows), len(ranks), table)
            self.assertEqual(len(rows), total)
            self.assertEqual(sum(r[0] not in colleges for r in rows), missing)
            self.assertEqual(sum(x is None for values in ranks.values() for x in values), blanks)
            codes.update(r[1] for r in rows)
            if source:
                with Path(f"TGEAPCET_2025_LASTRANKS_{source}Phase.csv").open(encoding="utf-8-sig", newline="") as stream:
                    reader = csv.reader(stream)
                    self.assertEqual(next(reader)[15], "SC_I BOYS")
                    valid = [r for r in reader if len(r) >= 21 and r[0] and r[1]]
                    self.assertEqual(len(valid), total)
                    self.assertEqual({tuple(r[:2]): tuple(None if x in ("NA", "") else int(x)
                                                         for x in r[3:21]) for r in valid}, ranks)
        self.assertEqual(codes, set(main.branches()))
        self.assertTrue({"ETM", "CSI", "MMT"} <= codes)

    def test_fee_variation(self):
        rows = self.db.execute("select inst_code from courses group by inst_code having min(fee) != max(fee)")
        self.assertEqual({r[0] for r in rows}, {"JNTH", "JNTM", "JNTS", "KUWL", "OUCE"})


class Platform(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app, base_url="https://testserver", raise_server_exceptions=False)

    def login(self, subject="student"):
        session = auth.create_session(subject, "Test")
        self.client.cookies.set(auth.SESSION_COOKIE, session)
        with auth.connection() as db:
            return db.execute("SELECT csrf_token FROM account_sessions WHERE token_hash=?",
                              (auth.session_hash(session),)).fetchone()[0]

    def test_rank_order(self):
        with main.Session(main.engine) as db:
            rows = main.db_querying(db, main.CollegeFilter(courses=["CSE"], caste="ocb",
                                   lower_rank=15000, upper_rank=112345678, phase=3))
        ranks = [row["last_rank"] for row in rows]
        self.assertEqual(len(rows), 120)
        self.assertEqual(ranks, sorted(ranks))
        self.assertEqual(sum(rank < 15000 for rank in ranks), 5)
        path = "/smart_search_results?courses=CSE&user_rank=15000"
        r = self.client.get(path)
        self.assertEqual(r.text.count('class="match-row"'), 20)
        self.assertIn("Page 2 of 6", self.client.get(path+"&page=2").text)
        self.assertIn("No matching cutoffs", self.client.get(path+"&match=zzzzzzzzzz").text)
        self.assertIn("120 results", self.client.post("/smart_search_results", data={"user_rank":15000}).text)

    def test_each_phase(self):
        with main.Session(main.engine) as db:
            for phase, table in enumerate(["courses_phase1", "courses_phase2", "courses"], 1):
                for column in ("ocb", "bc_ag", "scg", "ewsb"):
                    actual = main.db_querying(db, main.CollegeFilter(
                        caste=column, phase=phase, lower_rank=15000, upper_rank=main.FINDER_LIMIT))
                    sql = f"select {column} from {table} join colleges using(inst_code) where {column} is not null"
                    if column.endswith("b"):
                        sql += " and coed='COED'" if phase == 3 else " and campus='COED'"
                    values = sorted(r[0] for r in db.connection().exec_driver_sql(sql))
                    expected = [x for x in values if x < 15000][-5:] + [x for x in values if x >= 15000]
                    self.assertEqual([row["last_rank"] for row in actual], expected)

    def test_validation(self):
        for query in ["phase=99", "courses=bad", "gender=X", "caste=x", "lower_rank=20&upper_rank=10"]:
            self.assertEqual(self.client.get("/search_results?courses=CSE&"+query).status_code, 422)
        self.assertEqual(self.client.get("/smart_search_results?courses=CSE&user_rank=-2").status_code,422)
        self.assertEqual(self.client.get("/college_suggestions?q=aarm").json()["results"][0]["inst_code"],"AARM")

    def test_errors_and_metadata(self):
        headers = {"Accept":"text/html"}
        self.assertEqual(len(ET.fromstring(self.client.get("/sitemap.xml").content)), 178)
        self.assertIn("Sitemap:", self.client.get("/robots.txt").text)
        self.assertEqual(self.client.get("/colleges/unknown",headers=headers).status_code,404)
        with patch.object(main,"directory",side_effect=RuntimeError("private detail")):
            r = self.client.get("/",headers=headers)
        self.assertEqual(r.status_code,500)
        self.assertIn("Return home",r.text)
        self.assertNotIn("private detail",r.text)

    def test_sign_in(self):
        for path in ["//example.org","https://example.org","/\\host","/x\n"]:
            self.assertEqual(auth.safe_next_path(path),"/")
        start = self.client.get("/auth/google?next_path=/profile", follow_redirects=False)
        query = parse_qs(urlsplit(start.headers["location"]).query)
        self.assertEqual(query["code_challenge_method"],["S256"])
        callback = "/auth/google/callback?code=test&state="
        self.assertEqual(self.client.get(callback+"wrong").status_code,400)
        with patch("requests.post") as post, patch("google.oauth2.id_token.verify_oauth2_token") as verify:
            post.return_value.json.return_value = {"id_token":"test"}
            verify.return_value = {"nonce":query["nonce"][0],"sub":"mock","name":"Student"}
            url = callback + query["state"][0]
            r = self.client.get(url,follow_redirects=False)
            self.assertEqual(r.headers["location"],"/profile")
            self.assertIn("code_verifier",post.call_args.kwargs["data"])
            self.assertEqual(self.client.get(url).status_code,400)
            with self.assertRaises(main.HTTPException):
                auth.google_identity("test","test","wrong")
        for flag in ("Secure","HttpOnly","SameSite=lax"):
            self.assertIn(flag,r.headers["set-cookie"])
        self.assertIn("no-store",self.client.get("/profile").headers["cache-control"])
        with patch("student_accounts.time.time",return_value=9999999999):
            self.assertEqual(self.client.get("/profile",follow_redirects=False).status_code,303)

    def test_lists(self):
        token = self.login()
        client = self.client
        r = client.post("/counselling",data=dict(name="Plans",token=token,college="AARM"))
        path = "/counselling/"+r.url.params["list_id"]
        def edit(action, **kw):
            return client.post(path,data=dict(token=token,action=action,**kw))
        self.assertIn("already",edit("add",college="AARM").text)
        self.assertEqual(edit("add",college="ACEG").status_code,200)
        r = edit("up",college="ACEG")
        self.assertLess(r.text.index("choice-ACEG"),r.text.index("choice-AARM"))
        self.assertIn("Renamed",edit("rename",name="Renamed").text)
        self.assertIn("removed",edit("remove",college="AARM").text)
        self.assertEqual(client.post(path,data=dict(token="bad",action="delete")).status_code,403)
        token = self.login("other")
        self.assertEqual(edit("delete").status_code,404)
        token = self.login()
        self.assertIn("List deleted",edit("delete").text)

    def test_discussion(self):
        path = "/colleges/AARM/discussions"
        client = self.client
        self.assertEqual(client.post(path+"/1/vote",data=dict(token="bad",value=1)).status_code,401)
        token = self.login()
        r = client.post(path,data=dict(token=token,title="Test",body="<script>alert(1)</script>"))
        self.assertIn("&lt;script&gt;",r.text)
        post = path+"/"+r.url.params["thread"]
        reply = client.post(post+"/replies",data=dict(token=token,body="First"))
        parent = reply.url.fragment.split("-")[-1]
        nested = client.post(post+"/replies",data=dict(token=token,body="Nested",parent_id=parent))
        self.assertIn("nested-reply",nested.text)
        for value in [1,1,-1,0]:
            r = client.post(post+"/vote",data=dict(token=token,value=value))
            self.assertIn(f'Score {value}"',r.text)
        self.assertEqual(client.post(post+"/vote",data=dict(token="bad",value=1)).status_code,403)
        self.assertEqual(client.post(post+"/vote",data=dict(token=token,value=2)).status_code,422)
        self.assertEqual(client.post("/auth/logout",data=dict(token=token)).status_code,200)
        self.assertIn("Nested",client.get(str(nested.url)).text)

    def test_navigation(self):
        query = "?phase=2&sort=active&back=%2Fsearch_results%3Fcourses%3DCSE&branch=CSE"
        path = "/colleges/ANUG"
        self.assertIn("Back to results", self.client.get(path+query+"&tab=discussions").text)
        for bad in ["//evil.test", "/search_results.evil?x=1", "/other?q=1"]:
            self.assertNotIn("Back to results", self.client.get(path,params={"back":bad}).text)
        token = self.login()
        post = path+"/discussions"
        r = self.client.post(post+query,data=dict(token=token,title="Course?",body="Details"))
        self.assertIn("Back to results",r.text)
        for action in ("replies","vote"):
            res = self.client.post(post+"/"+r.url.params["thread"]+"/"+action+query,
                                   data=dict(token=token,value=1,body="Example"))
            self.assertIn("Back to results",res.text)

    def test_official_data(self):
        import admissions_import
        db=sqlite3.connect("file:admissions.db?mode=ro",uri=True)
        self.addCleanup(db.close)
        admissions_import.audit(db)
        for phase in (1,2,4):
            self.assertIn("ANUG",self.client.get(f"/search_results?phase={phase}&courses=CSE&upper_rank=999999&match=ANUG&caste=SC_II").text)
        self.assertIn("38,805",self.client.get("/colleges/AARM?phase=4").text)

    def test_compare(self):
        response=self.client.get("/compare?codes=AARM&codes=ANUG&rank=15000")
        self.assertIn("+23,805",response.text)
        self.assertNotIn("rank=",response.context["share"])
        for params in ("codes=AARM&codes=AARM","codes=bad","codes=AARM&codes=ANUG&codes=ACEG&codes=SKEC&codes=TUCE","rank=-1"):
            self.assertEqual(self.client.get("/compare?"+params).status_code,422)

    def test_filters(self):
        path="/smart_search_results?courses=CSE&user_rank=15000&district=HYD&place=BANDLAGUDA&kind=PVT&affiliation=JNTUH&campus=COED&min_fee=60000&max_fee=60000"
        r=self.client.get(path)
        self.assertIn("AARM",[row["inst_code"] for row in r.context["results"]])
        self.assertIn("district=HYD",r.context["page_url"](2))
        self.assertEqual(self.client.get(path+"&phase=1").status_code,422)
        self.assertEqual(self.client.get(path+"&min_fee=70000").status_code,422)

    def test_plans(self):
        token=self.login("planner")
        def act(action,**kwargs):
            return self.client.post("/plans",data=dict(action=action,token=token,**kwargs))
        pid=act("create",name="Test").url.params["pid"]
        for branch in ("CSE","CSM"):
            self.assertEqual(act("add",pid=pid,code="AARM",branch=branch).status_code,200)
        self.assertEqual(act("add",pid=pid,code="AARM",branch="CSE").status_code,409)
        r=act("move",pid=pid,position=2,target=1,expected="AARM|CSM")
        self.assertEqual(r.context["rows"][0]["branch"],"CSM")
        self.assertEqual(len(act("duplicate",pid=pid).context["rows"]),2)
        self.assertEqual(act("edit",pid=pid,position=1,expected="AARM|CSM",code="ACEG",branch="CSE").status_code,200)
        token=self.login("other")
        self.assertEqual(act("delete",pid=pid).status_code,404)
        self.assertEqual(self.client.get("/plans?pid="+pid).status_code,404)

    def test_export(self):
        token=self.login("export")
        for kind,path,key in [("plans","/plans","pid"),("shortlists","/counselling","list_id")]:
            pid=self.client.post(path,data=dict(token=token,action="create",name="Choices",college="AARM",code="AARM",branch="CSE")).url.params[key]
            root=f"/export/{kind}/{pid}/"
            for fmt,needle in [("pdf",b"%PDF"),("csv",b"AARM"),("print",b"Planning only")]:
                r=self.client.get(root+fmt)
                self.assertIn(needle,r.content)
                self.assertIn("no-store",r.headers["cache-control"])
            self.login("different")
            self.assertEqual(self.client.get(root+"pdf").status_code,404)
            token=self.login("export")

    def test_trends(self):
        r=self.client.get("/compare?codes=AARM&phase=4")
        self.assertEqual(r.context["series"],[("AARM",1,24147),("AARM",2,30248),("AARM",4,38805)])
        self.assertEqual(r.text.count("<meter"),3)

    def test_moderation(self):
        token=self.login("reports")
        path="/colleges/ANUG/discussions"
        data=dict(title="A question",body="Example content",token=token)
        r=self.client.post(path,data=data)
        q=r.url.params["thread"]
        self.assertEqual(self.client.post(path,data=data).status_code,429)
        self.assertEqual(self.client.get("/moderation").status_code,403)
        self.client.post("/report",data=dict(token=token,kind="question",target=q,reason="Spam"))
        with auth.connection() as db:
            uid=db.execute("SELECT id FROM accounts WHERE google_subject='reports'").fetchone()[0]
            flag=db.execute("SELECT id FROM flags WHERE target=?",(q,)).fetchone()[0]
        action=dict(token=token,flag=flag,decision="hide")
        self.assertEqual(self.client.post("/moderation",data=action).status_code,403)
        with patch.dict(os.environ,MCL_MODERATORS=str(uid)):
            self.assertIn("Example content",self.client.get("/moderation").text)
            self.assertEqual(self.client.post("/moderation",data=action).status_code,200)
            self.assertEqual(self.client.get(str(r.url)).status_code,404)
            action["decision"]="restore"
            self.client.post("/moderation",data=action)
            self.assertEqual(self.client.get(str(r.url)).status_code,200)

    def test_notices(self):
        self.assertIn("No verified dates",self.client.get("/updates").text)
        with patch("pathlib.Path.read_text",return_value='[{"year":2027,"source":"https://example.org","title":"Bad source","details":"Ignore"}]'):
            self.assertNotIn("Bad source",self.client.get("/updates").text)

    def test_migration_replay(self):
        import plans,moderation,counselling
        token=self.login("existing")
        pid=self.client.post("/counselling",data=dict(token=token,name="Original",college="AARM")).url.params["list_id"]
        for _ in range(2):
            counselling.initialize()
            plans.initialize()
            moderation.initialize()
        r=self.client.get("/counselling?list_id="+pid)
        self.assertEqual(r.context["codes"],["AARM"])
        self.assertEqual(self.client.post("/plans",data=dict(token="bad",action="create",name="No")).status_code,403)
        self.client.cookies.clear()
        self.assertEqual(self.client.get(f"/export/shortlists/{pid}/csv").status_code,401)

    def test_reply_review_and_limits(self):
        token=self.login("content")
        page="/colleges/ACEG/discussions"
        r=self.client.post(page,data=dict(token=token,title="Discussion",body="Local"))
        url=str(r.url)
        path=page+"/"+r.url.params["thread"]+"/replies"
        parent=self.client.post(path,data=dict(token=token,body="Parent message")).url.fragment[6:]
        self.client.post(path,data=dict(token=token,body="Child",parent_id=parent))
        self.assertEqual(self.client.post("/report",data=dict(token="wrong",kind="reply",target=parent,reason="Other")).status_code,403)
        self.client.post("/report",data=dict(token=token,kind="reply",target=parent,reason="Other"))
        with auth.connection() as db:
            uid=db.execute("SELECT id FROM accounts WHERE google_subject='content'").fetchone()[0]
            flag=db.execute("SELECT id FROM flags WHERE kind='reply' AND target=?",(parent,)).fetchone()[0]
        with patch.dict(os.environ,MCL_MODERATORS=str(uid)):
            r=self.client.post("/moderation",data=dict(token=token,flag=flag,decision="hide"))
            self.assertEqual(r.status_code,200)
        r=self.client.get(url)
        self.assertNotIn("Parent message",r.text)
        self.assertIn("Child",r.text)
        self.assertNotIn("Parent message",self.client.get("/profile").text)
        with auth.connection() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM moderation_events WHERE flag=?",(flag,)).fetchone()[0],1)
        for i in range(5):
            r=self.client.post(path,data=dict(token=token,body=f"Answer {i}"))
        self.assertEqual(r.status_code,429)

    def test_comparison_limit_and_legacy(self):
        self.assertEqual(len(self.client.get("/compare?codes=AARM&codes=ANUG&codes=ACEG&codes=TUCE").context["rows"]),4)
        self.assertEqual(self.client.get("/colleges/ANUG").context["selected_phase"],4)
        self.assertEqual(self.client.get("/compare?phase=3&caste=SC_II").status_code,422)
        r=self.client.get("/search_results?courses=CSE&phase=3&upper_rank=50000")
        self.assertIn("Historical fee (year unknown)",r.text)
