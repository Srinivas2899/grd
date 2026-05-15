from flask import Flask, render_template, request, redirect, url_for, session
from datetime import datetime
from urllib.parse import quote
from database import get_db, init_db

app = Flask(__name__)
app.secret_key = "grd_school_secret_key"

init_db()


def login_required(role=None):
    if "user_id" not in session:
        return False

    if role and session.get("role") != role:
        return False

    return True


@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE username=? AND password=?",
            (username, password)
        ).fetchone()
        conn.close()

        if user:
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]
            session["assigned_class"] = user["assigned_class"]

            if user["role"] == "admin":
                return redirect(url_for("admin_dashboard"))

            return redirect(url_for("teacher_dashboard"))

        return render_template("login.html", error="Invalid username or password")

    return render_template("login.html")


@app.route("/admin-dashboard", methods=["GET", "POST"])
def admin_dashboard():
    if not login_required("admin"):
        return redirect(url_for("login"))

    conn = get_db()
    today = datetime.now().strftime("%d %B %Y")

    filter_date = request.args.get("date")
    filter_teacher = request.args.get("teacher")
    filter_class = request.args.get("class_name")

    total_teachers = conn.execute(
        "SELECT COUNT(*) as count FROM users WHERE role='teacher'"
    ).fetchone()["count"]

    total_students = conn.execute(
        "SELECT COUNT(*) as count FROM students"
    ).fetchone()["count"]

    total_classes = conn.execute(
        "SELECT COUNT(DISTINCT assigned_class) as count FROM users WHERE role='teacher'"
    ).fetchone()["count"]

    submitted_today = conn.execute(
        "SELECT COUNT(DISTINCT class_name || teacher_id) as count FROM attendance WHERE date=?",
        (today,)
    ).fetchone()["count"]

    total_present = conn.execute(
        "SELECT COUNT(*) as count FROM attendance WHERE date=? AND status='Present'",
        (today,)
    ).fetchone()["count"]

    total_absent = conn.execute(
        "SELECT COUNT(*) as count FROM attendance WHERE date=? AND status='Absent'",
        (today,)
    ).fetchone()["count"]

    teachers = conn.execute("""
        SELECT id, name, assigned_class
        FROM users
        WHERE role='teacher'
        ORDER BY name ASC
    """).fetchall()

    classes = conn.execute("""
        SELECT DISTINCT class_name
        FROM attendance
        ORDER BY class_name ASC
    """).fetchall()

    query = """
        SELECT
            attendance.date,
            attendance.time,
            attendance.class_name,
            attendance.teacher_id,
            users.name as teacher_name,
            SUM(CASE WHEN attendance.status='Present' THEN 1 ELSE 0 END) as present_count,
            SUM(CASE WHEN attendance.status='Absent' THEN 1 ELSE 0 END) as absent_count,
            COUNT(*) as total_count
        FROM attendance
        JOIN users ON attendance.teacher_id = users.id
        WHERE 1=1
    """

    params = []

    if filter_date:
        formatted_date = datetime.strptime(filter_date, "%Y-%m-%d").strftime("%d %B %Y")
        query += " AND attendance.date = ?"
        params.append(formatted_date)

    if filter_teacher:
        query += " AND attendance.teacher_id = ?"
        params.append(filter_teacher)

    if filter_class:
        query += " AND attendance.class_name = ?"
        params.append(filter_class)

    query += """
        GROUP BY attendance.date, attendance.class_name, attendance.teacher_id
        ORDER BY attendance.id DESC
    """

    records = conn.execute(query, params).fetchall()
    conn.close()

    return render_template(
        "admin_dashboard.html",
        name=session["name"],
        total_teachers=total_teachers,
        total_students=total_students,
        total_classes=total_classes,
        submitted_today=submitted_today,
        total_present=total_present,
        total_absent=total_absent,
        records=records,
        teachers=teachers,
        classes=classes,
        filter_date=filter_date,
        filter_teacher=filter_teacher,
        filter_class=filter_class
    )


@app.route("/add-teacher", methods=["GET", "POST"])
def add_teacher():
    if not login_required("admin"):
        return redirect(url_for("login"))

    if request.method == "POST":
        name = request.form.get("name")
        username = request.form.get("username")
        password = request.form.get("password")
        assigned_class = request.form.get("assigned_class")

        conn = get_db()

        try:
            conn.execute("""
                INSERT INTO users (name, username, password, role, assigned_class)
                VALUES (?, ?, ?, ?, ?)
            """, (name, username, password, "teacher", assigned_class))

            conn.commit()
            conn.close()

            return redirect(url_for("teacher_list"))

        except Exception:
            conn.close()
            return render_template(
                "add_teacher.html",
                error="Username already exists. Please use another username."
            )

    return render_template("add_teacher.html")


