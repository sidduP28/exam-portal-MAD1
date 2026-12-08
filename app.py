import os
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, Course, Examination, Rubric, Slot, Booking
from datetime import datetime, date


def load_env(env_path='.env'):
    """Load key=value pairs from a local .env file into os.environ if unset."""
    path = Path(__file__).resolve().parent / env_path
    if not path.exists():
        return
    for raw_line in path.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


load_env()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'emp-secret-key-exam')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('SQLALCHEMY_DATABASE_URI', 'sqlite:///emp.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

#admin creation
with app.app_context():
    db.create_all()
    admin_email = os.environ.get('ADMIN_EMAIL', 'admin@emp.com').strip().lower()
    admin = User.query.filter_by(email=admin_email).first()
    if admin is None:
        admin_user = User(
            name=os.environ.get('ADMIN_NAME', 'Admin'),
            email=admin_email,
            password=generate_password_hash(os.environ.get('ADMIN_PASSWORD', 'admin123')),
            role='admin',
            status='active',
            department='Administration',
            contact='0000000000'
        )
        db.session.add(admin_user)
        db.session.commit()


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email'].strip().lower()
        password = request.form['password']

        user = User.query.filter_by(email=email).first()
        if user is None or not check_password_hash(user.password, password):
            flash('Invalid email or password.')
            return redirect(url_for('login'))

        if user.status == 'pending':
            flash('Your account is pending admin approval.')
            return redirect(url_for('login'))

        if user.status == 'deactivated':
            flash('Your account is deactivated. Contact the admin.')
            return redirect(url_for('login'))

        session['user_id'] = user.id
        session['user_name'] = user.name
        session['user_role'] = user.role

        if user.role == 'admin':
            return redirect(url_for('admin_dashboard'))
        elif user.role == 'examiner':
            return redirect(url_for('examiner_dashboard'))
        else:
            return redirect(url_for('student_dashboard'))

    return render_template('auth/login.html')



@app.route('/')
def home():
    if 'user_id' in session:
        role = session.get('user_role')
        if role == 'admin':
            return redirect(url_for('admin_dashboard'))
        elif role == 'examiner':
            return redirect(url_for('examiner_dashboard'))
        elif role == 'student':
            return redirect(url_for('student_dashboard'))
    return redirect(url_for('login'))


@app.route('/register/student', methods=['GET', 'POST'])
def register_student():
    if request.method == 'POST':
        name = request.form['name'].strip()
        email = request.form['email'].strip().lower()
        password = request.form['password']
        department = request.form['department'].strip()
        contact = request.form['contact'].strip()

        existing = User.query.filter_by(email=email).first()
        if existing is not None:
            flash('Email is already registered.')
            return redirect(url_for('register_student'))

        student = User(
            name=name,
            email=email,
            password=generate_password_hash(password),
            role='student',
            status='active',
            department=department,
            contact=contact
        )
        db.session.add(student)
        db.session.commit()
        flash('Registration successful! Please log in.')
        return redirect(url_for('login'))

    return render_template('auth/register_student.html')


@app.route('/register/examiner', methods=['GET', 'POST'])
def register_examiner():
    if request.method == 'POST':
        name = request.form['name'].strip()
        email = request.form['email'].strip().lower()
        password = request.form['password']
        department = request.form['department'].strip()
        contact = request.form['contact'].strip()

        existing = User.query.filter_by(email=email).first()
        if existing is not None:
            flash('Email is already registered.')
            return redirect(url_for('register_examiner'))

        examiner = User(
            name=name,
            email=email,
            password=generate_password_hash(password),
            role='examiner',
            status='pending',
            department=department,
            contact=contact
        )
        db.session.add(examiner)
        db.session.commit()
        flash('Registration submitted! Please wait for admin approval before logging in.')
        return redirect(url_for('login'))

    return render_template('auth/register_examiner.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.')
    return redirect(url_for('login'))


# ADMIN ROUTES====================================================================================================================================


@app.route('/admin/dashboard')
def admin_dashboard():
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    courses_count = Course.query.count()
    exams_count = Examination.query.count()
    examiners_count = User.query.filter_by(role='examiner').count()
    students_count = User.query.filter_by(role='student').count()
    slots_count = Slot.query.count()

    return render_template(
        'admin/dashboard.html',
        courses_count=courses_count,
        exams_count=exams_count,
        examiners_count=examiners_count,
        students_count=students_count,
        slots_count=slots_count
    )


@app.route('/admin/courses', methods=['GET', 'POST'])
def admin_courses():
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    if request.method == 'POST':
        code = request.form['code'].strip().upper()
        name = request.form['name'].strip()
        description = request.form['description'].strip()
        status = request.form['status']

        existing = Course.query.filter_by(code=code).first()
        if existing is not None:
            flash('Course code already exists.')
            return redirect(url_for('admin_courses'))

        course = Course(
            code=code,
            name=name,
            description=description,
            status=status
        )
        db.session.add(course)
        db.session.commit()
        flash('Course created successfully.')
        return redirect(url_for('admin_courses'))

    courses = Course.query.all()
    return render_template('admin/courses.html', courses=courses)



@app.route('/admin/courses/edit/<int:course_id>', methods=['GET', 'POST'])
def edit_course(course_id):
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    course = Course.query.get_or_404(course_id)

    if request.method == 'POST':
        code = request.form['code'].strip().upper()
        name = request.form['name'].strip()
        description = request.form['description'].strip()
        status = request.form['status']

        existing = Course.query.filter_by(code=code).first()
        if existing is not None and existing.id != course.id:
            flash('Another course already uses that code.')
            return redirect(url_for('edit_course', course_id=course.id))

        course.code = code
        course.name = name
        course.description = description
        course.status = status
        db.session.commit()
        flash('Course updated successfully.')
        return redirect(url_for('admin_courses'))

    return render_template('admin/edit_course.html', course=course)



@app.route('/admin/courses/delete/<int:course_id>', methods=['POST'])
def delete_course(course_id):
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    course = Course.query.get_or_404(course_id)
    if len(course.examinations) > 0:
        flash('Cannot delete course because it has examinations.')
        return redirect(url_for('admin_courses'))

    db.session.delete(course)
    db.session.commit()
    flash('Course deleted.')
    return redirect(url_for('admin_courses'))


@app.route('/admin/exams', methods=['GET', 'POST'])
def admin_exams():
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    if request.method == 'POST':
        try:
            course_id = int(request.form['course_id'])
            name = request.form['name'].strip()
            exam_type = request.form['exam_type']
            slot_creation_start = datetime.strptime(request.form['slot_creation_start'], '%Y-%m-%d').date()
            slot_creation_end = datetime.strptime(request.form['slot_creation_end'], '%Y-%m-%d').date()
            slot_booking_start = datetime.strptime(request.form['slot_booking_start'], '%Y-%m-%d').date()
            slot_booking_end = datetime.strptime(request.form['slot_booking_end'], '%Y-%m-%d').date()
            examiner_id_raw = request.form.get('examiner_id', '').strip()
            examiner_id = int(examiner_id_raw) if examiner_id_raw else None
        except (ValueError, KeyError):
            flash('Please provide valid examination details.')
            return redirect(url_for('admin_exams'))

        if not name or examiner_id is None:
            flash('Examination name and examiner are required.')
            return redirect(url_for('admin_exams'))

        if slot_creation_end < slot_creation_start:
            flash('Slot creation end date cannot be before start date.')
            return redirect(url_for('admin_exams'))

        if slot_booking_end < slot_booking_start:
            flash('Slot booking end date cannot be before start date.')
            return redirect(url_for('admin_exams'))

        exam = Examination(
            course_id=course_id,
            name=name,
            exam_type=exam_type,
            slot_creation_start=slot_creation_start,
            slot_creation_end=slot_creation_end,
            slot_booking_start=slot_booking_start,
            slot_booking_end=slot_booking_end,
            status='Draft',
            examiner_id=examiner_id
        )
        db.session.add(exam)
        db.session.commit()
        flash('Examination created successfully.')
        return redirect(url_for('admin_exams'))
    examiners = User.query.filter_by(role='examiner', status='active').all()
    courses = Course.query.all()
    exams = Examination.query.all()
    return render_template('admin/exams.html', courses=courses, exams=exams, examiners=examiners)


@app.route('/admin/exams/edit/<int:exam_id>', methods=['GET', 'POST'])
def edit_exam(exam_id):
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    exam = Examination.query.get_or_404(exam_id)

    if request.method == 'POST':
        try:
            course_id = int(request.form['course_id'])
            name = request.form['name'].strip()
            exam_type = request.form['exam_type']
            slot_creation_start = datetime.strptime(request.form['slot_creation_start'], '%Y-%m-%d').date()
            slot_creation_end = datetime.strptime(request.form['slot_creation_end'], '%Y-%m-%d').date()
            slot_booking_start = datetime.strptime(request.form['slot_booking_start'], '%Y-%m-%d').date()
            slot_booking_end = datetime.strptime(request.form['slot_booking_end'], '%Y-%m-%d').date()
            status = request.form['status']
            examiner_id_raw = request.form.get('examiner_id', '').strip()
            examiner_id = int(examiner_id_raw) if examiner_id_raw else None
        except (ValueError, KeyError):
            flash('Please provide valid examination details.')
            return redirect(url_for('edit_exam', exam_id=exam.id))

        if slot_creation_end < slot_creation_start:
            flash('Slot creation end date cannot be before start date.')
            return redirect(url_for('edit_exam', exam_id=exam.id))

        if slot_booking_end < slot_booking_start:
            flash('Slot booking end date cannot be before start date.')
            return redirect(url_for('edit_exam', exam_id=exam.id))

        exam.course_id = course_id
        exam.name = name
        exam.exam_type = exam_type
        exam.slot_creation_start = slot_creation_start
        exam.slot_creation_end = slot_creation_end
        exam.slot_booking_start = slot_booking_start
        exam.slot_booking_end = slot_booking_end
        exam.status = status
        exam.examiner_id = examiner_id
        db.session.commit()
        flash('Examination updated successfully.')
        return redirect(url_for('admin_exams'))

    courses = Course.query.all()
    examiners = User.query.filter_by(role='examiner', status='active').all()
    return render_template('admin/edit_exam.html', exam=exam, courses=courses, examiners=examiners)

@app.route('/admin/exams/delete/<int:exam_id>', methods=['POST'])
def delete_exam(exam_id):
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    exam = Examination.query.get_or_404(exam_id)
    if exam.status == 'Completed':
        flash('Cannot delete a completed examination.')
        return redirect(url_for('admin_exams'))
    
    for slot in exam.slots:
        for booking in slot.bookings:
            db.session.delete(booking)
        db.session.delete(slot)

    for rubric in exam.rubrics:
        db.session.delete(rubric)

    db.session.delete(exam)
    db.session.commit()
    flash('Examination deleted along with its slots and bookings.')
    return redirect(url_for('admin_exams'))


@app.route('/admin/exams/status/<int:exam_id>', methods=['POST'])
def change_exam_status(exam_id):
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    exam = Examination.query.get_or_404(exam_id)
    action = request.form['action']

    if action == 'open_creation':
        exam.status = 'Slot Creation'
        flash('Slot creation opened for ' + exam.name + '.')
    elif action == 'close_creation':
        exam.status = 'Closed'
        flash('Slot creation closed for ' + exam.name + '.')
    elif action == 'open_booking':
        exam.status = 'Booking Open'
        flash('Student booking opened for ' + exam.name + '.')
    elif action == 'close_booking':
        exam.status = 'Closed'
        flash('Student booking closed for ' + exam.name + '.')
    elif action == 'complete':
        exam.status = 'Completed'
        flash('Examination marked as Completed.')

    db.session.commit()
    return redirect(url_for('admin_exams'))


@app.route('/admin/exams/<int:exam_id>/rubrics', methods=['GET', 'POST'])
def admin_rubrics(exam_id):
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    exam = Examination.query.get_or_404(exam_id)

    if request.method == 'POST':
        try:
            criterion_name = request.form['criterion_name'].strip()
            max_marks = int(request.form['max_marks'])
            weightage = int(request.form['weightage'])
            description = request.form['description'].strip()
        except (ValueError, KeyError):
            flash('Please enter valid numeric values for marks and weightage.')
            return redirect(url_for('admin_rubrics', exam_id=exam.id))

        if max_marks < 1 or weightage < 1 or weightage > 100:
            flash('Max marks must be at least 1 and weightage between 1 and 100.')
            return redirect(url_for('admin_rubrics', exam_id=exam.id))

        rubric = Rubric(
            examination_id=exam.id,
            criterion_name=criterion_name,
            max_marks=max_marks,
            weightage=weightage,
            description=description
        )
        db.session.add(rubric)
        db.session.commit()
        flash('Rubric criterion added.')
        return redirect(url_for('admin_rubrics', exam_id=exam.id))

    rubrics = Rubric.query.filter_by(examination_id=exam.id).all()
    return render_template('admin/rubrics.html', exam=exam, rubrics=rubrics)


@app.route('/admin/rubrics/edit/<int:rubric_id>', methods=['GET', 'POST'])
def edit_rubric(rubric_id):
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    rubric = Rubric.query.get_or_404(rubric_id)

    if request.method == 'POST':
        try:
            criterion_name = request.form['criterion_name'].strip()
            max_marks = int(request.form['max_marks'])
            weightage = int(request.form['weightage'])
            description = request.form['description'].strip()
        except (ValueError, KeyError):
            flash('Please enter valid numeric values for marks and weightage.')
            return redirect(url_for('edit_rubric', rubric_id=rubric.id))

        if max_marks < 1 or weightage < 1 or weightage > 100:
            flash('Max marks must be at least 1 and weightage between 1 and 100.')
            return redirect(url_for('edit_rubric', rubric_id=rubric.id))

        rubric.criterion_name = criterion_name
        rubric.max_marks = max_marks
        rubric.weightage = weightage
        rubric.description = description
        db.session.commit()
        flash('Rubric updated.')
        return redirect(url_for('admin_rubrics', exam_id=rubric.examination_id))

    return render_template('admin/edit_rubric.html', rubric=rubric)

@app.route('/admin/rubrics/delete/<int:rubric_id>', methods=['POST'])
def delete_rubric(rubric_id):
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    rubric = Rubric.query.get_or_404(rubric_id)
    exam_id = rubric.examination_id
    db.session.delete(rubric)
    db.session.commit()
    flash('Rubric deleted.')
    return redirect(url_for('admin_rubrics', exam_id=exam_id))


@app.route('/admin/examiners')
def admin_examiners():
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    examiners = User.query.filter_by(role='examiner').all()
    return render_template('admin/examiners.html', examiners=examiners)


@app.route('/admin/examiners/approve/<int:user_id>', methods=['POST'])
def approve_examiner(user_id):
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    examiner = User.query.get_or_404(user_id)
    if examiner.role == 'examiner':
        examiner.status = 'active'
        db.session.commit()
        flash('Examiner ' + examiner.name + ' approved.')
    return redirect(url_for('admin_examiners'))


@app.route('/admin/examiners/deactivate/<int:user_id>', methods=['POST'])
def deactivate_examiner(user_id):
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    examiner = User.query.get_or_404(user_id)
    if examiner.role == 'examiner':
        examiner.status = 'deactivated'
        db.session.commit()
        flash('Examiner ' + examiner.name + ' deactivated.')
    return redirect(url_for('admin_examiners'))


@app.route('/admin/slots')
def admin_slots():
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))
    exams=Examination.query.all()
    slots = Slot.query.all()
    examiners = User.query.filter_by(role='examiner', status='active').all()
    return render_template('admin/slots.html', slots=slots, examiners=examiners,exams=exams)


