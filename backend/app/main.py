"""Aurora Agent API (FastAPI).

Run:  python -m uvicorn app.main:app --port 8000
Then open http://localhost:8000 for the landing page and /docs for the
styled API documentation. Presentation (docs theme, landing page, banner)
lives in app/presentation.py; this module is routes + wiring only.
"""
import json
import os
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from .agent import (cache as semantic_cache, confirm_action, handle_chat,
                    student_record,
                    tool_attendance, tool_class_summary, tool_fees,
                    tool_fees_summary, tool_salary, tool_salary_summary)
from .auth import create_token, decode_token, hash_password, verify_password
from .db import connect, init_db
from .knowledge import get_kb
from . import portal
from .presentation import (API_DESCRIPTION, OPENAPI_TAGS, SERVICE_NAME,
                           SERVICE_TAGLINE, VERSION, landing_html,
                           mode_key, redoc_html, startup_banner,
                           swagger_html)

app = FastAPI(
    title=f"{SERVICE_NAME} — {SERVICE_TAGLINE}",
    description=API_DESCRIPTION,
    version=VERSION,
    openapi_tags=OPENAPI_TAGS,
    docs_url=None,   # custom styled Swagger UI below
    redoc_url=None,  # custom themed ReDoc below
)
def _cors_config():
    """CORS origins from CORS_ORIGIN (comma-separated).

    Exact origins go to allow_origins; wildcard entries such as
    https://*.vercel.app become an allow_origin_regex. Local dev origins
    are always allowed so `npm.cmd run dev` keeps working unchanged.
    """
    import re
    origins = ["http://localhost:5173", "http://localhost:5174",
               "http://127.0.0.1:5173", "http://127.0.0.1:5174"]
    patterns = []
    for entry in os.environ.get("CORS_ORIGIN", "").split(","):
        entry = entry.strip().rstrip("/")
        if not entry:
            continue
        if "*" in entry:
            patterns.append(re.escape(entry).replace(r"\*", r"[^/]+"))
        elif entry not in origins:
            origins.append(entry)
    regex = "|".join(f"^{p}$" for p in patterns) or None
    return origins, regex


_CORS_ORIGINS, _CORS_REGEX = _cors_config()
app.add_middleware(CORSMiddleware, allow_origins=_CORS_ORIGINS,
                   allow_origin_regex=_CORS_REGEX,
                   allow_methods=["*"], allow_headers=["*"])
bearer = HTTPBearer(auto_error=False)


@app.on_event("startup")
def startup():
    if os.environ.get("RENDER") and not os.environ.get("CORS_ORIGIN"):
        print("WARNING: CORS_ORIGIN is not set — the deployed frontend "
              "will be blocked. Set CORS_ORIGIN to your Vercel URL in "
              "the Render dashboard.", flush=True)
    init_db()
    get_kb()
    print(startup_banner(len(get_kb().documents())), flush=True)


def current_user(creds: HTTPAuthorizationCredentials = Depends(bearer)) -> dict:
    if creds is None:
        raise HTTPException(401, "Authentication required")
    try:
        payload = decode_token(creds.credentials)
    except Exception:
        raise HTTPException(401, "Invalid or expired token")
    conn = connect()
    row = conn.execute("SELECT id,name,email,role,department,phone,address FROM users WHERE id=?",
                       (payload["sub"],)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(401, "User not found")
    return dict(row)


def require_role(*roles):
    def dep(user=Depends(current_user)):
        if user["role"] not in roles:
            raise HTTPException(403, f"Requires role: {'/'.join(roles)}")
        return user
    return dep


# --- Request models ---------------------------------------------------------

class RegisterIn(BaseModel):
    name: str = Field(min_length=2)
    email: str
    password: str = Field(min_length=6)
    role: str = "student"


class LoginIn(BaseModel):
    email: str
    password: str


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class ConfirmIn(BaseModel):
    action: dict


class DocumentIn(BaseModel):
    title: str = Field(min_length=3)
    content: str = Field(min_length=20)



# --- Consistent error shape -------------------------------------------------
# Every error returns {"detail": ..., "message": ..., "status": ...}.
# "detail" is kept because the frontend reads data.detail; "message" and
# "status" mirror it for API consumers.

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "message": exc.detail,
                 "status": exc.status_code},
        headers=getattr(exc, "headers", None))


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request,
                                       exc: RequestValidationError):
    detail = "; ".join(
        f"{'.'.join(str(p) for p in e['loc'] if p != 'body')}: {e['msg']}"
        for e in exc.errors()) or "Validation error"
    return JSONResponse(status_code=422,
                        content={"detail": detail, "message": detail,
                                 "status": 422})


@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    # Preserve specific 404 details raised by routes (e.g. "No fee record
    # for this student"); only unknown URLs get the generic message.
    detail = getattr(exc, "detail", None) or "Not found"
    return JSONResponse(status_code=404,
                        content={"detail": detail, "message": detail,
                                 "status": 404})


# --- Styled human-facing pages ----------------------------------------------

@app.get("/", include_in_schema=False, response_class=HTMLResponse)
def landing():
    """Landing page: service status, mode, links to portal and docs."""
    return landing_html(len(get_kb().documents()))


