"""
Final Library Management System
---------------------------------
Roles:
  student    → profile, courses, GPA, browse books, request to borrow
  faculty    → profile, student records, browse books, request to borrow
  librarian  → all of the above + manage books (CRUD), approve/reject
               requests, view overdue/returned, manage library members (CRUD)

Librarian = faculty member who selected "Librarian" as designation.
Stored as: faculty.is_librarian = 1

Install: pip install flask pymysql cryptography bcrypt
Run:     python app.py  →  http://127.0.0.1:5000
"""

import pymysql, pymysql.cursors, bcrypt
from functools import wraps
from datetime import date, timedelta
from flask import (Flask, render_template, request, redirect,
                   url_for, session, flash, jsonify)

app = Flask(__name__)
app.secret_key = "library_system_secret_key_change_this"

DB_CONFIG = {
    "host":        "localhost",
    "user":        "root",
    "password":    "8808",   # ← change this to your MySQL password
    "database":    "final_library_management",
    "cursorclass": pymysql.cursors.DictCursor,
    "charset":     "utf8mb4",
}

def get_db(): return pymysql.connect(**DB_CONFIG)
def hash_pw(p): return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()
def check_pw(p, h): return bcrypt.checkpw(p.encode(), h.encode())


# ── Auth helpers ──────────────────────────────────────────────
def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please sign in first.", "error")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def librarian_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("is_librarian"):
            flash("Librarian access only.", "error")
            return redirect(url_for("dashboard"))
        return fn(*args, **kwargs)
    return wrapper

def faculty_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("user_role") != "faculty":
            flash("Faculty access only.", "error")
            return redirect(url_for("dashboard"))
        return fn(*args, **kwargs)
    return wrapper


# ════════════════════════════════════════════════════════════
#  AUTH
# ════════════════════════════════════════════════════════════

@app.route("/")
def index():
    return redirect(url_for("dashboard") if "user_id" in session else url_for("login"))