@app.route('/admin/slots/change_examiner/<int:slot_id>', methods=['POST'])
def change_slot_examiner(slot_id):
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    slot = Slot.query.get_or_404(slot_id)
    new_examiner_id = int(request.form['examiner_id'])
    examiner = User.query.get_or_404(new_examiner_id)

    if examiner.role != 'examiner' or examiner.status != 'active':
        flash('Please choose an active examiner.')
        return redirect(url_for('admin_slots'))

    slot.examiner_id = examiner.id
    db.session.commit()
    flash('Examiner changed to ' + examiner.name + '.')
    return redirect(url_for('admin_slots'))

@app.route('/admin/bookings/reschedule/<int:booking_id>', methods=['GET', 'POST'])
def reschedule_booking(booking_id):
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    booking = Booking.query.get_or_404(booking_id)
    if booking.status != 'Booked':
        flash('Only active Booked records can be rescheduled.')
        return redirect(url_for('admin_bookings'))

    old_slot = booking.slot
    all_exam_slots = Slot.query.filter_by(examination_id=old_slot.examination_id).all()
    available_slots = []
    for s in all_exam_slots:
        if s.id != old_slot.id and s.status == 'Available' and s.available_seats > 0:
            available_slots.append(s)

    if request.method == 'POST':
        new_slot_id = int(request.form['new_slot_id'])
        new_slot = Slot.query.get_or_404(new_slot_id)

        if new_slot.examination_id != old_slot.examination_id or new_slot.id == old_slot.id:
            flash('Invalid target slot selected.')
            return redirect(url_for('reschedule_booking', booking_id=booking.id))

        if new_slot.status != 'Available' or new_slot.available_seats <= 0:
            flash('Target slot has no available seats.')
            return redirect(url_for('reschedule_booking', booking_id=booking.id))

        old_slot.available_seats = old_slot.available_seats + 1
        if old_slot.available_seats > old_slot.max_capacity:
            old_slot.available_seats = old_slot.max_capacity
        if old_slot.status == 'Full' and old_slot.available_seats > 0:
            old_slot.status = 'Available'

        new_slot.available_seats = new_slot.available_seats - 1
        if new_slot.available_seats == 0:
            new_slot.status = 'Full'

        booking.slot_id = new_slot.id
        db.session.commit()
        flash('Booking rescheduled successfully.')
        return redirect(url_for('admin_bookings'))

    return render_template('admin/reschedule_booking.html', booking=booking, available_slots=available_slots)


