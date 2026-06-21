from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta, date
from calendar import monthrange
import qrcode, os, uuid, json, urllib.parse, random, calendar, sqlite3

app = Flask(__name__)
app.secret_key = 'primewashvip-secret-2025'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///carwash.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['QR_FOLDER'] = os.path.join('static', 'qrcodes')
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'images')
os.makedirs(app.config['QR_FOLDER'], exist_ok=True)
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db = SQLAlchemy(app)

# ===== MODELS =====
class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), unique=True, nullable=False)
    password_hash = db.Column(db.String(256))
    plain_password = db.Column(db.String(100))          # للعرض في لوحة التحكم فقط
    car_model = db.Column(db.String(100))
    car_plate = db.Column(db.String(30))
    uid = db.Column(db.String(36), unique=True, default=lambda: str(uuid.uuid4()))
    short_code = db.Column(db.String(6), unique=True)
    customer_type = db.Column(db.String(20), default='regular')  # regular / vip / subscription
    discount_percent = db.Column(db.Integer, default=0)
    wash_count = db.Column(db.Integer, default=0)
    total_washes = db.Column(db.Integer, default=0)
    free_washes_earned = db.Column(db.Integer, default=0)
    qr_path = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    active = db.Column(db.Boolean, default=True)

    def set_password(self, pw):
        self.password_hash = generate_password_hash(pw)
        self.plain_password = pw

    def check_password(self, pw):
        return self.password_hash and check_password_hash(self.password_hash, pw)

    def recalculate_from_logs(self):
        logs = WashLog.query.filter_by(customer_id=self.id).all()
        self.total_washes = len(logs)
        self.wash_count = len(logs)
        self.free_washes_earned = sum(1 for l in logs if l.was_free)

    @property
    def total_paid(self):
        return sum((l.final_price or 0) for l in self.wash_logs)

    @property
    def progress(self):
        return self.wash_count % 4

    @property
    def next_free_in(self):
        if self.wash_count > 0 and self.wash_count % 4 == 0:
            return 0
        return 4 - (self.wash_count % 4)

    @property
    def is_free_wash(self):
        return self.wash_count > 0 and self.wash_count % 4 == 0

    @property
    def type_label(self):
        return {'regular': 'عادي', 'vip': 'VIP', 'subscription': 'اشتراك'}.get(self.customer_type, 'عادي')

    @property
    def type_color(self):
        return {'regular': '#888', 'vip': '#FFD700', 'subscription': '#4CAF50'}.get(self.customer_type, '#888')


class Testimonial(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    text = db.Column(db.String(500), nullable=False)
    stars = db.Column(db.Integer, default=5)
    customer_phone = db.Column(db.String(20))
    approved = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class WashLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer.id'), nullable=False)
    was_free = db.Column(db.Boolean, default=False)
    service_type = db.Column(db.String(100), default='Standard')
    price = db.Column(db.Float, default=0)
    discount_applied = db.Column(db.Integer, default=0)
    final_price = db.Column(db.Float, default=0)
    worker_name = db.Column(db.String(100), default='')
    invoice_number = db.Column(db.String(20))
    notes = db.Column(db.String(255))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    customer = db.relationship('Customer', backref='wash_logs')


class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name_ar = db.Column(db.String(100), nullable=False)
    name_en = db.Column(db.String(100), nullable=False)
    desc_ar = db.Column(db.String(255))
    desc_en = db.Column(db.String(255))
    price = db.Column(db.Float, nullable=False)
    price_small = db.Column(db.Float)
    price_medium = db.Column(db.Float)
    price_large = db.Column(db.Float)
    icon = db.Column(db.String(10), default='✦')
    image_path = db.Column(db.String(300))
    active = db.Column(db.Boolean, default=True)
    sort_order = db.Column(db.Integer, default=0)


class Admin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)

    def set_password(self, pw):
        self.password_hash = generate_password_hash(pw)

    def check_password(self, pw):
        return check_password_hash(self.password_hash, pw)


class SiteSettings(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    hero_eyebrow = db.Column(db.String(200), default='تجربة الفخامة الحقيقية')
    hero_title = db.Column(db.String(200), default='نظافة تليق')
    hero_title_em = db.Column(db.String(200), default='بسيارتك')
    hero_sub = db.Column(db.String(500), default='خدمة تفصيلية راقية بأيدي خبراء متخصصين — كل غسلة تحكاية عناية')
    phone_number = db.Column(db.String(30), default='0500000000')
    whatsapp_number = db.Column(db.String(30), default='0500000000')
    maps_url = db.Column(db.String(500), default='https://maps.app.goo.gl/VBny4oFmSQuWmP4e9?g_st=ic')
    address = db.Column(db.String(200), default='جدة، المملكة العربية السعودية')
    working_hours = db.Column(db.String(200), default='يومياً: 8 صباحاً — 12 منتصف الليل')
    logo_path = db.Column(db.String(200), default='static/images/logo.png')
    theme = db.Column(db.String(20), default='dark')


# ===== FINANCE MODELS =====
class DailyRevenue(db.Model):
    __tablename__ = 'daily_revenues'
    id             = db.Column(db.Integer, primary_key=True)
    amount         = db.Column(db.Float, nullable=False)
    payment_method = db.Column(db.String(30), default='cash')
    description    = db.Column(db.String(200))
    date           = db.Column(db.Date, nullable=False, default=lambda: datetime.utcnow().date())
    created_at     = db.Column(db.DateTime, default=datetime.utcnow)
    notes          = db.Column(db.Text)

    PAYMENT_LABELS = {'cash': 'نقدي', 'network': 'شبكة', 'transfer': 'تحويل', 'other': 'أخرى'}

    def to_dict(self):
        return {
            'id': self.id, 'amount': self.amount,
            'payment_method': self.payment_method,
            'payment_label': self.PAYMENT_LABELS.get(self.payment_method, self.payment_method),
            'description': self.description or '',
            'date': self.date.strftime('%Y-%m-%d'), 'notes': self.notes or '',
        }


class Creditor(db.Model):
    __tablename__ = 'creditors'
    id          = db.Column(db.Integer, primary_key=True)
    name        = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(200))
    amount      = db.Column(db.Float, nullable=False)
    date        = db.Column(db.Date, nullable=False, default=lambda: datetime.utcnow().date())
    status      = db.Column(db.String(20), default='pending')
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)
    notes       = db.Column(db.Text)

    def to_dict(self):
        return {
            'id': self.id, 'name': self.name, 'description': self.description or '',
            'amount': self.amount, 'date': self.date.strftime('%Y-%m-%d'),
            'status': self.status, 'notes': self.notes or '',
        }


class Expense(db.Model):
    __tablename__ = 'expenses'
    id          = db.Column(db.Integer, primary_key=True)
    category    = db.Column(db.String(50), nullable=False)
    description = db.Column(db.String(200))
    amount      = db.Column(db.Float, nullable=False)
    date        = db.Column(db.Date, nullable=False, default=lambda: datetime.utcnow().date())
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)
    notes       = db.Column(db.Text)

    CATEGORY_LABELS = {
        'rent': 'إيجار', 'cleaning_supplies': 'مواد تنظيف',
        'utilities': 'كهرباء / ماء', 'salaries': 'رواتب العمال',
        'tips': 'الإكراميات', 'other': 'مصروفات أخرى',
    }

    def to_dict(self):
        return {
            'id': self.id, 'category': self.category,
            'category_label': self.CATEGORY_LABELS.get(self.category, self.category),
            'description': self.description, 'amount': self.amount,
            'date': self.date.strftime('%Y-%m-%d'), 'notes': self.notes,
        }


class FinanceInvoice(db.Model):
    __tablename__ = 'finance_invoices'
    id                    = db.Column(db.Integer, primary_key=True)
    invoice_number        = db.Column(db.String(30), unique=True, nullable=False)
    service_id            = db.Column(db.Integer, db.ForeignKey('service.id'), nullable=True)
    service_name          = db.Column(db.String(100))   # اسم الخدمة وقت إنشاء الفاتورة
    customer_name         = db.Column(db.String(100))
    customer_phone        = db.Column(db.String(20))
    car_plate             = db.Column(db.String(20))
    original_price        = db.Column(db.Float, nullable=False)
    discount              = db.Column(db.Float, default=0.0)
    extra_services_amount = db.Column(db.Float, default=0.0)
    final_price           = db.Column(db.Float, nullable=False)
    extra_services_notes  = db.Column(db.Text)
    created_at            = db.Column(db.DateTime, default=datetime.utcnow)
    date                  = db.Column(db.Date, nullable=False, default=lambda: datetime.utcnow().date())
    notes                 = db.Column(db.Text)

    def to_dict(self):
        return {
            'id': self.id, 'invoice_number': self.invoice_number,
            'service_id': self.service_id, 'service_name': self.service_name,
            'customer_name': self.customer_name,
            'customer_phone': self.customer_phone, 'car_plate': self.car_plate,
            'original_price': self.original_price, 'discount': self.discount,
            'extra_services_amount': self.extra_services_amount,
            'final_price': self.final_price,
            'extra_services_notes': self.extra_services_notes,
            'date': self.date.strftime('%Y-%m-%d'), 'notes': self.notes,
        }

    @staticmethod
    def make_invoice_number():
        today = datetime.utcnow()
        prefix = f"FIN-{today.strftime('%Y%m%d')}"
        last = FinanceInvoice.query.filter(
            FinanceInvoice.invoice_number.like(f"{prefix}%")
        ).order_by(FinanceInvoice.id.desc()).first()
        seq = (int(last.invoice_number.split('-')[-1]) + 1) if last else 1
        return f"{prefix}-{seq:03d}"


# ===== HELPERS =====
def generate_invoice_number():
    year = datetime.utcnow().year
    count = WashLog.query.filter(
        db.func.strftime('%Y', WashLog.timestamp) == str(year)
    ).count() + 1
    return f"INV-{year}-{count:04d}"


def generate_short_code():
    for _ in range(100):
        code = str(random.randint(1000, 9999))
        if not Customer.query.filter_by(short_code=code).first():
            return code
    # fallback 6 digits if all 4-digit taken
    return str(random.randint(100000, 999999))


def get_settings():
    s = SiteSettings.query.first()
    if not s:
        s = SiteSettings()
        db.session.add(s)
        db.session.commit()
    return s


@app.context_processor
def inject_globals():
    s = SiteSettings.query.first()
    if not s:
        s = SiteSettings()
    return dict(site_settings=s)


def generate_qr(uid):
    url = f"http://localhost:5000/account/{uid}"
    qr = qrcode.QRCode(version=1, box_size=8, border=2,
                        error_correction=qrcode.constants.ERROR_CORRECT_H)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#1A9BD7", back_color="white")
    path = os.path.join(app.config['QR_FOLDER'], f"{uid}.png")
    img.save(path)
    return path