@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email","").strip()
        pw    = request.form.get("password","")
        role  = request.form.get("role","student")
        table = "students" if role == "student" else "faculty"
        db = get_db(); cur = db.cursor()
        cur.execute(f"SELECT * FROM {table} WHERE email=%s", (email,))
        user = cur.fetchone(); cur.close(); db.close()
        if user and check_pw(pw, user["password"]):
            session["user_id"]      = user["id"]
            session["user_name"]    = user["name"]
            session["user_role"]    = role
            session["is_librarian"] = bool(user.get("is_librarian", 0)) if role == "faculty" else False
            flash(f"Welcome back, {user['name']}!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "error")
    return render_template("login.html")


@app.route("/register/student", methods=["GET","POST"])
def register_student():
    if request.method == "POST":
        name=request.form.get("name","").strip()
        email=request.form.get("email","").strip()
        sid=request.form.get("student_id","").strip()
        pw=request.form.get("password","")
        program=request.form.get("program","")
        year=request.form.get("year","")
        if not all([name,email,sid,pw]):
            flash("Please fill all required fields.","error")
            return render_template("register_student.html")
        db=get_db(); cur=db.cursor()
        try:
            cur.execute("INSERT INTO students (name,email,student_id,password,program,year) VALUES (%s,%s,%s,%s,%s,%s)",
                        (name,email,sid,hash_pw(pw),program,year))
            db.commit(); flash("Account created! Please sign in.","success")
            return redirect(url_for("login"))
        except: db.rollback(); flash("Email or Student ID already registered.","error")
        finally: cur.close(); db.close()
    return render_template("register_student.html")


@app.route("/register/faculty", methods=["GET","POST"])
def register_faculty():
    if request.method == "POST":
        name=request.form.get("name","").strip()
        email=request.form.get("email","").strip()
        eid=request.form.get("employee_id","").strip()
        pw=request.form.get("password","")
        dept=request.form.get("department","")
        desig=request.form.get("designation","")
        is_lib = 1 if desig == "Librarian" else 0
        if not all([name,email,eid,pw]):
            flash("Please fill all required fields.","error")
            return render_template("register_faculty.html")
        db=get_db(); cur=db.cursor()
        try:
            cur.execute("INSERT INTO faculty (name,email,employee_id,password,department,designation,is_librarian) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                        (name,email,eid,hash_pw(pw),dept,desig,is_lib))
            db.commit()
            flash(f'{"Librarian" if is_lib else "Faculty"} account created! Please sign in.','success')
            return redirect(url_for("login"))
        except: db.rollback(); flash("Email or Employee ID already registered.","error")
        finally: cur.close(); db.close()
    return render_template("register_faculty.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Signed out successfully.","success")
    return redirect(url_for("login"))


# ════════════════════════════════════════════════════════════
#  DASHBOARD  (role-aware)
# ════════════════════════════════════════════════════════════

@app.route("/dashboard")
@login_required
def dashboard():
    role   = session["user_role"]
    uid    = session["user_id"]
    is_lib = session.get("is_librarian", False)
    db = get_db(); cur = db.cursor()

    if role == "student":
        cur.execute("SELECT * FROM students WHERE id=%s",(uid,))
        user = cur.fetchone()
        cur.execute("""SELECT c.code,c.name,c.credits,e.grade,e.status
            FROM enrolments e JOIN courses c ON c.id=e.course_id WHERE e.student_id=%s""",(uid,))
        enrolments = cur.fetchall()
        grade_map={"A":4.0,"A-":3.7,"B+":3.3,"B":3.0,"B-":2.7,"C+":2.3,"C":2.0}
        tp=tc=0
        for e in enrolments:
            if e["grade"] and e["grade"] in grade_map:
                tp+=grade_map[e["grade"]]*e["credits"]; tc+=e["credits"]
        gpa=round(tp/tc,2) if tc else 0.0
        cur.execute("SELECT COUNT(*) as c FROM books"); total_books=cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) as c FROM borrow_requests WHERE requester_id=%s AND requester_type='student' AND status='Approved'",(uid,))
        active_borrows=cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) as c FROM borrow_requests WHERE requester_id=%s AND requester_type='student' AND status='Pending'",(uid,))
        pending=cur.fetchone()["c"]
        cur.execute("""SELECT br.request_id,b.title,br.status,br.request_date,br.due_date
            FROM borrow_requests br JOIN books b ON b.book_id=br.book_id
            WHERE br.requester_id=%s AND br.requester_type='student'
            ORDER BY br.request_id DESC LIMIT 5""",(uid,))
        my_requests=cur.fetchall()
        cur.close(); db.close()
        return render_template("dashboard_student.html",user=user,enrolments=enrolments,
            gpa=gpa,total_books=total_books,active_borrows=active_borrows,
            pending=pending,my_requests=my_requests)

    else:  # faculty or librarian
        cur.execute("SELECT * FROM faculty WHERE id=%s",(uid,))
        user = cur.fetchone()
        cur.execute("SELECT COUNT(*) as c FROM students"); s_cnt=cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) as c FROM faculty WHERE is_librarian=0"); f_cnt=cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) as c FROM books"); b_cnt=cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) as c FROM borrow_requests WHERE status='Pending'"); pend_cnt=cur.fetchone()["c"]

        if is_lib:
            cur.execute("SELECT COUNT(*) as c FROM borrow_requests WHERE status='Approved'"); act_cnt=cur.fetchone()["c"]
            cur.execute("SELECT COUNT(*) as c FROM borrow_requests WHERE status='Approved' AND due_date<CURDATE()"); ov_cnt=cur.fetchone()["c"]
            cur.execute("SELECT COUNT(*) as c FROM members"); m_cnt=cur.fetchone()["c"]
            cur.execute("""SELECT br.request_id,br.requester_type,br.status,br.request_date,br.due_date,
                b.title,COALESCE(s.name,f.name) as requester_name
                FROM borrow_requests br
                JOIN books b ON b.book_id=br.book_id
                LEFT JOIN students s ON s.id=br.requester_id AND br.requester_type='student'
                LEFT JOIN faculty  f ON f.id=br.requester_id AND br.requester_type='faculty'
                WHERE br.status='Pending' ORDER BY br.request_id ASC LIMIT 8""")
            pending_reqs=cur.fetchall()
            cur.close(); db.close()
            return render_template("dashboard_librarian.html",user=user,
                s_cnt=s_cnt,f_cnt=f_cnt,b_cnt=b_cnt,pend_cnt=pend_cnt,
                act_cnt=act_cnt,ov_cnt=ov_cnt,m_cnt=m_cnt,pending_reqs=pending_reqs)
        else:
            cur.execute("""SELECT br.request_id,b.title,br.status,br.request_date,br.due_date
                FROM borrow_requests br JOIN books b ON b.book_id=br.book_id
                WHERE br.requester_id=%s AND br.requester_type='faculty'
                ORDER BY br.request_id DESC LIMIT 5""",(uid,))
            my_requests=cur.fetchall()
            cur.execute("SELECT COUNT(*) as c FROM borrow_requests WHERE requester_id=%s AND requester_type='faculty' AND status='Approved'",(uid,))
            active_borrows=cur.fetchone()["c"]
            cur.close(); db.close()
            return render_template("dashboard_faculty.html",user=user,
                s_cnt=s_cnt,f_cnt=f_cnt,b_cnt=b_cnt,pend_cnt=pend_cnt,
                active_borrows=active_borrows,my_requests=my_requests)


