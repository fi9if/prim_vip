# 🗄️ DATABASE.md — قاعدة البيانات

> **آخر تحديث:** 2026-05-11  
> **النوع:** SQLite  
> **المسار:** `instance/carwash.db`

---

## 📊 مخطط العلاقات (ERD)

```
┌──────────────────────────────────────────────────────────────────────┐
│                           CUSTOMER                                    │
├──────────────────────────────────────────────────────────────────────┤
│ id (PK)          │ name             │ phone (UNIQUE)                  │
│ password_hash    │ plain_password   │ uid (UNIQUE, UUID4)             │
│ short_code (UNQ) │ car_model        │ car_plate                       │
│ customer_type    │ discount_percent │ wash_count                      │
│ total_washes     │ free_washes_earn │ qr_path                         │
│ created_at       │ active           │                                 │
└────────────────────────┬─────────────────────────────────────────────┘
                         │ 1
                         │
                         │ N
┌────────────────────────▼─────────────────────────────────────────────┐
│                           WASH_LOG                                    │
├──────────────────────────────────────────────────────────────────────┤
│ id (PK)          │ customer_id (FK) │ was_free                        │
│ service_type     │ price            │ discount_applied                │
│ final_price      │ worker_name      │ invoice_number                  │
│ notes            │ timestamp        │                                 │
└──────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────┐
│                           SERVICE                                     │
├──────────────────────────────────────────────────────────────────────┤
│ id (PK)   │ name_ar   │ name_en   │ desc_ar   │ desc_en              │
│ price     │ icon      │ active    │ sort_order│                      │
└──────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────┐
│                           ADMIN                                       │
├──────────────────────────────────────────────────────────────────────┤
│ id (PK)   │ username (UNIQUE)   │ password_hash                      │
└──────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────┐
│                        SITE_SETTINGS                                  │
├──────────────────────────────────────────────────────────────────────┤
│ id (PK)         │ hero_eyebrow     │ hero_title                      │
│ hero_title_em   │ hero_sub         │ phone_number                    │
│ whatsapp_number │ maps_url         │ address                         │
│ working_hours   │ logo_path        │                                 │
└──────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────┐
│                          TESTIMONIAL                                  │
├──────────────────────────────────────────────────────────────────────┤
│ id (PK)   │ name   │ text   │ stars   │ customer_phone               │
│ approved  │ created_at                                               │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 📋 الجداول التفصيلية

### 1. `customer` — بيانات العملاء

| العمود | النوع | القيود | الوصف |
|--------|-------|--------|-------|
| `id` | INTEGER | PK, Auto | المعرّف الرئيسي |
| `name` | VARCHAR(100) | NOT NULL | اسم العميل |
| `phone` | VARCHAR(20) | UNIQUE, NOT NULL | رقم الجوال (مفتاح تسجيل الدخول) |
| `password_hash` | VARCHAR(256) | | كلمة المرور مشفرة (Werkzeug) |
| `plain_password` | VARCHAR(100) | | كلمة المرور بنص صريح (للعرض في لوحة التحكم فقط) |
| `uid` | VARCHAR(36) | UNIQUE | UUID4 — مرتبط بـ QR code |
| `short_code` | VARCHAR(6) | UNIQUE | رمز قصير 4 أرقام (fallback للـ QR) |
| `car_model` | VARCHAR(100) | | موديل السيارة |
| `car_plate` | VARCHAR(30) | | رقم اللوحة |
| `customer_type` | VARCHAR(20) | default='regular' | `regular` / `vip` / `subscription` |
| `discount_percent` | INTEGER | default=0 | نسبة الخصم الدائمة (0-100) |
| `wash_count` | INTEGER | default=0 | عداد الغسلات (للولاء، يُحسب mod 4) |
| `total_washes` | INTEGER | default=0 | إجمالي الغسلات الكلي (لا يُصفَّر) |
| `free_washes_earned` | INTEGER | default=0 | عدد الغسلات المجانية المستحقة |
| `qr_path` | VARCHAR(200) | | مسار صورة QR (`static/qrcodes/<uid>.png`) |
| `created_at` | DATETIME | default=now | تاريخ التسجيل |
| `active` | BOOLEAN | default=True | حالة الحساب (نشط/موقوف) |

**Properties محسوبة (Python — ليست في DB):**

| الخاصية | المنطق | الوصف |
|---------|--------|-------|
| `total_paid` | `sum(log.final_price)` | إجمالي ما دفعه العميل |
| `progress` | `wash_count % 4` | التقدم نحو الغسلة المجانية (0-3) |
| `next_free_in` | `4 - progress` | كم غسلة باقية للمجانية |
| `is_free_wash` | `wash_count > 0 and wash_count % 4 == 0` | هل الغسلة الحالية مجانية؟ |
| `type_label` | dict lookup | نص نوع العميل بالعربية |
| `type_color` | dict lookup | لون نوع العميل للعرض |

---

### 2. `wash_log` — سجل الغسلات

| العمود | النوع | القيود | الوصف |
|--------|-------|--------|-------|
| `id` | INTEGER | PK, Auto | المعرّف |
| `customer_id` | INTEGER | FK → customer.id | ربط بالعميل |
| `was_free` | BOOLEAN | default=False | هل كانت مجانية؟ |
| `service_type` | VARCHAR(100) | default='Standard' | اسم الخدمة (من جدول Service) |
| `price` | FLOAT | default=0 | السعر الأساسي قبل الخصم |
| `discount_applied` | INTEGER | default=0 | نسبة الخصم المطبقة (%) |
| `final_price` | FLOAT | default=0 | السعر النهائي بعد الخصم (0 إذا مجانية) |
| `worker_name` | VARCHAR(100) | | اسم العامل الذي نفّذ الغسلة |
| `invoice_number` | VARCHAR(20) | | رقم الفاتورة `INV-2025-0001` |
| `notes` | VARCHAR(255) | | ملاحظات (للاستخدام المستقبلي) |
| `timestamp` | DATETIME | default=now | وقت الغسلة |

**العلاقة:** `WashLog.customer` → `Customer.wash_logs` (One-to-Many)

---

### 3. `service` — الخدمات المتاحة

| العمود | النوع | الوصف |
|--------|-------|-------|
| `id` | INTEGER PK | المعرّف |
| `name_ar` | VARCHAR(100) | اسم الخدمة بالعربية |
| `name_en` | VARCHAR(100) | اسم الخدمة بالإنجليزية |
| `desc_ar` | VARCHAR(255) | وصف الخدمة بالعربية |
| `desc_en` | VARCHAR(255) | وصف الخدمة بالإنجليزية |
| `price` | FLOAT | السعر (بالريال) |
| `icon` | VARCHAR(10) | رمز/أيقونة (emoji أو رمز) |
| `active` | BOOLEAN | هل الخدمة ظاهرة في الموقع؟ |
| `sort_order` | INTEGER | ترتيب الظهور |

**البيانات الافتراضية:**

| الخدمة | السعر |
|--------|-------|
| الغسيل الخارجي الفاخر | 49 ر |
| التنظيف الداخلي | 79 ر |
| الباقة الشاملة | 149 ر |
| تلميع السيراميك | 599 ر |

---

### 4. `admin` — المشرفون

| العمود | النوع | الوصف |
|--------|-------|-------|
| `id` | INTEGER PK | المعرّف |
| `username` | VARCHAR(50) UNIQUE | اسم المستخدم |
| `password_hash` | VARCHAR(256) | كلمة المرور مشفرة |

> حالياً: مشرف واحد فقط. للتوسع: إضافة `role` و`branch_id`.

---

### 5. `site_settings` — إعدادات الموقع

| العمود | النوع | الوصف |
|--------|-------|-------|
| `id` | INTEGER PK | دائماً = 1 (سجل واحد فقط) |
| `hero_eyebrow` | VARCHAR(200) | النص الصغير فوق العنوان |
| `hero_title` | VARCHAR(200) | العنوان الرئيسي |
| `hero_title_em` | VARCHAR(200) | الجزء المُلوَّن من العنوان |
| `hero_sub` | VARCHAR(500) | النص التوضيحي تحت العنوان |
| `phone_number` | VARCHAR(30) | رقم الاتصال |
| `whatsapp_number` | VARCHAR(30) | رقم واتساب |
| `maps_url` | VARCHAR(500) | رابط الخريطة |
| `address` | VARCHAR(200) | العنوان النصي |
| `working_hours` | VARCHAR(200) | ساعات العمل |
| `logo_path` | VARCHAR(200) | مسار الشعار |

---

### 6. `testimonial` — التقييمات

| العمود | النوع | الوصف |
|--------|-------|-------|
| `id` | INTEGER PK | المعرّف |
| `name` | VARCHAR(100) | اسم صاحب التقييم |
| `text` | VARCHAR(500) | نص التقييم |
| `stars` | INTEGER | التقييم (1-5 نجوم) |
| `customer_phone` | VARCHAR(20) | جوال العميل (لمنع التكرار) |
| `approved` | BOOLEAN | تمت الموافقة عليه من المشرف؟ |
| `created_at` | DATETIME | تاريخ الإضافة |

---

## 🔄 نظام الترحيل (Migration)

بسبب عدم استخدام Flask-Migrate، يتم الترحيل عبر `migrate_db()` في `app.py`:

```python
def migrate_db():
    # 1. تفحص أعمدة جدول customer
    # 2. يضيف الأعمدة الناقصة فقط (ALTER TABLE ADD COLUMN)
    # 3. يكرر نفس الشيء لـ wash_log و testimonial
```

**عند إضافة عمود جديد في المستقبل:**
```python
# في migrate_db() → customer_cols أو washlog_cols
'اسم_العمود': 'VARCHAR(100) DEFAULT ""',
```

---

## 📌 ملاحظات مهمة

1. **`wash_count` vs `total_washes`**: كلاهما يتزايد بنفس الطريقة حالياً — `wash_count` مُصمَّم للاستخدام مع `% 4`، و`total_washes` للعرض الإجمالي. لكن لا يوجد منطق يُصفِّر `wash_count` — **تناقض محتمل**.

2. **`total_paid` property**: محسوبة من جميع الـ `wash_logs` في كل طلب — قد تكون بطيئة مع آلاف السجلات. يُنصح بتخزينها في العمود مستقبلاً.

3. **`invoice_number` ليس UNIQUE**: في حالات السباق (race condition) قد يتكرر. يُنصح بإضافة `UNIQUE` constraint.

4. **لا يوجد `ForeignKey` على `testimonial.customer_phone`**: العلاقة بين التقييم والعميل منطقية فقط (بالجوال)، وليست FK حقيقية.