@app.route("/teacher-list")
def teacher_list():
    if not login_required("admin"):
        return redirect(url_for("login"))

    conn = get_db()
    teachers = conn.execute(
        "SELECT * FROM users WHERE role='teacher' ORDER BY id DESC"
    ).fetchall()
    conn.close()

    return render_template("teacher_list.html", teachers=teachers)


@app.route("/edit-teacher/<int:teacher_id>", methods=["GET", "POST"])
def edit_teacher(teacher_id):
    if not login_required("admin"):
        return redirect(url_for("login"))

    conn = get_db()

    teacher = conn.execute(
        "SELECT * FROM users WHERE id=? AND role='teacher'",
        (teacher_id,)
    ).fetchone()

    if request.method == "POST":
        name = request.form.get("name")
        username = request.form.get("username")
        password = request.form.get("password")
        assigned_class = request.form.get("assigned_class")

        try:
            conn.execute("""
                UPDATE users
                SET name=?, username=?, password=?, assigned_class=?
                WHERE id=? AND role='teacher'
            """, (name, username, password, assigned_class, teacher_id))

            conn.execute("""
                UPDATE students
                SET class_name=?
                WHERE teacher_id=?
            """, (assigned_class, teacher_id))

            conn.execute("""
                UPDATE attendance
                SET class_name=?
                WHERE teacher_id=?
            """, (assigned_class, teacher_id))

            conn.commit()
            conn.close()

            return redirect(url_for("teacher_list"))

        except Exception:
            conn.close()
            return render_template(
                "edit_teacher.html",
                teacher=teacher,
                error="Username already exists. Please use another username."
            )

    conn.close()

    return render_template("edit_teacher.html", teacher=teacher)


@app.route("/delete-teacher/<int:teacher_id>")
def delete_teacher(teacher_id):
    if not login_required("admin"):
        return redirect(url_for("login"))

    conn = get_db()

    conn.execute("DELETE FROM attendance WHERE teacher_id=?", (teacher_id,))
    conn.execute("DELETE FROM students WHERE teacher_id=?", (teacher_id,))
    conn.execute("DELETE FROM users WHERE id=? AND role='teacher'", (teacher_id,))

    conn.commit()
    conn.close()

    return redirect(url_for("teacher_list"))


@app.route("/attendance-detail/<date>/<int:teacher_id>/<class_name>")
def attendance_detail(date, teacher_id, class_name):
    if not login_required("admin"):
        return redirect(url_for("login"))

    conn = get_db()

    teacher = conn.execute(
        "SELECT * FROM users WHERE id=?",
        (teacher_id,)
    ).fetchone()

    present_students = conn.execute("""
        SELECT students.name, students.roll_number, attendance.status
        FROM attendance
        JOIN students ON attendance.student_id = students.id
        WHERE attendance.date=?
        AND attendance.teacher_id=?
        AND attendance.class_name=?
        AND attendance.status='Present'
        ORDER BY CAST(students.roll_number AS INTEGER)
    """, (date, teacher_id, class_name)).fetchall()

    absent_students = conn.execute("""
        SELECT students.name, students.roll_number, attendance.status
        FROM attendance
        JOIN students ON attendance.student_id = students.id
        WHERE attendance.date=?
        AND attendance.teacher_id=?
        AND attendance.class_name=?
        AND attendance.status='Absent'
        ORDER BY CAST(students.roll_number AS INTEGER)
    """, (date, teacher_id, class_name)).fetchall()

    conn.close()

    return render_template(
        "attendance_detail.html",
        date=date,
        class_name=class_name,
        teacher=teacher,
        present_students=present_students,
        absent_students=absent_students
    )