# ════════════════════════════════════════════════════════════
#  STUDENT – Profile & Courses
# ════════════════════════════════════════════════════════════

@app.route("/student/profile", methods=["GET","POST"])
@login_required
def student_profile():
    uid=session["user_id"]; db=get_db(); cur=db.cursor()
    if request.method=="POST":
        cur.execute("UPDATE students SET name=%s,program=%s,year=%s,phone=%s WHERE id=%s",
            (request.form.get("name"),request.form.get("program"),
             request.form.get("year"),request.form.get("phone"),uid))
        db.commit(); session["user_name"]=request.form.get("name")
        flash("Profile updated!","success"); cur.close(); db.close()
        return redirect(url_for("student_profile"))
    cur.execute("SELECT * FROM students WHERE id=%s",(uid,))
    user=cur.fetchone(); cur.close(); db.close()
    return render_template("student_profile.html",user=user)


@app.route("/student/courses")
@login_required
def student_courses():
    uid=session["user_id"]; db=get_db(); cur=db.cursor()
    cur.execute("""SELECT c.code,c.name,c.credits,e.grade,e.status
        FROM enrolments e JOIN courses c ON c.id=e.course_id WHERE e.student_id=%s""",(uid,))
    enrolments=cur.fetchall(); cur.close(); db.close()
    return render_template("student_courses.html",enrolments=enrolments)


@app.route("/student/courses/catalog")
@login_required
def course_catalog():
    uid=session["user_id"]; db=get_db(); cur=db.cursor()
    cur.execute("SELECT * FROM courses ORDER BY code")
    all_courses=cur.fetchall()
    cur.execute("SELECT course_id FROM enrolments WHERE student_id=%s",(uid,))
    enrolled_ids={r["course_id"] for r in cur.fetchall()}
    cur.close(); db.close()
    return render_template("course_catalog.html",all_courses=all_courses,enrolled_ids=enrolled_ids)


@app.route("/enrol/<int:course_id>", methods=["POST"])
@login_required
def enrol(course_id):
    uid=session["user_id"]; db=get_db(); cur=db.cursor()
    try:
        cur.execute("INSERT INTO enrolments (student_id,course_id,status) VALUES (%s,%s,'Enrolled')",(uid,course_id))
        db.commit(); flash("Enrolled successfully!","success")
    except: db.rollback(); flash("Already enrolled in this course.","error")
    finally: cur.close(); db.close()
    return redirect(url_for("course_catalog"))


