"""Portal data layer: courses, timetable, results, library,
transport, notices, fee payments and notifications.

Everything here shares the same SQLite database as the assistant, so a
fee paid on the Fees page is the balance Aurora quotes in chat, a leave
applied from the form is the leave Aurora lists, and so on.
"""
import secrets
from datetime import date, timedelta

PORTAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS courses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT UNIQUE NOT NULL, name TEXT NOT NULL, credits REAL NOT NULL,
  faculty_name TEXT, department TEXT, semester INTEGER, section TEXT,
  room TEXT
);
CREATE TABLE IF NOT EXISTS enrollments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id INTEGER REFERENCES students(id),
  course_id INTEGER REFERENCES courses(id),
  UNIQUE(student_id, course_id)
);
CREATE TABLE IF NOT EXISTS timetable (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  day TEXT NOT NULL, start_time TEXT NOT NULL, end_time TEXT NOT NULL,
  subject TEXT NOT NULL, faculty_name TEXT, room TEXT,
  kind TEXT DEFAULT 'Lecture', semester INTEGER, section TEXT
);
CREATE TABLE IF NOT EXISTS results (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id INTEGER REFERENCES students(id), semester INTEGER,
  subject TEXT, grade TEXT, grade_points REAL, credits REAL
);
CREATE TABLE IF NOT EXISTS library_loans (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id INTEGER REFERENCES students(id), title TEXT, author TEXT,
  issued_on TEXT, due_on TEXT, returned_on TEXT,
  status TEXT DEFAULT 'Issued', fine REAL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS transport (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id INTEGER UNIQUE REFERENCES students(id), route TEXT,
  pickup_point TEXT, bus_number TEXT, pass_valid_until TEXT,
  fee_status TEXT DEFAULT 'Paid'
);
CREATE TABLE IF NOT EXISTS notices (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL, body TEXT NOT NULL, category TEXT DEFAULT 'General',
  audience TEXT DEFAULT 'all', pinned INTEGER DEFAULT 0,
  posted_by TEXT DEFAULT 'Registrar office',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS fee_payments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id INTEGER REFERENCES students(id), amount REAL NOT NULL,
  method TEXT DEFAULT 'UPI', reference TEXT, receipt_no TEXT,
  paid_on TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS notification_reads (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER REFERENCES users(id), notif_key TEXT,
  UNIQUE(user_id, notif_key)
);
CREATE TABLE IF NOT EXISTS password_resets (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT NOT NULL, token_hash TEXT, expires_at TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""

# code, name, credits, faculty, room
COURSES = [
    ("AIML401", "Data Science", 4, "Dr. Sara Thomas", "C-204"),
    ("AIML402", "Machine Learning", 4, "Dr. Meera Rao", "C-204"),
    ("AIML403", "DBMS", 3, "Prof. Arjun Patel", "C-204"),
    ("AIML404", "Operating Systems", 3, "Dr. Meera Rao", "C-204"),
    ("AIML405", "Data Science Lab", 1.5, "K. Venkatesh", "Lab 3"),
    ("AIML406", "Machine Learning Lab", 1.5, "Dr. Meera Rao", "Lab 2"),
]
COURSE_FACULTY = {name: fac for _, name, _, fac, _ in COURSES}
COURSE_ROOM = {name: room for _, name, _, _, room in COURSES}

# day -> [(start, end, subject, kind), ...]
TIMETABLE = {
    "Monday": [("09:00", "09:50", "Data Science", "Lecture"),
               ("09:50", "10:40", "Machine Learning", "Lecture"),
               ("10:55", "11:45", "DBMS", "Lecture"),
               ("11:45", "12:35", "Operating Systems", "Lecture"),
               ("13:30", "15:10", "Data Science Lab", "Lab"),
               ("15:10", "16:00", "Mentoring", "Tutorial")],
    "Tuesday": [("09:00", "09:50", "Machine Learning", "Lecture"),
                ("09:50", "10:40", "Data Science", "Lecture"),
                ("10:55", "11:45", "Operating Systems", "Lecture"),
                ("11:45", "12:35", "DBMS", "Lecture"),
                ("13:30", "15:10", "Machine Learning Lab", "Lab"),
                ("15:10", "16:00", "Library", "Self study")],
    "Wednesday": [("09:00", "09:50", "DBMS", "Lecture"),
                  ("09:50", "10:40", "Operating Systems", "Lecture"),
                  ("10:55", "11:45", "Data Science", "Lecture"),
                  ("11:45", "12:35", "Machine Learning", "Lecture"),
                  ("13:30", "14:20", "Data Science", "Tutorial"),
                  ("14:20", "15:10", "Aptitude & Placements", "Training"),
                  ("15:10", "16:00", "Sports", "Activity")],
    "Thursday": [("09:00", "09:50", "Operating Systems", "Lecture"),
                 ("09:50", "10:40", "DBMS", "Lecture"),
                 ("10:55", "11:45", "Machine Learning", "Lecture"),
                 ("11:45", "12:35", "Data Science", "Lecture"),
                 ("13:30", "15:10", "Data Science Lab", "Lab"),
                 ("15:10", "16:00", "Machine Learning", "Tutorial")],
    "Friday": [("09:00", "09:50", "Data Science", "Lecture"),
               ("09:50", "10:40", "Machine Learning", "Lecture"),
               ("10:55", "11:45", "DBMS", "Lecture"),
               ("11:45", "12:35", "Operating Systems", "Lecture"),
               ("13:30", "15:10", "Machine Learning Lab", "Lab"),
               ("15:10", "16:00", "Clubs & Societies", "Activity")],
    "Saturday": [("09:00", "09:50", "Machine Learning", "Tutorial"),
                 ("09:50", "10:40", "DBMS", "Tutorial"),
                 ("10:55", "12:35", "Mini Project", "Project")],
}
EXTRA_FACULTY = {"Mentoring": "Dr. Meera Rao", "Library": "—",
                 "Aptitude & Placements": "Placement Cell",
                 "Sports": "Physical Education", "Clubs & Societies": "Student Affairs",
                 "Mini Project": "Dr. Meera Rao"}
EXTRA_ROOM = {"Mentoring": "C-204", "Library": "Central Library",
              "Aptitude & Placements": "Seminar Hall 1", "Sports": "Playground",
              "Clubs & Societies": "Activity Centre", "Mini Project": "Lab 2"}

RESULT_SUBJECTS = {
    1: [("Engineering Mathematics I", 4), ("Programming in C", 4),
        ("Engineering Physics", 3), ("English for Engineers", 2),
        ("Basic Electrical Engineering", 3)],
    2: [("Engineering Mathematics II", 4), ("Data Structures", 4),
        ("Digital Logic Design", 3), ("Object Oriented Programming", 3),
        ("Environmental Science", 2)],
    3: [("Probability & Statistics", 4), ("Python for Data Science", 4),
        ("Computer Organisation", 3), ("Discrete Mathematics", 3),
        ("Database Concepts", 3)],
}
# Grade points on the college 4.0 scale (maximum GPA is 4.0).
GRADE_POINTS = {"A+": 4.0, "A": 3.7, "A-": 3.3, "B+": 3.3, "B": 3.0,
                "B-": 2.7, "C+": 2.7, "C": 2.3, "C-": 2.0, "D": 1.0,
                "F": 0.0}
# grade pattern per roll number, cycled across subjects/semesters
GRADE_PATTERNS = {
    "22AIML001": ["A", "A+", "A", "B+", "A",
                  "A+", "A", "A", "B+", "A",
                  "A", "A+", "A", "A", "B+"],
    "22AIML002": ["B", "B+", "C+", "B", "B+",
                  "B", "C+", "B+", "B+", "B",
                  "B+", "B", "C+", "B", "B+"],
    "22AIML003": ["A", "B+", "A", "A", "B+",
                  "B+", "A", "B+", "A", "B+",
                  "A", "B+", "A", "B+", "A"],
}


_OLD_SCALE = {10: 4.0, 9: 3.7, 8: 3.3, 7: 3.0, 6: 2.7, 5: 2.3, 4: 2.0}


def normalize_grade_points(grade, points):
    """Any value above 4.0 is a leftover from the old 10-point scale;
    convert it by grade letter (falling back to the numeric mapping)."""
    try:
        points = float(points)
    except (TypeError, ValueError):
        return GRADE_POINTS.get(grade, 0.0)
    if points <= 4.0:
        return points
    if grade in GRADE_POINTS:
        return GRADE_POINTS[grade]
    return _OLD_SCALE.get(round(points), 4.0)


def heal_results(conn) -> None:
    """Bulletproof upgrade heal: rescale every stored result above the
    4.0 maximum, on every startup and every read, so an old database
    carried over from a previous version can never show 9.08/10.0."""
    rows = conn.execute(
        "SELECT id, grade, grade_points FROM results"
        " WHERE grade_points > 4").fetchall()
    for row in rows:
        conn.execute(
            "UPDATE results SET grade_points=? WHERE id=?",
            (normalize_grade_points(row["grade"], row["grade_points"]),
             row["id"]))
    if rows:
        conn.commit()


def purge_removed_facility(conn) -> None:
    """Remove every trace of the removed facility from old databases:
    knowledge documents, notices and ticket text mentioning it."""
    conn.execute("DROP TABLE IF EXISTS hostel")
    conn.execute(
        "DELETE FROM documents WHERE lower(title) LIKE '%hostel%'"
        " OR lower(content) LIKE '%hostel%'")
    conn.execute(
        "DELETE FROM notices WHERE lower(title) LIKE '%hostel%'"
        " OR lower(body) LIKE '%hostel%'")
    for table, cols in (("support_tickets", ("subject", "description", "category")),):
        for col in cols:
            conn.execute(
                f"UPDATE {table} SET {col}=REPLACE(REPLACE({col},"
                " 'hostel', 'campus'), 'Hostel', 'Campus')"
                f" WHERE lower({col}) LIKE '%hostel%'")
    conn.commit()


def _student_ids_by_roll(conn):
    return {r["roll_number"]: r["id"] for r in conn.execute(
        "SELECT id, roll_number FROM students")}


def seed_portal(conn) -> None:
    """Create portal tables and seed them once (idempotent)."""
    conn.executescript(PORTAL_SCHEMA)
    # profile columns on users (added after first release)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(users)")}
    for col in ("phone", "address"):
        if col not in cols:
            conn.execute(f"ALTER TABLE users ADD COLUMN {col} TEXT DEFAULT ''")

    today = date.today()
    by_roll = _student_ids_by_roll(conn)

    # Self-heal upgrades from older versions (see heal_results /
    # purge_removed_facility): 10-point grade values and removed-facility
    # documents/notices persisting in a carried-over database.
    heal_results(conn)
    purge_removed_facility(conn)
    conn.execute("UPDATE notices SET body=REPLACE(body, 'CGPA of 7.5 or above',"
                 " 'overall grade point average of 3.0 or above (on the 4.0 scale)')")
    conn.execute("UPDATE notices SET body=REPLACE(body,"
                 " 'CGPA of 3.0 or above (on the 4.0 scale)',"
                 " 'overall grade point average of 3.0 or above (on the 4.0 scale)')")

    if not conn.execute("SELECT COUNT(*) FROM courses").fetchone()[0]:
        conn.executemany(
            "INSERT INTO courses(code,name,credits,faculty_name,department,"
            "semester,section,room) VALUES(?,?,?,?,?,?,?,?)",
            [(c, n, cr, f, "CSE (AI & ML)", 4, "A", room)
             for c, n, cr, f, room in COURSES])
    course_ids = [r["id"] for r in conn.execute("SELECT id FROM courses")]
    for sid in by_roll.values():
        for cid in course_ids:
            conn.execute("INSERT OR IGNORE INTO enrollments(student_id,course_id)"
                         " VALUES(?,?)", (sid, cid))

    if not conn.execute("SELECT COUNT(*) FROM timetable").fetchone()[0]:
        rows = []
        for day, slots in TIMETABLE.items():
            for start, end, subject, kind in slots:
                rows.append((day, start, end, subject,
                             COURSE_FACULTY.get(subject) or EXTRA_FACULTY.get(subject, "—"),
                             COURSE_ROOM.get(subject) or EXTRA_ROOM.get(subject, "C-204"),
                             kind, 4, "A"))
        conn.executemany(
            "INSERT INTO timetable(day,start_time,end_time,subject,faculty_name,"
            "room,kind,semester,section) VALUES(?,?,?,?,?,?,?,?,?)", rows)

    if not conn.execute("SELECT COUNT(*) FROM results").fetchone()[0]:
        for roll, sid in by_roll.items():
            pattern = GRADE_PATTERNS.get(roll)
            if not pattern:
                continue
            i = 0
            for sem, subjects in RESULT_SUBJECTS.items():
                for subject, credits in subjects:
                    grade = pattern[i % len(pattern)]
                    points = GRADE_POINTS[grade]
                    i += 1
                    conn.execute(
                        "INSERT INTO results(student_id,semester,subject,grade,"
                        "grade_points,credits) VALUES(?,?,?,?,?,?)",
                        (sid, sem, subject, grade, points, credits))

    if not conn.execute("SELECT COUNT(*) FROM library_loans").fetchone()[0]:
        loans = {
            "22AIML001": [
                ("Hands-On Machine Learning", "Aurélien Géron", -9, 5, None, "Issued", 0),
                ("Database System Concepts", "Silberschatz, Korth & Sudarshan", -16, -2, None, "Issued", 4),
                ("Python Crash Course", "Eric Matthes", -40, -26, -28, "Returned", 0)],
            "22AIML002": [
                ("Operating System Concepts", "Silberschatz, Galvin & Gagne", -6, 8, None, "Issued", 0)],
            "22AIML003": [
                ("Introduction to Data Science", "Laura Igual & Santi Seguí", -11, 3, None, "Issued", 0),
                ("Designing Data-Intensive Applications", "Martin Kleppmann", -4, 10, None, "Issued", 0)],
        }
        for roll, items in loans.items():
            sid = by_roll.get(roll)
            if not sid:
                continue
            for title, author, issued, due, returned, status, fine in items:
                conn.execute(
                    "INSERT INTO library_loans(student_id,title,author,issued_on,"
                    "due_on,returned_on,status,fine) VALUES(?,?,?,?,?,?,?,?)",
                    (sid, title, author,
                     (today + timedelta(days=issued)).isoformat(),
                     (today + timedelta(days=due)).isoformat(),
                     (today + timedelta(days=returned)).isoformat() if returned else None,
                     status, fine))

    if not conn.execute("SELECT COUNT(*) FROM transport").fetchone()[0]:
        for roll, route, pickup, bus in (
                ("22AIML002", "Route 7 — Uppal to Campus", "Uppal Ring Road", "TS-07-4412"),
                ("22AIML003", "Route 3 — LB Nagar to Campus", "LB Nagar Metro", "TS-03-2218")):
            if roll in by_roll:
                conn.execute(
                    "INSERT INTO transport(student_id,route,pickup_point,bus_number,"
                    "pass_valid_until) VALUES(?,?,?,?,?)",
                    (by_roll[roll], route, pickup, bus, "2027-05-31"))

    if not conn.execute("SELECT COUNT(*) FROM notices").fetchone()[0]:
        notices = [
            ("Semester end examinations begin 20 April 2027",
             "The even-semester end examinations begin on 20 April 2027. Hall tickets "
             "will be issued from the examination section a week before the first paper. "
             "Carry your college identity card and hall ticket to every examination.",
             "Examinations", "all", 1, -2),
            ("First internal assessment tests: 9–14 February 2027",
             "The first internal assessment tests for the even semester are scheduled "
             "from 9 February 2027 to 14 February 2027. The subject-wise schedule will "
             "be displayed on department notice boards.",
             "Examinations", "all", 1, -4),
            ("Semester fee last date: 31 December 2026",
             "The semester fee for B.Tech programmes must be paid on or before "
             "31 December 2026 for the even semester. A late fee applies after the due "
             "date. Receipts can be downloaded from the Fees page after payment.",
             "Fees", "student", 1, -6),
            ("Merit-cum-means scholarship applications open",
             "Applications for the merit-cum-means scholarship are open. Students with "
             "a family income below the notified limit and an overall grade "
             "point average of 3.0 or above "
             "(on the 4.0 scale) may "
             "apply at the scholarship section with income and marks certificates.",
             "Scholarships", "student", 0, -8),
            ("Placement training sessions every Wednesday",
             "The Training and Placement Cell conducts aptitude and soft-skills training "
             "every Wednesday afternoon. Final and pre-final year students should attend "
             "in the Seminar Hall 1 slot shown in the timetable.",
             "Placements", "all", 0, -10),
            ("Library extended hours during examinations",
             "The central library will remain open until 10 PM on working days during "
             "the examination period. Books issued for 14 days can be renewed once from "
             "the library desk.",
             "Library", "all", 0, -12),
            ("Faculty: submit internal marks by 20 February",
             "Faculty members are requested to submit first internal assessment marks "
             "to the examination section on or before 20 February 2027.",
             "Academics", "faculty", 0, -3),
        ]
        for title, body, category, audience, pinned, days_ago in notices:
            conn.execute(
                "INSERT INTO notices(title,body,category,audience,pinned,created_at)"
                " VALUES(?,?,?,?,?,?)",
                (title, body, category, audience, pinned,
                 (today + timedelta(days=days_ago)).isoformat() + " 09:00:00"))

    if not conn.execute("SELECT COUNT(*) FROM fee_payments").fetchone()[0]:
        # Past instalments that add up to each student's paid_amount.
        history = {"22AIML001": [(50000, "UPI", -120), (35000, "Net banking", -30)],
                   "22AIML002": [(40000, "UPI", -45)],
                   "22AIML003": [(40000, "Card", -90), (20000, "UPI", -15)]}
        for roll, payments in history.items():
            sid = by_roll.get(roll)
            if not sid:
                continue
            for i, (amount, method, days_ago) in enumerate(payments, 1):
                conn.execute(
                    "INSERT INTO fee_payments(student_id,amount,method,reference,"
                    "receipt_no,paid_on) VALUES(?,?,?,?,?,?)",
                    (sid, amount, method, f"TXN{secrets.randbelow(900000000) + 100000000}",
                     f"AUR-2026-{roll[-3:]}-{i}",
                     (today + timedelta(days=days_ago)).isoformat() + " 11:30:00"))

    # friendly profile defaults for the seeded accounts
    conn.execute("UPDATE users SET phone='98765 43210',"
                 " address='Aurora University, Hyderabad'"
                 " WHERE email LIKE '%@aurora.demo' AND (phone IS NULL OR phone='')")


def ensure_student_portal(conn, student_id: int) -> None:
    """Newly registered students get the semester courses so every portal
    page has something real to show."""
    n = conn.execute("SELECT COUNT(*) FROM enrollments WHERE student_id=?",
                     (student_id,)).fetchone()[0]
    if not n:
        for r in conn.execute("SELECT id FROM courses"):
            conn.execute("INSERT OR IGNORE INTO enrollments(student_id,course_id)"
                         " VALUES(?,?)", (student_id, r["id"]))


def day_name(d: date | None = None) -> str:
    return (d or date.today()).strftime("%A")


def timetable_rows(conn, faculty_name: str | None = None):
    if faculty_name:
        rows = conn.execute(
            "SELECT * FROM timetable WHERE faculty_name=? "
            "ORDER BY CASE day WHEN 'Monday' THEN 1 WHEN 'Tuesday' THEN 2 "
            "WHEN 'Wednesday' THEN 3 WHEN 'Thursday' THEN 4 WHEN 'Friday' THEN 5 "
            "WHEN 'Saturday' THEN 6 ELSE 7 END, start_time", (faculty_name,))
    else:
        rows = conn.execute(
            "SELECT * FROM timetable ORDER BY CASE day WHEN 'Monday' THEN 1 "
            "WHEN 'Tuesday' THEN 2 WHEN 'Wednesday' THEN 3 WHEN 'Thursday' THEN 4 "
            "WHEN 'Friday' THEN 5 WHEN 'Saturday' THEN 6 ELSE 7 END, start_time")
    return [dict(r) for r in rows]


def notices_for(conn, role: str):
    rows = conn.execute(
        "SELECT * FROM notices WHERE audience IN ('all', ?) "
        "ORDER BY pinned DESC, created_at DESC, id DESC", (role,))
    return [dict(r) for r in rows]


def results_for(conn, student_id: int):
    heal_results(conn)  # read-time heal: never serve 10-scale values
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM results WHERE student_id=? ORDER BY semester, id",
        (student_id,))]
    semesters = []
    total_points = total_credits = 0.0
    for sem in sorted({r["semester"] for r in rows}):
        subjects = [r for r in rows if r["semester"] == sem]
        credits = sum(r["credits"] for r in subjects)
        points = sum(r["grade_points"] * r["credits"] for r in subjects)
        semesters.append({
            "semester": sem, "subjects": subjects,
            "sgpa": round(points / credits, 2) if credits else 0,
            "credits": credits})
        total_points += points
        total_credits += credits
    overall = round(total_points / total_credits, 2) if total_credits else 0
    return {"semesters": semesters, "overall_gpa": min(overall, 4.0),
            "cgpa": min(overall, 4.0),  # legacy key, same 4.0 value
            "total_credits": total_credits}