def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('admin_id'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated


# ===== FRONTEND =====
@app.route('/')
def index():
    services     = Service.query.filter_by(active=True).order_by(Service.sort_order).all()
    settings     = get_settings()
    testimonials = Testimonial.query.filter_by(approved=True).order_by(Testimonial.created_at.desc()).all()
    shop         = get_shop_settings()
    featured_products = []
    if shop.enabled:
        featured_products = ShopProduct.query.filter_by(active=True)\
            .order_by(ShopProduct.sort_order, ShopProduct.id).limit(4).all()
    current_customer = None
    has_reviewed     = False
    if session.get('customer_uid'):
        current_customer = Customer.query.filter_by(uid=session['customer_uid']).first()
        if current_customer:
            has_reviewed = Testimonial.query.filter_by(
                customer_phone=current_customer.phone).first() is not None
    return render_template('index.html', services=services, settings=settings,
                           testimonials=testimonials, current_customer=current_customer,
                           has_reviewed=has_reviewed, shop=shop,
                           featured_products=featured_products)


@app.route('/testimonial/add', methods=['POST'])
def add_testimonial():
    uid = session.get('customer_uid')
    if not uid:
        return redirect(url_for('register'))
    customer = Customer.query.filter_by(uid=uid).first()
    if not customer:
        return redirect(url_for('register'))
    # منع أكثر من تقييم واحد
    if Testimonial.query.filter_by(customer_phone=customer.phone).first():
        return redirect(url_for('index') + '#testimonials')
    text = request.form.get('text', '').strip()
    stars = max(1, min(5, int(request.form.get('stars', 5))))
    if text:
        db.session.add(Testimonial(name=customer.name, text=text, stars=stars,
                                   customer_phone=customer.phone))
        db.session.commit()
    return redirect(url_for('index') + '#testimonials')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        action = request.form.get('action', 'register')

        if action == 'login':
            phone = request.form.get('phone', '').strip()
            password = request.form.get('password', '').strip()
            customer = Customer.query.filter_by(phone=phone).first()
            settings = get_settings()
            if customer and customer.check_password(password):
                session['customer_uid'] = customer.uid
                return redirect(url_for('customer_account', uid=customer.uid))
            wa_num = settings.whatsapp_number.replace('+', '').replace(' ', '').replace('-', '')
            if wa_num.startswith('0'):
                wa_num = '966' + wa_num[1:]
            wa_link = f"https://wa.me/{wa_num}?text={urllib.parse.quote('مرحباً، أريد استرداد كلمة مرور حسابي في Prime Wash VIP. رقم جوالي: ' + phone)}"
            return render_template('register.html', error_login='رقم الجوال أو كلمة المرور غير صحيحة', wa_link=wa_link, active_tab='login')

        # Register new
        name = request.form.get('name', '').strip()
        phone = request.form.get('phone', '').strip()
        password = request.form.get('password', '').strip()
        car_model = request.form.get('car_model', '').strip()
        car_plate = request.form.get('car_plate', '').strip()

        if not name or not phone or not password:
            return render_template('register.html', error='الاسم ورقم الجوال وكلمة المرور مطلوبة', active_tab='register')

        existing = Customer.query.filter_by(phone=phone).first()
        if existing:
            settings = get_settings()
            wa_num = settings.whatsapp_number.replace('+', '').replace(' ', '').replace('-', '')
            if wa_num.startswith('0'):
                wa_num = '966' + wa_num[1:]
            wa_link = f"https://wa.me/{wa_num}?text={urllib.parse.quote('مرحباً، أريد استرداد كلمة مرور حسابي في Prime Wash VIP. رقم جوالي: ' + phone)}"
            return render_template('register.html', error='رقم الجوال مسجّل مسبقاً. استخدم تسجيل الدخول', wa_link=wa_link, active_tab='register')

        customer = Customer(name=name, phone=phone, car_model=car_model, car_plate=car_plate)
        customer.set_password(password)
        customer.short_code = generate_short_code()
        db.session.add(customer)
        db.session.flush()
        customer.qr_path = generate_qr(customer.uid)
        db.session.commit()
        session['customer_uid'] = customer.uid
        return redirect(url_for('customer_account', uid=customer.uid))

    return render_template('register.html', active_tab='register')


@app.route('/customer/logout')
def customer_logout():
    session.pop('customer_uid', None)
    return redirect(url_for('index'))


# ===== حساب العميل =====
@app.route('/account/<uid>')
def customer_account(uid):
    customer = Customer.query.filter_by(uid=uid).first_or_404()
    logs = WashLog.query.filter_by(customer_id=customer.id)\
                        .order_by(WashLog.timestamp.desc()).limit(15).all()
    return render_template('customer_account.html', customer=customer, logs=logs)


# ===== SCAN QR =====
@app.route('/scan', methods=['GET', 'POST'])
@app.route('/scan/<uid>', methods=['GET', 'POST'])
def scan_qr(uid=None):
    customer = None
    error = None
    services = Service.query.filter_by(active=True).order_by(Service.sort_order).all()

    if request.method == 'POST':
        uid = request.form.get('uid', '').strip()

    if uid:
        customer = Customer.query.filter_by(uid=uid).first()
        if not customer:
            customer = Customer.query.filter_by(short_code=uid.strip()).first()
        if not customer:
            error = 'الرمز أو QR غير صالح'
        elif not customer.active:
            error = 'هذا الحساب غير نشط'

    return render_template('scan.html', customer=customer, error=error, uid=uid, services=services)


@app.route('/scan/confirm/<uid>', methods=['POST'])
def confirm_wash(uid):
    customer = Customer.query.filter_by(uid=uid).first_or_404()

    # منع أكثر من غسلة خلال 12 ساعة
    last_wash = WashLog.query.filter_by(customer_id=customer.id)\
                             .order_by(WashLog.timestamp.desc()).first()
    if last_wash:
        elapsed = datetime.utcnow() - last_wash.timestamp
        if elapsed < timedelta(hours=12):
            remaining = timedelta(hours=12) - elapsed
            hours = int(remaining.total_seconds() / 3600)
            mins = int((remaining.total_seconds() % 3600) / 60)
            return jsonify({
                'success': False,
                'message': f'⚠️ تم تسجيل غسلة مؤخراً. يمكن تسجيل غسلة أخرى بعد {hours} ساعة و{mins} دقيقة'
            }), 400

    service_name = request.form.get('service_type', 'Standard')
    worker_name = request.form.get('worker_name', '').strip()

    # سعر الخدمة
    service_obj = Service.query.filter_by(name_ar=service_name).first()
    base_price = service_obj.price if service_obj else 0

    # تطبيق خصم العميل
    discount = customer.discount_percent or 0
    is_free = customer.wash_count > 0 and customer.wash_count % 4 == 0
    final_price = 0 if is_free else round(base_price * (1 - discount / 100), 2)

    if is_free:
        customer.free_washes_earned += 1
    customer.wash_count += 1
    customer.total_washes += 1

    invoice_num = generate_invoice_number()

    db.session.add(WashLog(
        customer_id=customer.id,
        was_free=is_free,
        service_type=service_name,
        price=base_price,
        discount_applied=discount,
        final_price=final_price,
        worker_name=worker_name,
        invoice_number=invoice_num
    ))
    db.session.commit()

    return jsonify({
        'success': True,
        'name': customer.name,
        'wash_count': customer.wash_count,
        'total_washes': customer.total_washes,
        'was_free': is_free,
        'next_free_in': customer.next_free_in,
        'progress': customer.progress,
        'invoice_number': invoice_num,
        'final_price': final_price,
        'message': '🎉 هذه الغسلة مجانية!' if is_free else f'تم تسجيل الغسلة ✅ باقي {customer.next_free_in} للمجانية'
    })


# ===== ADMIN AUTH =====
@app.route('/ادمن', methods=['GET', 'POST'])
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    error = None
    if request.method == 'POST':
        admin = Admin.query.filter_by(username=request.form.get('username')).first()
        if admin and admin.check_password(request.form.get('password', '')):
            session['admin_id'] = admin.id
            return redirect(url_for('admin_dashboard'))
        error = 'بيانات الدخول غير صحيحة'
    return render_template('admin_login.html', error=error)


@app.route('/admin/logout')
def admin_logout():
    session.clear()
    return redirect(url_for('admin_login'))


# ===== ADMIN DASHBOARD =====
@app.route('/admin')
@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    total_customers = Customer.query.count()
    total_washes = db.session.query(db.func.sum(Customer.total_washes)).scalar() or 0
    free_washes = WashLog.query.filter_by(was_free=True).count()
    new_today = Customer.query.filter(
        db.func.date(Customer.created_at) == datetime.utcnow().date()).count()
    recent = Customer.query.order_by(Customer.created_at.desc()).limit(10).all()
    monthly = db.session.query(
        db.func.strftime('%m', WashLog.timestamp).label('month'),
        db.func.count(WashLog.id).label('count')
    ).group_by('month').all()
    return render_template('admin_dashboard.html',
        total_customers=total_customers, total_washes=total_washes,
        free_washes=free_washes, new_today=new_today, recent=recent,
        monthly=json.dumps([{'month': m.month, 'count': m.count} for m in monthly]))


# ===== ADMIN CUSTOMERS =====
@app.route('/admin/customers')
@admin_required
def admin_customers():
    q = request.args.get('q', '')
    ft = request.args.get('filter', 'all')
    query = Customer.query
    if q:
        query = query.filter(
            (Customer.name.contains(q)) | (Customer.phone.contains(q)) | (Customer.car_plate.contains(q)))
    if ft == 'active':
        query = query.filter_by(active=True)
    elif ft == 'near_free':
        query = query.filter(Customer.wash_count % 4 == 3)
    elif ft == 'free_ready':
        ids = [c.id for c in Customer.query.filter(Customer.wash_count > 0).all() if c.wash_count % 4 == 0]
        query = query.filter(Customer.id.in_(ids))
    customers = query.order_by(Customer.created_at.desc()).all()
    wash_error = session.pop('wash_error', None)
    return render_template('admin_customers.html', customers=customers, q=q, filter_type=ft, wash_error=wash_error)


@app.route('/admin/customer/<int:cid>/delete', methods=['POST'])
@admin_required
def delete_customer(cid):
    WashLog.query.filter_by(customer_id=cid).delete()
    db.session.delete(Customer.query.get_or_404(cid))
    db.session.commit()
    return redirect(url_for('admin_customers'))


@app.route('/admin/customer/<int:cid>/toggle', methods=['POST'])
@admin_required
def toggle_customer(cid):
    c = Customer.query.get_or_404(cid)
    c.active = not c.active
    db.session.commit()
    return redirect(url_for('admin_customers'))


@app.route('/admin/customer/<int:cid>/wash', methods=['POST'])
@admin_required
def manual_wash(cid):
    c = Customer.query.get_or_404(cid)

    last_wash = WashLog.query.filter_by(customer_id=c.id)\
                             .order_by(WashLog.timestamp.desc()).first()
    if last_wash:
        elapsed = datetime.utcnow() - last_wash.timestamp
        if elapsed < timedelta(hours=12):
            remaining = timedelta(hours=12) - elapsed
            hours = int(remaining.total_seconds() / 3600)
            mins = int((remaining.total_seconds() % 3600) / 60)
            session['wash_error'] = f'⚠️ {c.name}: تم تسجيل غسلة مؤخراً. يمكن الإضافة بعد {hours} ساعة و{mins} دقيقة'
            return redirect(url_for('admin_customers'))

    is_free = c.wash_count > 0 and c.wash_count % 4 == 0
    if is_free:
        c.free_washes_earned += 1
    c.wash_count += 1
    c.total_washes += 1
    db.session.add(WashLog(customer_id=c.id, was_free=is_free, service_type='Manual'))
    db.session.commit()
    return redirect(url_for('admin_customers'))


@app.route('/admin/customer/<int:cid>/detail')
@admin_required
def admin_customer_detail(cid):
    customer = Customer.query.get_or_404(cid)
    logs = WashLog.query.filter_by(customer_id=cid).order_by(WashLog.timestamp.desc()).all()
    return render_template('admin_customer_detail.html', customer=customer, logs=logs)


@app.route('/admin/customer/<int:cid>/update', methods=['POST'])
@admin_required
def update_customer(cid):
    c = Customer.query.get_or_404(cid)
    c.customer_type = request.form.get('customer_type', 'regular')
    c.discount_percent = int(request.form.get('discount_percent', 0) or 0)
    c.name = request.form.get('name', c.name).strip() or c.name
    c.car_model = request.form.get('car_model', c.car_model).strip()
    c.car_plate = request.form.get('car_plate', c.car_plate).strip()
    db.session.commit()
    return redirect(url_for('admin_customer_detail', cid=cid))


@app.route('/admin/wash/<int:log_id>/delete', methods=['POST'])
@admin_required
def delete_wash(log_id):
    log = WashLog.query.get_or_404(log_id)
    cid = log.customer_id
    customer = log.customer
    db.session.delete(log)
    db.session.flush()
    customer.recalculate_from_logs()
    db.session.commit()
    return redirect(url_for('admin_customer_detail', cid=cid))


@app.route('/admin/invoice/<int:log_id>')
@admin_required
def print_invoice(log_id):
    log = WashLog.query.get_or_404(log_id)
    settings = get_settings()
    return render_template('invoice.html', log=log, customer=log.customer, settings=settings)


@app.route('/admin/customer/<int:cid>/reset-password', methods=['POST'])
@admin_required
def reset_customer_password(cid):
    c = Customer.query.get_or_404(cid)
    new_pw = request.form.get('new_password', '').strip()
    if new_pw:
        c.set_password(new_pw)
        db.session.commit()
    # redirect back to detail page if referer is detail, else customer list
    ref = request.referrer or ''
    if f'/admin/customer/{cid}/detail' in ref:
        return redirect(url_for('admin_customer_detail', cid=cid))
    return redirect(url_for('admin_customers'))


# ===== ADMIN SERVICES =====
@app.route('/admin/services')
@admin_required
def admin_services():
    services = Service.query.order_by(Service.sort_order).all()
    return render_template('admin_services.html', services=services)


@app.route('/admin/services/add', methods=['POST'])
@admin_required
def add_service():
    svc = Service(
        name_ar=request.form.get('name_ar', '').strip(),
        name_en=request.form.get('name_en', '').strip(),
        desc_ar=request.form.get('desc_ar', '').strip(),
        desc_en=request.form.get('desc_en', '').strip(),
        price=float(request.form.get('price', 0) or 0),
        price_small=float(request.form.get('price_small', 0) or 0) or None,
        price_medium=float(request.form.get('price_medium', 0) or 0) or None,
        price_large=float(request.form.get('price_large', 0) or 0) or None,
        icon=request.form.get('icon', '✦').strip(),
        sort_order=int(request.form.get('sort_order', 0) or 0)
    )
    db.session.add(svc)
    db.session.flush()
    img = request.files.get('image')
    if img and img.filename:
        ext = os.path.splitext(secure_filename(img.filename))[1].lower()
        if ext in ['.png', '.jpg', '.jpeg', '.webp', '.gif']:
            folder = os.path.join('static', 'services')
            os.makedirs(folder, exist_ok=True)
            filename = f'service_{svc.id}{ext}'
            img.save(os.path.join(folder, filename))
            svc.image_path = f'static/services/{filename}'
    db.session.commit()
    return redirect(url_for('admin_services'))


@app.route('/admin/services/<int:sid>/edit', methods=['POST'])
@admin_required
def edit_service(sid):
    s = Service.query.get_or_404(sid)
    s.name_ar    = request.form.get('name_ar', s.name_ar).strip()
    s.name_en    = request.form.get('name_en', s.name_en).strip()
    s.desc_ar    = request.form.get('desc_ar', s.desc_ar or '').strip()
    s.desc_en    = request.form.get('desc_en', s.desc_en or '').strip()
    s.price      = float(request.form.get('price', s.price) or s.price)
    s.price_small  = float(request.form.get('price_small', 0) or 0) or None
    s.price_medium = float(request.form.get('price_medium', 0) or 0) or None
    s.price_large  = float(request.form.get('price_large', 0) or 0) or None
    s.icon       = request.form.get('icon', s.icon).strip()
    s.sort_order = int(request.form.get('sort_order', s.sort_order) or s.sort_order)
    img = request.files.get('image')
    if img and img.filename:
        ext = os.path.splitext(secure_filename(img.filename))[1].lower()
        if ext in ['.png', '.jpg', '.jpeg', '.webp', '.gif']:
            folder = os.path.join('static', 'services')
            os.makedirs(folder, exist_ok=True)
            filename = f'service_{sid}{ext}'
            img.save(os.path.join(folder, filename))
            s.image_path = f'static/services/{filename}'
    db.session.commit()
    return redirect(url_for('admin_services'))


@app.route('/admin/services/<int:sid>/toggle', methods=['POST'])
@admin_required
def toggle_service(sid):
    s = Service.query.get_or_404(sid)
    s.active = not s.active
    db.session.commit()
    return redirect(url_for('admin_services'))


@app.route('/admin/services/<int:sid>/delete', methods=['POST'])
@admin_required
def delete_service(sid):
    db.session.delete(Service.query.get_or_404(sid))
    db.session.commit()
    return redirect(url_for('admin_services'))


# ===== ADMIN TESTIMONIALS =====
@app.route('/admin/testimonials')
@admin_required
def admin_testimonials():
    pending = Testimonial.query.filter_by(approved=False).order_by(Testimonial.created_at.desc()).all()
    approved = Testimonial.query.filter_by(approved=True).order_by(Testimonial.created_at.desc()).all()
    return render_template('admin_testimonials.html', pending=pending, approved=approved)


@app.route('/admin/testimonials/<int:tid>/approve', methods=['POST'])
@admin_required
def approve_testimonial(tid):
    t = Testimonial.query.get_or_404(tid)
    t.approved = True
    db.session.commit()
    return redirect(url_for('admin_testimonials'))


@app.route('/admin/testimonials/<int:tid>/delete', methods=['POST'])
@admin_required
def delete_testimonial(tid):
    db.session.delete(Testimonial.query.get_or_404(tid))
    db.session.commit()
    return redirect(url_for('admin_testimonials'))


# ===== ADMIN SETTINGS =====
@app.route('/admin/settings')
@admin_required
def admin_settings():
    settings = get_settings()
    admin = Admin.query.get(session['admin_id'])
    return render_template('admin_settings.html', settings=settings, admin=admin)


@app.route('/admin/settings/update', methods=['POST'])
@admin_required
def update_settings():
    s = get_settings()
    s.hero_eyebrow = request.form.get('hero_eyebrow', s.hero_eyebrow).strip()
    s.hero_title = request.form.get('hero_title', s.hero_title).strip()
    s.hero_title_em = request.form.get('hero_title_em', s.hero_title_em).strip()
    s.hero_sub = request.form.get('hero_sub', s.hero_sub).strip()
    s.phone_number = request.form.get('phone_number', s.phone_number).strip()
    s.whatsapp_number = request.form.get('whatsapp_number', s.whatsapp_number).strip()
    s.maps_url = request.form.get('maps_url', s.maps_url).strip()
    s.address = request.form.get('address', s.address).strip()
    s.working_hours = request.form.get('working_hours', s.working_hours).strip()

    # رفع الشعار
    logo_file = request.files.get('logo')
    if logo_file and logo_file.filename:
        ext = os.path.splitext(secure_filename(logo_file.filename))[1].lower()
        if ext in ['.png', '.jpg', '.jpeg', '.svg', '.webp']:
            filename = 'logo' + ext
            save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            logo_file.save(save_path)
            s.logo_path = f'static/images/{filename}'

    db.session.commit()
    return redirect(url_for('admin_settings'))


@app.route('/admin/settings/credentials', methods=['POST'])
@admin_required
def update_credentials():
    admin = Admin.query.get(session['admin_id'])
    current_pw = request.form.get('current_password', '')
    if not admin.check_password(current_pw):
        settings = get_settings()
        return render_template('admin_settings.html', settings=settings, admin=admin,
                               cred_error='كلمة المرور الحالية غير صحيحة')

    new_username = request.form.get('new_username', '').strip()
    new_pw = request.form.get('new_password', '').strip()
    confirm_pw = request.form.get('confirm_password', '').strip()

    if new_username and new_username != admin.username:
        existing = Admin.query.filter_by(username=new_username).first()
        if existing:
            settings = get_settings()
            return render_template('admin_settings.html', settings=settings, admin=admin,
                                   cred_error='اسم المستخدم مستخدم مسبقاً')
        admin.username = new_username

    if new_pw:
        if new_pw != confirm_pw:
            settings = get_settings()
            return render_template('admin_settings.html', settings=settings, admin=admin,
                                   cred_error='كلمة المرور الجديدة وتأكيدها غير متطابقتين')
        admin.set_password(new_pw)

    db.session.commit()
    settings = get_settings()
    return render_template('admin_settings.html', settings=settings, admin=admin,
                           cred_success='تم تحديث بيانات الدخول بنجاح ✅')


# ===== WHATSAPP =====
@app.route('/admin/whatsapp/<int:cid>')
@admin_required
def whatsapp_customer(cid):
    c = Customer.query.get_or_404(cid)
    phone = c.phone.replace('+','').replace(' ','').replace('-','')
    if phone.startswith('0'):
        phone = '966' + phone[1:]
    msg = f"مرحباً {c.name}! 👋\nشكراً لزيارتك Prime Wash VIP 🚗✨\nلديك {c.progress}/4 غسلات. باقي {c.next_free_in} غسلة للمجانية!\nنراك قريباً 💫"
    return redirect(f"https://wa.me/{phone}?text={urllib.parse.quote(msg)}")


@app.route('/admin/whatsapp/bulk', methods=['POST'])
@admin_required
def whatsapp_bulk():
    ft = request.form.get('filter', 'all')
    customers = Customer.query.filter_by(active=True).all()
    if ft == 'near_free':
        customers = [c for c in customers if c.wash_count % 4 == 3]
    numbers = []
    for c in customers:
        phone = c.phone.replace('+','').replace(' ','').replace('-','')
        if phone.startswith('0'):
            phone = '966' + phone[1:]
        numbers.append({'name': c.name, 'phone': phone, 'washes': c.wash_count})
    return jsonify({'customers': numbers, 'count': len(numbers)})


# ===== WORKERS =====
def get_workers_db():
    db_path = os.path.join(app.instance_path, 'carwash.db')
    conn = sqlite3.connect(db_path, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    # WAL mode يسمح للقراءة والكتابة في نفس الوقت دون تعارض مع SQLAlchemy
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=10000")
    return conn


def elapsed_workdays(month_str: str) -> int:
    today = date.today()
    year, mon = map(int, month_str.split('-'))
    first = date(year, mon, 1)
    last  = date(year, mon, calendar.monthrange(year, mon)[1])
    if today < first:
        return 0
    return (min(today, last) - first).days + 1


@app.route('/workers/')
@admin_required
def workers_page():
    return render_template('workers.html')


@app.route('/workers/api/list')
@admin_required
def workers_api_list():
    month = request.args.get('month', date.today().strftime('%Y-%m'))
    days_so_far = elapsed_workdays(month)
    try:
        conn = get_workers_db()
        # نجلب بيانات العمال والحضور والإكراميات من sqlite3
        rows = conn.execute("""
            SELECT
                w.id, w.name, w.phone, w.salary, w.hire_date, w.is_active,
                COUNT(DISTINCT CASE WHEN a.status='absent' THEN a.date END) AS days_absent,
                COUNT(DISTINCT CASE WHEN a.status='half'   THEN a.date END) AS days_half,
                COALESCE(SUM(b.amount), 0)                                   AS total_bonus
            FROM workers w
            LEFT JOIN worker_attendance a  ON a.worker_id=w.id AND strftime('%Y-%m',a.date)=?
            LEFT JOIN worker_bonuses b     ON b.worker_id=w.id AND strftime('%Y-%m',b.date)=?
            WHERE w.is_active=1
            GROUP BY w.id ORDER BY w.name
        """, (month, month)).fetchall()
        conn.close()

        # نجلب عدد السيارات من SQLAlchemy لتجنب التعارض مع قفل قاعدة البيانات
        cars_by_worker = {}
        wash_rows = db.session.execute(
            db.text("""
                SELECT worker_name, COUNT(*) as cnt
                FROM wash_log
                WHERE strftime('%Y-%m', timestamp) = :month
                GROUP BY worker_name
            """), {'month': month}
        ).fetchall()
        for row in wash_rows:
            if row[0]:
                cars_by_worker[row[0]] = row[1]

        result = []
        for r in rows:
            d = dict(r)
            d['cars_served'] = cars_by_worker.get(d['name'], 0)
            d['days_present'] = round(days_so_far - d['days_absent'] - d['days_half'] * 0.5, 1)
            d['days_elapsed'] = days_so_far
            result.append(d)
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/workers/api/add', methods=['POST'])
@admin_required
def workers_api_add():
    data = request.get_json(force=True, silent=True)
    if not data:
        return jsonify({'error': 'بيانات غير صالحة'}), 400
    name   = data.get('name', '').strip()
    phone  = data.get('phone', '').strip()
    salary = float(data.get('salary', 0) or 0)
    notes  = data.get('notes', '')
    if not name:
        return jsonify({'error': 'الاسم مطلوب'}), 400
    conn = get_workers_db()
    cur = conn.execute('INSERT INTO workers (name,phone,salary,notes) VALUES (?,?,?,?)',
                       (name, phone, salary, notes))
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return jsonify({'success': True, 'id': new_id}), 201


@app.route('/workers/api/<int:worker_id>', methods=['PUT'])
@admin_required
def workers_api_update(worker_id):
    data = request.get_json(force=True, silent=True)
    if not data:
        return jsonify({'error': 'بيانات غير صالحة'}), 400
    name   = data.get('name', '').strip()
    phone  = data.get('phone', '').strip()
    salary = float(data.get('salary', 0) or 0)
    notes  = data.get('notes', '')
    if not name:
        return jsonify({'error': 'الاسم مطلوب'}), 400
    conn = get_workers_db()
    conn.execute('UPDATE workers SET name=?,phone=?,salary=?,notes=? WHERE id=?',
                 (name, phone, salary, notes, worker_id))
    conn.commit()
    conn.close()
    return jsonify({'success': True})


@app.route('/workers/api/<int:worker_id>/delete', methods=['DELETE'])
@admin_required
def workers_api_delete(worker_id):
    """حذف العامل وكل سجلات حضوره وإكرامياته نهائياً."""
    db_conn = get_workers_db()
    cur = db_conn.cursor()
    cur.execute("DELETE FROM worker_attendance WHERE worker_id=?", (worker_id,))
    cur.execute("DELETE FROM worker_bonuses WHERE worker_id=?", (worker_id,))
    cur.execute("DELETE FROM workers WHERE id=?", (worker_id,))
    db_conn.commit()
    db_conn.close()
    return jsonify({'success': True})


@app.route('/workers/api/<int:worker_id>/deactivate', methods=['POST'])
@admin_required
def workers_api_deactivate(worker_id):
    conn = get_workers_db()
    conn.execute('UPDATE workers SET is_active=0 WHERE id=?', (worker_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True})


@app.route('/workers/api/attendance', methods=['POST'])
@admin_required
def workers_api_attendance():
    data      = request.get_json()
    worker_id = int(data.get('worker_id'))
    att_date  = data.get('date', str(date.today()))
    status    = data.get('status', 'absent')
    note      = data.get('note', '')
    if status not in ('absent', 'half'):
        return jsonify({'error': 'القيمة المسموحة: absent أو half فقط'}), 400
    conn = get_workers_db()
    conn.execute("""
        INSERT INTO worker_attendance (worker_id,date,status,note) VALUES (?,?,?,?)
        ON CONFLICT(worker_id,date) DO UPDATE SET status=excluded.status, note=excluded.note
    """, (worker_id, att_date, status, note))
    conn.commit()
    conn.close()
    return jsonify({'success': True})


@app.route('/workers/api/attendance/delete', methods=['POST'])
@admin_required
def workers_api_delete_attendance():
    data      = request.get_json()
    worker_id = int(data.get('worker_id'))
    att_date  = data.get('date')
    conn = get_workers_db()
    conn.execute('DELETE FROM worker_attendance WHERE worker_id=? AND date=?',
                 (worker_id, att_date))
    conn.commit()
    conn.close()
    return jsonify({'success': True})


@app.route('/workers/api/bonus', methods=['POST'])
@admin_required
def workers_api_bonus():
    data      = request.get_json()
    worker_id = int(data.get('worker_id'))
    amount    = float(data.get('amount', 0))
    source    = data.get('source', 'customer_tip')
    note      = data.get('note', '')
    if amount <= 0:
        return jsonify({'error': 'قيمة الإكرامية يجب أن تكون أكبر من صفر'}), 400
    conn = get_workers_db()
    conn.execute('INSERT INTO worker_bonuses (worker_id,amount,source,note) VALUES (?,?,?,?)',
                 (worker_id, amount, source, note))
    conn.commit()
    conn.close()
    return jsonify({'success': True})


@app.route('/workers/api/<int:worker_id>/detail')
@admin_required
def workers_api_detail(worker_id):
    month       = request.args.get('month', date.today().strftime('%Y-%m'))
    days_so_far = elapsed_workdays(month)
    conn        = get_workers_db()
    worker      = conn.execute('SELECT * FROM workers WHERE id=?', (worker_id,)).fetchone()
    if not worker:
        conn.close()
        return jsonify({'error': 'العامل غير موجود'}), 404
    absences = conn.execute("""
        SELECT date, status, note FROM worker_attendance
        WHERE worker_id=? AND strftime('%Y-%m',date)=? ORDER BY date DESC
    """, (worker_id, month)).fetchall()
    bonuses = conn.execute("""
        SELECT date, amount, source, note FROM worker_bonuses
        WHERE worker_id=? AND strftime('%Y-%m',date)=? ORDER BY date DESC
    """, (worker_id, month)).fetchall()
    conn.close()

    # استخدام SQLAlchemy لجلب wash_log لتجنب تعارض قفل قاعدة البيانات
    worker_name = worker['name']
    cars_rows = db.session.execute(
        db.text("""
            SELECT id, timestamp AS created_at, final_price AS total_price
            FROM wash_log
            WHERE worker_name = :wname AND strftime('%Y-%m', timestamp) = :month
            ORDER BY timestamp DESC
        """), {'wname': worker_name, 'month': month}
    ).fetchall()
    cars = [{'id': r[0], 'created_at': str(r[1]), 'total_price': r[2]} for r in cars_rows]

    days_absent  = sum(1   for a in absences if a['status'] == 'absent')
    days_half    = sum(0.5 for a in absences if a['status'] == 'half')
    days_present = round(days_so_far - days_absent - days_half, 1)
    total_bonus  = sum(b['amount'] for b in bonuses)
    return jsonify({
        'worker':       dict(worker),
        'absences':     [dict(r) for r in absences],
        'bonuses':      [dict(r) for r in bonuses],
        'cars':         cars,
        'days_present': days_present,
        'days_absent':  days_absent,
        'days_elapsed': days_so_far,
        'total_bonus':  total_bonus,
    })


# ===== FINANCE =====
@app.route('/finance/')
@admin_required
def finance_dashboard():
    s = get_settings()
    return render_template('finance/dashboard.html',
        today=date.today(),
        shop_name='Prime Wash VIP',
        shop_address=s.address,
        shop_phone=s.phone_number,
    )


@app.route('/finance/api/services')
@admin_required
def finance_api_services():
    services = Service.query.filter_by(active=True).order_by(Service.sort_order).all()
    return jsonify([{'id': s.id, 'name': s.name_ar, 'price': s.price, 'icon': s.icon} for s in services])


@app.route('/finance/api/summary')
@admin_required
def finance_api_summary():
    period = request.args.get('period', 'monthly')
    year   = int(request.args.get('year',  date.today().year))
    month  = int(request.args.get('month', date.today().month))
    day    = int(request.args.get('day',   date.today().day))
    if period == 'daily':
        start = end = date(year, month, day)
    elif period == 'yearly':
        start, end = date(year, 1, 1), date(year, 12, 31)
    else:
        _, last_day = monthrange(year, month)
        start, end  = date(year, month, 1), date(year, month, last_day)

    invoices = FinanceInvoice.query.filter(
        FinanceInvoice.date >= start, FinanceInvoice.date <= end).all()
    total_invoices  = len(invoices)
    total_discount  = sum(i.discount for i in invoices)
    extra_services  = sum(i.extra_services_amount for i in invoices)
    invoice_revenue = sum(i.final_price for i in invoices)

    daily_revs = DailyRevenue.query.filter(
        DailyRevenue.date >= start, DailyRevenue.date <= end).all()
    daily_cash    = sum(r.amount for r in daily_revs if r.payment_method == 'cash')
    daily_network = sum(r.amount for r in daily_revs if r.payment_method == 'network')
    daily_other   = sum(r.amount for r in daily_revs if r.payment_method not in ('cash', 'network'))
    daily_total   = sum(r.amount for r in daily_revs)

    total_revenue = invoice_revenue + daily_total

    expense_rows = db.session.query(
        Expense.category, db.func.sum(Expense.amount).label('total')
    ).filter(Expense.date >= start, Expense.date <= end).group_by(Expense.category).all()
    expenses_by_cat = {r.category: float(r.total) for r in expense_rows}

    cats = {
        'rent':'إيجار','cleaning_supplies':'مواد تنظيف','utilities':'كهرباء / ماء',
        'salaries':'رواتب العمال','tips':'الإكراميات','other':'مصروفات أخرى',
    }
    expenses_detail = [{'key':k,'label':v,'amount':expenses_by_cat.get(k,0.0)} for k,v in cats.items()]
    total_expenses  = sum(e['amount'] for e in expenses_detail)

    return jsonify({
        'period': period,
        'start': start.strftime('%Y-%m-%d'), 'end': end.strftime('%Y-%m-%d'),
        'revenue': {
            'total': total_revenue, 'invoices_count': total_invoices,
            'invoice_revenue': invoice_revenue,
            'total_discount': total_discount, 'extra_services': extra_services,
            'daily_total': daily_total,
            'daily_cash': daily_cash, 'daily_network': daily_network, 'daily_other': daily_other,
        },
        'expenses': {'total': total_expenses, 'detail': expenses_detail},
        'net_profit': total_revenue - total_expenses,
    })


@app.route('/finance/api/chart/monthly')
@admin_required
def finance_api_chart_monthly():
    year = int(request.args.get('year', date.today().year))
    months_data = []
    for m in range(1, 13):
        _, last_day = monthrange(year, m)
        s, e = date(year, m, 1), date(year, m, last_day)
        rev = db.session.query(db.func.sum(FinanceInvoice.final_price)).filter(
            FinanceInvoice.date >= s, FinanceInvoice.date <= e).scalar() or 0
        exp = db.session.query(db.func.sum(Expense.amount)).filter(
            Expense.date >= s, Expense.date <= e).scalar() or 0
        months_data.append({
            'month': m,
            'label': ['يناير','فبراير','مارس','أبريل','مايو','يونيو',
                      'يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر'][m-1],
            'revenue': float(rev), 'expenses': float(exp),
            'profit': float(rev) - float(exp),
        })
    return jsonify({'year': year, 'months': months_data})


@app.route('/finance/api/expenses', methods=['GET'])
@admin_required
def finance_api_expenses_list():
    page     = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))
    category = request.args.get('category')
    q = Expense.query
    if category:
        q = q.filter_by(category=category)
    total = q.count()
    items = q.order_by(Expense.date.desc()).offset((page-1)*per_page).limit(per_page).all()
    return jsonify({'total': total, 'page': page, 'items': [e.to_dict() for e in items]})