@app.route("/drop/<int:course_id>", methods=["POST"])
@login_required
def drop(course_id):
    uid=session["user_id"]; db=get_db(); cur=db.cursor()
    cur.execute("DELETE FROM enrolments WHERE student_id=%s AND course_id=%s",(uid,course_id))
    db.commit(); cur.close(); db.close()
    flash("Course dropped.","success")
    return redirect(url_for("course_catalog"))


# ════════════════════════════════════════════════════════════
#  FACULTY – Profile, Students, Directory
# ════════════════════════════════════════════════════════════

@app.route("/faculty/profile", methods=["GET","POST"])
@login_required
@faculty_required
def faculty_profile():
    uid=session["user_id"]; db=get_db(); cur=db.cursor()
    if request.method=="POST":
        cur.execute("UPDATE faculty SET name=%s,department=%s,phone=%s,office=%s,specialization=%s WHERE id=%s",
            (request.form.get("name"),request.form.get("department"),
             request.form.get("phone"),request.form.get("office"),
             request.form.get("specialization"),uid))
        db.commit(); session["user_name"]=request.form.get("name")
        flash("Profile updated!","success"); cur.close(); db.close()
        return redirect(url_for("faculty_profile"))
    cur.execute("SELECT * FROM faculty WHERE id=%s",(uid,))
    user=cur.fetchone(); cur.close(); db.close()
    return render_template("faculty_profile.html",user=user)


@app.route("/faculty/students")
@login_required
@faculty_required
def faculty_students():
    q=request.args.get("q","").strip(); db=get_db(); cur=db.cursor()
    if q:
        cur.execute("SELECT * FROM students WHERE name LIKE %s OR email LIKE %s OR student_id LIKE %s ORDER BY name",
                    (f"%{q}%",f"%{q}%",f"%{q}%"))
    else:
        cur.execute("SELECT * FROM students ORDER BY created_at DESC")
    students=cur.fetchall(); cur.close(); db.close()
    return render_template("faculty_students.html",students=students,query=q)


@app.route("/faculty/directory")
@login_required
@faculty_required
def faculty_directory():
    db=get_db(); cur=db.cursor()
    cur.execute("SELECT * FROM faculty ORDER BY is_librarian DESC, name")
    all_faculty=cur.fetchall(); cur.close(); db.close()
    return render_template("faculty_directory.html",all_faculty=all_faculty)


# ════════════════════════════════════════════════════════════
#  BOOKS – view for all, CRUD for librarian only
# ════════════════════════════════════════════════════════════

@app.route("/books")
@login_required
def books_list():
    q=request.args.get("q","").strip()
    field=request.args.get("field","title")
    sort=request.args.get("sort","title")
    order=request.args.get("order","asc")
    af={"title","author","category","isbn"}
    as_={"title","author","year","book_id"}
    if field not in af: field="title"
    if sort not in as_: sort="title"
    odir="DESC" if order=="desc" else "ASC"
    db=get_db(); cur=db.cursor()
    if q:
        cur.execute(f"SELECT * FROM books WHERE {field} LIKE %s ORDER BY {sort} {odir}",(f"%{q}%",))
    else:
        cur.execute(f"SELECT * FROM books ORDER BY {sort} {odir}")
    books=cur.fetchall()
    cur.execute("SELECT COUNT(*) as t,SUM(quantity) as c,SUM(available) as a FROM books")
    stats=cur.fetchone(); cur.close(); db.close()
    return render_template("books_list.html",books=books,query=q,field=field,
                           sort=sort,order=order,stats=stats)


