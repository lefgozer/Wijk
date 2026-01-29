import os
import uuid
import requests
import base64
from flask import Flask, render_template, redirect, url_for, request, flash, jsonify, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
from functools import wraps
import csv
from io import StringIO

app = Flask(__name__)
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

REPLIT_SIDECAR_ENDPOINT = "http://127.0.0.1:1106"

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_signed_upload_url(object_name):
    """Get a signed URL for uploading to Object Storage via Replit sidecar."""
    private_dir = os.environ.get('PRIVATE_OBJECT_DIR', '')
    if not private_dir:
        return None
    
    bucket_name = private_dir.strip('/').split('/')[0] if private_dir else ''
    full_object_name = f"{private_dir.strip('/')}/uploads/{object_name}".lstrip('/')
    object_path_only = '/'.join(full_object_name.split('/')[1:])
    
    try:
        response = requests.post(
            f"{REPLIT_SIDECAR_ENDPOINT}/object-storage/signed-object-url",
            json={
                "bucket_name": bucket_name,
                "object_name": object_path_only,
                "method": "PUT",
                "expires_at": (datetime.utcnow() + timedelta(minutes=15)).isoformat() + "Z"
            },
            timeout=10
        )
        if response.ok:
            return response.json().get('signed_url'), f"/{full_object_name}"
    except Exception as e:
        print(f"Error getting signed URL: {e}")
    return None, None

def get_signed_read_url(object_path):
    """Get a signed URL for reading from Object Storage."""
    if not object_path or not object_path.startswith('/'):
        return None
    
    parts = object_path.strip('/').split('/', 1)
    if len(parts) < 2:
        return None
    
    bucket_name = parts[0]
    object_name = parts[1]
    
    try:
        response = requests.post(
            f"{REPLIT_SIDECAR_ENDPOINT}/object-storage/signed-object-url",
            json={
                "bucket_name": bucket_name,
                "object_name": object_name,
                "method": "GET",
                "expires_at": (datetime.utcnow() + timedelta(hours=1)).isoformat() + "Z"
            },
            timeout=10
        )
        if response.ok:
            return response.json().get('signed_url')
    except Exception as e:
        print(f"Error getting read URL: {e}")
    return None
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///quality_control.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Log alstublieft in om deze pagina te bekijken.'
login_manager.login_message_category = 'info'

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # admin, planner, inspector, worker
    full_name = db.Column(db.String(120), nullable=False)
    photo_url = db.Column(db.String(256), default='')
    
    assigned_customers = db.relationship('Customer', backref='assigned_inspector', lazy=True)
    inspections = db.relationship('Inspection', backref='inspector', lazy=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    address = db.Column(db.String(256), nullable=False)
    phone = db.Column(db.String(20), nullable=True)
    email = db.Column(db.String(120), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), default='pending')  # pending, assigned, inspected
    assigned_inspector_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    
    inspections = db.relationship('Inspection', backref='customer', lazy=True)

class QuestionCategory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    display_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    
    questions = db.relationship('Question', backref='category', lazy=True)

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.String(256), nullable=False)
    type = db.Column(db.String(20), nullable=False)  # scale_1_10, boolean, text
    weight = db.Column(db.Integer, default=1)
    is_active = db.Column(db.Boolean, default=True)
    display_order = db.Column(db.Integer, default=0)
    category_id = db.Column(db.Integer, db.ForeignKey('question_category.id'), nullable=True)
    
    answers = db.relationship('Answer', backref='question', lazy=True)

class InspectionPhoto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    inspection_id = db.Column(db.Integer, db.ForeignKey('inspection.id'), nullable=False)
    filename = db.Column(db.String(256), nullable=False)
    original_name = db.Column(db.String(256), nullable=True)
    object_path = db.Column(db.String(512), nullable=True)  # Object Storage path
    content_type = db.Column(db.String(100), nullable=True)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    inspection = db.relationship('Inspection', backref='photos')