@app.route('/finance/api/expenses', methods=['POST'])
@admin_required
def finance_api_create_expense():
    data = request.get_json()
    exp  = Expense(
        category=data['category'],
        description=data.get('description',''),
        amount=float(data['amount']),
        date=datetime.strptime(data['date'], '%Y-%m-%d').date(),
        notes=data.get('notes',''),
    )
    db.session.add(exp)
    db.session.commit()
    return jsonify({'success': True, 'expense': exp.to_dict()}), 201


@app.route('/finance/api/expenses/<int:expense_id>', methods=['PUT'])
@admin_required
def finance_api_update_expense(expense_id):
    exp  = Expense.query.get_or_404(expense_id)
    data = request.get_json()
    exp.category    = data.get('category', exp.category)
    exp.description = data.get('description', exp.description)
    exp.amount      = float(data.get('amount', exp.amount))
    exp.notes       = data.get('notes', exp.notes)
    if 'date' in data:
        exp.date = datetime.strptime(data['date'], '%Y-%m-%d').date()
    db.session.commit()
    return jsonify({'success': True, 'expense': exp.to_dict()})


@app.route('/finance/api/expenses/<int:expense_id>', methods=['DELETE'])
@admin_required
def finance_api_delete_expense(expense_id):
    exp = Expense.query.get_or_404(expense_id)
    db.session.delete(exp)
    db.session.commit()
    return jsonify({'success': True})


