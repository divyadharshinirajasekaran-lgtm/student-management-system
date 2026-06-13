import os, requests
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, Response, session
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, Student, Mark
from teacher import teacher_bp
import csv, io

app = Flask(__name__)
app.config['SECRET_KEY']        = 'supersecretkey_change_in_production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///student_management.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

app.register_blueprint(teacher_bp)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ─── helpers ───────────────────────────────────────────────────────────────────

def calculate_grade(pct):
    if pct >= 90: return 'A+'
    elif pct >= 80: return 'A'
    elif pct >= 70: return 'B'
    elif pct >= 60: return 'C'
    elif pct >= 50: return 'D'
    else:           return 'F'

def track_login(username, status):
    try:
        ua_string = request.headers.get('User-Agent', '')
        try:
            from user_agents import parse as ua_parse
            ua = ua_parse(ua_string)
            browser = f"{ua.browser.family} {ua.browser.version_string}"
            os_info = f"{ua.os.family} {ua.os.version_string}"
            device  = 'Mobile' if ua.is_mobile else ('Tablet' if ua.is_tablet else 'Desktop')
        except Exception:
            browser = ua_string[:80]
            os_info = 'Unknown'
            device  = 'Unknown'
        payload = {
            'username':   username,
            'ip_address': request.remote_addr,
            'status':     status,
            'device':     device,
            'browser':    browser,
            'os':         os_info,
            'website':    'student'
        }
        requests.post('https://login-tracker-v2.onrender.com', json=payload, timeout=2)
    except Exception:
        pass   # never block login because tracker is down

# ─── public routes ─────────────────────────────────────────────────────────────

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return _dashboard_redirect()
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user     = User.query.filter_by(username=username).first()
        if not user or user.is_locked:
            if user and user.is_locked:
                flash('Account is locked. Contact administrator.', 'danger')
            else:
                flash('Invalid username or password.', 'danger')
            track_login(username, 'failed')
            return redirect(url_for('login'))
        if check_password_hash(user.password, password):
            user.fail_count = 0
            db.session.commit()
            login_user(user)
            track_login(username, 'success')
            return _dashboard_redirect()
        else:
            user.fail_count += 1
            if user.fail_count >= 5:
                user.is_locked = True
                flash('Account locked after 5 failed attempts.', 'danger')
            else:
                flash(f'Invalid password. {5 - user.fail_count} attempts remaining.', 'danger')
            db.session.commit()
            track_login(username, 'failed')
            return redirect(url_for('login'))
    return render_template('login.html')

def _dashboard_redirect():
    if current_user.is_admin:
        return redirect(url_for('admin_dashboard'))
    elif current_user.is_teacher:
        return redirect(url_for('teacher.dashboard'))
    else:
        return redirect(url_for('student_dashboard'))

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username  = request.form.get('username', '').strip()
        password  = request.form.get('password', '')
        role      = request.form.get('role', 'student')
        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'danger')
            return redirect(url_for('register'))
        hashed = generate_password_hash(password)
        is_teacher = (role == 'teacher')
        new_user = User(username=username, password=hashed, is_teacher=is_teacher)
        db.session.add(new_user)
        db.session.commit()
        if is_teacher:
            flash('Teacher account created. An admin must approve it before you can log in.', 'info')
        else:
            flash('Account created! Please log in.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

# ─── student routes ────────────────────────────────────────────────────────────

@app.route('/student/dashboard')
@login_required
def student_dashboard():
    if current_user.is_admin or current_user.is_teacher:
        return redirect(url_for('admin_dashboard'))
    student = Student.query.filter_by(email=current_user.username).first()
    marks   = []
    if student:
        marks = Mark.query.filter_by(student_id=student.id).order_by(Mark.date_uploaded.desc()).all()
    return render_template('student_dashboard.html', student=student, marks=marks)

@app.route('/student/profile', methods=['GET', 'POST'])
@login_required
def student_profile():
    student = Student.query.filter_by(email=current_user.username).first()
    if request.method == 'POST' and student:
        student.phone   = request.form.get('phone', '').strip()
        student.address = request.form.get('address', '').strip()
        db.session.commit()
        flash('Profile updated!', 'success')
        return redirect(url_for('student_profile'))
    return render_template('student_profile.html', student=student)

@app.route('/student/marks')
@login_required
def student_marks():
    student = Student.query.filter_by(email=current_user.username).first()
    marks   = []
    if student:
        marks = Mark.query.filter_by(student_id=student.id).order_by(Mark.date_uploaded.desc()).all()
    return render_template('student_marks.html', student=student, marks=marks)

@app.route('/student/marks/download')
@login_required
def student_marks_download():
    student = Student.query.filter_by(email=current_user.username).first()
    if not student:
        flash('Student record not found.', 'danger')
        return redirect(url_for('student_marks'))
    marks  = Mark.query.filter_by(student_id=student.id).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Subject', 'Marks', 'Total Marks', 'Percentage', 'Grade', 'Date'])
    for m in marks:
        writer.writerow([m.subject, m.marks, m.total_marks, m.percentage, m.grade,
                         m.date_uploaded.strftime('%Y-%m-%d')])
    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment;filename=report_card_{student.student_id}.csv'}
    )