_ASSETS = Path(__file__).parent / "assets"


@app.get("/assets/aurora-logo.png", include_in_schema=False)
def aurora_logo():
    """Aurora University logo, shown on the landing page."""
    return FileResponse(_ASSETS / "aurora-logo.png", media_type="image/png")


@app.get("/favicon.png", include_in_schema=False)
def favicon():
    return FileResponse(_ASSETS / "favicon.png", media_type="image/png")


@app.get("/docs", include_in_schema=False, response_class=HTMLResponse)
def swagger_docs():
    """Swagger UI styled to match the frontend identity."""
    return swagger_html(app.openapi_url)


@app.get("/redoc", include_in_schema=False, response_class=HTMLResponse)
def redoc_docs():
    """ReDoc reference, themed to the same identity."""
    return redoc_html(app.openapi_url)


@app.get("/api/health", tags=["System"], summary="Health check")
def health():
    return {"status": "ok", "service": "aurora-agent",
            "version": VERSION, "mode": mode_key(),
            "kb_chunks": len(get_kb().chunks)}


# --- Auth -------------------------------------------------------------------

@app.post("/api/auth/register", status_code=201, tags=["Auth"], summary="Register a student or faculty account")
def register(body: RegisterIn):
    body.name = body.name.strip()
    body.email = body.email.strip().lower()
    if len(body.name) < 2:
        raise HTTPException(400, "Enter your full name")
    if "@" not in body.email or "." not in body.email.split("@")[-1]:
        raise HTTPException(400, "Enter a valid email")
    if body.role not in ("student", "faculty"):
        raise HTTPException(400, "Role must be student or faculty (admin is seeded)")
    conn = connect()
    try:
        if conn.execute("SELECT id FROM users WHERE email=?",
                        (body.email.lower(),)).fetchone():
            raise HTTPException(409, "An account with this email already exists")
        cur = conn.execute(
            "INSERT INTO users(name,email,password_hash,role,department)"
            " VALUES(?,?,?,?,?)",
            (body.name.strip(), body.email.lower(),
             hash_password(body.password), body.role, "CSE (AI & ML)"))
        user_id = cur.lastrowid
        if body.role == "student":
            roll = f"NEW{user_id:04d}"
            cur2 = conn.execute(
                "INSERT INTO students(user_id,roll_number,department,section,semester)"
                " VALUES(?,?,?,?,?)", (user_id, roll, "CSE (AI & ML)", "A", 1))
            conn.execute("INSERT INTO fees(student_id,semester,total_amount,paid_amount,"
                         "due_date) VALUES(?,?,?,?,?)", (cur2.lastrowid, 1, 85000, 0, "2026-12-31"))
        conn.commit()
        user = {"id": user_id, "name": body.name.strip(),
                "email": body.email.lower(), "role": body.role,
                "department": "CSE (AI & ML)", "phone": "", "address": ""}
        return {"token": create_token(user), "user": user}
    finally:
        conn.close()


@app.post("/api/auth/login", tags=["Auth"], summary="Log in and receive a JWT")
def login(body: LoginIn):
    conn = connect()
    row = conn.execute("SELECT * FROM users WHERE email=?",
                       (body.email.strip().lower(),)).fetchone()
    conn.close()
    if not row or not verify_password(body.password, row["password_hash"]):
        raise HTTPException(401, "Invalid email or password")
    user = {k: row[k] for k in ("id", "name", "email", "role", "department", "phone", "address")}
    return {"token": create_token(user), "user": user}


class ForgotIn(BaseModel):
    email: str


@app.post("/api/auth/forgot-password", tags=["Auth"], summary="Request a password reset link")
def forgot_password(body: ForgotIn):
    """Record a reset request. The reply is identical whether or not the
    account exists, so the form never reveals registered emails."""
    import hashlib
    import secrets as _secrets
    from datetime import datetime, timedelta
    email = body.email.strip().lower()
    if "@" not in email:
        raise HTTPException(400, "Enter a valid email")
    conn = connect()
    try:
        exists = conn.execute("SELECT id FROM users WHERE email=?",
                              (email,)).fetchone()
        if exists:
            token = _secrets.token_urlsafe(32)
            conn.execute(
                "INSERT INTO password_resets(email,token_hash,expires_at)"
                " VALUES(?,?,?)",
                (email, hashlib.sha256(token.encode()).hexdigest(),
                 (datetime.now() + timedelta(hours=1)).isoformat()))
            conn.commit()
    finally:
        conn.close()
    return {"message": "If an account exists for this email, a secure reset "
                       "link has been sent. Please check your inbox."}


@app.get("/api/me", tags=["Auth"], summary="Current signed-in user")
def me(user=Depends(current_user)):
    return user


# --- Chat / agent -----------------------------------------------------------

@app.post("/api/chat", tags=["Chat / Agent"], summary="Ask the assistant (plan, tools, evidence)")
def chat(body: ChatIn, user=Depends(current_user)):
    if not body.message.strip():
        raise HTTPException(400, "Type a question first")
    return handle_chat(user, body.message)


@app.post("/api/chat/confirm", tags=["Chat / Agent"], summary="Confirm a pending action, e.g. leave submission")
def chat_confirm(body: ConfirmIn, user=Depends(current_user)):
    try:
        return confirm_action(user, body.action)
    except PermissionError as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


