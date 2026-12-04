"""
Section Platform - Main Flask Application & Routes
UC-01 Login | UC-02 View Weekly Materials | UC-03 View Quiz Alerts
UC-04 Publish Materials | UC-05 Create Assignment | UC-06 Announce Quiz
UC-07 Edit/Delete Materials | UC-08 Edit/Delete Assignment | UC-09 Edit/Delete Quiz
+ Admin Dashboard (/admin) for managing TAs, Students, Credentials, and Courses
Run: py app.py -> http://127.0.0.1:5000
"""
import os
import uuid
from datetime import datetime
from functools import wraps

from flask import (Flask, abort, flash, redirect, render_template, request,
                   send_from_directory, session, url_for)
from werkzeug.utils import secure_filename

from models import (ADMIN, STUDENT, TA, Assignment, MaterialItem, Quiz,
                    Section, User, WeeklyMaterial, db)
from seed import seed_database

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = Flask(__name__)
app.config["SECRET_KEY"] = "section-platform-secret-key"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(BASE_DIR, "section_platform.db")
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024  # 25 MB max upload

db.init_app(app)


# --------------------------------------------------------------------------
# Auth & Access Helpers
# --------------------------------------------------------------------------
def current_user():
    uid = session.get("user_id")
    return db.session.get(User, uid) if uid else None


@app.context_processor
def inject_user():
    return {"user": current_user()}


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user():
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        u = current_user()
        if not u:
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        if not u.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return wrapper


def get_section_or_403(section_id, ta_only=False):
    """Enforces course-level access: TAs manage their assigned courses; Students view enrolled courses."""
    user = current_user()
    if user.is_admin:
        abort(403)
    sec = db.get_or_404(Section, section_id)
    if ta_only and not user.is_ta:
        abort(403)
    if sec not in user.sections:
        abort(403)
    return sec


def remove_physical_file(item):
    if item.type == "FILE":
        path = os.path.join(UPLOAD_DIR, item.url_or_path)
        if os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass


