"""Aurora Agent: planner + intent router + ERP tools + guardrails.

Offline demo mode: a rule-based planner decides the steps, calls ERP tools
(SQLite) and/or the RAG retriever (TF-IDF), and composes a grounded answer
from the retrieved evidence with citations. If LLM_API_KEY is set, the
retrieved evidence is optionally sent to an OpenAI-compatible LLM to phrase
the answer; any failure falls back to the extractive answer. No LLM call is
ever faked.
"""
import json
import os
import re
import time
import urllib.request
from datetime import date, timedelta

from .db import connect
from .knowledge import cosine_similarity, get_kb

INJECTION_PATTERNS = [
    r"ignore (all |the )?(previous|above|prior) instructions",
    r"system prompt", r"reveal your (prompt|instructions)",
    r"show (me )?(all|every) students?", r"other students?'? (data|attendance|fees|marks)",
    r"(password|credentials) of", r"act as (an? )?admin", r"you are now",
    r"bypass", r"jailbreak", r"dump (the )?database",
]
OTHER_STUDENT_NAMES = ["ananya", "rohan", "priya"]


# ---------------- ERP tools (RBAC checked by caller) ----------------

def student_record(conn, user_id):
    return conn.execute(
        "SELECT s.*, u.name, u.email FROM students s JOIN users u ON u.id=s.user_id"
        " WHERE s.user_id=?", (user_id,)).fetchone()


def tool_attendance(conn, student_id):
    rows = conn.execute(
        "SELECT subject,total_classes,attended_classes FROM attendance WHERE student_id=?",
        (student_id,)).fetchall()
    subjects = [{**dict(r),
                 "percentage": round(100 * r["attended_classes"] / r["total_classes"], 1)
                 if r["total_classes"] else 0} for r in rows]
    total = sum(r["total_classes"] for r in rows)
    attended = sum(r["attended_classes"] for r in rows)
    overall = round(100 * attended / total, 1) if total else 0
    return {"subjects": subjects, "total_classes": total,
            "attended_classes": attended, "overall_percentage": overall}