@app.route("/edit-attendance/<date>/<int:teacher_id>/<class_name>", methods=["GET", "POST"])
def edit_attendance(date, teacher_id, class_name):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session["role"] == "teacher" and session["user_id"] != teacher_id:
        return redirect(url_for("teacher_dashboard"))

    conn = get_db()

    teacher = conn.execute(
        "SELECT * FROM users WHERE id=?",
        (teacher_id,)
    ).fetchone()

    attendance_students = conn.execute("""
        SELECT
            attendance.id as attendance_id,
            attendance.status,
            students.id as student_id,
            students.name,
            students.roll_number
        FROM attendance
        JOIN students ON attendance.student_id = students.id
        WHERE attendance.date=?
        AND attendance.teacher_id=?
        AND attendance.class_name=?
        ORDER BY CAST(students.roll_number AS INTEGER)
    """, (date, teacher_id, class_name)).fetchall()

    if request.method == "POST":
        current_time = datetime.now().strftime("%I:%M %p")

        for student in attendance_students:
            status = request.form.get(f"status_{student['attendance_id']}")

            if status in ["Present", "Absent"]:
                conn.execute("""
                    UPDATE attendance
                    SET status=?, time=?
                    WHERE id=?
                """, (status, current_time, student["attendance_id"]))

        conn.commit()
        conn.close()

        if session["role"] == "admin":
            return redirect(url_for(
                "attendance_detail",
                date=date,
                teacher_id=teacher_id,
                class_name=class_name
            ))

        return redirect(url_for(
            "teacher_attendance_detail",
            date=date,
            class_name=class_name
        ))

    conn.close()

    back_url = "/admin-dashboard" if session["role"] == "admin" else "/teacher-history"

    return render_template(
        "edit_attendance.html",
        date=date,
        class_name=class_name,
        teacher=teacher,
        students=attendance_students,
        back_url=back_url
    )


@app.route("/teacher-dashboard")
def teacher_dashboard():
    if not login_required("teacher"):
        return redirect(url_for("login"))

    conn = get_db()
    today = datetime.now().strftime("%d %B %Y")

    student_count = conn.execute(
        "SELECT COUNT(*) as count FROM students WHERE teacher_id=?",
        (session["user_id"],)
    ).fetchone()["count"]

    attendance_submitted = conn.execute(
        "SELECT COUNT(*) as count FROM attendance WHERE teacher_id=? AND date=?",
        (session["user_id"], today)
    ).fetchone()["count"]

    conn.close()

    return render_template(
        "teacher_dashboard.html",
        name=session["name"],
        assigned_class=session["assigned_class"],
        student_count=student_count,
        attendance_submitted=attendance_submitted,
        today=today
    )


@app.route("/add-student", methods=["GET", "POST"])
def add_student():
    if not login_required("teacher"):
        return redirect(url_for("login"))

    if request.method == "POST":
        name = request.form.get("name")
        roll_number = request.form.get("roll_number")

        conn = get_db()

        conn.execute("""
            INSERT INTO students (name, roll_number, class_name, teacher_id)
            VALUES (?, ?, ?, ?)
        """, (
            name,
            roll_number,
            session["assigned_class"],
            session["user_id"]
        ))

        conn.commit()
        conn.close()

        return redirect(url_for("student_list"))

    return render_template(
        "add_student.html",
        assigned_class=session["assigned_class"]
    )


@app.route("/student-list")
def student_list():
    if not login_required("teacher"):
        return redirect(url_for("login"))

    conn = get_db()

    students = conn.execute("""
        SELECT * FROM students
        WHERE teacher_id=?
        ORDER BY CAST(roll_number AS INTEGER)
    """, (session["user_id"],)).fetchall()

    conn.close()

    return render_template(
        "student_list.html",
        students=students,
        assigned_class=session["assigned_class"]
    )


@app.route("/edit-student/<int:student_id>", methods=["GET", "POST"])
def edit_student(student_id):
    if not login_required("teacher"):
        return redirect(url_for("login"))

    conn = get_db()

    student = conn.execute(
        "SELECT * FROM students WHERE id=? AND teacher_id=?",
        (student_id, session["user_id"])
    ).fetchone()

    if request.method == "POST":
        name = request.form.get("name")
        roll_number = request.form.get("roll_number")

        conn.execute("""
            UPDATE students
            SET name=?, roll_number=?
            WHERE id=? AND teacher_id=?
        """, (name, roll_number, student_id, session["user_id"]))

        conn.commit()
        conn.close()

        return redirect(url_for("student_list"))

    conn.close()

    return render_template("edit_student.html", student=student)


@app.route("/delete-student/<int:student_id>")
def delete_student(student_id):
    if not login_required("teacher"):
        return redirect(url_for("login"))

    conn = get_db()

    conn.execute("DELETE FROM attendance WHERE student_id=?", (student_id,))
    conn.execute(
        "DELETE FROM students WHERE id=? AND teacher_id=?",
        (student_id, session["user_id"])
    )

    conn.commit()
    conn.close()

    return redirect(url_for("student_list"))


