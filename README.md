# 🚗 لؤلؤة الخليج — نظام مغسلة السيارات الفاخر
# Pearl Gulf — Luxury Car Wash System

## 🏗️ هيكل المشروع / Project Structure

```
carwash/
├── app.py                    # Flask backend (المحرك الرئيسي)
├── requirements.txt          # المكتبات المطلوبة
├── instance/
│   └── carwash.db           # قاعدة بيانات SQLite (تُنشأ تلقائياً)
├── static/
│   ├── css/style.css        # كامل التنسيق (Dark/Light, AR/EN)
│   ├── js/main.js           # JavaScript (toggle theme/lang)
│   └── qrcodes/             # QR codes (تُنشأ تلقائياً)
└── templates/
    ├── index.html           # Landing Page الرئيسية
    ├── register.html        # صفحة تسجيل العملاء
    ├── register_success.html # صفحة النجاح + QR
    ├── scan.html            # صفحة مسح QR + تسجيل الغسلة
    ├── admin_login.html     # تسجيل دخول الإدارة
    ├── admin_dashboard.html # لوحة الإحصائيات
    └── admin_customers.html # إدارة العملاء
```

---

## ⚡ تشغيل المشروع / Quick Start

### 1. تثبيت المكتبات
```bash
pip install -r requirements.txt
```

### 2. تشغيل التطبيق
```bash
python app.py
```

### 3. فتح المتصفح
- **الموقع الرئيسي**: http://localhost:5000
- **تسجيل عميل**: http://localhost:5000/register
- **مسح QR**: http://localhost:5000/scan
- **لوحة التحكم**: http://localhost:5000/admin

---

## 🔐 بيانات الدخول الافتراضية
```
Username: admin
Password: admin123
```
> ⚠️ غيّر كلمة المرور في الإنتاج!

---

## ✨ المميزات / Features

### 🌐 Landing Page
- Dark/Light Mode مع حفظ الاختيار
- ثنائي اللغة عربي/انجليزي
- تصميم فاخر Responsive
- رسوم متحركة سلسة

### 👤 نظام العملاء
- تسجيل بالاسم، الجوال، السيارة، اللوحة
- QR Code تلقائي ذهبي اللون لكل عميل
- تحميل QR مباشرة

### 🎁 نظام الولاء
- 4 غسلات → الخامسة مجانية تلقائياً
- تتبع دقيق لكل عميل
- عرض مرئي للتقدم

### 📷 مسح QR
- مسح + تأكيد الغسلة بضغطة
- عرض فوري لحالة العميل
- اختيار نوع الخدمة
- تحديث تلقائي

### 📊 لوحة التحكم
- إحصائيات فورية (عملاء، غسلات، مجانية، اليوم)
- رسم بياني شهري
- جدول آخر العملاء

### 👥 إدارة العملاء
- بحث بالاسم/الجوال/اللوحة
- فلترة (كل، نشط، قريب من المجانية، مستحق المجاني)
- عرض QR في Modal
- إضافة غسلة يدوية
- تفعيل/تعطيل
- حذف

### 📱 واتساب
- رسائل فردية تلقائية مع بيانات الولاء
- إرسال جماعي (كل العملاء أو القريبين من المجانية)

---

## 🛠️ تخصيص النظام

### تغيير اسم المغسلة
في `templates/index.html`:
```html
<span data-ar="اسم المغسلة" data-en="Wash Name">...</span>
```

### تغيير الألوان
في `static/css/style.css`:
```css
:root {
  --gold: #C9A84C;      /* اللون الذهبي الرئيسي */
  --accent: #4CAFC9;    /* اللون المكمل */
}
```

### تغيير نظام الولاء (عدد الغسلات)
في `app.py`:
```python
# غيّر 4 إلى أي رقم تريده
is_free = customer.wash_count > 0 and customer.wash_count % 4 == 0
```

### رابط QR الفعلي
في `app.py`:
```python
url = f"https://YOURDOMAIN.com/scan/{uid}"
```

---

## 🚀 نشر على الإنترنت (Production)

```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

للنشر على Railway/Render/VPS — أضف `Procfile`:
```
web: gunicorn app:app
```