@app.route("/books/add", methods=["GET","POST"])
@login_required
@librarian_required
def add_book():
    if request.method=="POST":
        title=request.form.get("title","").strip()
        author=request.form.get("author","").strip()
        category=request.form.get("category","")
        isbn=request.form.get("isbn","").strip()
        publisher=request.form.get("publisher","")
        year=request.form.get("year","")
        qty=request.form.get("quantity","1")
        errors=[]
        if not title: errors.append("Title is required.")
        if not author: errors.append("Author is required.")
        if year and (not year.isdigit() or not(1000<=int(year)<=2100)): errors.append("Invalid year.")
        if not qty.isdigit() or int(qty)<1: errors.append("Invalid quantity.")
        if errors:
            for e in errors: flash(e,"error")
            return render_template("book_form.html",mode="add",form=request.form)
        q=int(qty); yr=int(year) if year else None
        db=get_db(); cur=db.cursor()
        try:
            cur.execute("INSERT INTO books (title,author,category,isbn,publisher,year,quantity,available) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                        (title,author,category,isbn or None,publisher,yr,q,q))
            db.commit(); flash(f'"{title}" added successfully!','success')
            return redirect(url_for("books_list"))
        except: db.rollback(); flash("ISBN already exists.","error")
        finally: cur.close(); db.close()
    return render_template("book_form.html",mode="add",form={})


@app.route("/books/edit/<int:book_id>", methods=["GET","POST"])
@login_required
@librarian_required
def edit_book(book_id):
    db=get_db(); cur=db.cursor()
    if request.method=="POST":
        title=request.form.get("title","").strip()
        author=request.form.get("author","").strip()
        category=request.form.get("category","")
        publisher=request.form.get("publisher","")
        year=request.form.get("year","")
        qty=request.form.get("quantity","1")
        errors=[]
        if not title: errors.append("Title is required.")
        if not author: errors.append("Author is required.")
        if year and (not year.isdigit() or not(1000<=int(year)<=2100)): errors.append("Invalid year.")
        if not qty.isdigit() or int(qty)<1: errors.append("Invalid quantity.")
        if errors:
            for e in errors: flash(e,"error")
            cur.execute("SELECT * FROM books WHERE book_id=%s",(book_id,))
            book=cur.fetchone(); cur.close(); db.close()
            return render_template("book_form.html",mode="edit",form=request.form,book=book)
        q=int(qty); yr=int(year) if year else None
        cur.execute("SELECT quantity,available FROM books WHERE book_id=%s",(book_id,))
        old=cur.fetchone()
        new_avail=max(0,old["available"]+(q-old["quantity"]))
        try:
            cur.execute("UPDATE books SET title=%s,author=%s,category=%s,publisher=%s,year=%s,quantity=%s,available=%s WHERE book_id=%s",
                        (title,author,category,publisher,yr,q,new_avail,book_id))
            db.commit(); flash(f'"{title}" updated!','success')
            return redirect(url_for("books_list"))
        except: db.rollback(); flash("Update failed.","error")
        finally: cur.close(); db.close()
    cur.execute("SELECT * FROM books WHERE book_id=%s",(book_id,))
    book=cur.fetchone(); cur.close(); db.close()
    if not book: flash("Book not found.","error"); return redirect(url_for("books_list"))
    return render_template("book_form.html",mode="edit",form=book,book=book)


@app.route("/books/delete/<int:book_id>", methods=["GET","POST"])
@login_required
@librarian_required
def delete_book(book_id):
    db=get_db(); cur=db.cursor()
    cur.execute("SELECT * FROM books WHERE book_id=%s",(book_id,))
    book=cur.fetchone()
    if not book:
        flash("Book not found.","error"); cur.close(); db.close()
        return redirect(url_for("books_list"))
    if request.method=="POST":
        cur.execute("DELETE FROM books WHERE book_id=%s",(book_id,))
        db.commit(); cur.close(); db.close()
        flash(f'"{book["title"]}" deleted.','success')
        return redirect(url_for("books_list"))
    cur.close(); db.close()
    return render_template("book_delete.html",book=book)


@app.route("/books/<int:book_id>")
@login_required
def book_detail(book_id):
    db=get_db(); cur=db.cursor()
    cur.execute("SELECT * FROM books WHERE book_id=%s",(book_id,))
    book=cur.fetchone()
    uid=session["user_id"]; role=session["user_role"]
    cur.execute("SELECT status FROM borrow_requests WHERE book_id=%s AND requester_id=%s AND requester_type=%s AND status IN ('Pending','Approved')",
                (book_id,uid,role))
    existing=cur.fetchone()
    cur.execute("""SELECT COALESCE(s.name,f.name) as name,br.request_date,br.due_date,br.status
        FROM borrow_requests br
        LEFT JOIN students s ON s.id=br.requester_id AND br.requester_type='student'
        LEFT JOIN faculty  f ON f.id=br.requester_id AND br.requester_type='faculty'
        WHERE br.book_id=%s ORDER BY br.request_id DESC LIMIT 5""",(book_id,))
    history=cur.fetchall()
    cur.close(); db.close()
    if not book: flash("Book not found.","error"); return redirect(url_for("books_list"))
    return render_template("book_detail.html",book=book,history=history,existing=existing)


# ════════════════════════════════════════════════════════════
#  BORROW REQUESTS
# ════════════════════════════════════════════════════════════

@app.route("/borrow/request/<int:book_id>", methods=["POST"])
@login_required
def request_borrow(book_id):
    uid=session["user_id"]; role=session["user_role"]
    db=get_db(); cur=db.cursor()
    cur.execute("SELECT * FROM borrow_requests WHERE book_id=%s AND requester_id=%s AND requester_type=%s AND status IN ('Pending','Approved')",
                (book_id,uid,role))
    if cur.fetchone():
        flash("You already have an active request for this book.","error")
        cur.close(); db.close()
        return redirect(url_for("book_detail",book_id=book_id))
    cur.execute("SELECT available,title FROM books WHERE book_id=%s",(book_id,))
    book=cur.fetchone()
    if not book or book["available"]<=0:
        flash("This book is not currently available.","error")
        cur.close(); db.close()
        return redirect(url_for("book_detail",book_id=book_id))
    cur.execute("INSERT INTO borrow_requests (requester_id,requester_type,book_id,request_date,status) VALUES (%s,%s,%s,%s,'Pending')",
                (uid,role,book_id,date.today().isoformat()))
    db.commit(); cur.close(); db.close()
    flash(f'Borrow request for "{book["title"]}" submitted! Waiting for librarian approval.','success')
    return redirect(url_for("my_requests"))


@app.route("/borrow/cancel/<int:request_id>", methods=["POST"])
@login_required
def cancel_request(request_id):
    uid=session["user_id"]; role=session["user_role"]
    db=get_db(); cur=db.cursor()
    cur.execute("DELETE FROM borrow_requests WHERE request_id=%s AND requester_id=%s AND requester_type=%s AND status='Pending'",
                (request_id,uid,role))
    db.commit(); cur.close(); db.close()
    flash("Request cancelled.","success")
    return redirect(url_for("my_requests"))


@app.route("/my-requests")
@login_required
def my_requests():
    uid=session["user_id"]; role=session["user_role"]
    db=get_db(); cur=db.cursor()
    cur.execute("""SELECT br.request_id,b.title,b.author,br.status,
        br.request_date,br.due_date,br.notes,br.return_date
        FROM borrow_requests br JOIN books b ON b.book_id=br.book_id
        WHERE br.requester_id=%s AND br.requester_type=%s
        ORDER BY br.request_id DESC""",(uid,role))
    requests=cur.fetchall(); cur.close(); db.close()
    return render_template("my_requests.html",requests=requests)


# ════════════════════════════════════════════════════════════
#  LIBRARIAN – Approve/Reject/Return
# ════════════════════════════════════════════════════════════

@app.route("/librarian/requests")
@login_required
@librarian_required
def librarian_requests():
    status_filter=request.args.get("status","Pending")
    db=get_db(); cur=db.cursor()
    cur.execute(f"""SELECT br.request_id,br.requester_type,br.status,
        br.request_date,br.due_date,br.notes,br.handled_at,br.return_date,
        b.title,b.book_id,b.available,
        COALESCE(s.name,f.name) as requester_name,
        COALESCE(s.email,f.email) as requester_email
        FROM borrow_requests br
        JOIN books b ON b.book_id=br.book_id
        LEFT JOIN students s ON s.id=br.requester_id AND br.requester_type='student'
        LEFT JOIN faculty  f ON f.id=br.requester_id AND br.requester_type='faculty'
        WHERE br.status=%s ORDER BY br.request_id {"ASC" if status_filter=="Pending" else "DESC"}
    """,(status_filter,))
    reqs=cur.fetchall()
    cur.execute("SELECT COUNT(*) as c FROM borrow_requests WHERE status='Pending'");   p=cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) as c FROM borrow_requests WHERE status='Approved'");  a=cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) as c FROM borrow_requests WHERE status='Rejected'");  r=cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) as c FROM borrow_requests WHERE status='Returned'");  ret=cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) as c FROM borrow_requests WHERE status='Approved' AND due_date<CURDATE()"); ov=cur.fetchone()["c"]
    cur.close(); db.close()
    today=date.today().isoformat()
    return render_template("librarian_requests.html",reqs=reqs,status_filter=status_filter,
        pending_cnt=p,approved_cnt=a,rejected_cnt=r,returned_cnt=ret,overdue_cnt=ov,today=today)


