from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db=SQLAlchemy()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='active')
    department = db.Column(db.String(100), nullable=True)
    contact = db.Column(db.String(50), nullable=True)

    slots = db.relationship('Slot', backref='examiner')
    bookings = db.relationship('Booking', backref='student')


class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), nullable=False, default='active')

    examinations = db.relationship('Examination', backref='course')


class Examination(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'), nullable=False)
    name = db.Column(db.String(150), nullable=False)
    exam_type = db.Column(db.String(50), nullable=False)
    slot_creation_start = db.Column(db.Date, nullable=False)
    slot_creation_end = db.Column(db.Date, nullable=False)
    slot_booking_start = db.Column(db.Date, nullable=False)
    slot_booking_end = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(30), nullable=False, default='Draft')
    examiner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    examiner = db.relationship('User', backref='examinations')
    rubrics = db.relationship('Rubric', backref='examination')
    slots = db.relationship('Slot', backref='examination')


class Rubric(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(db.Integer, db.ForeignKey('examination.id'), nullable=False)
    criterion_name = db.Column(db.String(150), nullable=False)
    max_marks = db.Column(db.Integer, nullable=False)
    weightage = db.Column(db.Integer, nullable=False, default=100)
    description = db.Column(db.Text, nullable=True)


class Slot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(db.Integer, db.ForeignKey('examination.id'), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.String(10), nullable=False)
    end_time = db.Column(db.String(10), nullable=False)
    max_capacity = db.Column(db.Integer, nullable=False)
    available_seats = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), nullable=False, default='Available')

    bookings = db.relationship('Booking', backref='slot')


class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey('slot.id'), nullable=False)
    booking_date = db.Column(db.DateTime, nullable=False, default=datetime.now)
    status = db.Column(db.String(20), nullable=False, default='Booked')
    marks = db.Column(db.Float, nullable=True)
    remarks = db.Column(db.Text, nullable=True)
    evaluated = db.Column(db.Boolean, nullable=False, default=False)