@app.route('/admin/search')
def admin_search():
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    q = request.args.get('q', '').strip()
    students = []
    examiners = []
    exams = []

    if q != '':
        q_lower = q.lower()
        all_students = User.query.filter_by(role='student').all()
        for student in all_students:
            if q_lower in student.name.lower() or (q.isdigit() and student.id == int(q)):
                students.append(student)

        all_examiners = User.query.filter_by(role='examiner').all()
        for examiner in all_examiners:
            if q_lower in examiner.name.lower() or (q.isdigit() and examiner.id == int(q)):
                examiners.append(examiner)

        all_exams = Examination.query.all()
        for exam in all_exams:
            if q_lower in exam.name.lower() or (q.isdigit() and exam.id == int(q)):
                exams.append(exam)

    return render_template(
        'admin/search.html',
        q=q,
        students=students,
        examiners=examiners,
        exams=exams
    )


@app.route('/admin/history')
def admin_history():
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    today = date.today()
    all_exams = Examination.query.all()
    past_exams = []
    for exam in all_exams:
        if exam.status in ('Closed', 'Completed') or exam.slot_booking_end < today:
            past_exams.append(exam)

    all_slots = Slot.query.all()
    all_bookings = Booking.query.all()
    return render_template(
        'admin/history.html',
        past_exams=past_exams,
        all_slots=all_slots,
        all_bookings=all_bookings
    )