class Inspection(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer.id'), nullable=False)
    inspector_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    date_created = db.Column(db.DateTime, default=datetime.utcnow)
    total_score = db.Column(db.Float, default=0.0)
    
    team_members = db.relationship('InspectionTeam', backref='inspection', lazy=True)
    answers = db.relationship('Answer', backref='inspection', lazy=True)

class InspectionTeam(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    inspection_id = db.Column(db.Integer, db.ForeignKey('inspection.id'), nullable=False)
    worker_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    worker = db.relationship('User', backref='inspection_teams')

class Answer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    inspection_id = db.Column(db.Integer, db.ForeignKey('inspection.id'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id'), nullable=False)
    score_value = db.Column(db.Integer, nullable=True)
    text_value = db.Column(db.String(512), nullable=True)
    comment = db.Column(db.Text, nullable=True)
    
    photos = db.relationship('AnswerPhoto', backref='answer', lazy=True)

class AnswerPhoto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    answer_id = db.Column(db.Integer, db.ForeignKey('answer.id'), nullable=False)
    filename = db.Column(db.String(256), nullable=False)
    original_name = db.Column(db.String(256), nullable=True)
    object_path = db.Column(db.String(512), nullable=True)
    content_type = db.Column(db.String(100), nullable=True)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

class Incentive(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    prize = db.Column(db.String(200), nullable=True)
    image_path = db.Column(db.String(512), nullable=True)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    questions = db.relationship('IncentiveQuestion', backref='incentive', lazy=True, cascade='all, delete-orphan')
    points = db.relationship('IncentivePoint', backref='incentive', lazy=True, cascade='all, delete-orphan')

class IncentiveQuestion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    incentive_id = db.Column(db.Integer, db.ForeignKey('incentive.id'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id'), nullable=False)
    min_score = db.Column(db.Integer, nullable=False, default=8)
    points_awarded = db.Column(db.Integer, nullable=False, default=1)
    
    question = db.relationship('Question', backref='incentive_questions')

class IncentivePoint(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    incentive_id = db.Column(db.Integer, db.ForeignKey('incentive.id'), nullable=False)
    worker_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    answer_id = db.Column(db.Integer, db.ForeignKey('answer.id'), nullable=False)
    points = db.Column(db.Integer, nullable=False)
    awarded_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    worker = db.relationship('User', backref='incentive_points')
    answer = db.relationship('Answer', backref='incentive_points')
    
    __table_args__ = (
        db.UniqueConstraint('incentive_id', 'worker_id', 'answer_id', name='unique_incentive_point'),
    )

def recalculate_incentive_points(incentive):
    """Recalculate all incentive points for inspections within the incentive's date range."""
    IncentivePoint.query.filter_by(incentive_id=incentive.id).delete()
    
    inspections = Inspection.query.filter(
        db.func.date(Inspection.date_created) >= incentive.start_date,
        db.func.date(Inspection.date_created) <= incentive.end_date
    ).all()
    
    incentive_question_map = {iq.question_id: iq for iq in incentive.questions}
    
    points_added = 0
    for inspection in inspections:
        worker_ids = [tm.worker_id for tm in inspection.team_members]
        answers = Answer.query.filter_by(inspection_id=inspection.id).all()
        
        for answer in answers:
            if answer.question_id in incentive_question_map:
                iq = incentive_question_map[answer.question_id]
                if answer.score_value is not None and answer.score_value >= iq.min_score:
                    for worker_id in worker_ids:
                        point = IncentivePoint(
                            incentive_id=incentive.id,
                            worker_id=worker_id,
                            answer_id=answer.id,
                            points=iq.points_awarded
                        )
                        db.session.add(point)
                        points_added += 1
    
    db.session.commit()
    return points_added

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            if current_user.role not in roles:
                flash('You do not have permission to access this page.', 'error')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password.', 'error')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    recent_inspections = Inspection.query.order_by(Inspection.date_created.desc()).limit(5).all()
    
    worker_scores = db.session.query(
        User.id, User.full_name, User.photo_url,
        db.func.avg(Inspection.total_score).label('avg_score'),
        db.func.count(InspectionTeam.id).label('inspection_count')
    ).join(InspectionTeam, User.id == InspectionTeam.worker_id)\
     .join(Inspection, InspectionTeam.inspection_id == Inspection.id)\
     .filter(User.role == 'worker')\
     .group_by(User.id)\
     .order_by(db.desc('avg_score'))\
     .all()
    
    question_stats = db.session.query(
        Question.id, Question.text,
        db.func.avg(Answer.score_value).label('avg_score')
    ).join(Answer, Question.id == Answer.question_id)\
     .filter(Question.type != 'text')\
     .group_by(Question.id)\
     .all()
    
    stats = {
        'total_customers': Customer.query.count(),
        'pending_customers': Customer.query.filter_by(status='pending').count(),
        'total_inspections': Inspection.query.count(),
        'total_workers': User.query.filter_by(role='worker').count()
    }
    
    # Get active incentives with top 3 standings
    today = datetime.utcnow().date()
    active_incentives = Incentive.query.filter(
        Incentive.is_active == True,
        Incentive.start_date <= today,
        Incentive.end_date >= today
    ).all()
    
    incentive_standings = []
    for incentive in active_incentives:
        standings = db.session.query(
            User.id, User.full_name, User.photo_url,
            db.func.coalesce(db.func.sum(IncentivePoint.points), 0).label('total_points')
        ).outerjoin(IncentivePoint, db.and_(
            User.id == IncentivePoint.worker_id,
            IncentivePoint.incentive_id == incentive.id
        )).filter(User.role == 'worker')\
         .group_by(User.id, User.full_name, User.photo_url)\
         .order_by(db.desc('total_points'))\
         .limit(3)\
         .all()
        
        image_url = None
        if incentive.image_path:
            image_url = get_signed_read_url(incentive.image_path)
        
        incentive_standings.append({
            'incentive': incentive,
            'top3': standings,
            'image_url': image_url
        })
    
    return render_template('dashboard.html', 
                         recent_inspections=recent_inspections,
                         worker_scores=worker_scores,
                         question_stats=question_stats,
                         stats=stats,
                         incentive_standings=incentive_standings)

@app.route('/admin/users')
@login_required
@role_required('admin')
def admin_users():
    users = User.query.all()
    return render_template('admin/users.html', users=users)

@app.route('/admin/users/add', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_add_user():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        role = request.form.get('role')
        full_name = request.form.get('full_name')
        photo_url = request.form.get('photo_url', '')
        
        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'error')
            return redirect(url_for('admin_add_user'))
        
        user = User(username=username, role=role, full_name=full_name, photo_url=photo_url)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        
        flash('User created successfully!', 'success')
        return redirect(url_for('admin_users'))
    
    return render_template('admin/add_user.html')

@app.route('/admin/users/edit/<int:user_id>', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_edit_user(user_id):
    user = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        user.username = request.form.get('username')
        user.role = request.form.get('role')
        user.full_name = request.form.get('full_name')
        user.photo_url = request.form.get('photo_url', '')
        
        if request.form.get('password'):
            user.set_password(request.form.get('password'))
        
        db.session.commit()
        flash('User updated successfully!', 'success')
        return redirect(url_for('admin_users'))
    
    return render_template('admin/edit_user.html', user=user)

@app.route('/admin/users/delete/<int:user_id>', methods=['POST'])
@login_required
@role_required('admin')
def admin_delete_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash('You cannot delete yourself!', 'error')
        return redirect(url_for('admin_users'))
    
    db.session.delete(user)
    db.session.commit()
    flash('User deleted successfully!', 'success')
    return redirect(url_for('admin_users'))

@app.route('/admin/questions')
@login_required
@role_required('admin')
def admin_questions():
    categories = QuestionCategory.query.order_by(QuestionCategory.display_order).all()
    return render_template('admin/questions.html', categories=categories)

@app.route('/api/questions/reorder', methods=['POST'])
@login_required
@role_required('admin')
def api_reorder_questions():
    data = request.get_json()
    if not data or 'order' not in data:
        return jsonify({'error': 'Invalid data'}), 400
    
    for index, question_id in enumerate(data['order']):
        question = Question.query.get(question_id)
        if question:
            question.display_order = index
    
    db.session.commit()
    return jsonify({'success': True})

@app.route('/admin/questions/add', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_add_question():
    if request.method == 'POST':
        text = request.form.get('text')
        q_type = request.form.get('type')
        weight = int(request.form.get('weight', 1))
        is_active = request.form.get('is_active') == 'on'
        category_id = request.form.get('category_id', type=int)
        
        question = Question(text=text, type=q_type, weight=weight, is_active=is_active, category_id=category_id)
        db.session.add(question)
        db.session.commit()
        
        flash('Vraag succesvol aangemaakt!', 'success')
        return redirect(url_for('admin_questions'))
    
    categories = QuestionCategory.query.order_by(QuestionCategory.display_order).all()
    return render_template('admin/add_question.html', categories=categories)

@app.route('/admin/questions/edit/<int:question_id>', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_edit_question(question_id):
    question = Question.query.get_or_404(question_id)
    
    if request.method == 'POST':
        question.text = request.form.get('text')
        question.type = request.form.get('type')
        question.weight = int(request.form.get('weight', 1))
        question.is_active = request.form.get('is_active') == 'on'
        question.category_id = request.form.get('category_id', type=int)
        
        db.session.commit()
        flash('Vraag succesvol bijgewerkt!', 'success')
        return redirect(url_for('admin_questions'))
    
    categories = QuestionCategory.query.order_by(QuestionCategory.display_order).all()
    return render_template('admin/edit_question.html', question=question, categories=categories)

@app.route('/admin/questions/delete/<int:question_id>', methods=['POST'])
@login_required
@role_required('admin')
def admin_delete_question(question_id):
    question = Question.query.get_or_404(question_id)
    db.session.delete(question)
    db.session.commit()
    flash('Question deleted successfully!', 'success')
    return redirect(url_for('admin_questions'))

@app.route('/admin/incentives')
@login_required
@role_required('admin')
def admin_incentives():
    incentives = Incentive.query.order_by(Incentive.created_at.desc()).all()
    return render_template('admin/incentives.html', incentives=incentives)

@app.route('/admin/incentives/add', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_add_incentive():
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        prize = request.form.get('prize')
        start_date = datetime.strptime(request.form.get('start_date'), '%Y-%m-%d').date()
        end_date = datetime.strptime(request.form.get('end_date'), '%Y-%m-%d').date()
        
        image_path = None
        if 'image' in request.files:
            image = request.files['image']
            if image and image.filename and allowed_file(image.filename):
                filename = secure_filename(image.filename)
                unique_filename = f"incentives/{uuid.uuid4().hex}_{filename}"
                signed_url, object_path = get_signed_upload_url(unique_filename)
                if signed_url and object_path:
                    try:
                        image_content = image.read()
                        upload_response = requests.put(
                            signed_url,
                            data=image_content,
                            headers={'Content-Type': image.content_type or 'image/jpeg'},
                            timeout=30
                        )
                        if upload_response.ok:
                            image_path = object_path
                    except Exception as e:
                        print(f"Error uploading incentive image: {e}")
        
        incentive = Incentive(
            name=name,
            description=description,
            prize=prize,
            image_path=image_path,
            start_date=start_date,
            end_date=end_date,
            is_active=True
        )
        db.session.add(incentive)
        db.session.commit()
        flash('Incentive aangemaakt!', 'success')
        return redirect(url_for('admin_edit_incentive', incentive_id=incentive.id))
    
    return render_template('admin/add_incentive.html')

@app.route('/admin/incentives/edit/<int:incentive_id>', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_edit_incentive(incentive_id):
    incentive = Incentive.query.get_or_404(incentive_id)
    
    if request.method == 'POST':
        incentive.name = request.form.get('name')
        incentive.description = request.form.get('description')
        incentive.prize = request.form.get('prize')
        incentive.start_date = datetime.strptime(request.form.get('start_date'), '%Y-%m-%d').date()
        incentive.end_date = datetime.strptime(request.form.get('end_date'), '%Y-%m-%d').date()
        incentive.is_active = request.form.get('is_active') == 'on'
        
        if 'image' in request.files:
            image = request.files['image']
            if image and image.filename and allowed_file(image.filename):
                filename = secure_filename(image.filename)
                unique_filename = f"incentives/{uuid.uuid4().hex}_{filename}"
                signed_url, object_path = get_signed_upload_url(unique_filename)
                if signed_url and object_path:
                    try:
                        image_content = image.read()
                        upload_response = requests.put(
                            signed_url,
                            data=image_content,
                            headers={'Content-Type': image.content_type or 'image/jpeg'},
                            timeout=30
                        )
                        if upload_response.ok:
                            incentive.image_path = object_path
                    except Exception as e:
                        print(f"Error uploading incentive image: {e}")
        
        db.session.commit()
        flash('Incentive bijgewerkt!', 'success')
        return redirect(url_for('admin_incentives'))
    
    categories = QuestionCategory.query.order_by(QuestionCategory.display_order).all()
    questions = Question.query.filter_by(is_active=True).order_by(Question.display_order).all()
    selected_question_ids = [iq.question_id for iq in incentive.questions]
    
    image_url = None
    if incentive.image_path:
        image_url = get_signed_read_url(incentive.image_path)
    
    return render_template('admin/edit_incentive.html', 
                         incentive=incentive, 
                         categories=categories,
                         questions=questions,
                         selected_question_ids=selected_question_ids,
                         image_url=image_url)

@app.route('/admin/incentives/<int:incentive_id>/questions', methods=['POST'])
@login_required
@role_required('admin')
def admin_incentive_questions(incentive_id):
    incentive = Incentive.query.get_or_404(incentive_id)
    
    IncentiveQuestion.query.filter_by(incentive_id=incentive_id).delete()
    
    question_ids = request.form.getlist('question_ids')
    for qid in question_ids:
        min_score = int(request.form.get(f'min_score_{qid}', 8))
        points = int(request.form.get(f'points_{qid}', 1))
        
        iq = IncentiveQuestion(
            incentive_id=incentive_id,
            question_id=int(qid),
            min_score=min_score,
            points_awarded=points
        )
        db.session.add(iq)
    
    db.session.commit()
    
    points_added = recalculate_incentive_points(incentive)
    flash(f'Incentive vragen bijgewerkt! {points_added} punten toegekend.', 'success')
    return redirect(url_for('admin_edit_incentive', incentive_id=incentive_id))

@app.route('/admin/incentives/<int:incentive_id>/recalculate', methods=['POST'])
@login_required
@role_required('admin')
def admin_recalculate_incentive(incentive_id):
    incentive = Incentive.query.get_or_404(incentive_id)
    points_added = recalculate_incentive_points(incentive)
    flash(f'Punten herberekend! {points_added} punten toegekend.', 'success')
    return redirect(url_for('admin_edit_incentive', incentive_id=incentive_id))

@app.route('/admin/incentives/delete/<int:incentive_id>', methods=['POST'])
@login_required
@role_required('admin')
def admin_delete_incentive(incentive_id):
    incentive = Incentive.query.get_or_404(incentive_id)
    db.session.delete(incentive)
    db.session.commit()
    flash('Incentive verwijderd!', 'success')
    return redirect(url_for('admin_incentives'))

@app.route('/incentive/<int:incentive_id>/race')
@login_required
def incentive_race(incentive_id):
    incentive = Incentive.query.get_or_404(incentive_id)
    
    image_url = None
    if incentive.image_path:
        image_url = get_signed_read_url(incentive.image_path)
    
    worker_points = db.session.query(
        User.id, User.full_name, User.photo_url,
        db.func.coalesce(db.func.sum(IncentivePoint.points), 0).label('total_points')
    ).outerjoin(IncentivePoint, db.and_(
        User.id == IncentivePoint.worker_id,
        IncentivePoint.incentive_id == incentive_id
    )).filter(User.role == 'worker')\
     .group_by(User.id, User.full_name, User.photo_url)\
     .order_by(db.desc('total_points'))\
     .all()
    
    max_points = max([w.total_points for w in worker_points]) if worker_points and worker_points[0].total_points > 0 else 1
    
    return render_template('incentive_race.html', 
                         incentive=incentive, 
                         worker_points=worker_points,
                         max_points=max_points,
                         image_url=image_url)

@app.route('/planner/customers')
@login_required
@role_required('admin', 'planner')
def planner_customers():
    customers = Customer.query.all()
    inspectors = User.query.filter_by(role='inspector').all()
    return render_template('planner/customers.html', customers=customers, inspectors=inspectors)

@app.route('/planner/customers/import', methods=['POST'])
@login_required
@role_required('admin', 'planner')
def planner_import_customers():
    if 'file' not in request.files:
        flash('No file uploaded.', 'error')
        return redirect(url_for('planner_customers'))
    
    file = request.files['file']
    if file.filename == '':
        flash('Geen bestand geselecteerd.', 'error')
        return redirect(url_for('planner_customers'))
    
    if not file.filename.endswith('.csv'):
        flash('Upload alstublieft een CSV bestand.', 'error')
        return redirect(url_for('planner_customers'))
    
    try:
        stream = StringIO(file.stream.read().decode('utf-8'))
        reader = csv.DictReader(stream)
        count = 0
        
        for row in reader:
            name = row.get('Name') or row.get('name', '')
            address = row.get('Address') or row.get('address', '')
            
            if name and address:
                customer = Customer(name=name, address=address, status='pending')
                db.session.add(customer)
                count += 1
        
        db.session.commit()
        flash(f'Successfully imported {count} customers!', 'success')
    except Exception as e:
        flash(f'Error importing CSV: {str(e)}', 'error')
    
    return redirect(url_for('planner_customers'))

@app.route('/planner/customers/add', methods=['POST'])
@login_required
@role_required('admin', 'planner')
def planner_add_customer():
    name = request.form.get('name', '').strip()
    address = request.form.get('address', '').strip()
    phone = request.form.get('phone', '').strip()
    email = request.form.get('email', '').strip()
    notes = request.form.get('notes', '').strip()
    
    if not name or not address:
        flash('Vul zowel naam als adres in.', 'error')
        return redirect(url_for('planner_customers'))
    
    customer = Customer(name=name, address=address, phone=phone or None, email=email or None, notes=notes or None, status='pending')
    db.session.add(customer)
    db.session.commit()
    
    flash(f'Klant "{name}" is toegevoegd!', 'success')
    return redirect(url_for('planner_customers'))

@app.route('/planner/customers/edit/<int:customer_id>', methods=['POST'])
@login_required
@role_required('admin', 'planner')
def planner_edit_customer(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    
    customer.name = request.form.get('name', '').strip()
    customer.address = request.form.get('address', '').strip()
    customer.phone = request.form.get('phone', '').strip() or None
    customer.email = request.form.get('email', '').strip() or None
    customer.notes = request.form.get('notes', '').strip() or None
    
    if not customer.name or not customer.address:
        flash('Vul zowel naam als adres in.', 'error')
        return redirect(url_for('planner_customers'))
    
    db.session.commit()
    flash(f'Klant "{customer.name}" is bijgewerkt!', 'success')
    return redirect(url_for('planner_customers'))

@app.route('/api/customers/<int:customer_id>')
@login_required
@role_required('admin', 'planner')
def api_get_customer(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    return {
        'id': customer.id,
        'name': customer.name,
        'address': customer.address,
        'phone': customer.phone or '',
        'email': customer.email or '',
        'notes': customer.notes or '',
        'status': customer.status
    }

@app.route('/planner/customers/assign', methods=['POST'])
@login_required
@role_required('admin', 'planner')
def planner_assign_customer():
    customer_id = request.form.get('customer_id')
    inspector_id = request.form.get('inspector_id')
    
    customer = Customer.query.get_or_404(customer_id)
    customer.assigned_inspector_id = inspector_id
    customer.status = 'assigned'
    db.session.commit()
    
    flash('Customer assigned to inspector successfully!', 'success')
    return redirect(url_for('planner_customers'))

@app.route('/planner/customers/bulk-delete', methods=['POST'])
@login_required
@role_required('admin', 'planner')
def planner_bulk_delete_customers():
    customer_ids = request.form.getlist('customer_ids')
    
    if not customer_ids:
        flash('Geen klanten geselecteerd.', 'error')
        return redirect(url_for('planner_customers'))
    
    deleted_count = 0
    for cid in customer_ids:
        customer = Customer.query.get(int(cid))
        if customer:
            for inspection in customer.inspections:
                Answer.query.filter_by(inspection_id=inspection.id).delete()
                InspectionTeam.query.filter_by(inspection_id=inspection.id).delete()
                db.session.delete(inspection)
            db.session.delete(customer)
            deleted_count += 1
    
    db.session.commit()
    flash(f'{deleted_count} klant(en) verwijderd!', 'success')
    return redirect(url_for('planner_customers'))

@app.route('/inspector/tasks')
@login_required
@role_required('admin', 'inspector')
def inspector_tasks():
    if current_user.role == 'admin':
        tasks = Customer.query.filter_by(status='assigned').all()
    else:
        tasks = Customer.query.filter_by(assigned_inspector_id=current_user.id, status='assigned').all()
    return render_template('inspector/tasks.html', tasks=tasks)

@app.route('/inspector/inspect/<int:customer_id>', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'inspector')
def inspector_inspect(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    categories = QuestionCategory.query.order_by(QuestionCategory.display_order).all()
    workers = User.query.filter_by(role='worker').all()
    
    if request.method == 'POST':
        worker_ids = request.form.getlist('workers')
        selected_categories = request.form.getlist('categories')
        
        if not worker_ids:
            flash('Selecteer alstublieft ten minste één medewerker.', 'error')
            return redirect(url_for('inspector_inspect', customer_id=customer_id))
        
        if not selected_categories:
            flash('Selecteer alstublieft ten minste één thema.', 'error')
            return redirect(url_for('inspector_inspect', customer_id=customer_id))
        
        inspection = Inspection(
            customer_id=customer_id,
            inspector_id=current_user.id
        )
        db.session.add(inspection)
        db.session.flush()
        
        total_score = 0
        max_score = 0
        
        # Get all active questions from selected categories
        questions = Question.query.filter(
            Question.is_active == True,
            Question.category_id.in_([int(c) for c in selected_categories])
        ).order_by(Question.display_order).all()
        
        for question in questions:
            comment = request.form.get(f'comment_{question.id}', '').strip()
            
            if question.type == 'scale_1_10':
                score_val = request.form.get(f'question_{question.id}')
                score = int(score_val) if score_val else 0
                answer = Answer(
                    inspection_id=inspection.id,
                    question_id=question.id,
                    score_value=score,
                    comment=comment
                )
                total_score += score * question.weight
                max_score += 10 * question.weight
            elif question.type == 'boolean':
                score = 10 if request.form.get(f'question_{question.id}') == 'yes' else 0
                answer = Answer(
                    inspection_id=inspection.id,
                    question_id=question.id,
                    score_value=score,
                    comment=comment
                )
                total_score += score * question.weight
                max_score += 10 * question.weight
            else:
                answer = Answer(
                    inspection_id=inspection.id,
                    question_id=question.id,
                    text_value=request.form.get(f'question_{question.id}', ''),
                    comment=comment
                )
            
            db.session.add(answer)
            db.session.flush()
            
            # Handle per-answer photos
            answer_photos = request.files.getlist(f'photos_{question.id}')
            for photo in answer_photos:
                if photo and photo.filename and allowed_file(photo.filename):
                    filename = secure_filename(photo.filename)
                    unique_filename = f"{uuid.uuid4().hex}_{filename}"
                    
                    signed_url, object_path = get_signed_upload_url(unique_filename)
                    
                    if signed_url and object_path:
                        try:
                            photo_content = photo.read()
                            upload_response = requests.put(
                                signed_url,
                                data=photo_content,
                                headers={'Content-Type': photo.content_type or 'image/jpeg'},
                                timeout=30
                            )
                            if upload_response.ok:
                                answer_photo = AnswerPhoto(
                                    answer_id=answer.id,
                                    filename=unique_filename,
                                    original_name=filename,
                                    object_path=object_path,
                                    content_type=photo.content_type
                                )
                                db.session.add(answer_photo)
                        except Exception as e:
                            print(f"Error uploading photo: {e}")
        
        if max_score > 0:
            inspection.total_score = (total_score / max_score) * 100
        
        for worker_id in worker_ids:
            team_member = InspectionTeam(
                inspection_id=inspection.id,
                worker_id=int(worker_id)
            )
            db.session.add(team_member)
        
        customer.status = 'inspected'
        
        # Calculate incentive points for workers
        today = datetime.utcnow().date()
        active_incentives = Incentive.query.filter(
            Incentive.is_active == True,
            Incentive.start_date <= today,
            Incentive.end_date >= today
        ).all()
        
        answers_for_points = Answer.query.filter_by(inspection_id=inspection.id).all()
        
        for incentive in active_incentives:
            incentive_question_map = {iq.question_id: iq for iq in incentive.questions}
            
            for answer in answers_for_points:
                if answer.question_id in incentive_question_map:
                    iq = incentive_question_map[answer.question_id]
                    if answer.score_value is not None and answer.score_value >= iq.min_score:
                        for worker_id in worker_ids:
                            existing = IncentivePoint.query.filter_by(
                                incentive_id=incentive.id,
                                worker_id=int(worker_id),
                                answer_id=answer.id
                            ).first()
                            if not existing:
                                point = IncentivePoint(
                                    incentive_id=incentive.id,
                                    worker_id=int(worker_id),
                                    answer_id=answer.id,
                                    points=iq.points_awarded
                                )
                                db.session.add(point)
        
        db.session.commit()
        
        flash('Inspectie succesvol opgeslagen!', 'success')
        return redirect(url_for('inspector_completed'))
    
    return render_template('inspector/inspect.html', customer=customer, categories=categories, workers=workers)

@app.route('/inspector/completed')
@login_required
@role_required('admin', 'inspector')
def inspector_completed():
    search = request.args.get('search', '').strip()
    location = request.args.get('location', '').strip()
    
    query = Inspection.query.join(Customer)
    
    if current_user.role != 'admin':
        query = query.filter(Inspection.inspector_id == current_user.id)
    
    if search:
        query = query.filter(Customer.name.ilike(f'%{search}%'))
    
    if location:
        query = query.filter(Customer.address.ilike(f'%{location}%'))
    
    inspections = query.order_by(Inspection.date_created.desc()).all()
    
    locations = db.session.query(Customer.address).join(Inspection).distinct().all()
    unique_locations = set()
    for loc in locations:
        parts = loc[0].split(',')
        if len(parts) > 1:
            unique_locations.add(parts[-1].strip())
        else:
            unique_locations.add(parts[0].strip())
    
    return render_template('inspector/completed.html', inspections=inspections, locations=sorted(unique_locations), search=search, selected_location=location)

@app.route('/inspector/inspection/<int:inspection_id>')
@login_required
@role_required('admin', 'inspector')
def inspector_view_inspection(inspection_id):
    inspection = Inspection.query.get_or_404(inspection_id)
    
    if current_user.role != 'admin' and inspection.inspector_id != current_user.id:
        flash('Geen toegang tot deze inspectie.', 'error')
        return redirect(url_for('inspector_completed'))
    
    answers = Answer.query.filter_by(inspection_id=inspection_id).all()
    team_members = InspectionTeam.query.filter_by(inspection_id=inspection_id).all()
    
    # Get signed URLs for inspection-level photos (legacy)
    photos_with_urls = []
    for photo in inspection.photos:
        if photo.object_path:
            signed_url = get_signed_read_url(photo.object_path)
            photos_with_urls.append({
                'id': photo.id,
                'original_name': photo.original_name,
                'url': signed_url,
                'uploaded_at': photo.uploaded_at
            })
    
    # Get signed URLs for answer photos
    answer_photos = {}
    for answer in answers:
        answer_photos[answer.id] = []
        for photo in answer.photos:
            if photo.object_path:
                signed_url = get_signed_read_url(photo.object_path)
                if signed_url:
                    answer_photos[answer.id].append({
                        'id': photo.id,
                        'original_name': photo.original_name,
                        'url': signed_url
                    })
    
    return render_template('inspector/view_inspection.html', inspection=inspection, answers=answers, team_members=team_members, photos=photos_with_urls, answer_photos=answer_photos)

@app.route('/leaderboard')
@login_required
def leaderboard():
    worker_scores = db.session.query(
        User.id, User.full_name, User.photo_url,
        db.func.avg(Inspection.total_score).label('avg_score'),
        db.func.count(InspectionTeam.id).label('inspection_count')
    ).join(InspectionTeam, User.id == InspectionTeam.worker_id)\
     .join(Inspection, InspectionTeam.inspection_id == Inspection.id)\
     .filter(User.role == 'worker')\
     .group_by(User.id)\
     .order_by(db.desc('avg_score'))\
     .all()
    
    return render_template('leaderboard.html', worker_scores=worker_scores)

@app.route('/api/dashboard-stats')
@login_required
def api_dashboard_stats():
    worker_id = request.args.get('worker_id', type=int)
    
    if worker_id:
        question_stats = db.session.query(
            Question.text,
            db.func.avg(Answer.score_value).label('avg_score')
        ).join(Answer, Question.id == Answer.question_id)\
         .join(Inspection, Answer.inspection_id == Inspection.id)\
         .join(InspectionTeam, Inspection.id == InspectionTeam.inspection_id)\
         .filter(Question.type != 'text')\
         .filter(InspectionTeam.worker_id == worker_id)\
         .group_by(Question.id)\
         .all()
    else:
        question_stats = db.session.query(
            Question.text,
            db.func.avg(Answer.score_value).label('avg_score')
        ).join(Answer, Question.id == Answer.question_id)\
         .filter(Question.type != 'text')\
         .group_by(Question.id)\
         .all()
    
    return jsonify({
        'labels': [q.text[:30] for q in question_stats],
        'data': [round(q.avg_score or 0, 1) for q in question_stats]
    })

@app.route('/api/workers')
@login_required
def api_workers():
    workers = User.query.filter_by(role='worker').all()
    return jsonify([{'id': w.id, 'name': w.full_name} for w in workers])

def seed_data():
    if User.query.count() > 0:
        return
    
    import random
    from datetime import timedelta
    
    admin = User(username='admin', role='admin', full_name='Administrator')
    admin.set_password('admin123')
    
    planner = User(username='gerda', role='planner', full_name='Gerda Planner', 
                   photo_url='https://ui-avatars.com/api/?name=Gerda+Planner&background=6366f1&color=fff')
    planner.set_password('gerda123')
    
    inspector1 = User(username='inspector1', role='inspector', full_name='Jan de Vries',
                      photo_url='https://ui-avatars.com/api/?name=Jan+de+Vries&background=10b981&color=fff')
    inspector1.set_password('inspect123')
    
    inspector2 = User(username='inspector2', role='inspector', full_name='Pieter Bakker',
                      photo_url='https://ui-avatars.com/api/?name=Pieter+Bakker&background=10b981&color=fff')
    inspector2.set_password('inspect123')
    
    workers = [
        User(username='worker_a', role='worker', full_name='Marco Jansen',
             photo_url='https://ui-avatars.com/api/?name=Marco+Jansen&background=f59e0b&color=fff'),
        User(username='worker_b', role='worker', full_name='Thomas van Dijk',
             photo_url='https://ui-avatars.com/api/?name=Thomas+van+Dijk&background=3b82f6&color=fff'),
        User(username='worker_c', role='worker', full_name='Erik Visser',
             photo_url='https://ui-avatars.com/api/?name=Erik+Visser&background=ef4444&color=fff'),
        User(username='worker_d', role='worker', full_name='Kees de Boer',
             photo_url='https://ui-avatars.com/api/?name=Kees+de+Boer&background=8b5cf6&color=fff'),
        User(username='worker_e', role='worker', full_name='Willem Smit',
             photo_url='https://ui-avatars.com/api/?name=Willem+Smit&background=ec4899&color=fff'),
        User(username='worker_f', role='worker', full_name='Henk Mulder',
             photo_url='https://ui-avatars.com/api/?name=Henk+Mulder&background=14b8a6&color=fff')
    ]
    for w in workers:
        w.set_password('worker123')
    
    questions = [
        Question(text='Technische Kwaliteit Isolatie', type='scale_1_10', weight=3, is_active=True),
        Question(text='Netheid Werkplek', type='scale_1_10', weight=2, is_active=True),
        Question(text='Veiligheidsvoorschriften Nageleefd', type='boolean', weight=3, is_active=True),
        Question(text='Materiaalgebruik Efficientie', type='scale_1_10', weight=2, is_active=True),
        Question(text='Aanvullende Opmerkingen', type='text', weight=0, is_active=True)
    ]
    
    customers_inspected = [
        Customer(name='Fam. De Jong', address='Kerkstraat 15, Amsterdam', status='inspected'),
        Customer(name='Fam. Pietersen', address='Dorpsweg 42, Rotterdam', status='inspected'),
        Customer(name='Fam. Van den Berg', address='Hoofdstraat 8, Utrecht', status='inspected'),
        Customer(name='Fam. Vermeer', address='Molenweg 23, Den Haag', status='inspected'),
        Customer(name='Fam. Bos', address='Stationsstraat 67, Eindhoven', status='inspected'),
        Customer(name='Fam. Dijkstra', address='Parkweg 12, Groningen', status='inspected'),
        Customer(name='Fam. Hendriks', address='Laan van Meerdervoort 89, Den Haag', status='inspected'),
        Customer(name='Fam. Willems', address='Bergstraat 34, Maastricht', status='inspected'),
        Customer(name='Fam. Kuiper', address='Zeeweg 56, Haarlem', status='inspected'),
        Customer(name='Fam. Dekker', address='Bosweg 78, Arnhem', status='inspected')
    ]
    
    customers_pending = [
        Customer(name='Fam. Van Leeuwen', address='Tulpenstraat 11, Leiden', status='pending'),
        Customer(name='Fam. Brouwer', address='Rozenweg 22, Delft', status='pending'),
        Customer(name='Fam. Meijer', address='Eikenlaan 33, Amersfoort', status='pending'),
        Customer(name='Fam. Huisman', address='Berkstraat 44, Tilburg', status='pending'),
        Customer(name='Fam. Peeters', address='Wilgenlaan 55, Breda', status='pending')
    ]
    
    db.session.add(admin)
    db.session.add(planner)
    db.session.add(inspector1)
    db.session.add(inspector2)
    for w in workers:
        db.session.add(w)
    for q in questions:
        db.session.add(q)
    for c in customers_inspected:
        db.session.add(c)
    for c in customers_pending:
        db.session.add(c)
    
    db.session.commit()
    
    all_workers = User.query.filter_by(role='worker').all()
    all_questions = Question.query.all()
    inspectors = [inspector1, inspector2]
    
    inspection_data = [
        {'customer_idx': 0, 'workers': [0, 1], 'scores': [9, 8, True, 9], 'inspector': 0, 'days_ago': 14},
        {'customer_idx': 1, 'workers': [2, 3], 'scores': [7, 6, True, 7], 'inspector': 1, 'days_ago': 12},
        {'customer_idx': 2, 'workers': [0, 2], 'scores': [8, 9, True, 8], 'inspector': 0, 'days_ago': 10},
        {'customer_idx': 3, 'workers': [1, 4], 'scores': [6, 5, False, 6], 'inspector': 1, 'days_ago': 9},
        {'customer_idx': 4, 'workers': [3, 5], 'scores': [9, 9, True, 10], 'inspector': 0, 'days_ago': 7},
        {'customer_idx': 5, 'workers': [0, 5], 'scores': [8, 7, True, 8], 'inspector': 1, 'days_ago': 5},
        {'customer_idx': 6, 'workers': [1, 2], 'scores': [7, 8, True, 7], 'inspector': 0, 'days_ago': 4},
        {'customer_idx': 7, 'workers': [4, 5], 'scores': [5, 4, False, 5], 'inspector': 1, 'days_ago': 3},
        {'customer_idx': 8, 'workers': [0, 3], 'scores': [10, 9, True, 9], 'inspector': 0, 'days_ago': 2},
        {'customer_idx': 9, 'workers': [2, 4], 'scores': [8, 8, True, 8], 'inspector': 1, 'days_ago': 1}
    ]
    
    comments = [
        'Uitstekend werk, zeer tevreden klant.',
        'Netjes afgewerkt, kleine verbeterpunten besproken.',
        'Professioneel uitgevoerd.',
        'Materiaal kon efficienter gebruikt worden.',
        'Topkwaliteit, klant zeer tevreden!',
        'Goed werk, op tijd afgerond.',
        'Prima resultaat.',
        'Enkele punten voor verbetering vatbaar.',
        'Perfecte isolatie, vakkundig werk.',
        'Goede teamwork, nette afwerking.'
    ]
    
    for idx, data in enumerate(inspection_data):
        customer = customers_inspected[data['customer_idx']]
        customer.assigned_inspector_id = inspectors[data['inspector']].id
        
        total_score = 0
        max_score = 0
        
        inspection = Inspection(
            customer_id=customer.id,
            inspector_id=inspectors[data['inspector']].id,
            date_created=datetime.utcnow() - timedelta(days=data['days_ago'])
        )
        db.session.add(inspection)
        db.session.flush()
        
        score_idx = 0
        for q in all_questions:
            if q.type == 'scale_1_10':
                score = data['scores'][score_idx]
                answer = Answer(inspection_id=inspection.id, question_id=q.id, score_value=score)
                total_score += score * q.weight
                max_score += 10 * q.weight
                score_idx += 1
            elif q.type == 'boolean':
                is_yes = data['scores'][score_idx]
                score = 10 if is_yes else 0
                answer = Answer(inspection_id=inspection.id, question_id=q.id, score_value=score)
                total_score += score * q.weight
                max_score += 10 * q.weight
                score_idx += 1
            else:
                answer = Answer(inspection_id=inspection.id, question_id=q.id, text_value=comments[idx])
            db.session.add(answer)
        
        if max_score > 0:
            inspection.total_score = (total_score / max_score) * 100
        
        for worker_idx in data['workers']:
            team_member = InspectionTeam(inspection_id=inspection.id, worker_id=all_workers[worker_idx].id)
            db.session.add(team_member)
    
    db.session.commit()
    print("Seed data with 6 workers and 10 completed inspections created successfully!")

def migrate_database():
    """Safely add new columns to existing tables without losing data"""
    from sqlalchemy import text, inspect
    
    inspector = inspect(db.engine)
    
    # Add category_id to question table if not exists
    if 'question' in inspector.get_table_names():
        columns = [col['name'] for col in inspector.get_columns('question')]
        if 'category_id' not in columns:
            try:
                db.session.execute(text('ALTER TABLE question ADD COLUMN category_id INTEGER REFERENCES question_category(id)'))
                db.session.commit()
                print("Added category_id column to question table")
            except Exception as e:
                db.session.rollback()
                print(f"Category_id column may already exist: {e}")
    
    # Add comment to answer table if not exists
    if 'answer' in inspector.get_table_names():
        columns = [col['name'] for col in inspector.get_columns('answer')]
        if 'comment' not in columns:
            try:
                db.session.execute(text('ALTER TABLE answer ADD COLUMN comment TEXT'))
                db.session.commit()
                print("Added comment column to answer table")
            except Exception as e:
                db.session.rollback()
                print(f"Comment column may already exist: {e}")

def seed_categories():
    """Create default question categories (themes)"""
    if QuestionCategory.query.count() > 0:
        return
    
    categories = [
        {'name': 'Algemeen', 'display_order': 0},
        {'name': 'Voegwerken', 'display_order': 1},
        {'name': 'Bodemisolatie', 'display_order': 2},
        {'name': 'Dakisolatie', 'display_order': 3},
        {'name': 'Vloerisolatie', 'display_order': 4},
        {'name': 'Spouwisolatie', 'display_order': 5},
        {'name': 'Timmerwerken', 'display_order': 6},
    ]
    
    for cat_data in categories:
        category = QuestionCategory(**cat_data)
        db.session.add(category)
    
    db.session.commit()
    print("Question categories created successfully!")
    
    # Assign existing questions without category to 'Algemeen'
    algemeen = QuestionCategory.query.filter_by(name='Algemeen').first()
    if algemeen:
        Question.query.filter(Question.category_id == None).update({'category_id': algemeen.id})
        db.session.commit()
        print("Existing questions assigned to 'Algemeen' category")

with app.app_context():
    db.create_all()
    migrate_database()
    seed_categories()
    if os.environ.get('DISABLE_SEED') != 'true':
        seed_data()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