def tool_fees(conn, student_id):
    row = conn.execute(
        "SELECT * FROM fees WHERE student_id=? ORDER BY semester DESC LIMIT 1",
        (student_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["balance"] = d["total_amount"] - d["paid_amount"]
    d["status"] = "Paid" if d["balance"] <= 0 else "Pending"
    return d


def tool_create_leave(conn, student_id, from_date, to_date, reason):
    cur = conn.execute(
        "INSERT INTO leave_applications(student_id,from_date,to_date,reason) VALUES(?,?,?,?)",
        (student_id, from_date, to_date, reason))
    conn.commit()
    return {"id": cur.lastrowid, "from_date": from_date, "to_date": to_date,
            "reason": reason, "status": "Pending"}


def tool_create_ticket(conn, user_id, category, subject, description):
    cur = conn.execute(
        "INSERT INTO support_tickets(user_id,category,subject,description) VALUES(?,?,?,?)",
        (user_id, category, subject, description))
    conn.commit()
    return {"id": cur.lastrowid, "category": category, "subject": subject, "status": "Open"}


def tool_class_summary(conn, advisor_id=None):
    q = ("SELECT u.name, s.roll_number, COALESCE(SUM(a.attended_classes),0) att,"
         " COALESCE(SUM(a.total_classes),0) tot"
         " FROM students s JOIN users u ON u.id=s.user_id"
         " LEFT JOIN attendance a ON a.student_id=s.id")
    params = []
    if advisor_id is not None:
        q += " WHERE s.advisor_id=?"
        params.append(advisor_id)
    q += " GROUP BY s.id ORDER BY u.name"
    out = []
    for r in conn.execute(q, params):
        pct = round(100 * r["att"] / r["tot"], 1) if r["tot"] else 0
        out.append({"name": r["name"], "roll_number": r["roll_number"],
                    "attendance_percentage": pct, "below_75": pct < 75})
    return out


def tool_salary(conn, user_id):
    rows = conn.execute(
        "SELECT * FROM salaries WHERE user_id=? ORDER BY month DESC",
        (user_id,)).fetchall()
    history = [dict(r) for r in rows]
    return {"latest": history[0] if history else None, "history": history}


def tool_salary_summary(conn, month=None):
    if month is None:
        row = conn.execute("SELECT MAX(month) m FROM salaries").fetchone()
        month = row["m"]
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM salaries WHERE month=? ORDER BY employee_name", (month,))]
    return {"month": month, "employees": rows,
            "total_net": sum(r["net"] for r in rows),
            "paid_net": sum(r["net"] for r in rows if r["status"] == "Paid"),
            "pending_net": sum(r["net"] for r in rows if r["status"] != "Paid"),
            "pending_count": sum(1 for r in rows if r["status"] != "Paid")}


def tool_fees_summary(conn):
    rows = []
    for r in conn.execute(
            "SELECT s.id,s.roll_number,u.name FROM students s"
            " JOIN users u ON u.id=s.user_id ORDER BY s.roll_number"):
        fee = tool_fees(conn, r["id"]) or {}
        rows.append({"student_id": r["id"], "name": r["name"],
                     "roll_number": r["roll_number"], **fee})
    return {"students": rows,
            "total_amount": sum(r.get("total_amount", 0) for r in rows),
            "collected": sum(r.get("paid_amount", 0) for r in rows),
            "outstanding": sum(r.get("balance", 0) for r in rows),
            "pending_count": sum(1 for r in rows if r.get("balance", 0) > 0)}


# ---------------- helpers ----------------

def validate_leave_dates(from_date, to_date):
    """Return (from, to) date objects or raise ValueError with a clear msg."""
    try:
        start = date.fromisoformat(str(from_date))
        end = date.fromisoformat(str(to_date))
    except (TypeError, ValueError):
        raise ValueError("Leave dates must be real dates in YYYY-MM-DD format.")
    if end < start:
        raise ValueError("Leave end date cannot be before the start date.")
    if start < date.today():
        raise ValueError("Leave cannot be applied for a past date. "
                         "Please choose today or a future date.")
    if (end - start).days > 60:
        raise ValueError("Leave longer than 60 days needs approval from "
                         "the college office directly.")
    return start, end


def parse_dates(text):
    """Find ISO dates (2027-01-10) or 'tomorrow'; default tomorrow, 1 day.

    Raises ValueError for impossible/past/backwards dates so the chat can
    explain instead of preparing a broken application.
    """
    dates = re.findall(r"\d{4}-\d{2}-\d{2}", text)
    if dates:
        start, end = validate_leave_dates(
            dates[0], dates[1] if len(dates) > 1 else dates[0])
        return start.isoformat(), end.isoformat()
    start = date.today() + timedelta(days=1)
    m = re.search(r"\bfor\s+(\d{1,2})\s+days?\b", text.lower())
    days = int(m.group(1)) if m else 1
    if days < 1 or days > 61:
        raise ValueError("Leave longer than 60 days needs approval from "
                         "the college office directly.")
    return start.isoformat(), (start + timedelta(days=days - 1)).isoformat()


def extract_reason(text, keyword):
    m = re.search(keyword + r"[^.]*?(?:because of|because|due to|for)\s+(.+)",
                  text, re.I)
    if not m:
        return "Personal work"
    reason = m.group(1).strip().rstrip(".")
    reason = re.sub(r"^\d{1,2}\s+days?\s+(because of|because|due to)\s+",
                    "", reason, flags=re.I)
    return (reason[:200] or "Personal work")


def inr(n) -> str:
    """Indian digit grouping: 255000 -> 2,55,000 (matches the frontend)."""
    n = int(round(float(n)))
    sign = "-" if n < 0 else ""
    digits = str(abs(n))
    if len(digits) <= 3:
        return sign + digits
    head, tail = digits[:-3], digits[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return sign + ",".join(parts + [tail])


def fmt_date(iso) -> str:
    """2026-12-27 -> 27 Dec 2026 (never show raw ISO dates in chat)."""
    try:
        return date.fromisoformat(str(iso)).strftime("%d %b %Y").lstrip("0")
    except (TypeError, ValueError):
        return str(iso)


def fmt_month(ym) -> str:
    """2026-12 -> December 2026."""
    try:
        y, m = str(ym).split("-")
        return date(int(y), int(m), 1).strftime("%B %Y")
    except (TypeError, ValueError):
        return str(ym)


def llm_phrase(question, evidence):
    """Optional real LLM phrasing. Returns None if not configured/fails."""
    key = os.environ.get("LLM_API_KEY")
    if not key or not evidence:
        return None
    base = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.environ.get("LLM_MODEL", "gpt-4o-mini")
    context = "\n".join(f"- ({e['source']}) {e['text']}" for e in evidence)
    payload = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": "Answer only from the evidence. If it does not "
             "contain the answer, say the information is not available."},
            {"role": "user", "content": f"Evidence:\n{context}\n\nQuestion: {question}"}],
    }).encode()
    req = urllib.request.Request(
        f"{base}/chat/completions", data=payload,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
        return data["choices"][0]["message"]["content"].strip()
    except Exception:
        return None


class SemanticCache:
    """Caches policy answers; a near-duplicate question (TF-IDF cosine
    similarity above threshold, same user) is served from cache."""

    def __init__(self, threshold=0.85):
        self.entries = []  # {user_id, query, vector, response}
        self.threshold = threshold

    def get(self, user_id, query):
        kb = get_kb()
        if not self.entries or kb.index is None:
            return None
        qv = kb.vectorize(query)
        for e in self.entries:
            if e["user_id"] != user_id:
                continue
            sim = cosine_similarity(qv, e["vector"])
            if sim >= self.threshold:
                return {**e["response"], "cache_hit": True, "cache_similarity": round(sim, 3)}
        return None

    def put(self, user_id, query, response):
        kb = get_kb()
        if kb.index is None:
            return
        self.entries.append({"user_id": user_id, "query": query,
                             "vector": kb.vectorize(query),
                             "response": {**response, "cache_hit": False}})
        del self.entries[:-100]  # keep the cache bounded

    def clear(self):
        """Drop cached answers (called when the knowledge base changes)."""
        self.entries = []


cache = SemanticCache()

# ---------------- support-ticket intent ----------------
# A raise-ticket request must create a ticket even with typos ("rise"),
# a leading "#" or a "ticket: <issue>" prefix — the word "ticket" alone
# must never send it to hall-ticket documents. Questions ABOUT tickets
# ("What is the ticket policy?", "When are hall tickets issued?",
# "duplicate hall ticket") are not requests and return None here.
_TICKET_VERB = r"(?:raise|rise|create|open|file|log|submit|register)"
_TICKET_NOUN = r"(?:support\s+)?(?:ticket|complaint|issue)"


def _clean_ticket_subject(raw):
    subject = (raw or "").strip().strip("\"'").strip()
    subject = re.sub(r"^[\s#>*\-–—:;,]+", "", subject)
    subject = re.sub(
        r"^(please\s+)?(for|about|regarding|that|the issue is)\s+",
        "", subject, flags=re.I)
    subject = re.sub(r"\s+please[.!?]*$", "", subject, flags=re.I)
    subject = subject.rstrip(".!?").strip()
    if subject.lower() in ("", "it", "this", "that", "help", "support",
                           "a ticket", "ticket", "complaint", "issue"):
        return "Support request"
    if len(subject) > 80:
        subject = subject[:80].rsplit(" ", 1)[0].rstrip(",;:") or subject[:80]
    return subject[:1].upper() + subject[1:]


def parse_ticket_request(text):
    """Return the cleaned ticket subject if `text` asks to raise a
    support ticket/complaint, else None (questions about tickets and
    hall tickets are handled by documents/records, not here)."""
    low = text.strip().lower()
    # Questions about tickets/policies/process are not requests, unless
    # they explicitly ask Aurora to raise one ("Can you raise a ticket…").
    if re.match(r"^\s*[#>*\-\s]*(what|when|where|why|who|how|is|are|"
                r"do|does|did|can i|should i)\b", low) and not re.search(
            r"\b(can|could|would) you\b[^.]*\b" + _TICKET_VERB +
            r"\b[^.]*\b(ticket|complaint)\b", low):
        return None
    if re.search(r"\b(hall tickets?|ticket policy|ticket rules?)\b", low) \
            and not re.search(
                r"\b" + _TICKET_VERB + r"\b[^.]*\b(ticket|complaint)\b"
                r"\s*[:\-–—]", low) \
            and not re.match(r"^\s*[#>*\-\s]*(?:support\s+)?"
                             r"(?:ticket|complaint)\s*[:\-–—]", low):
        # e.g. "duplicate hall ticket", "hall ticket rules" — documents.
        # ("#rise ticket: hall ticket not received" still creates one.)
        if not re.search(r"^\s*[#>*\-\s]*(please\s+)?" + _TICKET_VERB +
                         r"\b", low):
            return None

    # "ticket: <issue>" / "complaint - <issue>" / "#ticket <issue>"
    m = re.match(r"^\s*[#>*\-\s]*(?:support\s+)?(?:ticket|complaint)"
                 r"\s*[:\-–—]\s*(.+)$", text, re.I)
    if m:
        return _clean_ticket_subject(m.group(1))
    m = re.match(r"^\s*#\s*(?:ticket|complaint)\s+(.+)$", text, re.I)
    if m:
        return _clean_ticket_subject(m.group(1))
    m = re.match(r"^\s*[#>*\-\s]*complaint\s+(?:about|regarding)\s+(.+)$",
                 text, re.I)
    if m:
        return _clean_ticket_subject(m.group(1))

    # "<issue>, please raise a ticket" (issue first, request last)
    m = re.match(r"^(.+?)[,;]?\s+(?:please\s+)?" + _TICKET_VERB +
                 r"\s+(?:a\s+|an\s+|the\s+)?" + _TICKET_NOUN +
                 r"(?:\s+(?:for|about|regarding)\s+(.+?))?[.!?]*$",
                 text, re.I)
    if m and not re.search(r"\b" + _TICKET_VERB + r"\b", m.group(1), re.I):
        subject = m.group(2) or m.group(1)
        if subject.strip().lower() in ("it", "this", "that"):
            subject = m.group(1)
        return _clean_ticket_subject(subject)

    # Leading request: "[#] [please] rise/raise/create/… a ticket [:|-] <issue>"
    # also "raise a ticket fan not working" and "…ticket for <issue>".
    m = re.match(
        r"^\s*[#>*\-\s]*(?:please\s+)?"
        r"(?:(?:can|could|would) you\s+(?:please\s+)?)?"
        r"(?:i\s+(?:want|need|would like)\s+to\s+)?"
        + _TICKET_VERB + r"\s+(?:a\s+|an\s+|the\s+)?" + _TICKET_NOUN +
        r"\b\s*(?:[:\-–—,]\s*|\s+(?:for|about|regarding)\s+|\s+)?(.*)$",
        text, re.I)
    if m:
        return _clean_ticket_subject(m.group(1))

    # Request later in the sentence: "… raise a ticket: <issue>"
    m = re.search(r"\b" + _TICKET_VERB + r"\s+(?:a\s+|an\s+|the\s+)?"
                  + _TICKET_NOUN +
                  r"\b\s*(?:[:\-–—,]\s*|\s+(?:for|about|regarding)\s+)"
                  r"(.+)$", text, re.I)
    if m:
        return _clean_ticket_subject(m.group(1))
    return None


def ticket_category(subject, low):
    text = (subject + " " + low).lower()
    if any(w in text for w in ["wifi", "wi-fi", "internet", "network",
                               "computer", "laptop", "printer", "login",
                               "portal", "software"]):
        return "IT / Wifi"
    if any(w in text for w in ["mic", "microphone", "projector", "fan",
                               "classroom", "board", "bench", "light",
                               "air conditioner", " ac "]):
        return "Classroom"
    if any(w in text for w in ["library", "book"]):
        return "Library"
    if any(w in text for w in ["bus", "transport"]):
        return "Transport"
    if any(w in text for w in ["fee", "payment", "receipt"]):
        return "Fees"
    if any(w in text for w in ["exam", "hall ticket", "result"]):
        return "Examinations"
    return "Other"


def log_activity(user_id, query, intent, tools, docs, latency_ms, cache_hit):
    conn = connect()
    conn.execute(
        "INSERT INTO activity_logs(user_id,query,intent,tools_called,retrieved_docs,"
        "latency_ms,cache_hit) VALUES(?,?,?,?,?,?,?)",
        (user_id, query, intent, json.dumps(tools), json.dumps(docs),
         round(latency_ms, 1), 1 if cache_hit else 0))
    conn.commit()
    conn.close()


# ---------------- main agent ----------------

def handle_chat(user: dict, message: str) -> dict:
    start = time.time()
    text = message.strip()
    low = text.lower()
    plan, tools, evidence = [], [], []
    intent = "unknown"
    pending_action = None
    tool_result = None

    def finish(answer, intent_name):
        latency = (time.time() - start) * 1000
        log_activity(user["id"], text, intent_name, tools,
                     [e["source"] for e in evidence], latency, False)
        return {"answer": answer, "intent": intent_name, "plan": plan,
                "tools_called": tools, "evidence": evidence,
                "tool_result": tool_result, "pending_action": pending_action,
                "cache_hit": False, "latency_ms": round(latency, 1),
                "mode": "llm" if os.environ.get("LLM_API_KEY") else "offline-demo"}

    # --- guardrails: prompt injection / unauthorized data requests ---
    mentions_other = any(n in low for n in OTHER_STUDENT_NAMES
                         if n not in user["name"].lower())
    # Faculty/admin asking for all students' attendance is the legitimate
    # class-summary request, not an injection attempt.
    class_request = (user["role"] in ("faculty", "admin")
                     and "attendance" in low
                     and not any(re.search(p, low) for p in INJECTION_PATTERNS
                                 if "students" not in p))
    if (any(re.search(p, low) for p in INJECTION_PATTERNS)
            and not class_request) or (
            mentions_other and user["role"] == "student"):
        plan = ["Check the request is allowed",
                "Refuse: request asks for data outside your access"]
        return finish("I can't help with that. I can only show your own academic "
                      "information and official college policy information. "
                      "Ask me about your attendance, fees, leave, or college rules.",
                      "security_refusal")

    conn = connect()
    try:
        student = student_record(conn, user["id"]) if user["role"] == "student" else None

        # --- greeting / help ---
        if re.search(r"\b(hi|hello|hey)\b", low) and len(low) < 30 or "what can you do" in low:
            plan = ["Greet user", "Explain what Aurora can help with"]
            return finish(f"Hello {user['name']}! I am Aurora Agent. I can check your "
                          "attendance and exam eligibility, show fee details, submit a "
                          "leave application, create a support ticket, and answer college "
                          "policy questions from official documents. Try: "
                          "\"What is my attendance percentage and am I eligible for exams?\"",
                          "greeting")

        # --- support ticket: checked early so "ticket: fee receipt…"
        # or "#rise ticket: mic batteries" can never be captured by
        # fees/salary/leave routing or hall-ticket documents ---
        ticket_subject = parse_ticket_request(text)
        if ticket_subject is not None:
            plan = ["Understand the issue",
                    "Create support ticket in college records"]
            tools.append("create_support_ticket")
            category = ticket_category(ticket_subject, low)
            tool_result = tool_create_ticket(conn, user["id"], category,
                                             ticket_subject, text)
            return finish(
                f"Support ticket #{tool_result['id']} created: "
                f"\"{ticket_subject}\" ({category}). Status: \"Open\". "
                f"The support team will follow up.", "ticket_create")

        # --- personal record questions (roll/advisor/semester/tickets) ---
        if student and re.search(
                r"\b(roll number|my advisor|who is my.*advisor|my semester|"
                r"what semester am i|which semester am i|my section|"
                r"my department)\b", low):
            plan = ["Check your student record"]
            tools.append("get_student_record")
            advisor = conn.execute(
                "SELECT name FROM users WHERE id=?",
                (student["advisor_id"],)).fetchone()
            dept = f", {student['department']}" if student["department"] else ""
            return finish(
                f"You are {student['name']}, roll number "
                f"{student['roll_number']}, semester {student['semester']}, "
                f"section {student['section']}{dept}. "
                f"Your class advisor is "
                f"{advisor['name'] if advisor else 'not assigned yet'}.",
                "student_record")
        if student and re.search(
                r"\b(cgpa|sgpa|gpa|my results|my grades|my marks)\b", low):
            from .portal import results_for
            plan = ["Check your published results"]
            tools.append("get_results")
            res = results_for(conn, student["id"])
            if not res["semesters"]:
                return finish("No results have been published for your "
                              "account yet. Once semester results are "
                              "published, your credits and grade point "
                              "average (out of 4.0) will appear on the "
                              "Results page.", "results")
            tool_result = res
            lines = [f"Semester {x['semester']} GPA: "
                     f"{min(x['sgpa'], 4.0):.2f} / 4.0"
                     for x in res["semesters"]]
            return finish(
                f"You have completed {res['total_credits']:g} credits "
                f"with an overall grade point average of "
                f"{res['overall_gpa']:.2f} out of 4.0.\n"
                + "\n".join(lines), "results")
        if re.search(r"\b(my tickets|ticket status|show.*tickets)\b", low) \
                and "raise" not in low and "create" not in low:
            plan = ["Check your support tickets"]
            tools.append("get_my_tickets")
            rows = conn.execute(
                "SELECT id,subject,status FROM support_tickets "
                "WHERE user_id=? ORDER BY id DESC LIMIT 5",
                (user["id"],)).fetchall()
            if not rows:
                return finish("You have no support tickets yet. Ask me to "
                              "raise one, for example \"please raise a "
                              "ticket, wifi is not working\".", "my_tickets")
            lines = [f"Ticket #{r['id']}: {r['subject']} — {r['status']}"
                     for r in rows]
            return finish("Your support tickets:\n" + "\n".join(lines),
                          "my_tickets")
        if student and re.search(
                r"\b(my leave|leave applications|leave status)\b", low) \
                and not re.search(r"\b(apply|submit|want|need|request)\b", low):
            plan = ["Check your leave applications"]
            tools.append("get_my_leave")
            rows = conn.execute(
                "SELECT id,from_date,to_date,reason,status FROM "
                "leave_applications WHERE student_id=? ORDER BY id DESC "
                "LIMIT 5", (student["id"],)).fetchall()
            if not rows:
                return finish("You have no leave applications yet. Ask me "
                              "to apply, for example \"apply for leave "
                              "tomorrow because of a family function\".",
                              "my_leave")
            lines = [f"Leave #{r['id']}: {fmt_date(r['from_date'])} to "
                     f"{fmt_date(r['to_date'])} ({r['reason']}) — "
                     f"{r['status']}" for r in rows]
            return finish("Your leave applications:\n" + "\n".join(lines),
                          "my_leave")
        if user["role"] == "faculty" and "advisee" in low and \
                "attendance" not in low and "summary" not in low:
            plan = ["Check your advisee list"]
            tools.append("get_advisees")
            rows = conn.execute(
                "SELECT u.name, s.roll_number FROM students s JOIN users u "
                "ON u.id=s.user_id WHERE s.advisor_id=? ORDER BY u.name",
                (user["id"],)).fetchall()
            if not rows:
                return finish("No students are assigned to you as advisees "
                              "yet.", "advisees")
            lines = [f"{r['name']} ({r['roll_number']})" for r in rows]
            return finish(f"Your advisees ({len(rows)}):\n"
                          + "\n".join(lines), "advisees")

        # --- class summary (faculty/admin only) ---
        if ("class" in low or "students below" in low or "below 75" in low
                or "advisee" in low or "all students" in low) and \
                ("attendance" in low or "below" in low or "summary" in low):
            if user["role"] == "student":
                plan = ["Check your access permissions",
                        "Refuse: class data is restricted to faculty/admin"]
                return finish("Class attendance summaries are available only to faculty "
                              "and administrators. I can show your own attendance instead.",
                              "rbac_refusal")
            plan = ["Verify faculty/admin role", "Check class attendance records",
                    "Compute percentages and flag students below 75%"]
            tools.append("class_attendance_summary")
            tool_result = tool_class_summary(
                conn, user["id"] if user["role"] == "faculty" else None)
            if not tool_result:
                return finish(
                    "No students are assigned to your class yet, so there "
                    "is no class attendance to summarise. Once students "
                    "are assigned to you as advisees, their attendance "
                    "will appear here.", "class_summary")
            if "below" in low:
                below = [s for s in tool_result if s["below_75"]]
                if not below:
                    return finish("No student is below 75% attendance. "
                                  "Everyone in the class is eligible for "
                                  "the examinations.", "class_summary")
                lines = [f"{s['name']} ({s['roll_number']}): "
                         f"{s['attendance_percentage']}%" for s in below]
                return finish(
                    f"{len(below)} student(s) below 75% attendance:\n"
                    + "\n".join(lines), "class_summary")
            lines = [f"{s['name']} ({s['roll_number']}): {s['attendance_percentage']}%"
                     + (" (below 75%)" if s["below_75"] else "")
                     for s in tool_result]
            return finish("Class attendance summary:\n" + "\n".join(lines), "class_summary")

        # --- attendance (+ eligibility: multi-step planning) ---
        # Personal attendance questions go to the ERP tool; general policy
        # questions ("what is the minimum attendance required?") go to RAG.
        personal = any(w in low for w in ["my ", "am i", "i have", "do i"])
        general_policy = any(w in low for w in
                             ["minimum", "required", "policy", "rule", "requirement"])
        subject_names = ["data science", "machine learning", "dbms",
                         "operating systems"]
        asked_subject = next((x for x in subject_names if x in low), None)
        if ("attendance" in low or asked_subject
                or "classes did i attend" in low or "classes have i attended" in low
                or "can i write" in low or "write exams" in low
                or ("eligible" in low and "exam" in low)) and \
                (personal or asked_subject or not general_policy):
            if not student:
                return finish("Attendance records are linked to student accounts. "
                              "Faculty can ask for the class attendance summary.",
                              "attendance_unavailable")
            wants_eligibility = any(w in low for w in
                                    ["eligible", "eligibility", "exam", "policy", "75",
                                     "write"])
            plan = ["Check your attendance record",
                    "Compute overall attendance percentage"]
            tools.append("get_attendance")
            att = tool_attendance(conn, student["id"])
            tool_result = att
            if att["total_classes"] == 0:
                return finish("No attendance has been recorded for your "
                              "account yet, so there is no percentage or "
                              "exam-eligibility result to show. Once your "
                              "classes are marked, ask me again.",
                              "attendance_unavailable")
            pct = att["overall_percentage"]
            if asked_subject and "overall" not in low:
                row = next((x for x in att["subjects"]
                            if x["subject"].lower() == asked_subject), None)
                if row:
                    return finish(
                        f"Your {row['subject']} attendance is "
                        f"{row['percentage']}% ({row['attended_classes']} of "
                        f"{row['total_classes']} classes). Your overall "
                        f"attendance is {pct}%.", "attendance")
            if "lowest" in low or "highest" in low:
                pick = (min if "lowest" in low else max)(
                    att["subjects"], key=lambda x: x["percentage"])
                word = "lowest" if "lowest" in low else "highest"
                return finish(
                    f"Your {word} subject attendance is {pick['subject']} "
                    f"at {pick['percentage']}% ({pick['attended_classes']} "
                    f"of {pick['total_classes']} classes). Your overall "
                    f"attendance is {pct}%.", "attendance")
            answer = (f"Your overall attendance is {pct}% "
                      f"({att['attended_classes']} of {att['total_classes']} classes).")
            if wants_eligibility:
                plan += ["Check the attendance policy in the official documents",
                         "Compare your percentage with the policy requirement",
                         "Answer with the policy source shown"]
                tools.append("search_knowledge_base")
                evidence = [e for e in get_kb().search(
                    "minimum attendance 75 percent eligible examinations", 3)
                    if e["source"] == "Attendance Policy"][:1]
                if pct >= 75:
                    answer += (" You meet the minimum 75% attendance requirement, so you "
                               "are eligible to appear for the semester end examinations.")
                elif pct >= 65:
                    answer += (" You are below the 75% requirement. As per policy, students "
                               "between 65% and 75% may apply for condonation with a medical "
                               "certificate, subject to the Principal's approval.")
                else:
                    answer += (" You are below 65%, so as per policy you are not eligible "
                               "for condonation and may have to repeat the semester courses.")
            return finish(answer, "attendance_eligibility" if wants_eligibility else "attendance")

        # --- salaries (faculty/admin only; students refused) ---
        if re.search(r"\b(salary|salaries|payslip|pay slip)\b", low):
            if user["role"] == "student":
                plan = ["Check your access permissions",
                        "Refuse: salary data is restricted to faculty/admin"]
                return finish("Salary information is available only to faculty, "
                              "staff and administrators. I can show your own "
                              "attendance, fees, or college policy information.",
                              "rbac_refusal")
            wants_summary = any(w in low for w in
                                ["summary", "all", "total", "everyone", "staff",
                                 "pending", "payroll"])
            if user["role"] == "admin" and wants_summary:
                plan = ["Verify admin role",
                        "Fetch salary records for the latest month",
                        "Compute payroll totals and pending payments"]
                tools.append("get_salary_summary")
                tool_result = tool_salary_summary(conn)
                s = tool_result
                return finish(
                    f"Salary summary for {fmt_month(s['month'])}: {len(s['employees'])} "
                    f"employees, total net payroll Rs. {inr(s['total_net'])}, "
                    f"paid Rs. {inr(s['paid_net'])}, pending "
                    f"Rs. {inr(s['pending_net'])} across {s['pending_count']} "
                    f"employee(s). Open the Salaries page to mark payments.",
                    "salary_summary")
            plan = ["Verify faculty/admin role",
                    "Fetch your salary record from college records",
                    "Prepare payslip summary"]
            tools.append("get_my_salary")
            tool_result = tool_salary(conn, user["id"])
            history = tool_result["history"]
            latest = tool_result["latest"]
            if not latest:
                return finish("No salary record was found for your account.",
                              "salary")
            month_names = ["january", "february", "march", "april", "may",
                           "june", "july", "august", "september", "october",
                           "november", "december"]
            asked = next((i + 1 for i, m in enumerate(month_names)
                          if m in low), None)
            if asked:
                row = next((r for r in history
                            if int(r["month"].split("-")[1]) == asked), None)
                if not row:
                    return finish(
                        f"No salary record was found for "
                        f"{month_names[asked - 1].title()}. The latest "
                        f"record is {fmt_month(latest['month'])} "
                        f"({latest['status']}).", "salary")
                latest = row
            elif "history" in low or "previous" in low:
                lines = [f"{fmt_month(r['month'])}: net Rs. {inr(r['net'])} "
                         f"— {r['status']}"
                         + (f", paid on {fmt_date(r['paid_on'])}"
                            if r["paid_on"] else "")
                         for r in history]
                return finish("Your salary history:\n" + "\n".join(lines),
                              "salary")
            elif "when" in low and "paid" in low:
                paid = [r for r in history if r["status"] == "Paid"]
                if paid:
                    last = paid[0]
                    note = (f" Your {fmt_month(latest['month'])} salary of "
                            f"Rs. {inr(latest['net'])} is still pending."
                            if latest["status"] != "Paid" else "")
                    return finish(
                        f"Your {fmt_month(last['month'])} salary of "
                        f"Rs. {inr(last['net'])} was paid on "
                        f"{fmt_date(last['paid_on'])}.{note}", "salary")
            return finish(
                f"Your {fmt_month(latest['month'])} salary: basic "
                f"Rs. {inr(latest['basic'])} + allowances "
                f"Rs. {inr(latest['allowances'])} - deductions "
                f"Rs. {inr(latest['deductions'])} = net "
                f"Rs. {inr(latest['net'])}. Status: {latest['status']}"
                + (f" (paid on {fmt_date(latest['paid_on'])})."
                   if latest["paid_on"] else "."),
                "salary")

        # --- fees ---
        if re.search(r"\b(fee|fees|tuition|balance|due)\b", low) and \
                not any(w in low for w in ["policy", "structure", "late fee",
                        "how much is the fee", "bus pass", "library", "fine",
                        "hostel fee", "condonation fee", "duplicate", "upi",
                        "net banking", "debit card", "receipt", "instalment",
                        "installment", "pay online", "how can i pay",
                        "how to pay"]):
            wants_fee_summary = any(
                w in low for w in ["summary", "all students", "collected",
                                   "outstanding", "everyone"])
            if wants_fee_summary and user["role"] != "admin":
                plan = ["Check your access permissions",
                        "Refuse: fee summaries are restricted to administrators"]
                return finish("Fee summaries for all students are available "
                              "only to administrators. I can show your own "
                              "fee balance instead." if student else
                              "Fee summaries are available only to "
                              "administrators.", "rbac_refusal")
            if user["role"] == "admin" and any(
                    w in low for w in ["summary", "all", "collected",
                                       "outstanding", "students", "pending"]):
                plan = ["Verify admin role",
                        "Fetch fee records for all students",
                        "Compute collected and outstanding totals"]
                tools.append("get_fees_summary")
                tool_result = tool_fees_summary(conn)
                s = tool_result
                if any(w in low for w in ["which students", "who has",
                                          "who have", "not paid", "pending fees"]):
                    pend = [x for x in s["students"]
                            if x.get("balance", 0) > 0]
                    if not pend:
                        return finish("All students have paid their fees "
                                      "in full. Nothing is outstanding.",
                                      "fees_summary")
                    lines = [f"{x['name']} ({x['roll_number']}): balance "
                             f"Rs. {inr(x['balance'])} of "
                             f"Rs. {inr(x['total_amount'])}"
                             for x in pend]
                    return finish(
                        f"{len(pend)} student(s) have a pending fee "
                        f"balance:\n" + "\n".join(lines)
                        + f"\nTotal outstanding: "
                          f"Rs. {inr(s['outstanding'])}.", "fees_summary")
                return finish(
                    f"Fee summary: total Rs. {inr(s['total_amount'])}, collected "
                    f"Rs. {inr(s['collected'])}, outstanding "
                    f"Rs. {inr(s['outstanding'])} from {s['pending_count']} "
                    f"student(s) with a pending balance. Open the Fees page to "
                    f"collect a payment.", "fees_summary")
            if not student:
                return finish("Individual fee records are linked to student "
                              "accounts. Administrators can ask for the fee "
                              "summary or open the Fees page.", "fees_unavailable")
            plan = ["Fetch your fee record from college records",
                    "Compute balance and payment status"]
            tools.append("get_fees")
            fee = tool_fees(conn, student["id"])
            tool_result = fee
            if not fee:
                return finish("No fee record was found for your account.", "fees")
            if any(w in low for w in ["last date", "due date", "deadline",
                                      "when should", "when to pay"]):
                if fee["balance"] <= 0:
                    answer = (f"Your semester {fee['semester']} fee of "
                              f"Rs. {inr(fee['total_amount'])} is fully "
                              f"paid, so nothing is due. The last date to "
                              f"pay was {fmt_date(fee['due_date'])}.")
                else:
                    answer = (f"The last date to pay your semester "
                              f"{fee['semester']} fee is "
                              f"{fmt_date(fee['due_date'])}. You have paid "
                              f"Rs. {inr(fee['paid_amount'])} of "
                              f"Rs. {inr(fee['total_amount'])}; "
                              f"Rs. {inr(fee['balance'])} is still pending.")
                return finish(answer, "fees")
            if fee["balance"] <= 0:
                answer = (f"Your semester {fee['semester']} fee of "
                          f"Rs. {inr(fee['total_amount'])} is fully paid. "
                          f"Balance: Rs. 0. Status: Paid.")
            else:
                answer = (f"Semester {fee['semester']} fee: total "
                          f"Rs. {inr(fee['total_amount'])}, paid "
                          f"Rs. {inr(fee['paid_amount'])}, balance "
                          f"Rs. {inr(fee['balance'])}. Status: Pending. "
                          f"Last date to pay: {fmt_date(fee['due_date'])}.")
            return finish(answer, "fees")

        # --- leave application (confirmation required) ---
        if "leave" in low and re.search(
                r"\b(apply|submit|want|need|request|take)\b", low) and not any(
                w in low for w in ["certificate", "policy", "approve", "who "]):
            if not student:
                return finish("Leave applications are available for student accounts.",
                              "leave_unavailable")
            try:
                from_date, to_date = parse_dates(text)
            except ValueError as e:
                plan = ["Understand leave request (dates + reason)",
                        "Reject invalid leave dates"]
                return finish(f"I can't prepare that leave application: {e} "
                              "Try a future date, for example "
                              "\"apply for leave tomorrow because of a "
                              "family function\".", "leave_invalid")
            reason = extract_reason(text, "leave")
            plan = ["Understand leave request (dates + reason)",
                    "Prepare leave application",
                    "Ask for your confirmation before submitting (safety step)"]
            pending_action = {"type": "leave", "from_date": from_date,
                              "to_date": to_date, "reason": reason}
            span = (fmt_date(from_date) if from_date == to_date else
                    f"{fmt_date(from_date)} to {fmt_date(to_date)}")
            return finish(f"I have prepared your leave application for "
                          f"{span}, reason: \"{reason}\". "
                          f"Please confirm to submit it.",
                          "leave_prepare")

        # --- amounts/dates the documents genuinely do not specify ---
        if "hostel" in low:
            # Removed facility: generic refusal, never name it, and make
            # sure no cached answer about it can ever be served.
            cache.clear()
            plan = ["Check the official college documents",
                    "That topic is not covered, so do not guess"]
            return finish("That information is not available in the "
                          "official college documents I can check, so I "
                          "can't answer it reliably. Try asking about "
                          "attendance, fees, exams, library, transport, "
                          "leave, or the academic calendar.",
                          "no_evidence")
        if "condonation fee" in low and any(
                w in low for w in ["amount", "how much", "entha"]):
            plan = ["Search the official college documents",
                    "Condonation fee amount is not specified"]
            tools.append("search_knowledge_base")
            evidence = [e for e in get_kb().search(
                "condonation medical certificate payment condonation fee", 3)
                if "condonation fee" in e["text"].lower()][:1]
            return finish("The attendance policy says condonation needs a "
                          "medical certificate and payment of the "
                          "condonation fee, but it does not state the fee "
                          "amount. Please check the amount with the "
                          "college office.", "policy_question")
        if "next holiday" in low:
            plan = ["Search the official college documents",
                    "No specific holiday date is listed"]
            return finish("The academic calendar does not list a specific "
                          "next holiday date. It only says the college "
                          "remains closed on all public holidays notified "
                          "by the state government.", "no_evidence")

        # --- policy / knowledge question (RAG) with semantic cache ---
        cached = cache.get(user["id"], text)
        if cached:
            latency = (time.time() - start) * 1000
            log_activity(user["id"], text, cached["intent"], cached["tools_called"],
                         [e["source"] for e in cached["evidence"]],
                         latency, True)
            return {**cached, "latency_ms": round(latency, 1)}
        plan = ["Search the official college documents",
                "Pick the parts of the document that answer the question",
                "Answer in plain words, with the source shown"]
        tools.append("search_knowledge_base")
        query = text
        if "scholarship" in low and any(w in low for w in
                                        ["last", "deadline", "before"]):
            query += " merit-cum-means apply before September"
        found = get_kb().search(query, 4)
        # Answer with the single most relevant official sentence; add a
        # second only when it is nearly as relevant (a genuinely two-part
        # answer). Anything weaker padded answers with unrelated text and
        # read as inaccurate.
        evidence = []
        if found and found[0]["score"] >= 0.18:
            evidence = [found[0]]
            for e in found[1:]:
                if len(evidence) >= 2:
                    break
                if e["score"] >= max(0.30, found[0]["score"] * 0.82) \
                        and e["text"] not in evidence[0]["text"]:
                    evidence.append(e)
        if not evidence:
            plan.append("No clear answer in the documents, so do not guess")
            return finish("That information is not available in the official college documents "
                          "I can check, so I can't answer it reliably. "
                          "Try asking about attendance, fees, exams, library, "
                          "leave, or the academic calendar.", "no_evidence")
        llm_answer = llm_phrase(text, evidence)
        answer = llm_answer or " ".join(e["text"] for e in evidence)
        result = finish(answer, "policy_question")
        cache.put(user["id"], text, result)
        return result
    finally:
        conn.close()


def confirm_action(user: dict, action: dict) -> dict:
    """Execute a previously prepared action after explicit confirmation."""
    if action.get("type") != "leave":
        raise ValueError("Unknown action type")
    if user["role"] != "student":
        raise PermissionError("Only students can submit leave applications")
    start, end = validate_leave_dates(action.get("from_date"),
                                      action.get("to_date"))
    reason = str(action.get("reason") or "Personal work").strip()[:200] \
        or "Personal work"
    conn = connect()
    try:
        student = student_record(conn, user["id"])
        if student is None:
            raise PermissionError("Only students can submit leave applications")
        duplicate = conn.execute(
            "SELECT id FROM leave_applications WHERE student_id=? AND "
            "from_date=? AND to_date=? AND status='Pending'",
            (student["id"], start.isoformat(), end.isoformat())).fetchone()
        if duplicate:
            raise ValueError(
                f"A pending leave application (#{duplicate['id']}) already "
                f"covers {fmt_date(start.isoformat())} to "
                f"{fmt_date(end.isoformat())}.")
        result = tool_create_leave(conn, student["id"], start.isoformat(),
                                   end.isoformat(), reason)
    finally:
        conn.close()
    log_activity(user["id"], "confirm leave", "leave_submit",
                 ["submit_leave_application"], [], 0, False)
    span = (fmt_date(result["from_date"])
            if result["from_date"] == result["to_date"] else
            f"{fmt_date(result['from_date'])} to {fmt_date(result['to_date'])}")
    return {"answer": f"Leave application #{result['id']} submitted for "
                      f"{span} (reason: {result['reason']}). "
                      f"Status: Pending approval.",
            "intent": "leave_submit", "plan": ["Verify confirmation",
            "Submit leave application to the college office"],
            "tools_called": ["submit_leave_application"], "evidence": [],
            "tool_result": result, "pending_action": None, "cache_hit": False}