# --------------------------------------------------------------------------
# UC-01: Authentication & Role-Based Routing
# --------------------------------------------------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        pw = request.form.get("password", "")
        u = User.query.filter_by(email=email).first()
        if u and u.check_password(pw):
            session["user_id"] = u.id
            if u.is_admin:
                return redirect(url_for("admin_dashboard"))
            return redirect(url_for("home"))
        flash("Wrong email or password. Try again.", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def home():
    u = current_user()
    if u.is_admin:
        return redirect(url_for("admin_dashboard"))
    cards = [(s, s.get_upcoming_quiz()) for s in u.sections]
    return render_template("home.html", cards=cards)


# --------------------------------------------------------------------------
# Admin Dashboard: Manage TAs, Students, Emails, Passwords, and Courses
# --------------------------------------------------------------------------
@app.route("/admin")
@admin_required
def admin_dashboard():
    sections = Section.query.order_by(Section.id).all()
    tas = User.query.filter_by(role=TA).order_by(User.id).all()
    students = User.query.filter_by(role=STUDENT).order_by(User.id).all()
    return render_template("admin.html", sections=sections, tas=tas, students=students)


@app.route("/admin/users/new", methods=["POST"])
@admin_required
def admin_create_user():
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "").strip()
    role = request.form.get("role", "").strip()
    section_ids = [int(x) for x in request.form.getlist("section_ids") if x.isdigit()]

    errors = []
    if not full_name:
        errors.append("Full name is required.")
    if not email:
        errors.append("Email is required.")
    elif User.query.filter_by(email=email).first():
        errors.append(f"Email '{email}' is already in use.")
    if not password:
        errors.append("Password is required.")
    if role not in (TA, STUDENT):
        errors.append("Choose a valid role (TA or Student).")

    if errors:
        for e in errors:
            flash(e, "danger")
        return redirect(url_for("admin_dashboard"))

    new_user = User(full_name=full_name, email=email, role=role)
    new_user.set_password(password)
    selected_sections = Section.query.filter(Section.id.in_(section_ids)).all() if section_ids else []
    if role == TA:
        new_user.assigned_sections = selected_sections
    else:
        new_user.enrolled_sections = selected_sections

    db.session.add(new_user)
    db.session.commit()
    role_label = "TA" if role == TA else "Student"
    flash(f"Created {role_label} account for {full_name} ({email}).", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/users/<int:user_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_edit_user(user_id):
    target = db.get_or_404(User, user_id)
    if target.is_admin:
        abort(403)
    sections = Section.query.order_by(Section.id).all()

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "").strip()
        section_ids = [int(x) for x in request.form.getlist("section_ids") if x.isdigit()]

        errors = []
        if not full_name:
            errors.append("Full name is required.")
        if not email:
            errors.append("Email is required.")
        else:
            existing = User.query.filter_by(email=email).first()
            if existing and existing.id != target.id:
                errors.append(f"Email '{email}' is already used by another account.")
        if not password:
            errors.append("Password is required.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("admin_edit_user.html", target=target, sections=sections)

        target.full_name = full_name
        target.email = email
        target.set_password(password)
        selected_sections = Section.query.filter(Section.id.in_(section_ids)).all() if section_ids else []
        if target.is_ta:
            target.assigned_sections = selected_sections
        else:
            target.enrolled_sections = selected_sections

        db.session.commit()
        flash(f"Updated {target.full_name}'s account and courses.", "success")
        return redirect(url_for("admin_dashboard"))

    return render_template("admin_edit_user.html", target=target, sections=sections)


@app.route("/admin/users/<int:user_id>/delete", methods=["POST"])
@admin_required
def admin_delete_user(user_id):
    target = db.get_or_404(User, user_id)
    if target.is_admin:
        abort(403)

    # Enforce Schema Integrity Rule: RESTRICT deleting a TA who has published content
    if target.is_ta:
        has_content = (
            WeeklyMaterial.query.filter_by(published_by_id=target.id).first()
            or Assignment.query.filter_by(published_by_id=target.id).first()
            or Quiz.query.filter_by(published_by_id=target.id).first()
        )
        if has_content:
            flash(f"Cannot delete TA '{target.full_name}' because they have published materials, assignments, or quizzes (Database RESTRICT rule).", "danger")
            return redirect(url_for("admin_dashboard"))

    name = target.full_name
    db.session.delete(target)
    db.session.commit()
    flash(f"Deleted account '{name}'.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/sections/new", methods=["POST"])
@admin_required
def admin_create_section():
    name = request.form.get("name", "").strip()
    course_code = request.form.get("course_code", "").strip().upper()
    semester = request.form.get("semester", "").strip()
    ta_ids = [int(x) for x in request.form.getlist("ta_ids") if x.isdigit()]

    if not name or not course_code or not semester:
        flash("Course name, code, and semester are required.", "danger")
        return redirect(url_for("admin_dashboard"))

    sec = Section(name=name, course_code=course_code, semester=semester)
    if ta_ids:
        sec.tas = User.query.filter(User.id.in_(ta_ids), User.role == TA).all()

    db.session.add(sec)
    db.session.commit()
    flash(f"Added course '{name}' ({course_code}).", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/sections/<int:section_id>/delete", methods=["POST"])
@admin_required
def admin_delete_section(section_id):
    """Schema Integrity Rule: Deleting a section removes its enrollments, TA links and content."""
    sec = db.get_or_404(Section, section_id)
    for wm in sec.materials:
        for it in wm.items:
            remove_physical_file(it)
    name = sec.name
    code = sec.course_code
    db.session.delete(sec)
    db.session.commit()
    flash(f"Deleted course '{name}' ({code}) along with its enrollments, TA links, and content.", "success")
    return redirect(url_for("admin_dashboard"))


# --------------------------------------------------------------------------
# UC-02 & UC-03: Course Page (Weekly Materials, Assignments & Quiz Alerts)
# --------------------------------------------------------------------------
@app.route("/section/<int:section_id>")
@login_required
def section_page(section_id):
    sec = get_section_or_403(section_id)
    weeks = sorted({m.week_number for m in sec.materials} | {a.week_number for a in sec.assignments})
    by_week = []
    for w in weeks:
        mat = next((m for m in sec.materials if m.week_number == w), None)
        asg = next((a for a in sec.assignments if a.week_number == w), None)
        by_week.append((w, mat, asg))
    return render_template(
        "section.html",
        section=sec,
        by_week=by_week,
        upcoming_quizzes=sec.get_upcoming_quizzes(),
        past_quizzes=sec.get_past_quizzes(),
    )


# --------------------------------------------------------------------------
# UC-04 & UC-07: Weekly Materials (Publish, Edit, Delete Anytime)
# --------------------------------------------------------------------------
@app.route("/section/<int:section_id>/materials/new", methods=["GET", "POST"])
@login_required
def publish_material(section_id):
    sec = get_section_or_403(section_id, ta_only=True)
    if request.method == "POST":
        errors = []
        try:
            week = int(request.form.get("week", ""))
            if not 1 <= week <= 20:
                raise ValueError
        except ValueError:
            week = None
            errors.append("Choose a week between 1 and 20.")

        files = [f for f in request.files.getlist("files") if f and f.filename]
        links = [l.strip() for l in request.form.get("links", "").splitlines() if l.strip()]
        if not files and not links:
            errors.append("Add at least one file or link.")
        if week and sec.has_materials_for_week(week):
            errors.append(f"Week {week} already has materials. Edit or delete them instead of posting again.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("publish_material.html", section=sec, form=request.form)

        wm = WeeklyMaterial(section_id=sec.id, week_number=week, published_by_id=current_user().id)
        for f in files:
            safe = secure_filename(f.filename) or "file"
            stored = f"{uuid.uuid4().hex}_{safe}"
            f.save(os.path.join(UPLOAD_DIR, stored))
            wm.items.append(MaterialItem(type="FILE", title=safe, url_or_path=stored))
        for l in links:
            wm.items.append(MaterialItem(type="LINK", title=l, url_or_path=l))

        db.session.add(wm)
        db.session.commit()
        flash(f"Published materials for week {week}.", "success")
        return redirect(url_for("section_page", section_id=sec.id))
    return render_template("publish_material.html", section=sec, form={})


@app.route("/section/<int:section_id>/materials/<int:material_id>/edit", methods=["GET", "POST"])
@login_required
def edit_material(section_id, material_id):
    sec = get_section_or_403(section_id, ta_only=True)
    wm = db.get_or_404(WeeklyMaterial, material_id)
    if wm.section_id != sec.id:
        abort(404)

    if request.method == "POST":
        errors = []
        try:
            week = int(request.form.get("week", ""))
            if not 1 <= week <= 20:
                raise ValueError
        except ValueError:
            week = None
            errors.append("Choose a week between 1 and 20.")

        if week and sec.has_materials_for_week(week, exclude_id=wm.id):
            errors.append(f"Week {week} already has materials.")

        remove_ids = {int(x) for x in request.form.getlist("remove_items") if x.isdigit()}
        remaining_items = [it for it in wm.items if it.id not in remove_ids]
        new_files = [f for f in request.files.getlist("files") if f and f.filename]
        new_links = [l.strip() for l in request.form.get("links", "").splitlines() if l.strip()]

        if not remaining_items and not new_files and not new_links:
            errors.append("A week cannot have zero materials. Keep at least one item, add new ones, or delete the week.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("edit_material.html", section=sec, material=wm, form=request.form)

        for it in list(wm.items):
            if it.id in remove_ids:
                remove_physical_file(it)
                db.session.delete(it)

        for f in new_files:
            safe = secure_filename(f.filename) or "file"
            stored = f"{uuid.uuid4().hex}_{safe}"
            f.save(os.path.join(UPLOAD_DIR, stored))
            wm.items.append(MaterialItem(type="FILE", title=safe, url_or_path=stored))
        for l in new_links:
            wm.items.append(MaterialItem(type="LINK", title=l, url_or_path=l))

        wm.week_number = week
        db.session.commit()
        flash(f"Updated materials for week {week}.", "success")
        return redirect(url_for("section_page", section_id=sec.id))

    return render_template("edit_material.html", section=sec, material=wm, form={})


@app.route("/section/<int:section_id>/materials/<int:material_id>/delete", methods=["POST"])
@login_required
def delete_material(section_id, material_id):
    sec = get_section_or_403(section_id, ta_only=True)
    wm = db.get_or_404(WeeklyMaterial, material_id)
    if wm.section_id != sec.id:
        abort(404)
    week = wm.week_number
    for it in wm.items:
        remove_physical_file(it)
    db.session.delete(wm)
    db.session.commit()
    flash(f"Deleted materials for week {week}.", "success")
    return redirect(url_for("section_page", section_id=sec.id))


# --------------------------------------------------------------------------
# UC-05 & UC-08: Assignments (Create, Edit, Delete Anytime)
# --------------------------------------------------------------------------
@app.route("/section/<int:section_id>/assignments/new", methods=["GET", "POST"])
@login_required
def create_assignment(section_id):
    sec = get_section_or_403(section_id, ta_only=True)
    if request.method == "POST":
        errors = []
        desc = request.form.get("description", "").strip()
        guide = request.form.get("guidelines", "").strip()
        try:
            week = int(request.form.get("week", ""))
            if not 1 <= week <= 20:
                raise ValueError
        except ValueError:
            week = None
            errors.append("Choose a week between 1 and 20.")
        try:
            due = datetime.strptime(request.form.get("due_date", ""), "%Y-%m-%dT%H:%M")
        except ValueError:
            due = None
            errors.append("Due date is required.")
        if not desc:
            errors.append("Description is required.")
        if not guide:
            errors.append("Submission guidelines are required.")
        if week and sec.has_assignment_for_week(week):
            errors.append(f"Week {week} already has an assignment.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("create_assignment.html", section=sec, form=request.form)

        db.session.add(Assignment(
            section_id=sec.id,
            published_by_id=current_user().id,
            week_number=week,
            description=desc,
            due_date=due,
            submission_guidelines=guide,
        ))
        db.session.commit()
        flash(f"Published the assignment for week {week}.", "success")
        return redirect(url_for("section_page", section_id=sec.id))
    return render_template("create_assignment.html", section=sec, form={})


@app.route("/section/<int:section_id>/assignments/<int:assignment_id>/edit", methods=["GET", "POST"])
@login_required
def edit_assignment(section_id, assignment_id):
    sec = get_section_or_403(section_id, ta_only=True)
    asg = db.get_or_404(Assignment, assignment_id)
    if asg.section_id != sec.id:
        abort(404)

    if request.method == "POST":
        errors = []
        desc = request.form.get("description", "").strip()
        guide = request.form.get("guidelines", "").strip()
        try:
            week = int(request.form.get("week", ""))
            if not 1 <= week <= 20:
                raise ValueError
        except ValueError:
            week = None
            errors.append("Choose a week between 1 and 20.")
        try:
            due = datetime.strptime(request.form.get("due_date", ""), "%Y-%m-%dT%H:%M")
        except ValueError:
            due = None
            errors.append("Due date is required.")
        if not desc:
            errors.append("Description is required.")
        if not guide:
            errors.append("Submission guidelines are required.")
        if week and sec.has_assignment_for_week(week, exclude_id=asg.id):
            errors.append(f"Week {week} already has an assignment.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("edit_assignment.html", section=sec, assignment=asg, form=request.form)

        asg.week_number = week
        asg.due_date = due
        asg.description = desc
        asg.submission_guidelines = guide
        db.session.commit()
        flash(f"Updated the assignment for week {week}.", "success")
        return redirect(url_for("section_page", section_id=sec.id))

    form_data = {
        "week": asg.week_number,
        "due_date": asg.due_date.strftime("%Y-%m-%dT%H:%M"),
        "description": asg.description,
        "guidelines": asg.submission_guidelines,
    }
    return render_template("edit_assignment.html", section=sec, assignment=asg, form=form_data)


@app.route("/section/<int:section_id>/assignments/<int:assignment_id>/delete", methods=["POST"])
@login_required
def delete_assignment(section_id, assignment_id):
    sec = get_section_or_403(section_id, ta_only=True)
    asg = db.get_or_404(Assignment, assignment_id)
    if asg.section_id != sec.id:
        abort(404)

    week = asg.week_number
    db.session.delete(asg)
    db.session.commit()
    flash(f"Deleted the assignment for week {week}.", "success")
    return redirect(url_for("section_page", section_id=sec.id))


# --------------------------------------------------------------------------
# UC-06 & UC-09: Quizzes (Announce, Edit, Delete Anytime)
# --------------------------------------------------------------------------
@app.route("/section/<int:section_id>/quiz/new", methods=["GET", "POST"])
@login_required
def announce_quiz(section_id):
    sec = get_section_or_403(section_id, ta_only=True)
    if request.method == "POST":
        topics = request.form.get("topics", "")
        try:
            qdate = datetime.strptime(request.form.get("quiz_date", ""), "%Y-%m-%d").date()
        except ValueError:
            qdate = None
        errors = Quiz.validate(qdate, topics)
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("announce_quiz.html", section=sec, form=request.form)
        db.session.add(Quiz(
            section_id=sec.id,
            published_by_id=current_user().id,
            quiz_date=qdate,
            topics=topics.strip(),
        ))
        db.session.commit()
        flash("Quiz announced. Students will see the alert now.", "success")
        return redirect(url_for("section_page", section_id=sec.id))
    return render_template("announce_quiz.html", section=sec, form={})


@app.route("/section/<int:section_id>/quiz/<int:quiz_id>/edit", methods=["GET", "POST"])
@login_required
def edit_quiz(section_id, quiz_id):
    sec = get_section_or_403(section_id, ta_only=True)
    quiz = db.get_or_404(Quiz, quiz_id)
    if quiz.section_id != sec.id:
        abort(404)

    if request.method == "POST":
        topics = request.form.get("topics", "")
        try:
            qdate = datetime.strptime(request.form.get("quiz_date", ""), "%Y-%m-%d").date()
        except ValueError:
            qdate = None
        errors = Quiz.validate(qdate, topics, allow_past=True)
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("edit_quiz.html", section=sec, quiz=quiz, form=request.form)

        quiz.quiz_date = qdate
        quiz.topics = topics.strip()
        db.session.commit()
        flash("Quiz updated.", "success")
        return redirect(url_for("section_page", section_id=sec.id))

    form_data = {
        "quiz_date": quiz.quiz_date.strftime("%Y-%m-%d"),
        "topics": quiz.topics,
    }
    return render_template("edit_quiz.html", section=sec, quiz=quiz, form=form_data)


@app.route("/section/<int:section_id>/quiz/<int:quiz_id>/delete", methods=["POST"])
@login_required
def delete_quiz(section_id, quiz_id):
    sec = get_section_or_403(section_id, ta_only=True)
    quiz = db.get_or_404(Quiz, quiz_id)
    if quiz.section_id != sec.id:
        abort(404)

    db.session.delete(quiz)
    db.session.commit()
    flash("Quiz deleted.", "success")
    return redirect(url_for("section_page", section_id=sec.id))


# --------------------------------------------------------------------------
# File Downloads & Error Handlers
# --------------------------------------------------------------------------
@app.route("/files/<int:item_id>")
@login_required
def download(item_id):
    item = db.get_or_404(MaterialItem, item_id)
    get_section_or_403(item.material.section_id)
    if item.type != "FILE":
        abort(404)
    return send_from_directory(UPLOAD_DIR, item.url_or_path, as_attachment=True, download_name=item.title)


@app.errorhandler(403)
def forbidden(_):
    return render_template("403.html"), 403


with app.app_context():
    db.create_all()
    seed_database()

if __name__ == "__main__":
    app.run(debug=True)