@app.route("/librarian/approve/<int:request_id>", methods=["POST"])
@login_required
@librarian_required
def approve_request(request_id):
    lib_id=session["user_id"]
    due=request.form.get("due_date",(date.today()+timedelta(days=14)).isoformat())
    db=get_db(); cur=db.cursor()
    cur.execute("SELECT * FROM borrow_requests WHERE request_id=%s AND status='Pending'",(request_id,))
    req=cur.fetchone()
    if req:
        cur.execute("SELECT available FROM books WHERE book_id=%s",(req["book_id"],))
        book=cur.fetchone()
        if book["available"]<=0:
            flash("Book no longer available.","error")
        else:
            cur.execute("UPDATE borrow_requests SET status='Approved',handled_by=%s,handled_at=NOW(),due_date=%s WHERE request_id=%s",
                        (lib_id,due,request_id))
            cur.execute("UPDATE books SET available=available-1 WHERE book_id=%s",(req["book_id"],))
            db.commit(); flash("Request approved!","success")
    else:
        flash("Request not found or already handled.","error")
    cur.close(); db.close()
    return redirect(url_for("librarian_requests"))


@app.route("/librarian/reject/<int:request_id>", methods=["POST"])
@login_required
@librarian_required
def reject_request(request_id):
    lib_id=session["user_id"]
    notes=request.form.get("notes","")
    db=get_db(); cur=db.cursor()
    cur.execute("UPDATE borrow_requests SET status='Rejected',handled_by=%s,handled_at=NOW(),notes=%s WHERE request_id=%s AND status='Pending'",
                (lib_id,notes,request_id))
    db.commit(); cur.close(); db.close()
    flash("Request rejected.","success")
    return redirect(url_for("librarian_requests"))