@app.route('/admin/bookings')
def admin_bookings():
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('Please log in as admin to view this page.')
        return redirect(url_for('login'))

    bookings = Booking.query.all()
    return render_template('admin/bookings.html', bookings=bookings)


#examiner routes====================================================================================================================================


@app.route('/examiner/dashboard')
def examiner_dashboard():
    if 'user_id' not in session or session.get('user_role') != 'examiner':
        flash('Please log in as examiner to view this page.')
        return redirect(url_for('login'))

    examiner_id = session['user_id']
    slots = Slot.query.filter_by(examiner_id=examiner_id).all()
    slots_count = len(slots)
    booked_count = 0
    pending_evals_count = 0

    for slot in slots:
        for booking in slot.bookings:
            if booking.status == 'Booked' or booking.status == 'Completed':
                booked_count = booked_count + 1
            if booking.status == 'Booked' and not booking.evaluated:
                pending_evals_count = pending_evals_count + 1

    return render_template(
        'examiner/dashboard.html',
        slots_count=slots_count,
        booked_count=booked_count,
        pending_evals_count=pending_evals_count
    )

@app.route('/examiner/slots', methods=['GET', 'POST'])
def examiner_slots():
    if 'user_id' not in session or session.get('user_role') != 'examiner':
        flash('Please log in as examiner to view this page.')
        return redirect(url_for('login'))

    today = date.today()
    examiner_id = session['user_id']

    if request.method == 'POST':
        try:
            examination_id = int(request.form['examination_id'])
            slot_date = datetime.strptime(request.form['date'], '%Y-%m-%d').date()
            start_time = request.form['start_time'].strip()
            end_time = request.form['end_time'].strip()
            max_capacity = int(request.form['max_capacity'])
        except (ValueError, KeyError):
            flash('Please provide valid slot details.')
            return redirect(url_for('examiner_slots'))

        exam = Examination.query.get_or_404(examination_id)

        if exam.examiner_id is not None and exam.examiner_id != examiner_id:
            flash('You are not assigned to this examination.')
            return redirect(url_for('examiner_slots'))

        if exam.status != 'Slot Creation' or today < exam.slot_creation_start or today > exam.slot_creation_end:
            flash('Slot can not be created.')
            return redirect(url_for('examiner_slots'))

        if end_time <= start_time:
            flash('End time must be after start time.')
            return redirect(url_for('examiner_slots'))

        if max_capacity < 1:
            flash('Maximum capacity must be at least 1.')
            return redirect(url_for('examiner_slots'))

        slot = Slot(
            examination_id=exam.id,
            examiner_id=examiner_id,
            date=slot_date,
            start_time=start_time,
            end_time=end_time,
            max_capacity=max_capacity,
            available_seats=max_capacity,
            status='Available'
        )
        db.session.add(slot)
        db.session.commit()
        flash('Slot created successfully.')
        return redirect(url_for('examiner_slots'))

    all_exams = Examination.query.filter_by(examiner_id=examiner_id).all()
    open_exams = []
    for exam in all_exams:
        if exam.status == 'Slot Creation' and exam.slot_creation_start <= today <= exam.slot_creation_end:
            open_exams.append(exam)

    slots = Slot.query.filter_by(examiner_id=examiner_id).all()
    return render_template('examiner/slots.html', open_exams=open_exams, slots=slots, today=today)


