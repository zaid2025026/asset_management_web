import os, csv, io
from datetime import datetime, date
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, Response, abort
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-key-before-production")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///" + os.path.join(BASE_DIR, "assets.db"))
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(30), default="user")
    active = db.Column(db.Boolean, default=True)
    def set_password(self, p): self.password_hash = generate_password_hash(p)
    def check_password(self, p): return check_password_hash(self.password_hash, p)

class Department(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    code = db.Column(db.String(30))
    description = db.Column(db.Text)

class Location(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    building = db.Column(db.String(120))
    floor = db.Column(db.String(50))
    department_id = db.Column(db.Integer, db.ForeignKey("department.id"))
    department = db.relationship("Department")

class Employee(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_no = db.Column(db.String(50), unique=True)
    name = db.Column(db.String(120), nullable=False)
    job_title = db.Column(db.String(120))
    department_id = db.Column(db.Integer, db.ForeignKey("department.id"))
    phone = db.Column(db.String(50))
    department = db.relationship("Department")

class Asset(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    asset_no = db.Column(db.String(60), unique=True, nullable=False)
    name = db.Column(db.String(160), nullable=False)
    category = db.Column(db.String(100), nullable=False)
    brand = db.Column(db.String(100))
    model = db.Column(db.String(100))
    serial_no = db.Column(db.String(120))
    purchase_date = db.Column(db.Date)
    purchase_cost = db.Column(db.Float, default=0)
    supplier = db.Column(db.String(160))
    status = db.Column(db.String(40), default="يعمل")
    condition = db.Column(db.String(40), default="جيد")
    department_id = db.Column(db.Integer, db.ForeignKey("department.id"))
    location_id = db.Column(db.Integer, db.ForeignKey("location.id"))
    employee_id = db.Column(db.Integer, db.ForeignKey("employee.id"))
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    department = db.relationship("Department")
    location = db.relationship("Location")
    employee = db.relationship("Employee")

class Transfer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.Integer, db.ForeignKey("asset.id"), nullable=False)
    from_department = db.Column(db.String(120))
    to_department = db.Column(db.String(120))
    from_location = db.Column(db.String(120))
    to_location = db.Column(db.String(120))
    employee_name = db.Column(db.String(120))
    transfer_date = db.Column(db.Date, default=date.today)
    notes = db.Column(db.Text)
    asset = db.relationship("Asset")

class Maintenance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.Integer, db.ForeignKey("asset.id"), nullable=False)
    issue = db.Column(db.Text, nullable=False)
    maintenance_type = db.Column(db.String(80), default="إصلاح")
    status = db.Column(db.String(40), default="مفتوحة")
    opened_on = db.Column(db.Date, default=date.today)
    closed_on = db.Column(db.Date)
    cost = db.Column(db.Float, default=0)
    technician = db.Column(db.String(120))
    asset = db.relationship("Asset")

class InventorySession(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    inventory_date = db.Column(db.Date, default=date.today)
    scope = db.Column(db.String(160))
    status = db.Column(db.String(40), default="مفتوح")
    notes = db.Column(db.Text)

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"): return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"): return redirect(url_for("login"))
        if session.get("role") != "admin":
            flash("ليس لديك صلاحية لتنفيذ هذا الإجراء", "error")
            return redirect(url_for("dashboard"))
        return fn(*args, **kwargs)
    return wrapper

@app.context_processor
def inject_globals():
    return {"current_user": session.get("full_name"), "role": session.get("role")}

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = User.query.filter_by(username=request.form.get("username","").strip(), active=True).first()
        if u and u.check_password(request.form.get("password","")):
            session.update(user_id=u.id, username=u.username, full_name=u.full_name, role=u.role)
            return redirect(url_for("dashboard"))
        flash("اسم المستخدم أو كلمة المرور غير صحيحة", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/")
@login_required
def dashboard():
    total = Asset.query.count()
    working = Asset.query.filter_by(status="يعمل").count()
    maintenance = Asset.query.filter_by(status="تحت الصيانة").count()
    stopped = Asset.query.filter_by(status="متوقف").count()
    lost = Asset.query.filter_by(status="مفقود").count()
    recent = Asset.query.order_by(Asset.created_at.desc()).limit(7).all()
    by_dept = db.session.query(Department.name, db.func.count(Asset.id)).outerjoin(Asset).group_by(Department.id).all()
    categories = db.session.query(Asset.category, db.func.count(Asset.id)).group_by(Asset.category).all()
    return render_template("dashboard.html", total=total, working=working, maintenance=maintenance,
        stopped=stopped, lost=lost, recent=recent, by_dept=by_dept, categories=categories)

@app.route("/assets")
@login_required
def assets():
    q = request.args.get("q","").strip()
    query = Asset.query
    if q:
        query = query.filter(db.or_(Asset.asset_no.ilike(f"%{q}%"), Asset.name.ilike(f"%{q}%"),
            Asset.serial_no.ilike(f"%{q}%"), Asset.category.ilike(f"%{q}%")))
    rows = query.order_by(Asset.id.desc()).all()
    return render_template("assets.html", rows=rows, q=q)

@app.route("/assets/new", methods=["GET","POST"])
@app.route("/assets/<int:item_id>/edit", methods=["GET","POST"])
@login_required
def asset_form(item_id=None):
    item = Asset.query.get_or_404(item_id) if item_id else Asset()
    if request.method == "POST":
        f = request.form
        item.asset_no=f.get("asset_no","").strip(); item.name=f.get("name","").strip()
        item.category=f.get("category","").strip(); item.brand=f.get("brand"); item.model=f.get("model")
        item.serial_no=f.get("serial_no"); item.supplier=f.get("supplier"); item.status=f.get("status","يعمل")
        item.condition=f.get("condition","جيد"); item.notes=f.get("notes")
        item.purchase_cost=float(f.get("purchase_cost") or 0)
        item.purchase_date=datetime.strptime(f["purchase_date"],"%Y-%m-%d").date() if f.get("purchase_date") else None
        item.department_id=int(f["department_id"]) if f.get("department_id") else None
        item.location_id=int(f["location_id"]) if f.get("location_id") else None
        item.employee_id=int(f["employee_id"]) if f.get("employee_id") else None
        try:
            db.session.add(item); db.session.commit()
            flash("تم حفظ بيانات الأصل بنجاح", "success"); return redirect(url_for("assets"))
        except Exception:
            db.session.rollback(); flash("تعذر الحفظ. تحقق من رقم الأصل وأنه غير مكرر.", "error")
    return render_template("asset_form.html", item=item, departments=Department.query.all(),
        locations=Location.query.all(), employees=Employee.query.all())

@app.route("/assets/<int:item_id>/delete", methods=["POST"])
@admin_required
def asset_delete(item_id):
    item=Asset.query.get_or_404(item_id)
    if Transfer.query.filter_by(asset_id=item.id).first() or Maintenance.query.filter_by(asset_id=item.id).first():
        flash("لا يمكن حذف أصل له حركات أو سجلات صيانة. غيّر حالته بدلاً من ذلك.", "error")
    else:
        db.session.delete(item); db.session.commit(); flash("تم حذف الأصل", "success")
    return redirect(url_for("assets"))

@app.route("/departments", methods=["GET","POST"])
@login_required
def departments():
    if request.method=="POST":
        db.session.add(Department(name=request.form["name"].strip(), code=request.form.get("code"), description=request.form.get("description")))
        try: db.session.commit(); flash("تمت إضافة الإدارة", "success")
        except: db.session.rollback(); flash("اسم الإدارة موجود مسبقاً", "error")
        return redirect(url_for("departments"))
    return render_template("simple_list.html", title="الإدارات", rows=Department.query.order_by(Department.id.desc()).all(), kind="department")

@app.route("/locations", methods=["GET","POST"])
@login_required
def locations():
    if request.method=="POST":
        db.session.add(Location(name=request.form["name"], building=request.form.get("building"), floor=request.form.get("floor"),
            department_id=int(request.form["department_id"]) if request.form.get("department_id") else None))
        db.session.commit(); flash("تمت إضافة الموقع", "success"); return redirect(url_for("locations"))
    return render_template("simple_list.html", title="المواقع", rows=Location.query.order_by(Location.id.desc()).all(), kind="location", departments=Department.query.all())

@app.route("/employees", methods=["GET","POST"])
@login_required
def employees():
    if request.method=="POST":
        db.session.add(Employee(employee_no=request.form.get("employee_no"), name=request.form["name"],
            job_title=request.form.get("job_title"), phone=request.form.get("phone"),
            department_id=int(request.form["department_id"]) if request.form.get("department_id") else None))
        try: db.session.commit(); flash("تمت إضافة الموظف", "success")
        except: db.session.rollback(); flash("رقم الموظف مستخدم مسبقاً", "error")
        return redirect(url_for("employees"))
    return render_template("simple_list.html", title="الموظفون والعهد", rows=Employee.query.order_by(Employee.id.desc()).all(), kind="employee", departments=Department.query.all())

@app.route("/transfers", methods=["GET","POST"])
@login_required
def transfers():
    if request.method=="POST":
        a=Asset.query.get_or_404(int(request.form["asset_id"]))
        t=Transfer(asset=a, from_department=a.department.name if a.department else "",
            to_department=request.form.get("to_department",""), from_location=a.location.name if a.location else "",
            to_location=request.form.get("to_location",""), employee_name=request.form.get("employee_name"),
            notes=request.form.get("notes"))
        a.department=Department.query.filter_by(name=t.to_department).first() if t.to_department else a.department
        a.location=Location.query.filter_by(name=t.to_location).first() if t.to_location else a.location
        db.session.add(t); db.session.commit(); flash("تم تسجيل نقل الأصل وتحديث موقعه", "success")
        return redirect(url_for("transfers"))
    return render_template("transfers.html", rows=Transfer.query.order_by(Transfer.id.desc()).all(),
        assets=Asset.query.all(), departments=Department.query.all(), locations=Location.query.all())

@app.route("/maintenance", methods=["GET","POST"])
@login_required
def maintenance():
    if request.method=="POST":
        m=Maintenance(asset_id=int(request.form["asset_id"]), issue=request.form["issue"],
            maintenance_type=request.form.get("maintenance_type"), status=request.form.get("status","مفتوحة"),
            technician=request.form.get("technician"), cost=float(request.form.get("cost") or 0))
        db.session.add(m)
        a=Asset.query.get(m.asset_id)
        if m.status != "مغلقة": a.status="تحت الصيانة"
        db.session.commit(); flash("تم تسجيل طلب الصيانة", "success"); return redirect(url_for("maintenance"))
    return render_template("maintenance.html", rows=Maintenance.query.order_by(Maintenance.id.desc()).all(), assets=Asset.query.all())

@app.route("/maintenance/<int:mid>/close", methods=["POST"])
@login_required
def close_maintenance(mid):
    m=Maintenance.query.get_or_404(mid); m.status="مغلقة"; m.closed_on=date.today()
    if m.asset: m.asset.status="يعمل"
    db.session.commit(); flash("تم إغلاق طلب الصيانة وتحديث حالة الأصل", "success")
    return redirect(url_for("maintenance"))

@app.route("/inventory", methods=["GET","POST"])
@login_required
def inventory():
    if request.method=="POST":
        db.session.add(InventorySession(title=request.form["title"], scope=request.form.get("scope"),
            notes=request.form.get("notes"))); db.session.commit(); flash("تم إنشاء جولة جرد", "success")
        return redirect(url_for("inventory"))
    return render_template("inventory.html", rows=InventorySession.query.order_by(InventorySession.id.desc()).all())

@app.route("/reports")
@login_required
def reports():
    rows=Asset.query.order_by(Asset.asset_no).all()
    return render_template("reports.html", rows=rows)

@app.route("/reports/export.csv")
@login_required
def export_csv():
    output=io.StringIO(); w=csv.writer(output)
    w.writerow(["رقم الأصل","اسم الأصل","الفئة","الشركة","الرقم التسلسلي","الإدارة","الموقع","المستلم","الحالة","القيمة"])
    for a in Asset.query.order_by(Asset.asset_no).all():
        w.writerow([a.asset_no,a.name,a.category,a.brand,a.serial_no,a.department.name if a.department else "",
            a.location.name if a.location else "",a.employee.name if a.employee else "",a.status,a.purchase_cost])
    return Response("\\ufeff"+output.getvalue(), mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition":"attachment; filename=assets-report.csv"})

@app.route("/barcode/<int:item_id>")
@login_required
def barcode(item_id):
    return render_template("barcode.html", item=Asset.query.get_or_404(item_id))

@app.route("/users", methods=["GET","POST"])
@admin_required
def users():
    if request.method=="POST":
        u=User(username=request.form["username"].strip(), full_name=request.form["full_name"].strip(),
            role=request.form.get("role","user"), active=True)
        u.set_password(request.form["password"]); db.session.add(u)
        try: db.session.commit(); flash("تم إنشاء المستخدم", "success")
        except: db.session.rollback(); flash("اسم المستخدم مستخدم مسبقاً", "error")
        return redirect(url_for("users"))
    return render_template("users.html", rows=User.query.all())

@app.route("/users/<int:uid>/toggle", methods=["POST"])
@admin_required
def toggle_user(uid):
    u=User.query.get_or_404(uid)
    if u.username=="admin": flash("لا يمكن تعطيل حساب المدير الافتراضي", "error")
    else: u.active=not u.active; db.session.commit(); flash("تم تحديث حالة المستخدم", "success")
    return redirect(url_for("users"))

@app.route("/health")
def health(): return {"status":"ok"}

with app.app_context():
    db.create_all()
    if not User.query.filter_by(username="admin").first():
        admin=User(username="admin", full_name="مدير النظام", role="admin", active=True)
        admin.set_password(os.environ.get("ADMIN_PASSWORD","Admin@123"))
        db.session.add(admin); db.session.commit()