@app.route("/librarian/return/<int:request_id>", methods=["POST"])
@login_required
@librarian_required
def mark_returned(request_id):
    db=get_db(); cur=db.cursor()
    cur.execute("SELECT * FROM borrow_requests WHERE request_id=%s AND status='Approved'",(request_id,))
    req=cur.fetchone()
    if req:
        cur.execute("UPDATE borrow_requests SET status='Returned',return_date=NOW() WHERE request_id=%s",(request_id,))
        cur.execute("UPDATE books SET available=available+1 WHERE book_id=%s",(req["book_id"],))
        db.commit(); flash("Book marked as returned!","success")
    else:
        flash("Not found or already returned.","error")
    cur.close(); db.close()
    return redirect(url_for("librarian_requests",status="Approved"))


# ════════════════════════════════════════════════════════════
#  MEMBERS – Librarian only CRUD
# ════════════════════════════════════════════════════════════

@app.route("/members")
@login_required
@librarian_required
def members_list():
    q=request.args.get("q","").strip(); db=get_db(); cur=db.cursor()
    if q:
        cur.execute("SELECT * FROM members WHERE name LIKE %s OR email LIKE %s OR phone LIKE %s ORDER BY name",
                    (f"%{q}%",f"%{q}%",f"%{q}%"))
    else:
        cur.execute("SELECT * FROM members ORDER BY name")
    members=cur.fetchall()
    cur.execute("SELECT COUNT(*) as cnt FROM members")
    total=cur.fetchone()["cnt"]; cur.close(); db.close()
    return render_template("members_list.html",members=members,query=q,total=total)