@app.route('/examiner/slots/edit/<int:slot_id>', methods=['GET', 'POST'])
def edit_slot(slot_id):
    if 'user_id' not in session or session.get('user_role') != 'examiner':
        flash('Please log in as examiner to view this page.')
        return redirect(url_for('login'))

    slot = Slot.query.get_or_404(slot_id)
    if slot.examiner_id != session['user_id']:
        flash('You can only edit your own slots.')
        return redirect(url_for('examiner_slots'))

    today = date.today()
    exam = slot.examination
    if today >= exam.slot_booking_start or exam.status in ('Booking Open', 'Closed', 'Completed'):
        flash('Slots cannot be edited once booking starts.')
        return redirect(url_for('examiner_slots'))

    for booking in slot.bookings:
        if booking.status != 'Cancelled':
            flash('Cannot edit a slot that already has active bookings.')
            return redirect(url_for('examiner_slots'))

    if request.method == 'POST':
        try:
            slot_date = datetime.strptime(request.form['date'], '%Y-%m-%d').date()
            start_time = request.form['start_time'].strip()
            end_time = request.form['end_time'].strip()
            max_capacity = int(request.form['max_capacity'])
        except (ValueError, KeyError):
            flash('Please provide valid slot details.')
            return redirect(url_for('edit_slot', slot_id=slot.id))

        if end_time <= start_time:
            flash('End time must be after start time.')
            return redirect(url_for('edit_slot', slot_id=slot.id))

        if max_capacity < 1:
            flash('Maximum capacity must be at least 1.')
            return redirect(url_for('edit_slot', slot_id=slot.id))

        slot.date = slot_date
        slot.start_time = start_time
        slot.end_time = end_time
        slot.max_capacity = max_capacity
        slot.available_seats = max_capacity
        db.session.commit()
        flash('Slot updated successfully.')
        return redirect(url_for('examiner_slots'))

    return render_template('examiner/edit_slot.html', slot=slot)


