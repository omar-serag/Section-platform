"""
Database Models (Mapped directly to the Class Diagram: CL-01 to CL-09 + Admin Role)
"""
from datetime import date, datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()

STUDENT, TA, ADMIN = "STUDENT", "TA", "ADMIN"

# Many-to-many association tables
enrollments = db.Table(
    "enrollments",
    db.Column("user_id", db.Integer, db.ForeignKey("user.id"), primary_key=True),
    db.Column("section_id", db.Integer, db.ForeignKey("section.id"), primary_key=True),
)

ta_assignments = db.Table(
    "ta_assignments",
    db.Column("user_id", db.Integer, db.ForeignKey("user.id"), primary_key=True),
    db.Column("section_id", db.Integer, db.ForeignKey("section.id"), primary_key=True),
)


class User(db.Model):
    """CL-01 User: Student, TeachingAssistant, and Admin distinguished by `role`."""
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    plain_password = db.Column(db.String(100), nullable=False, default="1234")
    role = db.Column(db.String(10), nullable=False)  # STUDENT | TA | ADMIN

    enrolled_sections = db.relationship("Section", secondary=enrollments, back_populates="students")
    assigned_sections = db.relationship("Section", secondary=ta_assignments, back_populates="tas")

    def set_password(self, pw):
        self.plain_password = pw
        self.password_hash = generate_password_hash(pw)

    def check_password(self, pw):
        return check_password_hash(self.password_hash, pw)

    @property
    def is_ta(self):
        return self.role == TA

    @property
    def is_admin(self):
        return self.role == ADMIN

    @property
    def sections(self):
        return self.assigned_sections if self.is_ta else self.enrolled_sections


class Section(db.Model):
    """CL-04 Section (Course)."""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    course_code = db.Column(db.String(20), nullable=False)
    semester = db.Column(db.String(30), nullable=False)

    students = db.relationship("User", secondary=enrollments, back_populates="enrolled_sections")
    tas = db.relationship("User", secondary=ta_assignments, back_populates="assigned_sections")
    materials = db.relationship(
        "WeeklyMaterial", back_populates="section", order_by="WeeklyMaterial.week_number", cascade="all, delete-orphan"
    )
    assignments = db.relationship(
        "Assignment", back_populates="section", order_by="Assignment.week_number", cascade="all, delete-orphan"
    )
    quizzes = db.relationship(
        "Quiz", back_populates="section", order_by="Quiz.quiz_date", cascade="all, delete-orphan"
    )

    def get_upcoming_quiz(self):
        upcoming = self.get_upcoming_quizzes()
        return upcoming[0] if upcoming else None

    def get_upcoming_quizzes(self):
        today = date.today()
        return [q for q in self.quizzes if q.quiz_date >= today]

    def get_past_quizzes(self):
        today = date.today()
        return [q for q in self.quizzes if q.quiz_date < today]

    def has_materials_for_week(self, week, exclude_id=None):
        return any(m.week_number == week and m.id != exclude_id for m in self.materials)

    def has_assignment_for_week(self, week, exclude_id=None):
        return any(a.week_number == week and a.id != exclude_id for a in self.assignments)


class SectionContent:
    """CL-05 Abstract parent mixin for all content published by a TA."""
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    @db.declared_attr
    def section_id(cls):
        return db.Column(db.Integer, db.ForeignKey("section.id"), nullable=False)

    @db.declared_attr
    def published_by_id(cls):
        return db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)


class WeeklyMaterial(SectionContent, db.Model):
    """CL-06 WeeklyMaterial: At most one per (section, week)."""
    __table_args__ = (db.UniqueConstraint("section_id", "week_number", name="uq_material_section_week"),)
    week_number = db.Column(db.Integer, nullable=False)
    section = db.relationship("Section", back_populates="materials")
    published_by = db.relationship("User")
    items = db.relationship("MaterialItem", back_populates="material", cascade="all, delete-orphan")


class MaterialItem(db.Model):
    """CL-07 MaterialItem: Composition relationship with WeeklyMaterial."""
    id = db.Column(db.Integer, primary_key=True)
    material_id = db.Column(db.Integer, db.ForeignKey("weekly_material.id"), nullable=False)
    type = db.Column(db.String(10), nullable=False)  # FILE | LINK
    title = db.Column(db.String(200), nullable=False)
    url_or_path = db.Column(db.String(500), nullable=False)
    material = db.relationship("WeeklyMaterial", back_populates="items")


class Assignment(SectionContent, db.Model):
    """CL-08 Assignment: At most one per (section, week)."""
    __table_args__ = (db.UniqueConstraint("section_id", "week_number", name="uq_assignment_section_week"),)
    week_number = db.Column(db.Integer, nullable=False)
    description = db.Column(db.Text, nullable=False)
    due_date = db.Column(db.DateTime, nullable=False)
    submission_guidelines = db.Column(db.Text, nullable=False)
    section = db.relationship("Section", back_populates="assignments")
    published_by = db.relationship("User")

    def is_overdue(self):
        return self.due_date <= datetime.now()

    def can_modify(self):
        """UC-08: TA can edit/delete assignments at any time."""
        return True


class Quiz(SectionContent, db.Model):
    """CL-09 Quiz."""
    quiz_date = db.Column(db.Date, nullable=False)
    topics = db.Column(db.Text, nullable=False)
    section = db.relationship("Section", back_populates="quizzes")
    published_by = db.relationship("User")

    def is_upcoming(self):
        return self.quiz_date >= date.today()

    def can_modify(self):
        """UC-09: TA can edit/delete quizzes at any time."""
        return True

    @staticmethod
    def validate(quiz_date, topics, allow_past=False):
        """UC-06 / UC-09 validation."""
        errors = []
        if not quiz_date:
            errors.append("Quiz date is required.")
        elif not allow_past and quiz_date < date.today():
            errors.append("Quiz date can't be in the past.")
        if not topics.strip():
            errors.append("Topics are required.")
        return errors
