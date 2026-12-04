"""
Initial Demo Data Seeder:
- 1 Admin: admin@demo.com (password: 1234)
- 4 Courses: Software Engineering, Network, Computer Architecture, Operational Research
- 2 TAs: each assigned 2 courses
- 3 Students: enrolled in 4, 3, and 0 courses respectively
"""
from datetime import date, datetime, timedelta
from models import (ADMIN, STUDENT, TA, Assignment, MaterialItem, Quiz, Section,
                    User, WeeklyMaterial, db)


def seed_database():
    if User.query.first():
        return

    # 1. Admin Account
    admin = User(full_name="System Admin", email="admin@demo.com", role=ADMIN)
    admin.set_password("1234")

    # 2. Four Courses
    se = Section(name="Software Engineering", course_code="CS301", semester="Fall 2026")
    net = Section(name="Network", course_code="CS302", semester="Fall 2026")
    arch = Section(name="Computer Architecture", course_code="CS303", semester="Fall 2026")
    or_sec = Section(name="Operational Research", course_code="CS304", semester="Fall 2026")

    # 3. Two TAs (2 courses each)
    ta1 = User(full_name="Sara Hassan", email="ta1@demo.com", role=TA)
    ta1.set_password("1234")
    ta1.assigned_sections.extend([se, net])

    ta2 = User(full_name="Omar Tarek", email="ta2@demo.com", role=TA)
    ta2.set_password("1234")
    ta2.assigned_sections.extend([arch, or_sec])

    # 4. Three Students (4 courses, 3 courses, and 0 courses)
    stu1 = User(full_name="Ahmed Ali", email="student1@demo.com", role=STUDENT)
    stu1.set_password("1234")
    stu1.enrolled_sections.extend([se, net, arch, or_sec])

    stu2 = User(full_name="Mona Samir", email="student2@demo.com", role=STUDENT)
    stu2.set_password("1234")
    stu2.enrolled_sections.extend([se, net, arch])

    stu3 = User(full_name="Karim Nabil", email="student3@demo.com", role=STUDENT)
    stu3.set_password("1234")
    # Enrolled in 0 courses

    db.session.add_all([admin, se, net, arch, or_sec, ta1, ta2, stu1, stu2, stu3])
    db.session.commit()

    # Sample weekly material in Software Engineering (Week 1)
    wm1 = WeeklyMaterial(section_id=se.id, week_number=1, published_by_id=ta1.id)
    wm1.items.append(MaterialItem(
        type="LINK",
        title="Lab 1: UML Diagrams & Repository",
        url_or_path="https://github.com"
    ))
    db.session.add(wm1)

    # Upcoming assignment
    upcoming_asg = Assignment(
        section_id=se.id,
        published_by_id=ta1.id,
        week_number=1,
        description="Design Use Case and Class Diagrams for the Section Platform.",
        due_date=datetime.now() + timedelta(days=5),
        submission_guidelines="Upload a single PDF file before the deadline.",
    )

    # Past-due assignment
    past_asg = Assignment(
        section_id=se.id,
        published_by_id=ta1.id,
        week_number=2,
        description="Submit initial Software Requirements Specification (SRS) draft.",
        due_date=datetime.now() - timedelta(days=2),
        submission_guidelines="Hand in printed copy during the lab.",
    )

    # Upcoming quiz
    upcoming_quiz = Quiz(
        section_id=se.id,
        published_by_id=ta1.id,
        quiz_date=date.today() + timedelta(days=4),
        topics="Requirements Engineering & Use Case Modeling",
    )

    # Past quiz
    past_quiz = Quiz(
        section_id=se.id,
        published_by_id=ta1.id,
        quiz_date=date.today() - timedelta(days=3),
        topics="Software Process Models (Waterfall & Agile)",
    )

    db.session.add_all([upcoming_asg, past_asg, upcoming_quiz, past_quiz])
    db.session.commit()