@app.route('/examiner/slots/delete/<int:slot_id>', methods=['POST'])
def delete_slot(slot_id):
    if 'user_id' not in session or session.get('user_role') != 'examiner':
        flash('Please log in as examiner to view this page.')
        return redirect(url_for('login'))

    slot = Slot.query.get_or_404(slot_id)
    if slot.examiner_id != session['user_id']:
        flash('You can only delete your own slots.')
        return redirect(url_for('examiner_slots'))

    today = date.today()
    exam = slot.examination
    if today >= exam.slot_booking_start or exam.status in ('Booking Open', 'Closed', 'Completed'):
        flash('Slots cannot be deleted once booking starts.')
        return redirect(url_for('examiner_slots'))

    for booking in slot.bookings:
        if booking.status != 'Cancelled':
            flash('Cannot delete a slot that has active bookings.')
            return redirect(url_for('examiner_slots'))

    for booking in slot.bookings:
        db.session.delete(booking)

    db.session.delete(slot)
    db.session.commit()
    flash('Slot deleted.')
    return redirect(url_for('examiner_slots'))

@app.route('/examiner/bookings')
def examiner_bookings():
    if 'user_id' not in session or session.get('user_role') != 'examiner':
        flash('Please log in as examiner to view this page.')
        return redirect(url_for('login'))

    examiner_id = session['user_id']
    slot_id = request.args.get('slot_id', '').strip()
    slots = Slot.query.filter_by(examiner_id=examiner_id).all()
    bookings = []

    for slot in slots:
        if slot_id == '' or str(slot.id) == slot_id:
            for booking in slot.bookings:
                bookings.append(booking)

    return render_template('examiner/bookings.html', bookings=bookings, slot_id_filter=slot_id)



