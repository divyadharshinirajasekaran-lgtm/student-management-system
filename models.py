from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class User(db.Model, UserMixin):
    __tablename__ = 'user'
    id         = db.Column(db.Integer, primary_key=True)
    username   = db.Column(db.String(80), unique=True, nullable=False)
    password   = db.Column(db.String(200), nullable=False)
    is_admin   = db.Column(db.Boolean, default=False)
    is_teacher = db.Column(db.Boolean, default=False)
    is_locked  = db.Column(db.Boolean, default=False)
    fail_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Student(db.Model):
    __tablename__ = 'student'
    id         = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(20), unique=True, nullable=False)
    name       = db.Column(db.String(120), nullable=False)
    email      = db.Column(db.String(120), unique=True, nullable=False)
    phone      = db.Column(db.String(20))
    class_name = db.Column(db.String(50))
    dob        = db.Column(db.String(20))
    address    = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    marks      = db.relationship('Mark', backref='student', lazy=True, cascade='all, delete-orphan')

class Mark(db.Model):
    __tablename__ = 'mark'
    id             = db.Column(db.Integer, primary_key=True)
    student_id     = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    subject        = db.Column(db.String(80), nullable=False)
    marks          = db.Column(db.Float, nullable=False)
    total_marks    = db.Column(db.Float, nullable=False)
    percentage     = db.Column(db.Float)
    grade          = db.Column(db.String(5))
    date_uploaded  = db.Column(db.DateTime, default=datetime.utcnow)