@app.route("/attendance", methods=["GET", "POST"])
def attendance():
    if not login_required("teacher"):
        return redirect(url_for("login"))

    conn = get_db()

    students = conn.execute("""
        SELECT * FROM students
        WHERE teacher_id=?
        ORDER BY CAST(roll_number AS INTEGER)
    """, (session["user_id"],)).fetchall()

    today = datetime.now().strftime("%d %B %Y")

    already_submitted = conn.execute(
        "SELECT COUNT(*) as count FROM attendance WHERE teacher_id=? AND date=?",
        (session["user_id"], today)
    ).fetchone()["count"]

    if request.method == "POST":
        if already_submitted > 0:
            conn.close()
            return redirect(url_for("teacher_dashboard"))

        absent_ids = request.form.getlist("absent")
        current_time = datetime.now().strftime("%I:%M %p")

        for student in students:
            status = "Absent" if str(student["id"]) in absent_ids else "Present"

            conn.execute("""
                INSERT INTO attendance (student_id, teacher_id, class_name, status, date, time)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                student["id"],
                session["user_id"],
                session["assigned_class"],
                status,
                today,
                current_time
            ))

        conn.commit()

        absent_students = conn.execute("""
            SELECT students.name, students.roll_number
            FROM attendance
            JOIN students ON attendance.student_id = students.id
            WHERE attendance.teacher_id=?
            AND attendance.date=?
            AND attendance.status='Absent'
        """, (session["user_id"], today)).fetchall()

        total_students = len(students)
        absent_count = len(absent_students)
        present_count = total_students - absent_count

        message = f"""GRD School, Dehradun Attendance Report

Class: {session["assigned_class"]}
Teacher: {session["name"]}
Date: {today}

Total Students: {total_students}
Present: {present_count}
Absent: {absent_count}

Absent Students:
"""

        if absent_students:
            for index, student in enumerate(absent_students, start=1):
                message += f"{index}. Roll {student['roll_number']} - {student['name']}\n"
        else:
            message += "No absent students today."

        whatsapp_link = "https://wa.me/?text=" + quote(message)

        conn.close()

        return render_template(
            "submitted.html",
            class_name=session["assigned_class"],
            total_students=total_students,
            present_count=present_count,
            absent_count=absent_count,
            message=message,
            whatsapp_link=whatsapp_link
        )

    conn.close()

    return render_template(
        "attendance.html",
        students=students,
        assigned_class=session["assigned_class"],
        teacher=session["name"],
        today=today,
        already_submitted=already_submitted
    )


@app.route("/teacher-history")
def teacher_history():
    if not login_required("teacher"):
        return redirect(url_for("login"))

    conn = get_db()

    records = conn.execute("""
        SELECT
            date,
            time,
            class_name,
            SUM(CASE WHEN status='Present' THEN 1 ELSE 0 END) as present_count,
            SUM(CASE WHEN status='Absent' THEN 1 ELSE 0 END) as absent_count,
            COUNT(*) as total_count
        FROM attendance
        WHERE teacher_id=?
        GROUP BY date, class_name
        ORDER BY id DESC
    """, (session["user_id"],)).fetchall()

    conn.close()

    return render_template("teacher_history.html", records=records)


@app.route("/teacher-attendance-detail/<date>/<class_name>")
def teacher_attendance_detail(date, class_name):
    if not login_required("teacher"):
        return redirect(url_for("login"))

    conn = get_db()

    present_students = conn.execute("""
        SELECT students.name, students.roll_number, attendance.status
        FROM attendance
        JOIN students ON attendance.student_id = students.id
        WHERE attendance.date=?
        AND attendance.teacher_id=?
        AND attendance.class_name=?
        AND attendance.status='Present'
        ORDER BY CAST(students.roll_number AS INTEGER)
    """, (date, session["user_id"], class_name)).fetchall()

    absent_students = conn.execute("""
        SELECT students.name, students.roll_number, attendance.status
        FROM attendance
        JOIN students ON attendance.student_id = students.id
        WHERE attendance.date=?
        AND attendance.teacher_id=?
        AND attendance.class_name=?
        AND attendance.status='Absent'
        ORDER BY CAST(students.roll_number AS INTEGER)
    """, (date, session["user_id"], class_name)).fetchall()

    conn.close()

    return render_template(
        "teacher_attendance_detail.html",
        date=date,
        class_name=class_name,
        present_students=present_students,
        absent_students=absent_students
    )


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=False)