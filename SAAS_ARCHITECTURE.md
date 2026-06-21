# 🏗️ SAAS_ARCHITECTURE.md — معمارية التوسع لنظام متعدد المغاسل

> **هدف هذا الملف:** خارطة طريق لتحويل النظام الحالي (مغسلة واحدة) إلى منصة SaaS (Software as a Service) تخدم عدة مغاسل.

---

## 🗺️ المعمارية الحالية vs المستهدفة

```
الحالي (v2):                          المستهدف (SaaS v3):
─────────────────────                  ────────────────────────────────────
مغسلة واحدة                     →     مغاسل غير محدودة (Tenants)
Admin واحد                       →     Super Admin + Branch Admins + Workers
قاعدة بيانات واحدة              →     قاعدة بيانات مشتركة (multi-tenant) أو منفصلة
URL واحد                         →     subdomains: primewash.example.com / xyz.example.com
كود واحد                         →     نفس الكود يخدم الجميع
```

---

## 📐 معمارية SaaS المقترحة (Phase 3)

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          SAAS PLATFORM                                   │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐    │
│   │   BRANCH A      │    │   BRANCH B      │    │   BRANCH C      │    │
│   │ (مغسلة جدة)    │    │ (مغسلة الرياض) │    │ (مغسلة مكة)    │    │
│   │                 │    │                 │    │                 │    │
│   │ /branch/A/...   │    │ /branch/B/...   │    │ /branch/C/...   │    │
│   │ أو A.domain.com │    │ أو B.domain.com │    │ أو C.domain.com │    │
│   └────────┬────────┘    └────────┬────────┘    └────────┬────────┘    │
│            │                      │                      │             │
│   ┌────────▼──────────────────────▼──────────────────────▼────────┐   │
│   │                     SHARED BACKEND (Flask)                      │   │
│   │                                                                  │   │
│   │  ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌──────────┐ │   │
│   │  │  Auth      │  │  Customers │  │  Loyalty   │  │  Reports │ │   │
│   │  │  System    │  │  System    │  │  Engine    │  │  Engine  │ │   │
│   │  └────────────┘  └────────────┘  └────────────┘  └──────────┘ │   │
│   │  ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌──────────┐ │   │
│   │  │  Barcode   │  │  Services  │  │  Workers   │  │  Notif.  │ │   │
│   │  │  System    │  │  Mgmt      │  │  System    │  │  System  │ │   │
│   │  └────────────┘  └────────────┘  └────────────┘  └──────────┘ │   │
│   └──────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   ┌──────────────────────────────────────────────────────────────┐   │
│   │                    DATABASE LAYER                              │   │
│   │  SQLite (dev) → PostgreSQL (prod)                             │   │
│   │  كل الجداول تحتوي على branch_id                               │   │
│   └──────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   ┌──────────────────────────────────────────────────────────────┐   │
│   │               SUPER ADMIN PANEL (/superadmin)                  │   │
│   │  - إدارة جميع الفروع والاشتراكات                             │   │
│   │  - تقارير موحدة                                               │   │
│   │  - إضافة فرع جديد                                             │   │
│   └──────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🗄️ تغييرات قاعدة البيانات للـ SaaS

### جدول جديد: `branch` (الفروع / المغاسل)
```python
class Branch(db.Model):
    id           = db.Column(db.Integer, primary_key=True)
    name         = db.Column(db.String(100), nullable=False)  # "Prime Wash جدة"
    slug         = db.Column(db.String(50), unique=True)      # "primewash-jeddah"
    phone        = db.Column(db.String(30))
    address      = db.Column(db.String(200))
    plan         = db.Column(db.String(20), default='basic')  # basic/pro/enterprise
    active       = db.Column(db.Boolean, default=True)
    created_at   = db.Column(db.DateTime, default=datetime.utcnow)
    # Billing
    subscription_end = db.Column(db.DateTime)
```

### جدول جديد: `worker` (العمال)
```python
class Worker(db.Model):
    id           = db.Column(db.Integer, primary_key=True)
    branch_id    = db.Column(db.Integer, db.ForeignKey('branch.id'))
    name         = db.Column(db.String(100))
    pin          = db.Column(db.String(10))          # PIN للدخول السريع
    phone        = db.Column(db.String(20))
    active       = db.Column(db.Boolean, default=True)
```

### جدول جديد: `subscription_plan` (باقات الاشتراك للعملاء)
```python
class SubscriptionPlan(db.Model):
    id           = db.Column(db.Integer, primary_key=True)
    branch_id    = db.Column(db.Integer, db.ForeignKey('branch.id'))
    name         = db.Column(db.String(100))         # "باقة 8 غسلات/شهر"
    price        = db.Column(db.Float)               # 299 ريال/شهر
    washes_count = db.Column(db.Integer)             # 8 غسلات
    duration_days= db.Column(db.Integer, default=30) # 30 يوم
    active       = db.Column(db.Boolean, default=True)
```