@app.route('/examiner/evaluate/<int:booking_id>', methods=['GET', 'POST'])
def evaluate_booking(booking_id):
    if 'user_id' not in session or session.get('user_role') != 'examiner':
        flash('Please log in as examiner to view this page.')
        return redirect(url_for('login'))

    booking = Booking.query.get_or_404(booking_id)
    if booking.slot.examiner_id != session['user_id']:
        flash('You can only evaluate students in your own slots.')
        return redirect(url_for('examiner_bookings'))

    if booking.status == 'Cancelled':
        flash('Cannot evaluate a cancelled booking.')
        return redirect(url_for('examiner_bookings'))

    rubrics = Rubric.query.filter_by(examination_id=booking.slot.examination_id).all()

    if request.method == 'POST':
        remarks_text = request.form.get('remarks', '').strip()
        total_marks = 0.0

        try:
            if len(rubrics) > 0:
                parts = []
                for rubric in rubrics:
                    field_name = 'rubric_' + str(rubric.id)
                    score = float(request.form[field_name])
                    if score < 0 or score > rubric.max_marks:
                        flash('Marks for ' + rubric.criterion_name + ' must be between 0 and ' + str(rubric.max_marks) + '.')
                        return redirect(url_for('evaluate_booking', booking_id=booking.id))
                    total_marks = total_marks + score
                    parts.append(rubric.criterion_name + ': ' + str(score) + '/' + str(rubric.max_marks))

                booking.marks = total_marks
                booking.remarks = 'Rubric Scores: ' + ', '.join(parts) + ' | Remarks: ' + remarks_text
            else:
                total_marks = float(request.form['total_marks'])
                if total_marks < 0:
                    flash('Total marks cannot be negative.')
                    return redirect(url_for('evaluate_booking', booking_id=booking.id))
                booking.marks = total_marks
                booking.remarks = remarks_text
        except (ValueError, KeyError):
            flash('Please enter valid numeric marks.')
            return redirect(url_for('evaluate_booking', booking_id=booking.id))

        booking.evaluated = True
        booking.status = 'Completed'
        db.session.commit()
        flash('Evaluation submitted successfully.')
        return redirect(url_for('examiner_bookings'))

    existing_remarks = ''
    existing_scores = {}
    if booking.evaluated and booking.remarks:
        if ' | Remarks: ' in booking.remarks:
            scores_part, existing_remarks = booking.remarks.split(' | Remarks: ', 1)
            scores_part = scores_part.replace('Rubric Scores: ', '', 1)
            for item in scores_part.split(', '):
                if ': ' in item:
                    cname, cscore = item.rsplit(': ', 1)
                    if '/' in cscore:
                        existing_scores[cname] = cscore.split('/', 1)[0]
        else:
            existing_remarks = booking.remarks

    return render_template(
        'examiner/evaluate_booking.html',
        booking=booking,
        rubrics=rubrics,
        existing_remarks=existing_remarks,
        existing_scores=existing_scores
    )


#student routes====================================================================================================================================

@app.route('/student/dashboard')
def student_dashboard():
    if 'user_id' not in  session or session.get('user_role') != 'student':
        flash('Please log in as Student to view this page')
        return redirect(url_for('login'))

    today=date.today()
    student_id=session['user_id']

    all_exams=Examination.query.all()
    avaliable_exams=[]
    for exam in all_exams:
        if exam.status=='Booking Open' and exam.slot_booking_start <= today <= exam.slot_booking_end:
            avaliable_exams.append(exam)
    all_slots=Slot.query.all()
    avaliable_slots=[]
    for slot in all_slots:
        exam=slot.examination
        if slot.status=='Available' and slot.available_seats>0:
            if exam.status=='Booking Open'and exam.slot_booking_start <= today <= exam.slot_booking_end:
                avaliable_slots.append(slot)
    my_bookings=Booking.query.filter_by(student_id=student_id,status='Booked').all()
    upcoming_booking=[]
    for booking in my_bookings:
        if booking.slot.date>=today:
            upcoming_booking.append(booking)
    return render_template(
        'student/dashboard.html',
        available_exams=avaliable_exams,
        available_slots=avaliable_slots,
        upcoming_bookings=upcoming_booking
    )

@app.route('/student/exams')
def student_exams():
    if 'user_id' not in session or session['user_role'] !='student':
        flash('Please log in as student to view this page.')
        return redirect(url_for('login'))
    q=request.args.get('q','').strip()
    exam_type=request.args.get('exam_type','').strip()
    course_id=request.args.get('course_id','').strip()
    today=date.today()
    all_exams=Examination.query.all()
    filt_exam=[]
    for exam in all_exams:
        matches = True
        if q != '':
            q_lower = q.lower()
            if q_lower not in exam.name.lower() and q_lower not in exam.course.name.lower() and q_lower not in exam.course.code.lower():
                matches = False
        if exam_type != '' and exam.exam_type != exam_type:
            matches = False
        if course_id != '' and str(exam.course_id) != course_id:
            matches = False
        if matches:
            filt_exam.append(exam)
    courses=Course.query.all()
    return render_template(
        'student/exams.html',
        exams=filt_exam,
        courses=courses,
        q=q,
        exam_type=exam_type,
        course_id=course_id,
        today=today
    )

