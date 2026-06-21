# 🌐 API_ROUTES.md — جميع المسارات

> **آخر تحديث:** 2026-05-11

---

## 🔖 فهرس سريع

| المجموعة | عدد المسارات | الوصف |
|----------|-------------|-------|
| [Frontend](#frontend) | 5 | الصفحات العامة للعملاء |
| [Admin Auth](#admin-auth) | 2 | تسجيل دخول/خروج المشرف |
| [Admin Dashboard](#admin-dashboard) | 1 | لوحة التحكم |
| [Admin Customers](#admin-customers) | 9 | إدارة العملاء |
| [Admin Services](#admin-services) | 5 | إدارة الخدمات |
| [Admin Testimonials](#admin-testimonials) | 3 | إدارة التقييمات |
| [Admin Settings](#admin-settings) | 3 | الإعدادات |
| [WhatsApp](#whatsapp) | 2 | إشعارات واتساب |
| [Scan](#scan) | 2 | مسح QR وتأكيد الغسلة |

---

## 🌐 Frontend

| Route | Method | Auth | الوصف |
|-------|--------|------|-------|
| `/` | GET | — | الصفحة الرئيسية |
| `/register` | GET/POST | — | تسجيل عميل جديد أو تسجيل دخول |
| `/account/<uid>` | GET | — | صفحة حساب العميل |
| `/customer/logout` | GET | — | تسجيل خروج العميل |
| `/testimonial/add` | POST | Customer session | إضافة تقييم |

### تفاصيل `/register` POST

**تسجيل جديد** (`action=register`):
```
name, phone, password, car_model, car_plate
← redirect /account/<uid>  إذا نجح
← render register.html + error  إذا فشل
```

**تسجيل دخول** (`action=login`):
```
phone, password
← redirect /account/<uid>  إذا صح
← render register.html + error_login + wa_link  إذا خطأ
```

---

## 🔐 Admin Auth

| Route | Method | Auth | الوصف |
|-------|--------|------|-------|
| `/admin/login` | GET/POST | — | صفحة تسجيل دخول المشرف |
| `/ادمن` | GET/POST | — | نفس صفحة تسجيل الدخول (مخفية) |
| `/admin/logout` | GET | Admin | تسجيل الخروج (يمسح الـ session) |

---

## 📊 Admin Dashboard

| Route | Method | Auth | الوصف |
|-------|--------|------|-------|
| `/admin` | GET | Admin | لوحة التحكم الرئيسية |
| `/admin/dashboard` | GET | Admin | نفس لوحة التحكم |

**البيانات المُعادة للـ template:**
```python
total_customers, total_washes, free_washes,
new_today, recent (آخر 10),
monthly (JSON للرسم البياني)
```

---

## 👥 Admin Customers

| Route | Method | Auth | الوصف |
|-------|--------|------|-------|
| `/admin/customers` | GET | Admin | قائمة العملاء مع بحث وفلاتر |
| `/admin/customer/<cid>/detail` | GET | Admin | صفحة تفاصيل عميل كامل |
| `/admin/customer/<cid>/update` | POST | Admin | تعديل بيانات العميل |
| `/admin/customer/<cid>/delete` | POST | Admin | حذف العميل وجميع غسلاته |
| `/admin/customer/<cid>/toggle` | POST | Admin | تفعيل/إيقاف حساب العميل |
| `/admin/customer/<cid>/wash` | POST | Admin | إضافة غسلة يدوية سريعة |
| `/admin/customer/<cid>/reset-password` | POST | Admin | تغيير كلمة مرور العميل |
| `/admin/wash/<log_id>/delete` | POST | Admin | حذف غسلة واحدة (مع إعادة احتساب) |
| `/admin/invoice/<log_id>` | GET | Admin | عرض الفاتورة القابلة للطباعة |

### Query Parameters لـ `/admin/customers`
```
?q=<نص البحث>         # بحث في: الاسم، الجوال، اللوحة
?filter=all            # الكل (افتراضي)
?filter=active         # النشطون فقط
?filter=near_free      # wash_count % 4 == 3 (قريب من المجانية)
?filter=free_ready     # wash_count % 4 == 0 (مستحق المجانية)
```

### update_customer POST fields
```
name, car_model, car_plate, customer_type, discount_percent
```

---

## 🔧 Admin Services

| Route | Method | Auth | الوصف |
|-------|--------|------|-------|
| `/admin/services` | GET | Admin | قائمة الخدمات |
| `/admin/services/add` | POST | Admin | إضافة خدمة جديدة |
| `/admin/services/<sid>/edit` | POST | Admin | تعديل خدمة |
| `/admin/services/<sid>/toggle` | POST | Admin | تفعيل/إيقاف خدمة |
| `/admin/services/<sid>/delete` | POST | Admin | حذف خدمة |

### add/edit Service POST fields
```
name_ar, name_en, desc_ar, desc_en, price, icon, sort_order
```

---

## ⭐ Admin Testimonials

| Route | Method | Auth | الوصف |
|-------|--------|------|-------|
| `/admin/testimonials` | GET | Admin | عرض المعلق + الموافق عليه |
| `/admin/testimonials/<tid>/approve` | POST | Admin | الموافقة على تقييم |
| `/admin/testimonials/<tid>/delete` | POST | Admin | حذف تقييم |

---

## ⚙️ Admin Settings

| Route | Method | Auth | الوصف |
|-------|--------|------|-------|
| `/admin/settings` | GET | Admin | صفحة الإعدادات |
| `/admin/settings/update` | POST | Admin | تحديث إعدادات الموقع + رفع الشعار |
| `/admin/settings/credentials` | POST | Admin | تغيير بيانات دخول المشرف |

### update_settings POST fields
```
hero_eyebrow, hero_title, hero_title_em, hero_sub,
phone_number, whatsapp_number, maps_url, address, working_hours,
logo (file upload: PNG/JPG/SVG/WebP)
```

### update_credentials POST fields
```
current_password, new_username, new_password, confirm_password
```

---

## 📱 WhatsApp

| Route | Method | Auth | الوصف |
|-------|--------|------|-------|
| `/admin/whatsapp/<cid>` | GET | Admin | فتح واتساب لعميل واحد |
| `/admin/whatsapp/bulk` | POST | Admin | قائمة أرقام للواتساب الجماعي |

### `/admin/whatsapp/bulk` Response (JSON)
```json
{
  "customers": [{"name": "...", "phone": "966...", "washes": 5}],
  "count": 12
}
```

---

## 📷 Scan

| Route | Method | Auth | الوصف |
|-------|--------|------|-------|
| `/scan` | GET/POST | Admin | صفحة مسح QR |
| `/scan/<uid>` | GET/POST | Admin | مسح QR مع UID في URL |
| `/scan/confirm/<uid>` | POST | — | تأكيد الغسلة (AJAX/JSON) |

### `/scan/confirm/<uid>` POST fields
```
service_type   # اسم الخدمة
worker_name    # اسم العامل
```

### `/scan/confirm/<uid>` Response — نجاح (200)
```json
{
  "success": true,
  "name": "اسم العميل",
  "wash_count": 5,
  "total_washes": 5,
  "was_free": false,
  "next_free_in": 3,
  "progress": 1,
  "invoice_number": "INV-2025-0005",
  "final_price": 44.1,
  "message": "تم تسجيل الغسلة ✅ باقي 3 للمجانية"
}
```

### `/scan/confirm/<uid>` Response — فشل (400)
```json
{
  "success": false,
  "message": "⚠️ تم تسجيل غسلة مؤخراً. يمكن تسجيل غسلة أخرى بعد 8 ساعة و30 دقيقة"
}
```

---

## 🔒 آلية المصادقة

### Admin Session
```python
session['admin_id'] = admin.id   # عند تسجيل الدخول
# التحقق عبر decorator:
@admin_required   # يتحقق من session['admin_id']
```

### Customer Session
```python
session['customer_uid'] = customer.uid   # عند تسجيل الدخول/التسجيل
# التحقق في routes:
uid = session.get('customer_uid')
```

---

## ⚠️ غياب حماية في بعض Routes

| Route | المشكلة | الأولوية |
|-------|---------|---------|
| `/scan/confirm/<uid>` | لا يتطلب admin session | عالية |
| `/account/<uid>` | لا يتحقق من customer session | متوسطة |
| `/scan/<uid>` | لا يتطلب admin session | متوسطة |