@app.route('/finance/api/invoices', methods=['GET'])
@admin_required
def finance_api_invoices_list():
    page     = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))
    q = FinanceInvoice.query
    total = q.count()
    items = q.order_by(FinanceInvoice.date.desc()).offset((page-1)*per_page).limit(per_page).all()
    return jsonify({'total': total, 'page': page, 'items': [i.to_dict() for i in items]})


@app.route('/finance/api/invoices', methods=['POST'])
@admin_required
def finance_api_create_invoice():
    try:
        data = request.get_json(force=True, silent=True)
        if not data:
            return jsonify({'error': 'لم يتم استلام بيانات صحيحة'}), 400
        original = float(data.get('original_price', 0) or 0)
        if original <= 0:
            return jsonify({'error': 'السعر الأصلي مطلوب'}), 400
        discount = float(data.get('discount') or 0)
        extra    = float(data.get('extra_services_amount') or 0)
        raw_date = data.get('date', '')
        inv_date = datetime.strptime(raw_date, '%Y-%m-%d').date() if raw_date else date.today()
        inv = FinanceInvoice(
            invoice_number=FinanceInvoice.make_invoice_number(),
            service_id=data.get('service_id'),
            service_name=data.get('service_name', ''),
            customer_name=data.get('customer_name',''),
            customer_phone=data.get('customer_phone',''),
            car_plate=data.get('car_plate',''),
            original_price=original, discount=discount,
            extra_services_amount=extra, final_price=original-discount+extra,
            extra_services_notes=data.get('extra_services_notes',''),
            date=inv_date, notes=data.get('notes',''),
        )
        db.session.add(inv)
        db.session.commit()
        return jsonify({'success': True, 'invoice': inv.to_dict()}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/finance/api/invoices/<int:invoice_id>', methods=['PUT'])
@admin_required
def finance_api_update_invoice(invoice_id):
    try:
        inv  = FinanceInvoice.query.get_or_404(invoice_id)
        data = request.get_json(force=True, silent=True)
        inv.service_id            = data.get('service_id', inv.service_id)
        inv.service_name          = data.get('service_name', inv.service_name)
        inv.customer_name         = data.get('customer_name', inv.customer_name)
        inv.customer_phone        = data.get('customer_phone', inv.customer_phone)
        inv.car_plate             = data.get('car_plate', inv.car_plate)
        inv.original_price        = float(data.get('original_price', inv.original_price) or inv.original_price)
        inv.discount              = float(data.get('discount', inv.discount) or 0)
        inv.extra_services_amount = float(data.get('extra_services_amount', inv.extra_services_amount) or 0)
        inv.final_price           = inv.original_price - inv.discount + inv.extra_services_amount
        inv.extra_services_notes  = data.get('extra_services_notes', inv.extra_services_notes)
        inv.notes                 = data.get('notes', inv.notes)
        db.session.commit()
        return jsonify({'success': True, 'invoice': inv.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/finance/invoices/<int:invoice_id>/print')
@admin_required
def finance_invoice_print(invoice_id):
    inv = FinanceInvoice.query.get_or_404(invoice_id)
    return render_template('finance/invoice_print.html', invoice=inv)



# ===== SHOP MODELS =====

class ShopSettings(db.Model):
    """إعدادات متجر منتجات العناية — سجل واحد فقط."""
    __tablename__ = 'shop_settings'
    id               = db.Column(db.Integer, primary_key=True)
    enabled          = db.Column(db.Boolean, default=True)
    section_title_ar = db.Column(db.String(200), default='متجر منتجات العناية بالسيارة')
    section_title_en = db.Column(db.String(200), default='Car Care Products')
    section_sub_ar   = db.Column(db.String(500), default='منتجات احترافية لعناية فائقة بسيارتك')
    section_sub_en   = db.Column(db.String(500), default='Professional products for superior car care')
    whatsapp_notify  = db.Column(db.Boolean, default=True)


class ShopProduct(db.Model):
    __tablename__ = 'shop_products'
    id         = db.Column(db.Integer, primary_key=True)
    name_ar    = db.Column(db.String(150), nullable=False)
    name_en    = db.Column(db.String(150), nullable=False, default='')
    desc_ar    = db.Column(db.String(500))
    desc_en    = db.Column(db.String(500))
    price      = db.Column(db.Float, nullable=False)
    image_url  = db.Column(db.String(300))
    icon       = db.Column(db.String(10), default='🧴')
    category   = db.Column(db.String(50), default='general')
    stock      = db.Column(db.Integer, default=999)
    active     = db.Column(db.Boolean, default=True)
    sort_order = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def category_label(self):
        return {
            'general': 'عام', 'wax': 'شمع وتلميع',
            'interior': 'داخلية', 'tire': 'إطارات',
            'accessory': 'إكسسوارات', 'cleaner': 'منظفات',
        }.get(self.category, self.category)


class ShopOrder(db.Model):
    __tablename__ = 'shop_orders'
    id             = db.Column(db.Integer, primary_key=True)
    order_number   = db.Column(db.String(20), unique=True)
    customer_id    = db.Column(db.Integer, db.ForeignKey('customer.id'), nullable=True)
    customer_name  = db.Column(db.String(100))
    customer_phone = db.Column(db.String(20))
    total_amount   = db.Column(db.Float, nullable=False)
    status         = db.Column(db.String(30), default='pending')
    notes           = db.Column(db.Text)
    admin_notes     = db.Column(db.Text)
    payment_method  = db.Column(db.String(20), default='cash_on_pickup')
    discount_code   = db.Column(db.String(50))
    discount_amount = db.Column(db.Float, default=0.0)
    created_at     = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at     = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    customer       = db.relationship('Customer', backref='shop_orders')
    items          = db.relationship('ShopOrderItem', backref='order', cascade='all, delete-orphan')

    STATUS_LABELS = {
        'pending':   ('قيد المراجعة', '⏳', '#F59E0B'),
        'confirmed': ('تم التأكيد',   '✅', '#3B82F6'),
        'ready':     ('جاهز للاستلام','🎉', '#10B981'),
        'completed': ('مكتمل',        '🏁', '#6B7280'),
        'cancelled': ('ملغي',         '❌', '#EF4444'),
    }

    @property
    def status_label(self):
        return self.STATUS_LABELS.get(self.status, (self.status, '', '#888'))[0]

    @property
    def status_icon(self):
        return self.STATUS_LABELS.get(self.status, (self.status, '', '#888'))[1]

    @property
    def status_color(self):
        return self.STATUS_LABELS.get(self.status, (self.status, '', '#888'))[2]

    @staticmethod
    def make_order_number():
        year = datetime.utcnow().year
        count = ShopOrder.query.filter(
            db.func.strftime('%Y', ShopOrder.created_at) == str(year)
        ).count() + 1
        return f'ORD-{year}-{count:04d}'


class ShopOrderItem(db.Model):
    __tablename__ = 'shop_order_items'
    id         = db.Column(db.Integer, primary_key=True)
    order_id   = db.Column(db.Integer, db.ForeignKey('shop_orders.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('shop_products.id'), nullable=True)
    name_ar    = db.Column(db.String(150))
    price      = db.Column(db.Float)
    quantity   = db.Column(db.Integer, default=1)
    subtotal   = db.Column(db.Float)
    product    = db.relationship('ShopProduct')


class DiscountCode(db.Model):
    __tablename__ = 'discount_codes'
    id             = db.Column(db.Integer, primary_key=True)
    code           = db.Column(db.String(50), unique=True, nullable=False)
    discount_type  = db.Column(db.String(20), default='percent')  # percent / fixed
    discount_value = db.Column(db.Float, nullable=False)
    min_order      = db.Column(db.Float, default=0)
    max_uses       = db.Column(db.Integer)
    use_count      = db.Column(db.Integer, default=0)
    active         = db.Column(db.Boolean, default=True)
    expires_at     = db.Column(db.DateTime)
    created_at     = db.Column(db.DateTime, default=datetime.utcnow)

    def is_valid(self, order_total=0):
        if not self.active:
            return False, 'الكود غير مفعّل'
        if self.expires_at and datetime.utcnow() > self.expires_at:
            return False, 'انتهت صلاحية الكود'
        if self.max_uses and self.use_count >= self.max_uses:
            return False, 'تجاوز الكود الحد الأقصى للاستخدام'
        if order_total < self.min_order:
            return False, f'الحد الأدنى للطلب {self.min_order:.0f} ر.س'
        return True, 'صالح'

    def calc_discount(self, total):
        if self.discount_type == 'percent':
            return round(total * self.discount_value / 100, 2)
        return round(min(self.discount_value, total), 2)

    def to_dict(self):
        return {
            'id': self.id, 'code': self.code,
            'discount_type': self.discount_type,
            'discount_value': self.discount_value,
            'min_order': self.min_order,
            'max_uses': self.max_uses,
            'use_count': self.use_count,
            'active': self.active,
            'expires_at': self.expires_at.strftime('%Y-%m-%d') if self.expires_at else None,
        }


class ShopOrderHistory(db.Model):
    __tablename__ = 'shop_order_history'
    id         = db.Column(db.Integer, primary_key=True)
    order_id   = db.Column(db.Integer, db.ForeignKey('shop_orders.id'), nullable=False)
    status     = db.Column(db.String(30))
    note       = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    order      = db.relationship('ShopOrder', backref='history')


# ===== SHOP HELPER =====
def get_shop_settings():
    s = ShopSettings.query.first()
    if not s:
        s = ShopSettings()
        db.session.add(s)
        db.session.commit()
    return s


# ===== SHOP ROUTES — FRONTEND =====

@app.route('/shop')
def shop_page():
    shop = get_shop_settings()
    if not shop.enabled:
        return redirect(url_for('index'))
    products   = ShopProduct.query.filter_by(active=True).order_by(ShopProduct.sort_order, ShopProduct.id).all()
    categories = list(dict.fromkeys(p.category for p in products))
    settings   = get_settings()
    current_customer = None
    if session.get('customer_uid'):
        current_customer = Customer.query.filter_by(uid=session['customer_uid']).first()
    return render_template('shop/shop.html',
                           products=products, categories=categories,
                           shop=shop, settings=settings,
                           current_customer=current_customer)


@app.route('/shop/discount/validate', methods=['POST'])
def shop_validate_discount():
    data  = request.get_json(force=True, silent=True) or {}
    code  = data.get('code', '').strip().upper()
    total = float(data.get('total', 0))
    if not code:
        return jsonify({'valid': False, 'message': 'أدخل كود الخصم'})
    dc = DiscountCode.query.filter_by(code=code).first()
    if not dc:
        return jsonify({'valid': False, 'message': 'الكود غير صحيح'})
    valid, msg = dc.is_valid(total)
    if not valid:
        return jsonify({'valid': False, 'message': msg})
    discount = dc.calc_discount(total)
    label    = f'{dc.discount_value:.0f}%' if dc.discount_type == 'percent' else f'{dc.discount_value:.2f} ر.س'
    return jsonify({
        'valid': True, 'discount': discount,
        'label': label, 'message': f'✅ خصم {label} مطبق!',
        'new_total': round(total - discount, 2),
    })


@app.route('/shop/order', methods=['POST'])
def shop_create_order():
    data       = request.get_json(force=True, silent=True) or {}
    items_data = data.get('items', [])
    if not items_data:
        return jsonify({'success': False, 'message': 'السلة فارغة'}), 400

    customer_name  = data.get('customer_name', '').strip()
    customer_phone = data.get('customer_phone', '').strip()

    customer_id = None
    if session.get('customer_uid'):
        c = Customer.query.filter_by(uid=session['customer_uid']).first()
        if c:
            customer_id    = c.id
            customer_name  = c.name
            customer_phone = c.phone

    if not customer_name or not customer_phone:
        return jsonify({'success': False, 'message': 'الاسم ورقم الجوال مطلوبان'}), 400

    total       = 0
    order_items = []
    for it in items_data:
        pid     = it.get('product_id')
        qty     = max(1, int(it.get('quantity', 1)))
        product = ShopProduct.query.get(pid)
        if not product or not product.active:
            continue
        sub = round(product.price * qty, 2)
        total += sub
        order_items.append(ShopOrderItem(
            product_id=product.id,
            name_ar=product.name_ar,
            price=product.price,
            quantity=qty,
            subtotal=sub,
        ))

    if not order_items:
        return jsonify({'success': False, 'message': 'لا توجد منتجات صالحة'}), 400

    # تطبيق كود الخصم
    discount_amount = 0.0
    discount_code_str = ''
    code_str = data.get('discount_code', '').strip().upper()
    if code_str:
        dc = DiscountCode.query.filter_by(code=code_str).first()
        if dc:
            valid, _ = dc.is_valid(total)
            if valid:
                discount_amount  = dc.calc_discount(total)
                discount_code_str = dc.code
                dc.use_count    += 1

    final_total = round(max(total - discount_amount, 0), 2)

    order = ShopOrder(
        order_number=ShopOrder.make_order_number(),
        customer_id=customer_id,
        customer_name=customer_name,
        customer_phone=customer_phone,
        total_amount=final_total,
        notes=data.get('notes', ''),
        status='pending',
        discount_code=discount_code_str or None,
        discount_amount=discount_amount,
    )
    db.session.add(order)
    db.session.flush()
    for item in order_items:
        item.order_id = order.id
        db.session.add(item)
    db.session.add(ShopOrderHistory(order_id=order.id, status='pending', note='تم استلام الطلب'))
    db.session.commit()

    return jsonify({
        'success':         True,
        'order_number':    order.order_number,
        'order_id':        order.id,
        'total':           final_total,
        'discount_amount': discount_amount,
        'message':         f'تم استلام طلبك ✅ رقم الطلب: {order.order_number}',
    }), 201


@app.route('/shop/order/<order_number>')
def shop_track_order(order_number):
    order    = ShopOrder.query.filter_by(order_number=order_number).first_or_404()
    settings = get_settings()
    shop     = get_shop_settings()
    history  = ShopOrderHistory.query.filter_by(order_id=order.id)\
                   .order_by(ShopOrderHistory.created_at.asc()).all()
    return render_template('shop/track_order.html',
                           order=order, history=history, settings=settings, shop=shop)


@app.route('/shop/order/<order_number>/status')
def shop_order_status_api(order_number):
    order   = ShopOrder.query.filter_by(order_number=order_number).first_or_404()
    history = ShopOrderHistory.query.filter_by(order_id=order.id)\
                  .order_by(ShopOrderHistory.created_at.asc()).all()
    return jsonify({
        'status':       order.status,
        'status_label': order.status_label,
        'status_icon':  order.status_icon,
        'status_color': order.status_color,
        'updated_at':   order.updated_at.strftime('%Y-%m-%d %H:%M') if order.updated_at else '',
        'history': [{
            'status': h.status,
            'label':  ShopOrder.STATUS_LABELS.get(h.status, (h.status, '', ''))[0],
            'icon':   ShopOrder.STATUS_LABELS.get(h.status, (h.status, '', ''))[1],
            'note':   h.note,
            'time':   h.created_at.strftime('%H:%M — %d/%m/%Y'),
        } for h in history],
    })


# ===== SHOP ROUTES — ADMIN =====

@app.route('/admin/shop')
@admin_required
def admin_shop():
    shop = get_shop_settings()
    products         = ShopProduct.query.order_by(ShopProduct.sort_order, ShopProduct.id).all()
    orders_pending   = ShopOrder.query.filter_by(status='pending').count()
    orders_confirmed = ShopOrder.query.filter_by(status='confirmed').count()
    orders_ready     = ShopOrder.query.filter_by(status='ready').count()
    orders_total     = ShopOrder.query.count()
    return render_template('shop/admin_shop.html',
                           shop=shop, products=products,
                           orders_pending=orders_pending,
                           orders_confirmed=orders_confirmed,
                           orders_ready=orders_ready,
                           orders_total=orders_total)


@app.route('/admin/shop/orders')
@admin_required
def admin_shop_orders():
    status_filter = request.args.get('status', 'all')
    q = ShopOrder.query
    if status_filter != 'all':
        q = q.filter_by(status=status_filter)
    orders = q.order_by(ShopOrder.created_at.desc()).all()
    shop   = get_shop_settings()
    return render_template('shop/admin_orders.html',
                           orders=orders, status_filter=status_filter, shop=shop)


@app.route('/admin/shop/order/<int:order_id>')
@admin_required
def admin_shop_order_detail(order_id):
    order   = ShopOrder.query.get_or_404(order_id)
    history = ShopOrderHistory.query.filter_by(order_id=order.id)\
                  .order_by(ShopOrderHistory.created_at.asc()).all()
    phone = order.customer_phone.replace('+','').replace(' ','').replace('-','')
    if phone.startswith('0'):
        phone = '966' + phone[1:]
    msg_ready = (f'مرحباً {order.customer_name} 🎉\n'
                 f'طلبك جاهز للاستلام من كاونتر المغسلة!\n'
                 f'رقم الطلب: {order.order_number}\n'
                 f'الإجمالي: {order.total_amount:.2f} ر.س (دفع نقدي عند الاستلام)\n'
                 f'يسعدنا خدمتك 🚗✨')
    wa_ready = f'https://wa.me/{phone}?text={urllib.parse.quote(msg_ready)}'
    return render_template('shop/admin_order_detail.html',
                           order=order, history=history, wa_ready=wa_ready)


@app.route('/admin/shop/order/<int:order_id>/update', methods=['POST'])
@admin_required
def admin_shop_update_order(order_id):
    order      = ShopOrder.query.get_or_404(order_id)
    new_status = request.form.get('status', order.status)
    admin_note = request.form.get('admin_note', '').strip()
    old_status = order.status

    valid_transitions = {
        'pending':   ['confirmed', 'cancelled'],
        'confirmed': ['ready',     'cancelled'],
        'ready':     ['completed', 'cancelled'],
        'completed': [], 'cancelled': [],
    }
    if new_status not in valid_transitions.get(old_status, []):
        return redirect(url_for('admin_shop_orders'))

    order.status     = new_status
    order.updated_at = datetime.utcnow()
    if admin_note:
        ts = datetime.utcnow().strftime('%Y-%m-%d %H:%M')
        order.admin_notes = (order.admin_notes or '') + f'\n[{ts}] {admin_note}'

    auto_notes = {
        'confirmed': 'تم تأكيد الطلب من قِبل الإدارة',
        'ready':     '🎉 الطلب جاهز للاستلام من الكاونتر',
        'completed': 'تم استلام الطلب والدفع نقداً',
        'cancelled': 'تم إلغاء الطلب',
    }
    note_text = admin_note or auto_notes.get(new_status, '')
    db.session.add(ShopOrderHistory(order_id=order.id, status=new_status, note=note_text))
    db.session.commit()

    # رابط واتساب
    shop = get_shop_settings()
    if shop.whatsapp_notify and request.form.get('send_wa') == '1' and new_status in ('confirmed', 'ready', 'cancelled'):
        phone = order.customer_phone.replace('+','').replace(' ','').replace('-','')
        if phone.startswith('0'):
            phone = '966' + phone[1:]
        msgs = {
            'ready':     f'مرحباً {order.customer_name} 🎉\nطلبك جاهز للاستلام من كاونتر المغسلة!\nرقم الطلب: {order.order_number}\nالإجمالي: {order.total_amount:.2f} ر.س (دفع نقدي عند الاستلام)\nيسعدنا خدمتك 🚗✨',
            'confirmed': f'مرحباً {order.customer_name} ✅\nتم تأكيد طلبك رقم {order.order_number}\nسنعلمك فور جاهزيته للاستلام!',
            'cancelled': f'مرحباً {order.customer_name}\nنأسف، تم إلغاء طلبك رقم {order.order_number}.\nللاستفسار تواصل معنا مباشرة.',
        }
        wa_link = f'https://wa.me/{phone}?text={urllib.parse.quote(msgs[new_status])}'
        return redirect(wa_link)

    status_filter = request.args.get('status', 'all')
    return redirect(url_for('admin_shop_orders', status=status_filter))


# ===== ADMIN — DISCOUNT CODES =====
@app.route('/admin/shop/discount-codes')
@admin_required
def admin_discount_codes():
    codes = DiscountCode.query.order_by(DiscountCode.created_at.desc()).all()
    return render_template('shop/admin_discount_codes.html', codes=codes)


@app.route('/admin/shop/discount-codes/add', methods=['POST'])
@admin_required
def admin_add_discount_code():
    code  = request.form.get('code', '').strip().upper()
    if not code:
        return redirect(url_for('admin_discount_codes'))
    expires_raw = request.form.get('expires_at', '').strip()
    expires_at  = datetime.strptime(expires_raw, '%Y-%m-%d') if expires_raw else None
    max_uses_raw = request.form.get('max_uses', '').strip()
    max_uses    = int(max_uses_raw) if max_uses_raw else None
    existing = DiscountCode.query.filter_by(code=code).first()
    if existing:
        return redirect(url_for('admin_discount_codes'))
    db.session.add(DiscountCode(
        code=code,
        discount_type=request.form.get('discount_type', 'percent'),
        discount_value=float(request.form.get('discount_value', 0) or 0),
        min_order=float(request.form.get('min_order', 0) or 0),
        max_uses=max_uses,
        active=request.form.get('active') == '1',
        expires_at=expires_at,
    ))
    db.session.commit()
    return redirect(url_for('admin_discount_codes'))


@app.route('/admin/shop/discount-codes/<int:dc_id>/toggle', methods=['POST'])
@admin_required
def admin_toggle_discount_code(dc_id):
    dc = DiscountCode.query.get_or_404(dc_id)
    dc.active = not dc.active
    db.session.commit()
    return redirect(url_for('admin_discount_codes'))


@app.route('/admin/shop/discount-codes/<int:dc_id>/delete', methods=['POST'])
@admin_required
def admin_delete_discount_code(dc_id):
    db.session.delete(DiscountCode.query.get_or_404(dc_id))
    db.session.commit()
    return redirect(url_for('admin_discount_codes'))


@app.route('/admin/shop/products/add', methods=['POST'])
@admin_required
def admin_shop_add_product():
    p = ShopProduct(
        name_ar    = request.form.get('name_ar', '').strip(),
        name_en    = request.form.get('name_en', '').strip(),
        desc_ar    = request.form.get('desc_ar', '').strip(),
        desc_en    = request.form.get('desc_en', '').strip(),
        price      = float(request.form.get('price', 0) or 0),
        icon       = request.form.get('icon', '🧴').strip(),
        category   = request.form.get('category', 'general'),
        sort_order = int(request.form.get('sort_order', 0) or 0),
        image_url  = request.form.get('image_url', '').strip(),
    )
    db.session.add(p)
    db.session.flush()
    img = request.files.get('image')
    if img and img.filename:
        ext = os.path.splitext(secure_filename(img.filename))[1].lower()
        if ext in ['.png', '.jpg', '.jpeg', '.webp', '.gif']:
            folder = os.path.join('static', 'products')
            os.makedirs(folder, exist_ok=True)
            filename = f'product_{p.id}{ext}'
            img.save(os.path.join(folder, filename))
            p.image_url = f'/static/products/{filename}'
    db.session.commit()
    return redirect(url_for('admin_shop'))


@app.route('/admin/shop/products/<int:pid>/edit', methods=['POST'])
@admin_required
def admin_shop_edit_product(pid):
    p = ShopProduct.query.get_or_404(pid)
    p.name_ar    = request.form.get('name_ar', p.name_ar).strip()
    p.name_en    = request.form.get('name_en', p.name_en or '').strip()
    p.desc_ar    = request.form.get('desc_ar', p.desc_ar or '').strip()
    p.desc_en    = request.form.get('desc_en', p.desc_en or '').strip()
    p.price      = float(request.form.get('price', p.price) or p.price)
    p.icon       = request.form.get('icon', p.icon).strip()
    p.category   = request.form.get('category', p.category)
    p.sort_order = int(request.form.get('sort_order', p.sort_order) or p.sort_order)
    img = request.files.get('image')
    if img and img.filename:
        ext = os.path.splitext(secure_filename(img.filename))[1].lower()
        if ext in ['.png', '.jpg', '.jpeg', '.webp', '.gif']:
            folder = os.path.join('static', 'products')
            os.makedirs(folder, exist_ok=True)
            filename = f'product_{pid}{ext}'
            img.save(os.path.join(folder, filename))
            p.image_url = f'/static/products/{filename}'
    elif request.form.get('image_url', '').strip():
        p.image_url = request.form.get('image_url', '').strip()
    db.session.commit()
    return redirect(url_for('admin_shop'))


@app.route('/admin/shop/products/<int:pid>/toggle', methods=['POST'])
@admin_required
def admin_shop_toggle_product(pid):
    p = ShopProduct.query.get_or_404(pid)
    p.active = not p.active
    db.session.commit()
    return redirect(url_for('admin_shop'))


@app.route('/admin/shop/products/<int:pid>/delete', methods=['POST'])
@admin_required
def admin_shop_delete_product(pid):
    db.session.delete(ShopProduct.query.get_or_404(pid))
    db.session.commit()
    return redirect(url_for('admin_shop'))


# ===== FINANCE — DAILY REVENUES =====
@app.route('/finance/api/daily-revenues', methods=['GET'])
@admin_required
def finance_api_daily_revenues():
    page     = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 30))
    q = DailyRevenue.query.order_by(DailyRevenue.date.desc())
    total = q.count()
    items = q.offset((page-1)*per_page).limit(per_page).all()
    return jsonify({'total': total, 'items': [r.to_dict() for r in items]})


@app.route('/finance/api/daily-revenues', methods=['POST'])
@admin_required
def finance_api_create_daily_revenue():
    data = request.get_json()
    rev = DailyRevenue(
        amount=float(data['amount']),
        payment_method=data.get('payment_method', 'cash'),
        description=data.get('description', ''),
        date=datetime.strptime(data['date'], '%Y-%m-%d').date() if data.get('date') else date.today(),
        notes=data.get('notes', ''),
    )
    db.session.add(rev)
    db.session.commit()
    return jsonify({'success': True, 'revenue': rev.to_dict()}), 201


@app.route('/finance/api/daily-revenues/<int:rev_id>', methods=['DELETE'])
@admin_required
def finance_api_delete_daily_revenue(rev_id):
    rev = DailyRevenue.query.get_or_404(rev_id)
    db.session.delete(rev)
    db.session.commit()
    return jsonify({'success': True})


# ===== FINANCE — CREDITORS =====
@app.route('/finance/api/creditors', methods=['GET'])
@admin_required
def finance_api_creditors():
    items = Creditor.query.order_by(Creditor.date.desc()).all()
    return jsonify({'items': [c.to_dict() for c in items]})


@app.route('/finance/api/creditors', methods=['POST'])
@admin_required
def finance_api_create_creditor():
    data = request.get_json()
    cred = Creditor(
        name=data['name'],
        description=data.get('description', ''),
        amount=float(data['amount']),
        date=datetime.strptime(data['date'], '%Y-%m-%d').date() if data.get('date') else date.today(),
        notes=data.get('notes', ''),
    )
    db.session.add(cred)
    db.session.commit()
    return jsonify({'success': True, 'creditor': cred.to_dict()}), 201


@app.route('/finance/api/creditors/<int:cred_id>', methods=['PUT'])
@admin_required
def finance_api_update_creditor(cred_id):
    cred = Creditor.query.get_or_404(cred_id)
    data = request.get_json()
    cred.status = data.get('status', cred.status)
    cred.notes  = data.get('notes', cred.notes)
    db.session.commit()
    return jsonify({'success': True, 'creditor': cred.to_dict()})


@app.route('/finance/api/creditors/<int:cred_id>', methods=['DELETE'])
@admin_required
def finance_api_delete_creditor(cred_id):
    cred = Creditor.query.get_or_404(cred_id)
    db.session.delete(cred)
    db.session.commit()
    return jsonify({'success': True})


# ===== ADMIN SETTINGS — THEME =====
@app.route('/admin/settings/theme', methods=['POST'])
@admin_required
def update_theme():
    s = get_settings()
    s.theme = request.form.get('theme', 'dark')
    db.session.commit()
    return redirect(url_for('admin_settings'))


# ===== ADMIN RESET — حذف البيانات التجريبية =====
@app.route('/admin/reset', methods=['POST'])
@admin_required
def admin_reset():
    confirm = request.form.get('confirm', '').strip().upper()
    if confirm != 'RESET':
        return redirect(url_for('admin_settings') + '?reset_error=1')

    # حذف بالترتيب الصحيح (FK constraints)
    ShopOrderHistory.query.delete()
    ShopOrderItem.query.delete()
    ShopOrder.query.delete()
    WashLog.query.delete()
    FinanceInvoice.query.delete()
    DailyRevenue.query.delete()
    Creditor.query.delete()
    Expense.query.delete()
    Testimonial.query.delete()

    # حذف ملفات QR قبل حذف العملاء
    qr_folder = app.config.get('QR_FOLDER', os.path.join('static', 'qrcodes'))
    for customer in Customer.query.all():
        if customer.qr_path:
            try:
                full = os.path.join(os.path.dirname(__file__), customer.qr_path) \
                       if not os.path.isabs(customer.qr_path) else customer.qr_path
                if os.path.exists(full):
                    os.remove(full)
            except Exception:
                pass

    Customer.query.delete()
    db.session.commit()

    session.clear()
    return redirect(url_for('admin_login') + '?reset_done=1')


@app.route('/admin/shop/settings', methods=['POST'])
@admin_required
def admin_shop_settings():
    shop = get_shop_settings()
    shop.enabled          = request.form.get('enabled') == '1'
    shop.section_title_ar = request.form.get('section_title_ar', shop.section_title_ar).strip()
    shop.section_title_en = request.form.get('section_title_en', shop.section_title_en).strip()
    shop.section_sub_ar   = request.form.get('section_sub_ar',   shop.section_sub_ar).strip()
    shop.section_sub_en   = request.form.get('section_sub_en',   shop.section_sub_en).strip()
    shop.whatsapp_notify  = request.form.get('whatsapp_notify') == '1'
    db.session.commit()
    return redirect(url_for('admin_shop'))

# ===== INIT =====
DEFAULT_SERVICES = [
    ('الغسيل الخارجي الفاخر','Luxury Exterior Wash','تنظيف شامل بأحدث المعدات وأجود المنتجات العالمية','Comprehensive cleaning with premium products',49,'✦',1),
    ('التنظيف الداخلي','Interior Detailing','شفط وتعطير وتلميع كامل للمقصورة الداخلية','Full vacuuming, perfuming and polishing',79,'◈',2),
    ('الباقة الشاملة','Complete Package','خارجي + داخلي + تلميع + حماية الطلاء','Exterior + Interior + Polish + Paint Protection',149,'❋',3),
    ('تلميع السيراميك','Ceramic Coating','طبقة حماية نانو سيراميك تدوم لسنوات','Nano ceramic protection layer',599,'◇',4),
]

def migrate_db():
    """إضافة أعمدة جديدة للجداول الموجودة إذا لم تكن موجودة."""
    with app.app_context():
        import sqlite3
        db_path = os.path.join(app.instance_path, 'carwash.db')
        os.makedirs(app.instance_path, exist_ok=True)
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()

        # ── أعمدة Service (صور + أسعار 3 فئات) ─────────────────────────────
        cur.execute("PRAGMA table_info(service)")
        svc_cols = [r[1] for r in cur.fetchall()]
        svc_new_cols = {
            'image_path':   'TEXT',
            'price_small':  'REAL',
            'price_medium': 'REAL',
            'price_large':  'REAL',
        }
        for col, col_type in svc_new_cols.items():
            if col not in svc_cols:
                cur.execute(f"ALTER TABLE service ADD COLUMN {col} {col_type}")
                print(f"✅ Added service.{col}")

        # ── عمود theme في site_settings ──────────────────────────────────
        cur.execute("PRAGMA table_info(site_settings)")
        ss_cols = [r[1] for r in cur.fetchall()]
        if ss_cols and 'theme' not in ss_cols:
            cur.execute("ALTER TABLE site_settings ADD COLUMN theme TEXT DEFAULT 'dark'")
            print("✅ Added site_settings.theme")

        # أعمدة Customer
        cur.execute("PRAGMA table_info(customer)")
        cols = [r[1] for r in cur.fetchall()]
        customer_cols = {
            'password_hash': 'VARCHAR(256)',
            'plain_password': 'VARCHAR(100)',
            'short_code': 'VARCHAR(6)',
            'customer_type': "VARCHAR(20) DEFAULT 'regular'",
            'discount_percent': 'INTEGER DEFAULT 0',
        }
        for col, col_type in customer_cols.items():
            if col not in cols:
                cur.execute(f"ALTER TABLE customer ADD COLUMN {col} {col_type}")
                print(f"✅ Added customer.{col}")

        # أعمدة WashLog
        cur.execute("PRAGMA table_info(wash_log)")
        wl_cols = [r[1] for r in cur.fetchall()]
        washlog_cols = {
            'price': 'FLOAT DEFAULT 0',
            'discount_applied': 'INTEGER DEFAULT 0',
            'final_price': 'FLOAT DEFAULT 0',
            'worker_name': 'VARCHAR(100)',
            'invoice_number': 'VARCHAR(20)',
        }
        for col, col_type in washlog_cols.items():
            if col not in wl_cols:
                cur.execute(f"ALTER TABLE wash_log ADD COLUMN {col} {col_type}")
                print(f"✅ Added wash_log.{col}")

        # فحص وإضافة testimonial.customer_phone
        cur.execute("PRAGMA table_info(testimonial)")
        t_cols = [r[1] for r in cur.fetchall()]
        if t_cols and 'customer_phone' not in t_cols:
            cur.execute("ALTER TABLE testimonial ADD COLUMN customer_phone VARCHAR(20)")
            print("✅ Added testimonial.customer_phone")

        # ── عمود service_name في finance_invoices ─────────────────────────────
        try:
            cur.execute("ALTER TABLE finance_invoices ADD COLUMN service_name TEXT")
            conn.commit()
            print("✅ Added finance_invoices.service_name")
        except Exception:
            pass  # العمود موجود بالفعل

        # ── جداول العمال ─────────────────────────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS workers (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                name       TEXT NOT NULL,
                phone      TEXT,
                salary     REAL NOT NULL DEFAULT 0,
                hire_date  TEXT NOT NULL DEFAULT (DATE('now')),
                is_active  INTEGER NOT NULL DEFAULT 1,
                notes      TEXT,
                created_at TEXT NOT NULL DEFAULT (DATETIME('now'))
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS worker_attendance (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                worker_id  INTEGER NOT NULL REFERENCES workers(id),
                date       TEXT NOT NULL DEFAULT (DATE('now')),
                status     TEXT NOT NULL DEFAULT 'present',
                note       TEXT,
                created_at TEXT NOT NULL DEFAULT (DATETIME('now')),
                UNIQUE(worker_id, date)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS worker_bonuses (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                worker_id  INTEGER NOT NULL REFERENCES workers(id),
                amount     REAL NOT NULL,
                date       TEXT NOT NULL DEFAULT (DATE('now')),
                source     TEXT,
                note       TEXT,
                created_at TEXT NOT NULL DEFAULT (DATETIME('now'))
            )
        """)


        # ── جداول المتجر ─────────────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS shop_settings (
                id INTEGER PRIMARY KEY,
                enabled INTEGER NOT NULL DEFAULT 1,
                section_title_ar TEXT DEFAULT 'متجر منتجات العناية بالسيارة',
                section_title_en TEXT DEFAULT 'Car Care Products',
                section_sub_ar   TEXT DEFAULT 'منتجات احترافية لعناية فائقة بسيارتك',
                section_sub_en   TEXT DEFAULT 'Professional products for superior car care',
                whatsapp_notify  INTEGER NOT NULL DEFAULT 1
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS shop_products (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                name_ar    TEXT NOT NULL,
                name_en    TEXT,
                desc_ar    TEXT,
                desc_en    TEXT,
                price      REAL NOT NULL,
                image_url  TEXT,
                icon       TEXT DEFAULT '🧴',
                category   TEXT DEFAULT 'general',
                stock      INTEGER DEFAULT 999,
                active     INTEGER NOT NULL DEFAULT 1,
                sort_order INTEGER DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (DATETIME('now'))
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS shop_orders (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                order_number   TEXT UNIQUE,
                customer_id    INTEGER REFERENCES customer(id),
                customer_name  TEXT,
                customer_phone TEXT,
                total_amount   REAL NOT NULL,
                status         TEXT NOT NULL DEFAULT 'pending',
                notes          TEXT,
                admin_notes    TEXT,
                payment_method TEXT DEFAULT 'cash_on_pickup',
                created_at     TEXT NOT NULL DEFAULT (DATETIME('now')),
                updated_at     TEXT NOT NULL DEFAULT (DATETIME('now'))
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS shop_order_items (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id   INTEGER NOT NULL REFERENCES shop_orders(id),
                product_id INTEGER REFERENCES shop_products(id),
                name_ar    TEXT,
                price      REAL,
                quantity   INTEGER DEFAULT 1,
                subtotal   REAL
            )
        """)
        # ── كود الخصم في الطلبات ────────────────────────────────────────────
        cur.execute("PRAGMA table_info(shop_orders)")
        so_cols = [r[1] for r in cur.fetchall()]
        if so_cols and 'discount_code' not in so_cols:
            cur.execute("ALTER TABLE shop_orders ADD COLUMN discount_code TEXT")
            print("✅ Added shop_orders.discount_code")
        if so_cols and 'discount_amount' not in so_cols:
            cur.execute("ALTER TABLE shop_orders ADD COLUMN discount_amount REAL DEFAULT 0")
            print("✅ Added shop_orders.discount_amount")

        # ── جدول أكواد الخصم ────────────────────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS discount_codes (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                code           TEXT UNIQUE NOT NULL,
                discount_type  TEXT DEFAULT 'percent',
                discount_value REAL NOT NULL,
                min_order      REAL DEFAULT 0,
                max_uses       INTEGER,
                use_count      INTEGER DEFAULT 0,
                active         INTEGER DEFAULT 1,
                expires_at     TEXT,
                created_at     TEXT NOT NULL DEFAULT (DATETIME('now'))
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS shop_order_history (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id   INTEGER NOT NULL REFERENCES shop_orders(id),
                status     TEXT,
                note       TEXT,
                created_at TEXT NOT NULL DEFAULT (DATETIME('now'))
            )
        """)

        # ── جدول الإيرادات اليومية ────────────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS daily_revenues (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                amount         REAL NOT NULL,
                payment_method TEXT DEFAULT 'cash',
                description    TEXT,
                date           TEXT NOT NULL DEFAULT (DATE('now')),
                created_at     TEXT NOT NULL DEFAULT (DATETIME('now')),
                notes          TEXT
            )
        """)

        # ── جدول الدائنين ─────────────────────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS creditors (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT NOT NULL,
                description TEXT,
                amount      REAL NOT NULL,
                date        TEXT NOT NULL DEFAULT (DATE('now')),
                status      TEXT DEFAULT 'pending',
                created_at  TEXT NOT NULL DEFAULT (DATETIME('now')),
                notes       TEXT
            )
        """)

        conn.commit()
        conn.close()


def init_db():
    with app.app_context():
        db.create_all()
        migrate_db()
        if not Admin.query.first():
            a = Admin(username='admin')
            a.set_password('admin123')
            db.session.add(a)
            db.session.commit()
            print("✅ Admin: admin / admin123")
        if not Service.query.first():
            for s in DEFAULT_SERVICES:
                db.session.add(Service(name_ar=s[0],name_en=s[1],desc_ar=s[2],desc_en=s[3],price=s[4],icon=s[5],sort_order=s[6]))
            db.session.commit()
            print("✅ Default services added")
        if not SiteSettings.query.first():
            db.session.add(SiteSettings())
            db.session.commit()
            print("✅ Default site settings created")
        # توليد رموز قصيرة للعملاء الذين ليس لديهم رمز
        missing = Customer.query.filter_by(short_code=None).all()
        for c in missing:
            c.short_code = generate_short_code()
        if missing:
            db.session.commit()
            print(f"✅ Generated short codes for {len(missing)} customers")

if __name__ == '__main__':
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
    