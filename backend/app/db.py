"""SQLite mock ERP: users, students, attendance, fees, leave, tickets, logs."""
import os
import sqlite3
import tempfile
from pathlib import Path

from .auth import hash_password, verify_password

BASE = Path(__file__).resolve().parent.parent
_REQUESTED_DB = Path(os.environ.get("AURORA_DB", BASE / "data" / "aurora.db"))
DB_PATH = _REQUESTED_DB


def _resolve_db_path() -> Path:
    """Pick a writable SQLite path; never crash on a read-only disk.

    On Render the disk is ephemeral but writable, so the default path
    works and demo data simply reseeds after a redeploy. If the folder
    cannot be created/written (locked-down host), fall back to the
    system temp directory.
    """
    global DB_PATH
    for candidate in (_REQUESTED_DB,
                      Path(tempfile.gettempdir()) / "aurora-agent.db"):
        try:
            candidate.parent.mkdir(parents=True, exist_ok=True)
            probe = sqlite3.connect(candidate)
            probe.execute("CREATE TABLE IF NOT EXISTS _write_probe (x INTEGER)")
            probe.execute("DROP TABLE IF EXISTS _write_probe")
            probe.commit()
            probe.close()
            if candidate != _REQUESTED_DB:
                print(f"WARNING: {_REQUESTED_DB} is not writable — "
                      f"using {candidate} for the SQLite database.",
                      flush=True)
            DB_PATH = candidate
            return candidate
        except Exception:
            continue
    DB_PATH = _REQUESTED_DB
    return _REQUESTED_DB


_resolve_db_path()


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('student','faculty','admin')),
  department TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS students (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER UNIQUE REFERENCES users(id),
  roll_number TEXT UNIQUE NOT NULL, department TEXT, section TEXT,
  semester INTEGER, advisor_id INTEGER REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS attendance (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id INTEGER REFERENCES students(id), subject TEXT,
  total_classes INTEGER, attended_classes INTEGER
);
CREATE TABLE IF NOT EXISTS fees (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id INTEGER REFERENCES students(id), semester INTEGER,
  total_amount REAL, paid_amount REAL, due_date TEXT
);
CREATE TABLE IF NOT EXISTS leave_applications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id INTEGER REFERENCES students(id),
  from_date TEXT, to_date TEXT, reason TEXT,
  status TEXT DEFAULT 'Pending', created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS support_tickets (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER REFERENCES users(id), category TEXT, subject TEXT,
  description TEXT, status TEXT DEFAULT 'Open',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT, content TEXT, added_by INTEGER,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS salaries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER REFERENCES users(id),
  employee_name TEXT NOT NULL, designation TEXT, department TEXT,
  month TEXT NOT NULL, basic REAL NOT NULL, allowances REAL NOT NULL DEFAULT 0,
  deductions REAL NOT NULL DEFAULT 0, net REAL NOT NULL,
  status TEXT DEFAULT 'Pending', paid_on TEXT,
  UNIQUE(employee_name, month)
);
CREATE TABLE IF NOT EXISTS activity_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER, query TEXT, intent TEXT, tools_called TEXT,
  retrieved_docs TEXT, latency_ms REAL, cache_hit INTEGER DEFAULT 0,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""

DEMO_USERS = [
    # name, email, password, role, department
    ("Admin", "admin@aurora.demo", "admin123", "admin", "Administration"),
    ("Dr. Meera Rao", "faculty@aurora.demo", "faculty123", "faculty", "CSE (AI & ML)"),
    ("Ananya Reddy", "ananya@aurora.demo", "student123", "student", "CSE (AI & ML)"),
    ("Rohan Sharma", "rohan@aurora.demo", "student123", "student", "CSE (AI & ML)"),
    ("Priya Nair", "priya@aurora.demo", "student123", "student", "CSE (AI & ML)"),
]

# roll, section, semester, [(subject,total,attended)...], (fee_total, fee_paid, due)
STUDENT_DATA = {
    "ananya@aurora.demo": ("22AIML001", "A", 4,
        [("Data Science", 40, 36), ("Machine Learning", 38, 33), ("DBMS", 36, 31), ("Operating Systems", 34, 29)],
        (85000, 85000, "2026-12-31")),
    "rohan@aurora.demo": ("22AIML002", "A", 4,
        [("Data Science", 40, 27), ("Machine Learning", 38, 25), ("DBMS", 36, 26), ("Operating Systems", 34, 23)],
        (85000, 40000, "2026-12-31")),
    "priya@aurora.demo": ("22AIML003", "A", 4,
        [("Data Science", 40, 32), ("Machine Learning", 38, 30), ("DBMS", 36, 27), ("Operating Systems", 34, 26)],
        (85000, 60000, "2026-12-31")),
}


# employee_name, email (portal user or None), designation, department,
# (basic, allowances, deductions) per month
SALARY_DATA = [
    ("Dr. Meera Rao", "faculty@aurora.demo", "Associate Professor",
     "CSE (AI & ML)", (92000, 28500, 12400)),
    ("Admin", "admin@aurora.demo", "Registrar", "Administration",
     (78000, 22000, 9800)),
    ("Prof. Arjun Patel", None, "Professor", "CSE (AI & ML)",
     (118000, 35400, 16800)),
    ("Dr. Sara Thomas", None, "Assistant Professor", "CSE (AI & ML)",
     (74000, 21800, 9200)),
    ("K. Venkatesh", None, "Lab Technician", "CSE (AI & ML)",
     (38000, 9400, 3600)),
    ("R. Lakshmi", None, "Office Superintendent", "Administration",
     (46000, 11200, 4700)),
]
SALARY_MONTHS = [("2026-10", "Paid", "2026-10-31"),
                 ("2026-11", "Paid", "2026-11-30"),
                 ("2026-12", "Pending", None)]


def seed_salaries(conn) -> None:
    if conn.execute("SELECT COUNT(*) c FROM salaries").fetchone()["c"]:
        return
    for name, email, designation, dept, (basic, allow, deduct) in SALARY_DATA:
        user_id = None
        if email:
            row = conn.execute("SELECT id FROM users WHERE email=?",
                               (email,)).fetchone()
            user_id = row["id"] if row else None
        for month, status, paid_on in SALARY_MONTHS:
            conn.execute(
                "INSERT OR IGNORE INTO salaries(user_id,employee_name,designation,"
                "department,month,basic,allowances,deductions,net,status,paid_on)"
                " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (user_id, name, designation, dept, month, basic, allow, deduct,
                 basic + allow - deduct, status, paid_on))