@app.route("/members/add", methods=["GET","POST"])
@login_required
@librarian_required
def add_member():
    if request.method=="POST":
        name=request.form.get("name","").strip()
        email=request.form.get("email","").strip()
        phone=request.form.get("phone","").strip()
        address=request.form.get("address","").strip()
        errors=[]
        if not name: errors.append("Name is required.")
        if not email: errors.append("Email is required.")
        if errors:
            for e in errors: flash(e,"error")
            return render_template("member_form.html",mode="add",form=request.form)
        db=get_db(); cur=db.cursor()
        try:
            cur.execute("INSERT INTO members (name,email,phone,address) VALUES (%s,%s,%s,%s)",
                        (name,email,phone or None,address or None))
            db.commit(); flash(f'"{name}" added as a library member!','success')
            return redirect(url_for("members_list"))
        except: db.rollback(); flash("Email already registered for another member.","error")
        finally: cur.close(); db.close()
    return render_template("member_form.html",mode="add",form={})


@app.route("/members/edit/<int:member_id>", methods=["GET","POST"])
@login_required
@librarian_required
def edit_member(member_id):
    db=get_db(); cur=db.cursor()
    if request.method=="POST":
        name=request.form.get("name","").strip()
        email=request.form.get("email","").strip()
        phone=request.form.get("phone","").strip()
        address=request.form.get("address","").strip()
        errors=[]
        if not name: errors.append("Name is required.")
        if not email: errors.append("Email is required.")
        if errors:
            for e in errors: flash(e,"error")
            cur.execute("SELECT * FROM members WHERE member_id=%s",(member_id,))
            m=cur.fetchone(); cur.close(); db.close()
            return render_template("member_form.html",mode="edit",form=request.form,member=m)
        try:
            cur.execute("UPDATE members SET name=%s,email=%s,phone=%s,address=%s WHERE member_id=%s",
                        (name,email,phone or None,address or None,member_id))
            db.commit(); flash("Member updated successfully!","success")
            return redirect(url_for("members_list"))
        except: db.rollback(); flash("Email already used by another member.","error")
        finally: cur.close(); db.close()
    cur.execute("SELECT * FROM members WHERE member_id=%s",(member_id,))
    member=cur.fetchone(); cur.close(); db.close()
    if not member: flash("Member not found.","error"); return redirect(url_for("members_list"))
    return render_template("member_form.html",mode="edit",form=member,member=member)


@app.route("/members/delete/<int:member_id>", methods=["GET","POST"])
@login_required
@librarian_required
def delete_member(member_id):
    db=get_db(); cur=db.cursor()
    cur.execute("SELECT * FROM members WHERE member_id=%s",(member_id,))
    member=cur.fetchone()
    if not member: flash("Member not found.","error"); cur.close(); db.close(); return redirect(url_for("members_list"))
    if request.method=="POST":
        cur.execute("DELETE FROM members WHERE member_id=%s",(member_id,))
        db.commit(); cur.close(); db.close()
        flash(f'"{member["name"]}" removed from members.','success')
        return redirect(url_for("members_list"))
    cur.close(); db.close()
    return render_template("member_delete.html",member=member)


# ════════════════════════════════════════════════════════════

if __name__ == "__main__":
   app.run(debug=True, port=5001)