# ─── admin routes ──────────────────────────────────────────────────────────────

def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('Admin access required.', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

@app.route('/admin/dashboard')
@login_required
@admin_required
def admin_dashboard():
    total_students = Student.query.count()
    total_users    = User.query.count()
    all_marks      = Mark.query.all()
    avg_marks      = round(sum(m.percentage for m in all_marks) / len(all_marks), 2) if all_marks else 0
    subject_data   = {}
    for m in all_marks:
        subject_data.setdefault(m.subject, []).append(m.percentage)
    subject_avg = {s: round(sum(v)/len(v), 2) for s, v in subject_data.items()}
    recent_students = Student.query.order_by(Student.created_at.desc()).limit(5).all()
    teachers        = User.query.filter_by(is_teacher=True).all()
    return render_template('admin_dashboard.html',
                           total_students=total_students,
                           total_users=total_users,
                           avg_marks=avg_marks,
                           subject_avg=subject_avg,
                           recent_students=recent_students,
                           teachers=teachers)

@app.route('/admin/students')
@login_required
@admin_required
def admin_students():
    search   = request.args.get('search', '')
    query    = Student.query
    if search:
        query = query.filter(
            (Student.name.ilike(f'%{search}%')) |
            (Student.student_id.ilike(f'%{search}%')) |
            (Student.email.ilike(f'%{search}%'))
        )
    students = query.order_by(Student.name).all()
    return render_template('manage_students.html', students=students, search=search)

@app.route('/admin/student/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_student():
    if request.method == 'POST':
        student_id = request.form.get('student_id', '').strip()
        email      = request.form.get('email', '').strip()
        if Student.query.filter_by(student_id=student_id).first():
            flash('Student ID already exists.', 'danger')
            return redirect(url_for('add_student'))
        if Student.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return redirect(url_for('add_student'))
        s = Student(
            student_id = student_id,
            name       = request.form.get('name', '').strip(),
            email      = email,
            phone      = request.form.get('phone', '').strip(),
            class_name = request.form.get('class_name', '').strip(),
            dob        = request.form.get('dob', '').strip(),
            address    = request.form.get('address', '').strip()
        )
        db.session.add(s)
        # also create a login account for the student
        if not User.query.filter_by(username=email).first():
            hashed = generate_password_hash(student_id)
            u = User(username=email, password=hashed)
            db.session.add(u)
        db.session.commit()
        flash('Student added successfully!', 'success')
        return redirect(url_for('admin_students'))
    return render_template('add_student.html')

@app.route('/admin/student/edit/<int:sid>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_student(sid):
    student = Student.query.get_or_404(sid)
    if request.method == 'POST':
        student.name       = request.form.get('name', '').strip()
        student.phone      = request.form.get('phone', '').strip()
        student.class_name = request.form.get('class_name', '').strip()
        student.dob        = request.form.get('dob', '').strip()
        student.address    = request.form.get('address', '').strip()
        db.session.commit()
        flash('Student updated!', 'success')
        return redirect(url_for('admin_students'))
    return render_template('add_student.html', student=student, edit=True)

@app.route('/admin/student/delete/<int:sid>', methods=['POST'])
@login_required
@admin_required
def delete_student(sid):
    student = Student.query.get_or_404(sid)
    db.session.delete(student)
    db.session.commit()
    flash('Student deleted.', 'success')
    return redirect(url_for('admin_students'))

@app.route('/admin/student/<int:sid>')
@login_required
@admin_required
def view_student(sid):
    student = Student.query.get_or_404(sid)
    marks   = Mark.query.filter_by(student_id=sid).order_by(Mark.date_uploaded.desc()).all()
    return render_template('student_detail.html', student=student, marks=marks)

@app.route('/admin/marks', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_marks():
    students = Student.query.order_by(Student.name).all()
    if request.method == 'POST':
        student_id = request.form.get('student_id')
        subject    = request.form.get('subject', '').strip()
        marks_val  = float(request.form.get('marks', 0))
        total      = float(request.form.get('total_marks', 100))
        if marks_val > total:
            flash('Marks cannot exceed total marks.', 'danger')
            return redirect(url_for('admin_marks'))
        pct   = round((marks_val / total) * 100, 2)
        grade = calculate_grade(pct)
        m = Mark(student_id=student_id, subject=subject,
                 marks=marks_val, total_marks=total,
                 percentage=pct, grade=grade)
        db.session.add(m)
        db.session.commit()
        flash('Marks uploaded!', 'success')
        return redirect(url_for('admin_marks'))
    marks_list = Mark.query.order_by(Mark.date_uploaded.desc()).all()
    return render_template('admin_marks.html', students=students, marks_list=marks_list)

@app.route('/admin/marks-report')
@login_required
@admin_required
def marks_report():
    all_marks = Mark.query.join(Student).order_by(Student.name).all()
    return render_template('marks_report.html', marks=all_marks)

@app.route('/admin/marks/export')
@login_required
@admin_required
def export_marks():
    all_marks = Mark.query.join(Student).order_by(Student.name).all()
    output    = io.StringIO()
    writer    = csv.writer(output)
    writer.writerow(['Student ID', 'Name', 'Subject', 'Marks', 'Total', 'Percentage', 'Grade', 'Date'])
    for m in all_marks:
        writer.writerow([m.student.student_id, m.student.name, m.subject,
                         m.marks, m.total_marks, m.percentage, m.grade,
                         m.date_uploaded.strftime('%Y-%m-%d')])
    output.seek(0)
    return Response(output.getvalue(), mimetype='text/csv',
                    headers={'Content-Disposition': 'attachment;filename=all_marks.csv'})

@app.route('/admin/teacher/toggle/<int:uid>', methods=['POST'])
@login_required
@admin_required
def toggle_teacher(uid):
    user = User.query.get_or_404(uid)
    user.is_teacher = not user.is_teacher
    db.session.commit()
    status = 'enabled' if user.is_teacher else 'disabled'
    flash(f'Teacher access {status} for {user.username}.', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/user/toggle-lock/<int:uid>', methods=['POST'])
@login_required
@admin_required
def toggle_lock(uid):
    user = User.query.get_or_404(uid)
    user.is_locked  = not user.is_locked
    user.fail_count = 0
    db.session.commit()
    flash(f'User {"locked" if user.is_locked else "unlocked"}.', 'success')
    return redirect(url_for('admin_dashboard'))

# ─── init ──────────────────────────────────────────────────────────────────────

with app.app_context():
    db.create_all()
    if not User.query.filter_by(username='admin').first():
        admin = User(
            username   = 'admin',
            password   = generate_password_hash('admin123'),
            is_admin   = True
        )
        db.session.add(admin)
        db.session.commit()
        print('Default admin created — username: admin  password: admin123')

if __name__ == '__main__':
    import os
    port = int(os.environ.get('PORT', 5000))  # change default port for each
    app.run(debug=False, host='0.0.0.0', port=port)