# --- Student record ---------------------------------------------------------

@app.get("/api/my/attendance", tags=["Student"], summary="My attendance and exam eligibility")
def my_attendance(user=Depends(require_role("student"))):
    conn = connect()
    try:
        student = student_record(conn, user["id"])
        return tool_attendance(conn, student["id"])
    finally:
        conn.close()


@app.get("/api/my/fees", tags=["Student"], summary="My fee structure, paid amount and balance")
def my_fees(user=Depends(require_role("student"))):
    conn = connect()
    try:
        student = student_record(conn, user["id"])
        return tool_fees(conn, student["id"]) or {}
    finally:
        conn.close()


@app.get("/api/my/leave", tags=["Student"], summary="My leave applications")
def my_leave(user=Depends(require_role("student"))):
    conn = connect()
    try:
        student = student_record(conn, user["id"])
        rows = conn.execute("SELECT * FROM leave_applications WHERE student_id=?"
                            " ORDER BY id DESC", (student["id"],)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@app.get("/api/my/tickets", tags=["Student"], summary="My support tickets")
def my_tickets(user=Depends(current_user)):
    conn = connect()
    try:
        rows = conn.execute("SELECT * FROM support_tickets WHERE user_id=?"
                            " ORDER BY id DESC", (user["id"],)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# --- Knowledge base ---------------------------------------------------------

@app.get("/api/knowledge", tags=["Knowledge Base"], summary="List official college documents")
def knowledge(user=Depends(current_user)):
    return get_kb().documents()


def _store_document(title: str, content: str, user_id: int) -> dict:
    title, content = title.strip(), content.strip()
    if len(title) < 3:
        raise HTTPException(400, "Give the document a title (at least 3 characters)")
    if len(content) < 20:
        raise HTTPException(400, "Document text is too short")
    existing = {d["title"].lower() for d in get_kb().documents()}
    if title.lower() in existing:
        raise HTTPException(409, f"A document titled \"{title}\" already "
                                 "exists in the knowledge base")
    conn = connect()
    try:
        conn.execute("INSERT INTO documents(title,content,added_by) VALUES(?,?,?)",
                     (title, content, user_id))
        conn.commit()
    finally:
        conn.close()
    get_kb().reload()
    semantic_cache.clear()  # answers must reflect the new document
    return {"message": f"\"{title}\" added",
            "kb_chunks": len(get_kb().chunks)}


@app.post("/api/knowledge", status_code=201, tags=["Knowledge Base"], summary="Add a document by pasting text (admin)")
def add_document(body: DocumentIn, user=Depends(require_role("admin"))):
    return _store_document(body.title, body.content, user["id"])


@app.post("/api/knowledge/upload", status_code=201, tags=["Knowledge Base"], summary="Upload a .txt/.md document (admin)")
async def upload_document(file: UploadFile = File(...),
                          user=Depends(require_role("admin"))):
    if not (file.filename or "").lower().endswith((".txt", ".md")):
        raise HTTPException(400, "Only .txt or .md files are supported")
    raw = await file.read()
    if len(raw) > 1_000_000:
        raise HTTPException(400, "File is too large (maximum 1 MB)")
    content = raw.decode("utf-8", errors="ignore")
    if len(content.strip()) < 20:
        raise HTTPException(400, "File content is too short")
    # Use the document's own heading as its title when present.
    first = content.strip().splitlines()[0].lstrip("# ").strip()
    title = first if 3 <= len(first) <= 90 else Path(file.filename).stem
    return _store_document(title, content, user["id"])


# --- Admin ------------------------------------------------------------------

@app.get("/api/admin/stats", tags=["Admin"], summary="Monitoring statistics and recent activity")
def admin_stats(user=Depends(require_role("admin"))):
    conn = connect()
    try:
        def count(sql):
            return conn.execute(sql).fetchone()[0]
        logs = conn.execute(
            "SELECT intent, COUNT(*) c FROM activity_logs GROUP BY intent").fetchall()
        avg = conn.execute("SELECT AVG(latency_ms) a FROM activity_logs").fetchone()["a"]
        recent = conn.execute(
            "SELECT l.*, u.email FROM activity_logs l LEFT JOIN users u ON u.id=l.user_id"
            " ORDER BY l.id DESC LIMIT 20").fetchall()
        return {
            "users": count("SELECT COUNT(*) FROM users"),
            "students": count("SELECT COUNT(*) FROM students"),
            "leave_applications": count("SELECT COUNT(*) FROM leave_applications"),
            "open_tickets": count("SELECT COUNT(*) FROM support_tickets WHERE status='Open'"),
            "total_queries": count("SELECT COUNT(*) FROM activity_logs"),
            "cache_hits": count("SELECT COUNT(*) FROM activity_logs WHERE cache_hit=1"),
            "avg_latency_ms": round(avg, 1) if avg else 0,
            "kb_chunks": len(get_kb().chunks),
            "kb_documents": len(get_kb().documents()),
            "queries_by_intent": {r["intent"]: r["c"] for r in logs},
            "recent_logs": [{**dict(r)} for r in recent],
        }
    finally:
        conn.close()


@app.get("/api/admin/eval", tags=["Admin"], summary="Run the assistant quality checks")
def admin_eval(user=Depends(require_role("admin"))):
    from .evaluate import run_evaluation
    return run_evaluation()


@app.get("/api/my/profile", tags=["Auth"], summary="My profile (students include ERP record)")
def my_profile(user=Depends(current_user)):
    """Profile for the signed-in user; students also get their ERP record."""
    profile = dict(user)
    if user["role"] == "student":
        conn = connect()
        try:
            row = student_record(conn, user["id"])
            if row:
                profile["student"] = {
                    k: row[k] for k in
                    ("roll_number", "department", "section", "semester")}
                advisor = conn.execute(
                    "SELECT name FROM users WHERE id=?",
                    (row["advisor_id"],)).fetchone() if row["advisor_id"] else None
                profile["student"]["advisor"] = advisor["name"] if advisor else None
        finally:
            conn.close()
    return profile


@app.get("/api/faculty/class-summary", tags=["Faculty"], summary="Advisee attendance and leave applications")
def faculty_class_summary(user=Depends(require_role("faculty", "admin"))):
    conn = connect()
    try:
        advisor_id = user["id"] if user["role"] == "faculty" else None
        students = tool_class_summary(conn, advisor_id)
        leave_q = ("SELECT l.id,l.from_date,l.to_date,l.reason,l.status,"
                   "u.name AS student_name,s.roll_number"
                   " FROM leave_applications l"
                   " JOIN students s ON s.id=l.student_id"
                   " JOIN users u ON u.id=s.user_id")
        params = []
        if advisor_id is not None:
            leave_q += " WHERE s.advisor_id=?"
            params.append(advisor_id)
        leave_q += " ORDER BY l.id DESC LIMIT 20"
        leave = [dict(r) for r in conn.execute(leave_q, params)]
        return {"students": students, "leave_applications": leave}
    finally:
        conn.close()


@app.get("/api/admin/overview", tags=["Admin"], summary="ERP overview: users, students, leave, tickets")
def admin_overview(user=Depends(require_role("admin"))):
    """ERP overview for the admin portal: users, students, leave, tickets."""
    conn = connect()
    try:
        users = [dict(r) for r in conn.execute(
            "SELECT id,name,email,role,department,created_at FROM users"
            " ORDER BY CASE role WHEN 'admin' THEN 0 WHEN 'faculty' THEN 1"
            " ELSE 2 END, name")]
        students = []
        for r in conn.execute(
                "SELECT s.id,s.roll_number,s.department,s.section,s.semester,"
                "u.name,u.email FROM students s JOIN users u ON u.id=s.user_id"
                " ORDER BY s.roll_number"):
            att = tool_attendance(conn, r["id"])
            fee = tool_fees(conn, r["id"]) or {}
            students.append({
                "name": r["name"], "email": r["email"],
                "roll_number": r["roll_number"], "department": r["department"],
                "section": r["section"], "semester": r["semester"],
                "attendance_percentage": att["overall_percentage"],
                "fee_balance": fee.get("balance"), "fee_status": fee.get("status"),
            })
        leave = [dict(r) for r in conn.execute(
            "SELECT l.id,l.from_date,l.to_date,l.reason,l.status,"
            "u.name AS student_name,s.roll_number FROM leave_applications l"
            " JOIN students s ON s.id=l.student_id"
            " JOIN users u ON u.id=s.user_id ORDER BY l.id DESC LIMIT 20")]
        tickets = [dict(r) for r in conn.execute(
            "SELECT t.id,t.category,t.subject,t.status,t.created_at,"
            "u.name AS user_name,u.role AS user_role FROM support_tickets t"
            " JOIN users u ON u.id=t.user_id ORDER BY t.id DESC LIMIT 20")]
        return {"users": users, "students": students,
                "leave_applications": leave, "tickets": tickets}
    finally:
        conn.close()


class CollectFeeIn(BaseModel):
    amount: float = Field(gt=0)


@app.get("/api/my/salary", tags=["Faculty"], summary="My salary and payslip history")
def my_salary(user=Depends(require_role("faculty", "admin"))):
    conn = connect()
    try:
        return tool_salary(conn, user["id"])
    finally:
        conn.close()


@app.get("/api/admin/fees", tags=["Admin"], summary="All student fees with collection totals")
def admin_fees(user=Depends(require_role("admin"))):
    conn = connect()
    try:
        return tool_fees_summary(conn)
    finally:
        conn.close()


@app.post("/api/admin/fees/{student_id}/collect", tags=["Admin"], summary="Collect a fee payment from a student")
def admin_collect_fee(student_id: int, body: CollectFeeIn,
                      user=Depends(require_role("admin"))):
    conn = connect()
    try:
        fee = tool_fees(conn, student_id)
        if not fee:
            raise HTTPException(404, "No fee record for this student")
        if fee["balance"] <= 0:
            raise HTTPException(409, "Fees already fully paid for this student")
        if body.amount > fee["balance"]:
            raise HTTPException(
                400, f"Amount is more than the pending balance "
                     f"(Rs. {fee['balance']:,.0f})")
        applied = body.amount
        conn.execute("UPDATE fees SET paid_amount=paid_amount+? WHERE id=?",
                     (applied, fee["id"]))
        conn.commit()
        updated = tool_fees(conn, student_id)
        return {"message": f"Collected Rs. {applied:,.0f}",
                "collected": applied, "fee": updated}
    finally:
        conn.close()


@app.get("/api/admin/salaries", tags=["Admin"], summary="Payroll summary by month")
def admin_salaries(month: str = None, user=Depends(require_role("admin"))):
    if month is not None:
        import re as _re
        if not _re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
            raise HTTPException(400, "Month must be in YYYY-MM format")
    conn = connect()
    try:
        months = [r["month"] for r in conn.execute(
            "SELECT DISTINCT month FROM salaries ORDER BY month DESC")]
        summary = tool_salary_summary(conn, month)
        summary["months"] = months
        return summary
    finally:
        conn.close()


@app.post("/api/admin/salaries/{salary_id}/pay", tags=["Admin"], summary="Mark a salary as paid")
def admin_pay_salary(salary_id: int, user=Depends(require_role("admin"))):
    from datetime import date
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM salaries WHERE id=?",
                           (salary_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Salary record not found")
        if row["status"] == "Paid":
            raise HTTPException(409, "Salary already marked as paid")
        conn.execute("UPDATE salaries SET status='Paid', paid_on=? WHERE id=?",
                     (date.today().isoformat(), salary_id))
        conn.commit()
        updated = conn.execute("SELECT * FROM salaries WHERE id=?",
                               (salary_id,)).fetchone()
        return {"message": f"Salary marked paid for {row['employee_name']}",
                "salary": dict(updated)}
    finally:
        conn.close()


# --- Portal: dashboard, academics, services, notices -----------------------
# Same database as the assistant: portal actions and chat answers agree.

def _student_id(conn, user):
    row = student_record(conn, user["id"])
    if not row:
        raise HTTPException(404, "Student record not found for this account")
    portal.ensure_student_portal(conn, row["id"])
    return row


@app.get("/api/dashboard", tags=["Portal"], summary="Role dashboard summary")
def dashboard(user=Depends(current_user)):
    from datetime import date
    conn = connect()
    try:
        today = portal.day_name()
        out = {"role": user["role"], "today": today,
               "notices": portal.notices_for(conn, user["role"])[:4]}
        if user["role"] == "student":
            st = _student_id(conn, user)
            out["student"] = {k: st[k] for k in
                              ("roll_number", "department", "section", "semester")}
            out["attendance"] = tool_attendance(conn, st["id"])
            out["fees"] = tool_fees(conn, st["id"]) or {}
            out["timetable_today"] = [r for r in portal.timetable_rows(conn)
                                      if r["day"] == today]
            out["library"] = [dict(r) for r in conn.execute(
                "SELECT * FROM library_loans WHERE student_id=? AND status='Issued'"
                " ORDER BY due_on", (st["id"],))]
            out["leave"] = [dict(r) for r in conn.execute(
                "SELECT * FROM leave_applications WHERE student_id=?"
                " ORDER BY id DESC LIMIT 3", (st["id"],))]
            out["tickets"] = [dict(r) for r in conn.execute(
                "SELECT * FROM support_tickets WHERE user_id=?"
                " ORDER BY id DESC LIMIT 3", (user["id"],))]
            out["results"] = portal.results_for(conn, st["id"])
        elif user["role"] == "faculty":
            students = tool_class_summary(conn, user["id"])
            out["class"] = {
                "students": len(students),
                "below_75": sum(1 for s in students if s["below_75"]),
                "average": round(sum(s["attendance_percentage"] for s in students)
                                 / len(students), 1) if students else 0}
            out["timetable_today"] = [r for r in
                                      portal.timetable_rows(conn, user["name"])
                                      if r["day"] == today]
            out["salary"] = tool_salary(conn, user["id"])
            out["pending_leave"] = conn.execute(
                "SELECT COUNT(*) FROM leave_applications l JOIN students s"
                " ON s.id=l.student_id WHERE s.advisor_id=? AND l.status='Pending'",
                (user["id"],)).fetchone()[0]
        else:
            fees = tool_fees_summary(conn)
            salaries = tool_salary_summary(conn)
            out["stats"] = {
                "users": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
                "students": conn.execute("SELECT COUNT(*) FROM students").fetchone()[0],
                "fees_outstanding": fees["outstanding"],
                "fees_collected": fees["collected"],
                "payroll_pending": salaries["pending_net"],
                "open_tickets": conn.execute(
                    "SELECT COUNT(*) FROM support_tickets WHERE status='Open'"
                ).fetchone()[0],
                "pending_leave": conn.execute(
                    "SELECT COUNT(*) FROM leave_applications WHERE status='Pending'"
                ).fetchone()[0]}
        return out
    finally:
        conn.close()


@app.get("/api/my/timetable", tags=["Portal"], summary="Weekly timetable")
def my_timetable(user=Depends(current_user)):
    conn = connect()
    try:
        if user["role"] == "faculty":
            rows = portal.timetable_rows(conn, user["name"])
        else:
            rows = portal.timetable_rows(conn)
        return {"today": portal.day_name(), "entries": rows}
    finally:
        conn.close()


@app.get("/api/my/courses", tags=["Portal"], summary="Enrolled / taught courses")
def my_courses(user=Depends(current_user)):
    conn = connect()
    try:
        if user["role"] == "student":
            st = _student_id(conn, user)
            att = {s["subject"]: s for s in
                   tool_attendance(conn, st["id"])["subjects"]}
            rows = [dict(r) for r in conn.execute(
                "SELECT c.* FROM courses c JOIN enrollments e ON e.course_id=c.id"
                " WHERE e.student_id=? ORDER BY c.code", (st["id"],))]
            for r in rows:
                a = att.get(r["name"])
                r["attendance_percentage"] = a["percentage"] if a else None
            return rows
        if user["role"] == "faculty":
            return [dict(r) for r in conn.execute(
                "SELECT * FROM courses WHERE faculty_name=? ORDER BY code",
                (user["name"],))]
        return [dict(r) for r in conn.execute(
            "SELECT * FROM courses ORDER BY code")]
    finally:
        conn.close()


@app.get("/api/my/results", tags=["Portal"], summary="Semester results and credits")
def my_results(user=Depends(require_role("student"))):
    conn = connect()
    try:
        st = _student_id(conn, user)
        return portal.results_for(conn, st["id"])
    finally:
        conn.close()


@app.get("/api/my/library", tags=["Portal"], summary="Library loans and fines")
def my_library(user=Depends(require_role("student"))):
    from datetime import date
    conn = connect()
    try:
        st = _student_id(conn, user)
        rows = [dict(r) for r in conn.execute(
            "SELECT * FROM library_loans WHERE student_id=?"
            " ORDER BY status, due_on", (st["id"],))]
        today = date.today().isoformat()
        for r in rows:
            r["overdue"] = r["status"] == "Issued" and r["due_on"] < today
        return {"loans": rows,
                "issued": sum(1 for r in rows if r["status"] == "Issued"),
                "fine_due": sum(r["fine"] for r in rows if r["status"] == "Issued")}
    finally:
        conn.close()


@app.get("/api/my/services", tags=["Portal"], summary="Transport details")
def my_services(user=Depends(require_role("student"))):
    conn = connect()
    try:
        st = _student_id(conn, user)
        transport = conn.execute("SELECT * FROM transport WHERE student_id=?",
                                 (st["id"],)).fetchone()
        return {"transport": dict(transport) if transport else None}
    finally:
        conn.close()


@app.get("/api/my/fee-payments", tags=["Portal"], summary="My fee payment receipts")
def my_fee_payments(user=Depends(require_role("student"))):
    conn = connect()
    try:
        st = _student_id(conn, user)
        return [dict(r) for r in conn.execute(
            "SELECT * FROM fee_payments WHERE student_id=? ORDER BY paid_on DESC",
            (st["id"],))]
    finally:
        conn.close()


class PayFeeIn(BaseModel):
    amount: float = Field(gt=0)
    method: str = "UPI"


@app.post("/api/my/fees/pay", tags=["Portal"], summary="Pay semester fee (simulated gateway)")
def pay_fee(body: PayFeeIn, user=Depends(require_role("student"))):
    import secrets as _secrets
    from datetime import datetime
    if body.method not in ("UPI", "Card", "Net banking"):
        raise HTTPException(400, "Choose UPI, Card or Net banking")
    conn = connect()
    try:
        st = _student_id(conn, user)
        fee = tool_fees(conn, st["id"])
        if not fee:
            raise HTTPException(404, "No fee record for this student")
        if fee["balance"] <= 0:
            raise HTTPException(409, "Your fees are already fully paid")
        if body.amount > fee["balance"]:
            raise HTTPException(
                400, f"Amount is more than your pending balance "
                     f"(Rs. {fee['balance']:,.0f})")
        reference = f"TXN{_secrets.randbelow(900000000) + 100000000}"
        count = conn.execute("SELECT COUNT(*) FROM fee_payments WHERE student_id=?",
                             (st["id"],)).fetchone()[0]
        receipt = f"AUR-{datetime.now().year}-{st['roll_number'][-3:]}-{count + 1}"
        conn.execute("UPDATE fees SET paid_amount=paid_amount+? WHERE id=?",
                     (body.amount, fee["id"]))
        cur = conn.execute(
            "INSERT INTO fee_payments(student_id,amount,method,reference,receipt_no)"
            " VALUES(?,?,?,?,?)",
            (st["id"], body.amount, body.method, reference, receipt))
        conn.commit()
        payment = dict(conn.execute("SELECT * FROM fee_payments WHERE id=?",
                                    (cur.lastrowid,)).fetchone())
        return {"message": "Payment successful", "payment": payment,
                "fee": tool_fees(conn, st["id"])}
    finally:
        conn.close()


class LeaveIn(BaseModel):
    from_date: str
    to_date: str
    reason: str = Field(min_length=3, max_length=300)


@app.post("/api/my/leave", status_code=201, tags=["Portal"], summary="Apply for leave")
def apply_leave(body: LeaveIn, user=Depends(require_role("student"))):
    from datetime import date
    try:
        start = date.fromisoformat(body.from_date)
        end = date.fromisoformat(body.to_date)
    except ValueError:
        raise HTTPException(400, "Choose valid leave dates")
    if end < start:
        raise HTTPException(400, "The end date is before the start date")
    if start < date.today():
        raise HTTPException(400, "Leave cannot start in the past")
    if (end - start).days > 30:
        raise HTTPException(400, "Leave longer than 30 days needs the Registrar's office")
    conn = connect()
    try:
        st = _student_id(conn, user)
        clash = conn.execute(
            "SELECT id FROM leave_applications WHERE student_id=? AND status='Pending'"
            " AND from_date<=? AND to_date>=?",
            (st["id"], body.to_date, body.from_date)).fetchone()
        if clash:
            raise HTTPException(409, "You already have a pending leave application "
                                     "covering these dates")
        cur = conn.execute(
            "INSERT INTO leave_applications(student_id,from_date,to_date,reason)"
            " VALUES(?,?,?,?)",
            (st["id"], body.from_date, body.to_date, body.reason.strip()))
        conn.commit()
        return dict(conn.execute("SELECT * FROM leave_applications WHERE id=?",
                                 (cur.lastrowid,)).fetchone())
    finally:
        conn.close()


class TicketIn(BaseModel):
    category: str = Field(min_length=2, max_length=60)
    subject: str = Field(min_length=4, max_length=160)
    description: str = Field(default="", max_length=1000)


@app.post("/api/my/tickets", status_code=201, tags=["Portal"], summary="Raise a support ticket")
def raise_ticket(body: TicketIn, user=Depends(current_user)):
    conn = connect()
    try:
        cur = conn.execute(
            "INSERT INTO support_tickets(user_id,category,subject,description)"
            " VALUES(?,?,?,?)",
            (user["id"], body.category.strip(), body.subject.strip(),
             body.description.strip()))
        conn.commit()
        return dict(conn.execute("SELECT * FROM support_tickets WHERE id=?",
                                 (cur.lastrowid,)).fetchone())
    finally:
        conn.close()


class LeaveStatusIn(BaseModel):
    status: str


@app.post("/api/leave/{leave_id}/status", tags=["Portal"],
          summary="Approve or reject a leave application (faculty/admin)")
def leave_status(leave_id: int, body: LeaveStatusIn,
                 user=Depends(require_role("faculty", "admin"))):
    if body.status not in ("Approved", "Rejected"):
        raise HTTPException(400, "Status must be Approved or Rejected")
    conn = connect()
    try:
        row = conn.execute(
            "SELECT l.*, s.advisor_id FROM leave_applications l"
            " JOIN students s ON s.id=l.student_id WHERE l.id=?",
            (leave_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Leave application not found")
        if user["role"] == "faculty" and row["advisor_id"] != user["id"]:
            raise HTTPException(403, "This student is not in your class")
        if row["status"] != "Pending":
            raise HTTPException(409, f"This application is already {row['status'].lower()}")
        conn.execute("UPDATE leave_applications SET status=? WHERE id=?",
                     (body.status, leave_id))
        conn.commit()
        return {"message": f"Leave {body.status.lower()}"}
    finally:
        conn.close()


class TicketStatusIn(BaseModel):
    status: str


@app.post("/api/tickets/{ticket_id}/status", tags=["Portal"],
          summary="Update a support ticket (admin)")
def ticket_status(ticket_id: int, body: TicketStatusIn,
                  user=Depends(require_role("admin"))):
    if body.status not in ("Open", "In progress", "Closed"):
        raise HTTPException(400, "Status must be Open, In progress or Closed")
    conn = connect()
    try:
        row = conn.execute("SELECT id FROM support_tickets WHERE id=?",
                           (ticket_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Ticket not found")
        conn.execute("UPDATE support_tickets SET status=? WHERE id=?",
                     (body.status, ticket_id))
        conn.commit()
        return {"message": f"Ticket marked {body.status.lower()}"}
    finally:
        conn.close()


@app.get("/api/notices", tags=["Portal"], summary="Notices for my role")
def notices(user=Depends(current_user)):
    conn = connect()
    try:
        return portal.notices_for(conn, user["role"])
    finally:
        conn.close()


class NoticeIn(BaseModel):
    title: str = Field(min_length=4, max_length=160)
    body: str = Field(min_length=10, max_length=2000)
    category: str = "General"
    audience: str = "all"
    pinned: bool = False


@app.post("/api/admin/notices", status_code=201, tags=["Admin"], summary="Post a notice")
def post_notice(body: NoticeIn, user=Depends(require_role("admin"))):
    if body.audience not in ("all", "student", "faculty", "admin"):
        raise HTTPException(400, "Audience must be all, student, faculty or admin")
    conn = connect()
    try:
        cur = conn.execute(
            "INSERT INTO notices(title,body,category,audience,pinned,posted_by)"
            " VALUES(?,?,?,?,?,?)",
            (body.title.strip(), body.body.strip(), body.category.strip() or "General",
             body.audience, 1 if body.pinned else 0, user["name"]))
        conn.commit()
        return dict(conn.execute("SELECT * FROM notices WHERE id=?",
                                 (cur.lastrowid,)).fetchone())
    finally:
        conn.close()


@app.delete("/api/admin/notices/{notice_id}", tags=["Admin"], summary="Remove a notice")
def delete_notice(notice_id: int, user=Depends(require_role("admin"))):
    conn = connect()
    try:
        cur = conn.execute("DELETE FROM notices WHERE id=?", (notice_id,))
        conn.commit()
        if not cur.rowcount:
            raise HTTPException(404, "Notice not found")
        return {"message": "Notice removed"}
    finally:
        conn.close()


@app.get("/api/notifications", tags=["Portal"], summary="My notifications")
def notifications(user=Depends(current_user)):
    from datetime import date
    conn = connect()
    try:
        items = []
        for n in portal.notices_for(conn, user["role"])[:6]:
            items.append({"key": f"notice-{n['id']}", "kind": "Notice",
                          "title": n["title"], "detail": n["category"],
                          "page": "notices", "at": n["created_at"]})
        if user["role"] == "student":
            st = _student_id(conn, user)
            fee = tool_fees(conn, st["id"]) or {}
            if fee.get("balance", 0) > 0:
                items.append({"key": f"fee-{st['id']}-{fee['balance']}",
                              "kind": "Fees",
                              "title": f"Fee balance of Rs. {fee['balance']:,.0f} is pending",
                              "detail": f"Due {fee['due_date']}", "page": "fees",
                              "at": fee["due_date"]})
            for loan in conn.execute(
                    "SELECT * FROM library_loans WHERE student_id=? AND status='Issued'"
                    " ORDER BY due_on", (st["id"],)):
                overdue = loan["due_on"] < date.today().isoformat()
                items.append({"key": f"loan-{loan['id']}", "kind": "Library",
                              "title": ("Overdue: " if overdue else "Return soon: ")
                                       + loan["title"],
                              "detail": f"Due {loan['due_on']}", "page": "library",
                              "at": loan["due_on"]})
            for lv in conn.execute(
                    "SELECT * FROM leave_applications WHERE student_id=?"
                    " ORDER BY id DESC LIMIT 3", (st["id"],)):
                items.append({"key": f"leave-{lv['id']}-{lv['status']}",
                              "kind": "Leave",
                              "title": f"Leave {lv['from_date']} to {lv['to_date']}: "
                                       f"{lv['status']}",
                              "detail": lv["reason"], "page": "requests",
                              "at": lv["created_at"]})
        if user["role"] in ("faculty", "admin"):
            pending = conn.execute(
                "SELECT COUNT(*) FROM leave_applications WHERE status='Pending'"
            ).fetchone()[0]
            if pending:
                items.append({"key": f"pending-leave-{pending}", "kind": "Leave",
                              "title": f"{pending} leave application(s) awaiting a decision",
                              "detail": "Review them in Requests",
                              "page": "requests" if user["role"] == "admin" else "class",
                              "at": date.today().isoformat()})
        read = {r["notif_key"] for r in conn.execute(
            "SELECT notif_key FROM notification_reads WHERE user_id=?",
            (user["id"],))}
        for item in items:
            item["read"] = item["key"] in read
        return {"items": items,
                "unread": sum(1 for i in items if not i["read"])}
    finally:
        conn.close()


@app.post("/api/notifications/read-all", tags=["Portal"], summary="Mark notifications read")
def notifications_read_all(user=Depends(current_user)):
    data = notifications(user)
    conn = connect()
    try:
        for item in data["items"]:
            conn.execute("INSERT OR IGNORE INTO notification_reads(user_id,notif_key)"
                         " VALUES(?,?)", (user["id"], item["key"]))
        conn.commit()
        return {"message": "All notifications marked as read"}
    finally:
        conn.close()


class ProfileIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str = Field(default="", max_length=20)
    address: str = Field(default="", max_length=200)


@app.patch("/api/my/profile", tags=["Portal"], summary="Update my profile")
def update_profile(body: ProfileIn, user=Depends(current_user)):
    conn = connect()
    try:
        conn.execute("UPDATE users SET name=?, phone=?, address=? WHERE id=?",
                     (body.name.strip(), body.phone.strip(),
                      body.address.strip(), user["id"]))
        conn.commit()
        row = conn.execute(
            "SELECT id,name,email,role,department,phone,address FROM users WHERE id=?",
            (user["id"],)).fetchone()
        return dict(row)
    finally:
        conn.close()


@app.get("/api/search", tags=["Portal"], summary="Search notices, courses and documents")
def search(q: str = "", user=Depends(current_user)):
    q = q.strip().lower()
    if len(q) < 2:
        return {"notices": [], "courses": [], "documents": []}
    conn = connect()
    try:
        notices = [n for n in portal.notices_for(conn, user["role"])
                   if q in n["title"].lower() or q in n["body"].lower()][:5]
        courses = [dict(r) for r in conn.execute(
            "SELECT * FROM courses WHERE lower(name) LIKE ? OR lower(code) LIKE ?"
            " ORDER BY code LIMIT 5", (f"%{q}%", f"%{q}%"))]
        documents = [d for d in get_kb().documents()
                     if q in d["title"].lower()][:5]
        return {"notices": notices, "courses": courses, "documents": documents}
    finally:
        conn.close()
