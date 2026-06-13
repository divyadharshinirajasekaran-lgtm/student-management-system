from flask import Blueprint, render_template, request, redirect, url_for, flash, Response
from flask_login import login_required, current_user
from functools import wraps
from models import db, Student, Mark
from datetime import datetime
import csv, io

teacher_bp = Blueprint('teacher', __name__, url_prefix='/teacher')

def teacher_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or (not current_user.is_teacher and not current_user.is_admin):
            flash('Access denied. Teacher privileges required.', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def calculate_grade(pct):
    if pct >= 90: return 'A+'
    elif pct >= 80: return 'A'
    elif pct >= 70: return 'B'
    elif pct >= 60: return 'C'
    elif pct >= 50: return 'D'
    else:           return 'F'

@teacher_bp.route('/dashboard')
@login_required
@teacher_required
def dashboard():
    total_students = Student.query.count()
    total_marks    = Mark.query.count()
    all_marks      = Mark.query.all()
    avg_pct        = round(sum(m.percentage for m in all_marks) / len(all_marks), 2) if all_marks else 0
    recent_uploads = Mark.query.order_by(Mark.date_uploaded.desc()).limit(10).all()
    return render_template('teacher_dashboard.html',
                           total_students=total_students,
                           total_marks=total_marks,
                           avg_pct=avg_pct,
                           recent_uploads=recent_uploads)

@teacher_bp.route('/marks', methods=['GET', 'POST'])
@login_required
@teacher_required
def marks():
    students = Student.query.order_by(Student.name).all()
    if request.method == 'POST':
        student_id = request.form.get('student_id')
        subject    = request.form.get('subject', '').strip()
        marks_val  = request.form.get('marks')
        total      = request.form.get('total_marks')
        if not all([student_id, subject, marks_val, total]):
            flash('All fields are required.', 'danger')
            return redirect(url_for('teacher.marks'))
        marks_val = float(marks_val)
        total     = float(total)
        if marks_val > total:
            flash('Marks cannot exceed total marks.', 'danger')
            return redirect(url_for('teacher.marks'))
        percentage = round((marks_val / total) * 100, 2)
        grade      = calculate_grade(percentage)
        record = Mark(
            student_id=student_id,
            subject=subject,
            marks=marks_val,
            total_marks=total,
            percentage=percentage,
            grade=grade
        )
        db.session.add(record)
        db.session.commit()
        flash(f'Marks uploaded successfully! Grade: {grade}', 'success')
        return redirect(url_for('teacher.marks'))
    filter_student = request.args.get('student_filter', '')
    filter_subject = request.args.get('subject_filter', '')
    query = Mark.query.join(Student)
    if filter_student:
        query = query.filter(Mark.student_id == filter_student)
    if filter_subject:
        query = query.filter(Mark.subject.ilike(f'%{filter_subject}%'))
    marks_list = query.order_by(Mark.date_uploaded.desc()).all()
    subjects   = db.session.query(Mark.subject).distinct().all()
    subjects   = [s[0] for s in subjects]
    return render_template('teacher_marks.html',
                           students=students,
                           marks_list=marks_list,
                           subjects=subjects,
                           filter_student=filter_student,
                           filter_subject=filter_subject)

@teacher_bp.route('/marks/edit/<int:mark_id>', methods=['GET', 'POST'])
@login_required
@teacher_required
def edit_mark(mark_id):
    mark     = Mark.query.get_or_404(mark_id)
    students = Student.query.order_by(Student.name).all()
    if request.method == 'POST':
        marks_val = float(request.form.get('marks'))
        total     = float(request.form.get('total_marks'))
        if marks_val > total:
            flash('Marks cannot exceed total marks.', 'danger')
            return redirect(url_for('teacher.edit_mark', mark_id=mark_id))
        mark.subject     = request.form.get('subject', '').strip()
        mark.marks       = marks_val
        mark.total_marks = total
        mark.percentage  = round((marks_val / total) * 100, 2)
        mark.grade       = calculate_grade(mark.percentage)
        db.session.commit()
        flash('Marks updated successfully!', 'success')
        return redirect(url_for('teacher.marks'))
    return render_template('teacher_edit_mark.html', mark=mark, students=students)

@teacher_bp.route('/marks/delete/<int:mark_id>', methods=['POST'])
@login_required
@teacher_required
def delete_mark(mark_id):
    mark = Mark.query.get_or_404(mark_id)
    db.session.delete(mark)
    db.session.commit()
    flash('Mark record deleted.', 'success')
    return redirect(url_for('teacher.marks'))

@teacher_bp.route('/marks/export')
@login_required
@teacher_required
def export_marks():
    all_marks = Mark.query.join(Student).order_by(Student.name).all()
    output    = io.StringIO()
    writer    = csv.writer(output)
    writer.writerow(['Student ID', 'Student Name', 'Subject', 'Marks', 'Total Marks', 'Percentage', 'Grade', 'Date'])
    for m in all_marks:
        writer.writerow([
            m.student.student_id,
            m.student.name,
            m.subject,
            m.marks,
            m.total_marks,
            m.percentage,
            m.grade,
            m.date_uploaded.strftime('%Y-%m-%d')
        ])
    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment;filename=marks_export.csv'}
    )
