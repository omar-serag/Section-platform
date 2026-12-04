# Section Platform

منصة إدارة السكاشن والمواد الدراسية — تطبيق عملي لمفاهيم هندسة البرمجيات (Software Engineering).

---

## طريقة التشغيل السريعة (Windows)
1. فك الضغط عن ملف `section_platform_v5.zip`.
2. افتح فولدر `section_platform` واضغط دبل كليك على ملف **`run.bat`** (هيفتحلك السيرفر والمتصفح تلقائياً على `http://127.0.0.1:5000`).
*(أو افتح الـ `cmd` جوه الفولدر واكتب `py app.py`)*.

---

## هيكل المشروع (Project Structure)
- **`models.py`**: تعريفات الـ Database والكلاسات مطابقة لـ Class Diagram (`CL-01` إلى `CL-09`) + صلاحيات الأدمن.
- **`seed.py`**: البيانات التجريبية الأولية (الأدمن، المواد الـ 4، المعيدين، والطلاب).
- **`app.py`**: المسارات (Routes) ومنطق العمل لكل الـ Use Cases + لوحة تحكم الأدمن (`/admin`).
- **`templates/`**: واجهات المستخدم (HTML + Bootstrap 5).
- **`test_flow.py`**: سكريبت اختبار تلقائي لكل الحالات الأساسية والبديلة ولوحة الأدمن.
- **`run.bat`**: ملف تشغيل سريع بضغطة واحدة لـ Windows.

---

## حسابات التجربة (الباسورد للكل: `1234`)

### 1. الأدمن (Admin — إدارة المعيدين والطلاب والمواد)
| الحساب | الإيميل | الباسورد | الصلاحيات |
|---|---|---|---|
| **System Admin** | `admin@demo.com` | `1234` | إضافة/تعديل/حذف المعيدين والطلاب وإضافة/حذف المواد وعرض بيانات الدخول لكل حساب |

### 2. المعيدين (2 TAs — كل معيد معاه مادتين فقط وصلاحية تعديل/مسح كاملة في أي وقت)
| الحساب | الإيميل | المواد المتاحة له |
|---|---|---|
| **TA 1 (Sara Hassan)** | `ta1@demo.com` | Software Engineering, Network |
| **TA 2 (Omar Tarek)** | `ta2@demo.com` | Computer Architecture, Operational Research |

### 3. الطلاب (3 Students — 4 مواد، 3 مواد، و 0 مواد)
| الحساب | الإيميل | المواد المسجلة |
|---|---|---|
| **Student 1 (Ahmed Ali)** | `student1@demo.com` | مسجل في الـ **4 مواد** بالكامل |
| **Student 2 (Mona Samir)** | `student2@demo.com` | مسجل في **3 مواد** (Software Engineering, Network, Computer Architecture) |
| **Student 3 (Karim Nabil)** | `student3@demo.com` | **غير مسجل** في أي مادة (تظهر له رسالة عدم التسجيل) |
