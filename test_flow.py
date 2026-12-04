"""Automated test suite for all 9 Use Cases + Admin Dashboard. Run: py test_flow.py"""
import io
import os
from datetime import date, timedelta

if os.path.exists("section_platform.db"):
    os.remove("section_platform.db")

import app as A

c = A.app.test_client()


def login(email, password="1234"):
    return c.post("/login", data={"email": email, "password": password}, follow_redirects=True)


def ok(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        raise SystemExit(1)


# Admin Tests: login, view credentials & courses, add/edit/delete TA, Student, Course
r_admin = login("admin@demo.com").data
ok("Admin login opens Admin Dashboard", b"Admin Dashboard" in r_admin)
ok("Admin sees Students & TAs emails, passwords, and courses",
   b"student1@demo.com" in r_admin and b"ta1@demo.com" in r_admin and b"Software Engineering" in r_admin)

# Admin creates a new course (id=5) and deletes another course (id=4 Operational Research)
ok("Admin adds new course", b"Added course" in c.post(
    "/admin/sections/new",
    data={"name": "Artificial Intelligence", "course_code": "CS305", "semester": "Fall 2026", "ta_ids": ["2"]},
    follow_redirects=True,
).data)
ok("Admin deletes course", b"Deleted course" in c.post(
    "/admin/sections/4/delete", follow_redirects=True
).data)

# Admin creates a new Student with email, password & courses (User id=7)
ok("Admin creates new student", b"Created Student account" in c.post(
    "/admin/users/new",
    data={"full_name": "Youssef Adel", "email": "student4@demo.com", "password": "pass99", "role": "STUDENT", "section_ids": ["1", "5"]},
    follow_redirects=True,
).data)

# Admin edits student's email, password & courses (User id=7)
ok("Admin edits student credentials & courses", b"Updated Youssef Adel" in c.post(
    "/admin/users/7/edit",
    data={"full_name": "Youssef Adel", "email": "student4_new@demo.com", "password": "newpass88", "section_ids": ["1", "2", "5"]},
    follow_redirects=True,
).data)

# Admin creates and deletes a new TA without content (User id=8)
ok("Admin creates new TA", b"Created TA account" in c.post(
    "/admin/users/new",
    data={"full_name": "Nourhan Ali", "email": "ta3@demo.com", "password": "ta3pass", "role": "TA", "section_ids": ["5"]},
    follow_redirects=True,
).data)
ok("Admin deletes TA with no content", b"Deleted account" in c.post(
    "/admin/users/8/delete", follow_redirects=True
).data)

# RESTRICT rule: TA 1 (id=2) has published content so cannot be deleted
ok("Database RESTRICT blocks deleting TA with published content", b"Cannot delete TA" in c.post(
    "/admin/users/2/delete", follow_redirects=True
).data)

# Verify the newly created student can log in with the new email & password set by Admin
c.get("/logout")
r_new_stu = login("student4_new@demo.com", "newpass88").data
ok("New student logs in with Admin-assigned credentials & sees courses",
   b"Software Engineering" in r_new_stu and b"Artificial Intelligence" in r_new_stu)

# Non-admin blocked from /admin
ok("Student blocked from /admin (403)", c.get("/admin").status_code == 403)

# UC-01 & 2 TAs course isolation
c.get("/logout")
ok("UC-01 invalid login shows error", b"Wrong email" in login("ta1@demo.com", "bad").data)
r_ta1 = login("ta1@demo.com").data
ok("UC-01 TA 1 sees assigned 2 courses",
   b"Software Engineering" in r_ta1 and b"Network" in r_ta1 and b"Computer Architecture" not in r_ta1)
ok("TA 1 blocked from TA 2 course (403)", c.get("/section/3").status_code == 403)

# UC-04 & UC-07 Materials
ok("UC-04 publish materials in Network", b"Published materials for week 1" in c.post(
    "/section/2/materials/new",
    data={"week": "1", "links": "https://example.com", "files": (io.BytesIO(b"hi"), "lab1.txt")},
    content_type="multipart/form-data",
    follow_redirects=True,
).data)
ok("UC-07 edit material adds new link", b"Updated materials for week 1" in c.post(
    "/section/2/materials/2/edit",
    data={"week": "1", "links": "https://added-link.com"},
    content_type="multipart/form-data",
    follow_redirects=True,
).data)
ok("UC-07 delete material", b"Deleted materials for week 1" in c.post(
    "/section/2/materials/2/delete", follow_redirects=True
).data)

# UC-05 & UC-08 Assignment (editable & deletable anytime)
d_fut = (date.today() + timedelta(days=7)).isoformat() + "T23:59"
ok("UC-05 create assignment in Network", b"Published the assignment" in c.post(
    "/section/2/assignments/new",
    data={"week": "2", "due_date": d_fut, "description": "Build X", "guidelines": "Zip it"},
    follow_redirects=True,
).data)
ok("UC-08 edit past-due assignment allowed", b"Updated the assignment" in c.post(
    "/section/1/assignments/2/edit",
    data={"week": "2", "due_date": d_fut, "description": "Updated past assignment", "guidelines": "PDF"},
    follow_redirects=True,
).data)
ok("UC-08 delete past-due assignment allowed", b"Deleted the assignment" in c.post(
    "/section/1/assignments/2/delete", follow_redirects=True
).data)

# UC-06 & UC-09 Quiz (editable & deletable anytime)
fut_q = (date.today() + timedelta(days=3)).isoformat()
ok("UC-06 announce quiz in Network", b"Quiz announced" in c.post(
    "/section/2/quiz/new",
    data={"quiz_date": fut_q, "topics": "OSI Model"},
    follow_redirects=True,
).data)
ok("UC-09 edit past quiz allowed", b"Quiz updated" in c.post(
    "/section/1/quiz/2/edit",
    data={"quiz_date": fut_q, "topics": "Updated Past Quiz"},
    follow_redirects=True,
).data)
ok("UC-09 delete past quiz allowed", b"Quiz deleted" in c.post(
    "/section/1/quiz/2/delete", follow_redirects=True
).data)

print("ALL 9 USE CASES + ADMIN DASHBOARD PASS!")