@app.route('/student/book/<int:slot_id>',methods=['POST'])
def book_slot(slot_id):
    if 'user_id' not in session or session['user_role']!='student':
        flash('Please log in as Student to view this page.')
        return redirect(url_for('login'))
    student_id=session['user_id']
    slot=Slot.query.get_or_404(slot_id)
    exam=slot.examination
    today=date.today()
    if exam.status!='Booking Open' or today < exam.slot_booking_start or today > exam.slot_booking_end:
        flash('Booking is not open for this examination right now.')
        return redirect(url_for('student_exams'))
    if slot.status!='Available' or slot.available_seats<=0:
        flash('This slot is already full or unavailable')
        return redirect(url_for('student_exams'))
    already_booked=Booking.query.filter_by(student_id=student_id ).all()
    for b in already_booked:
        if b.slot.examination_id==exam.id and b.status in ('Booked','Completed'):
            flash('You have already booked a slot for this examination.')
            return redirect(url_for('student_exams'))

    booking=Booking(
        student_id=student_id,
        slot_id=slot_id,
        status='Booked',
        evaluated=False
    )
    slot.available_seats=slot.available_seats-1
    if slot.available_seats== 0:
        slot.status='Full'
    db.session.add(booking)
    db.session.commit()
    flash('Slot booked successfully!')
    return redirect(url_for('student_bookings'))

@app.route('/student/bookings')
def student_bookings():
    if 'user_id' not in session or session['user_role'] != 'student':
        flash('Please log in as Student to view this page')
        return redirect(url_for('login'))
    student_id = session['user_id']
    bookings = Booking.query.filter_by(student_id=student_id).order_by(Booking.booking_date.desc()).all()
    return render_template('student/bookings.html', bookings=bookings, today=date.today())

@app.route('/student/bookings/cancel/<int:booking_id>',methods=['POST'])
def cancel_booking(booking_id):
    if 'user_id' not in session or session['user_role']!='student':
        flash('Please log in as Student to view this page.')
        return redirect(url_for('login'))

    booking=Booking.query.get_or_404(booking_id)
    if booking.student_id != session['user_id']:
        flash('You can only cancel your own bookings.')
        return redirect(url_for('student_bookings'))
    if booking.status!='Booked':
        flash('Only active bookings can be cancelled.')
        return redirect(url_for('student_bookings'))
    today=date.today()
    if today>booking.slot.examination.slot_booking_end:
        flash('Booking deadline has passed.Cancellation is no longer allowed.')
        return redirect(url_for('student_bookings'))
    booking.status='Cancelled'
    slot=booking.slot
    slot.available_seats=slot.available_seats+1
    if slot.available_seats > slot.max_capacity:
        slot.available_seats = slot.max_capacity
    if slot.status=='Full' and slot.available_seats>0:
        slot.status='Available'
    db.session.commit()
    flash('Booking cancelled successfully!')
    return redirect(url_for('student_bookings'))

@app.route('/student/schedule')
def student_schedule():
    if 'user_id' not in session or session.get('user_role') != 'student':
        flash('Please log in as student to view this page.')
        return redirect(url_for('login'))

    bookings = Booking.query.filter_by(student_id=session['user_id'], status='Booked').all()
    return render_template('student/schedule.html', bookings=bookings)

@app.route('/student/results')
def student_results():
    if 'user_id' not in session or session.get('user_role') != 'student':
        flash('Please log in as student to view this page.')
        return redirect(url_for('login'))
    results=Booking.query.filter_by(student_id=session['user_id'],evaluated=True).all()
    return render_template('student/results.html',results=results)

@app.route('/student/profile',methods=['GET','POST'])
def student_profile():
    if 'user_id' not in session or session.get('user_role') != 'student':
        flash('Please log in as student to view this page.')
        return redirect(url_for('login'))

    user = User.query.get_or_404(session['user_id'])

    if request.method == 'POST':
        user.name = request.form['name'].strip()
        user.department = request.form['department'].strip()
        user.contact = request.form['contact'].strip()
        db.session.commit()
        session['user_name'] = user.name
        flash('Profile updated successfully.')
        return redirect(url_for('student_profile'))

    return render_template('student/profile.html', user=user)

if __name__ == '__main__':
    debug_mode = os.environ.get('FLASK_DEBUG', 'True').lower() in ('1', 'true', 'yes')
    app.run(debug=debug_mode)