### جدول جديد: `customer_subscription` (اشتراكات العملاء)
```python
class CustomerSubscription(db.Model):
    id           = db.Column(db.Integer, primary_key=True)
    customer_id  = db.Column(db.Integer, db.ForeignKey('customer.id'))
    plan_id      = db.Column(db.Integer, db.ForeignKey('subscription_plan.id'))
    start_date   = db.Column(db.DateTime, default=datetime.utcnow)
    end_date     = db.Column(db.DateTime)
    washes_used  = db.Column(db.Integer, default=0)
    washes_total = db.Column(db.Integer)             # من الباقة
    active       = db.Column(db.Boolean, default=True)
```

### تعديلات على الجداول الحالية
```python
# Customer — إضافة
branch_id = db.Column(db.Integer, db.ForeignKey('branch.id'))
loyalty_points = db.Column(db.Integer, default=0)   # نظام نقاط مستقبلاً

# WashLog — إضافة
branch_id = db.Column(db.Integer, db.ForeignKey('branch.id'))
worker_id = db.Column(db.Integer, db.ForeignKey('worker.id'))  # FK بدلاً من نص

# Admin — إضافة
branch_id = db.Column(db.Integer, db.ForeignKey('branch.id'), nullable=True)
role      = db.Column(db.String(20), default='branch_admin')  # super_admin / branch_admin

# Service — إضافة
branch_id = db.Column(db.Integer, db.ForeignKey('branch.id'))
```

---

## 🔐 نظام الصلاحيات (Roles)

```
SUPER_ADMIN
  ├── يرى جميع الفروع
  ├── ينشئ/يحذف الفروع
  ├── يدير اشتراكات المغاسل (billing)
  └── تقارير موحدة

BRANCH_ADMIN (المشرف الحالي)
  ├── يدير عملاء فرعه فقط
  ├── يدير عمال فرعه
  ├── يدير خدمات فرعه
  └── تقارير فرعه

WORKER (عامل)
  ├── يفتح صفحة scan فقط
  ├── يسجّل غسلات باسمه تلقائياً
  └── لا يرى بيانات العملاء الحساسة
```

---

## 🛣️ خطة التنفيذ المقترحة (Roadmap)

### Phase 1 — الحالي (v2) ✅
نظام مغسلة واحدة مكتمل الوظائف

### Phase 2 — v2.5 (القريب)
```
✦ التقارير المتقدمة (إيرادات، خدمات، عملاء)
✦ نظام الاشتراكات الشهرية للعملاء
✦ إدارة العمال (Worker model)
✦ PIN login للعمال
✦ إشعارات واتساب تلقائية (APScheduler)
✦ تصدير Excel
```

### Phase 3 — v3.0 (SaaS)
```
✦ إضافة Branch model
✦ ربط جميع الجداول بـ branch_id
✦ Super Admin panel
✦ Subdomain routing (branch.domain.com)
✦ Billing system (يدوي في البداية)
✦ انتقال من SQLite إلى PostgreSQL
```

### Phase 4 — v3.5 (Mobile & API)
```
✦ REST API (Flask-RESTX أو FastAPI)
✦ Customer mobile app (React Native / Flutter)
✦ Worker mobile app
✦ Push notifications (FCM)
✦ Online payment (Stripe / Moyasar)
```

---

## 📦 المكتبات المقترحة للتوسع

| الحاجة | المكتبة | الأولوية |
|--------|---------|---------|
| جدولة مهام (إشعارات تلقائية) | `APScheduler` | 🟠 عالية |
| Caching | `Flask-Caching` + Redis | 🟡 متوسطة |
| تصدير Excel | `openpyxl` | 🟡 متوسطة |
| حماية CSRF | `Flask-WTF` | 🔴 حرجة |
| Rate limiting | `Flask-Limiter` | 🔴 حرجة |
| قاعدة بيانات production | `PostgreSQL` + `psycopg2` | 🟠 عالية |
| Migrations | `Flask-Migrate` (Alembic) | 🟠 عالية |
| REST API | `Flask-RESTX` أو `FastAPI` | 🟢 مستقبلي |
| Environment variables | `python-dotenv` | 🔴 حرجة |
| Email | `Flask-Mail` | 🟡 متوسطة |

---

## 🔧 إعداد `.env` (يجب إنشاؤه)

```env
# .env — لا تُرفع لـ Git أبداً
SECRET_KEY=your-very-secret-random-key-here
DATABASE_URL=sqlite:///carwash.db
# DATABASE_URL=postgresql://user:pass@localhost/carwash_db  # للـ production
BASE_URL=http://localhost:5000  # يستخدم لتوليد QR URLs
ADMIN_USERNAME=admin
ADMIN_PASSWORD=admin123
```

```python
# في app.py
from dotenv import load_dotenv
load_dotenv()
app.secret_key = os.environ.get('SECRET_KEY', 'fallback-dev-key')
```

---

## 📊 مقارنة التقنيات للـ Production

| الجانب | الحالي | الموصى به للإنتاج |
|--------|--------|------------------|
| Database | SQLite | PostgreSQL |
| Server | Flask dev server | Gunicorn + Nginx |
| Migrations | migrate_db() يدوي | Flask-Migrate (Alembic) |
| Config | مضمّن في الكود | python-dotenv (.env) |
| QR URL | localhost:5000 | BASE_URL من .env |
| Sessions | Flask built-in | Flask-Session + Redis |
| Hosting | محلي | VPS / Railway / Heroku |
