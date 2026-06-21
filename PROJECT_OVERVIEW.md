# 🚗 Prime Wash VIP — Project Overview

> **آخر تحديث:** 2026-05-11  
> **الإصدار:** 2.0  
> **الحالة:** نشط — قيد التطوير

---

## 📌 فكرة المشروع

**Prime Wash VIP** هو نظام إدارة مغسلة سيارات متكامل يجمع بين:
- موقع ويب للعملاء (landing page + حساب شخصي)
- نظام ولاء (كل 4 غسلات → الخامسة مجانية)
- لوحة تحكم للمشرف (إدارة كاملة)
- نظام QR باركود + رمز قصير
- فواتير رقمية قابلة للطباعة

---

## 🏗️ معمارية النظام (Architecture)

```
┌─────────────────────────────────────────────────────────────────┐
│                        PRIME WASH VIP                           │
├──────────────────┬──────────────────┬───────────────────────────┤
│   FRONTEND       │   BACKEND        │   ADMIN DASHBOARD         │
│  (Jinja2 HTML)   │  (Flask/Python)  │  (Flask + HTML)           │
│                  │                  │                           │
│  / (index)       │  app.py          │  /admin/dashboard         │
│  /register       │  SQLAlchemy ORM  │  /admin/customers         │
│  /account/<uid>  │  SQLite DB       │  /admin/services          │
│                  │                  │  /admin/scan              │
│                  │                  │  /admin/settings          │
│                  │                  │  /admin/testimonials      │
├──────────────────┴──────────────────┴───────────────────────────┤
│                     CROSS-CUTTING CONCERNS                      │
├──────────────┬───────────────┬──────────────┬───────────────────┤
│ AUTH SYSTEM  │ BARCODE SYS  │ NOTIF SYS    │ LOYALTY ENGINE    │
│              │               │              │                   │
│ Admin: sess  │ QR Code gen   │ WhatsApp API │ wash_count % 4    │
│ Customer:    │ jsQR scanner  │ Bulk WA msg  │ free_washes track │
│  phone+pass  │ Short Code    │              │ progress bar      │
│  session UID │  4-digit      │              │ auto invoice gen  │
├──────────────┴───────────────┴──────────────┴───────────────────┤
│                         DATA LAYER                              │
│  SQLite (instance/carwash.db)  ·  migrate_db() for schema       │
│  Models: Customer, WashLog, Service, Admin, SiteSettings,       │
│          Testimonial                                             │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🛠️ التقنيات المستخدمة

| الطبقة | التقنية | الوصف |
|--------|---------|-------|
| Backend | Python 3.x + Flask | إطار العمل الرئيسي |
| ORM | Flask-SQLAlchemy | تحويل النماذج لجداول قاعدة البيانات |
| Database | SQLite | قاعدة بيانات محلية (ملف واحد) |
| Auth | Werkzeug (bcrypt) | تشفير كلمات المرور |
| QR | qrcode + Pillow | توليد صور QR |
| Templates | Jinja2 | تشابك HTML + Python |
| Frontend | Vanilla JS + CSS | بدون framework خارجي |
| QR Scanner | jsQR (CDN) | قراءة QR من الكاميرا |
| Fonts | Google Fonts (Tajawal) | خط عربي احترافي |
| Notifications | WhatsApp API (wa.me) | إشعارات واتساب |
| PDF | window.print() | طباعة الفواتير (بدون مكتبة) |

---

## 📁 بنية الملفات

```
carwash/
├── app.py                          # ← القلب: نماذج + routes + منطق العمل
├── requirements.txt                # المكتبات المطلوبة
├── README.md                       # توثيق مبسط
│
├── PROJECT_OVERVIEW.md             # هذا الملف — نظرة عامة
├── FEATURES.md                     # المميزات التفصيلية
├── DATABASE.md                     # قاعدة البيانات والعلاقات
├── API_ROUTES.md                   # جميع المسارات (Routes)
├── TODO.md                         # المهام القادمة
├── CHANGELOG.md                    # سجل التعديلات
│
├── instance/
│   └── carwash.db                  # قاعدة البيانات SQLite
│
├── static/
│   ├── css/
│   │   └── style.css               # كل الأنماط (dark theme + RTL)
│   ├── js/
│   │   └── main.js                 # Theme toggle + language + scroll
│   ├── images/
│   │   └── logo.png                # شعار المغسلة
│   └── qrcodes/
│       └── {uuid}.png              # QR codes للعملاء
│
└── templates/
    ├── macros.html                 # admin_sidebar() macro
    ├── index.html                  # الصفحة الرئيسية (landing page)
    ├── register.html               # تسجيل + تسجيل دخول العملاء
    ├── customer_account.html       # حساب العميل الشخصي
    ├── scan.html                   # صفحة مسح QR (للمشرف)
    ├── invoice.html                # الفاتورة القابلة للطباعة
    ├── admin_login.html            # تسجيل دخول المشرف
    ├── admin_dashboard.html        # لوحة التحكم الرئيسية
    ├── admin_customers.html        # قائمة العملاء
    ├── admin_customer_detail.html  # سجل عميل واحد كامل
    ├── admin_services.html         # إدارة الخدمات
    ├── admin_settings.html         # الإعدادات العامة
    └── admin_testimonials.html     # إدارة التقييمات
```

---

## 🔑 بيانات الدخول الافتراضية

| الحساب | المستخدم | كلمة المرور |
|--------|----------|-------------|
| Admin | `admin` | `admin123` |

> ⚠️ **يجب تغييرها من:** `/admin/settings` → قسم "بيانات الدخول"

---

## 🌐 المسارات الرئيسية

| الوصول | المسار |
|--------|--------|
| الصفحة الرئيسية | `/` |
| تسجيل / دخول العملاء | `/register` |
| حساب العميل | `/account/<uid>` |
| لوحة التحكم | `/admin` أو `/ادمن` |
| مسح QR | `/scan` |

---

## ⚠️ ملاحظات مهمة للتطوير

1. **لا يوجد Flask-Migrate** — التعديلات على قاعدة البيانات تتم عبر `migrate_db()` في `app.py` باستخدام `sqlite3` مباشرة + `ALTER TABLE`.

2. **QR URL مشفر بـ localhost** — الدالة `generate_qr()` تستخدم `http://localhost:5000` في الـ QR URL. عند النشر على سيرفر حقيقي يجب تغيير هذا.

3. **plain_password** — كلمة المرور محفوظة بنص صريح في قاعدة البيانات للعرض في لوحة التحكم. مقبول للنظام البسيط لكن يجب مراجعته عند التوسع.

4. **Session Secret Key** — `'primewashvip-secret-2025'` مكتوبة ثابتة في الكود. يجب نقلها لـ `.env` قبل النشر.

5. **12-ساعة حد للغسلة** — يعتمد على `datetime.utcnow()` لا على توقيت السعودية. قد يسبب فرقاً في بعض الأوقات.

---

## 🚀 طريقة تشغيل المشروع

```bash
cd carwash
pip install -r requirements.txt
python app.py
# يعمل على: http://localhost:5000
```