def ensure_demo_users(conn) -> dict:
    """Create demo accounts if missing; reset their passwords if an older
    database has stale/mismatched hashes, so demo logins always work."""
    ids = {}
    for name, email, pw, role, dept in DEMO_USERS:
        # The seeded demo accounts ARE the product demo (also on the live
        # site), but the admin password can be overridden in production
        # by setting ADMIN_PASSWORD in the host dashboard.
        if role == "admin" and os.environ.get("ADMIN_PASSWORD"):
            pw = os.environ["ADMIN_PASSWORD"]
        row = conn.execute(
            "SELECT id, password_hash FROM users WHERE email=?", (email,)).fetchone()
        if row is None:
            cur = conn.execute(
                "INSERT INTO users(name,email,password_hash,role,department) VALUES(?,?,?,?,?)",
                (name, email, hash_password(pw), role, dept))
            ids[email] = cur.lastrowid
        else:
            ids[email] = row["id"]
            if not verify_password(pw, row["password_hash"]):
                conn.execute(
                    "UPDATE users SET password_hash=?, role=?, department=? WHERE id=?",
                    (hash_password(pw), role, dept, row["id"]))
    return ids


def init_db() -> None:
    conn = connect()
    conn.executescript(SCHEMA)
    ids = ensure_demo_users(conn)
    for email, (roll, section, sem, att, fee) in STUDENT_DATA.items():
        existing = conn.execute(
            "SELECT id FROM students WHERE user_id=?", (ids[email],)).fetchone()
        if existing is None:
            cur = conn.execute(
                "INSERT INTO students(user_id,roll_number,department,section,semester,advisor_id)"
                " VALUES(?,?,?,?,?,?)",
                (ids[email], roll, "CSE (AI & ML)", section, sem, ids["faculty@aurora.demo"]))
            sid = cur.lastrowid
            conn.executemany(
                "INSERT INTO attendance(student_id,subject,total_classes,attended_classes) VALUES(?,?,?,?)",
                [(sid, s, t, a) for s, t, a in att])
            conn.execute(
                "INSERT INTO fees(student_id,semester,total_amount,paid_amount,due_date) VALUES(?,?,?,?,?)",
                (sid, sem, fee[0], fee[1], fee[2]))
    seed_salaries(conn)
    from .portal import seed_portal
    seed_portal(conn)
    conn.commit()
    conn.close()


def row_to_dict(row):
    return dict(row) if row else None
