import os
from flask import Flask, render_template, redirect, url_for, request, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from functools import wraps
import csv
from io import StringIO

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///quality_control.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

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
    status = db.Column(db.String(20), default='pending')  # pending, assigned, inspected
    assigned_inspector_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    
    inspections = db.relationship('Inspection', backref='customer', lazy=True)

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.String(256), nullable=False)
    type = db.Column(db.String(20), nullable=False)  # scale_1_10, boolean, text
    weight = db.Column(db.Integer, default=1)
    is_active = db.Column(db.Boolean, default=True)
    
    answers = db.relationship('Answer', backref='question', lazy=True)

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
    
    return render_template('dashboard.html', 
                         recent_inspections=recent_inspections,
                         worker_scores=worker_scores,
                         question_stats=question_stats,
                         stats=stats)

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
    questions = Question.query.all()
    return render_template('admin/questions.html', questions=questions)

@app.route('/admin/questions/add', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_add_question():
    if request.method == 'POST':
        text = request.form.get('text')
        q_type = request.form.get('type')
        weight = int(request.form.get('weight', 1))
        is_active = request.form.get('is_active') == 'on'
        
        question = Question(text=text, type=q_type, weight=weight, is_active=is_active)
        db.session.add(question)
        db.session.commit()
        
        flash('Question created successfully!', 'success')
        return redirect(url_for('admin_questions'))
    
    return render_template('admin/add_question.html')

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
        
        db.session.commit()
        flash('Question updated successfully!', 'success')
        return redirect(url_for('admin_questions'))
    
    return render_template('admin/edit_question.html', question=question)

@app.route('/admin/questions/delete/<int:question_id>', methods=['POST'])
@login_required
@role_required('admin')
def admin_delete_question(question_id):
    question = Question.query.get_or_404(question_id)
    db.session.delete(question)
    db.session.commit()
    flash('Question deleted successfully!', 'success')
    return redirect(url_for('admin_questions'))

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
        flash('No file selected.', 'error')
        return redirect(url_for('planner_customers'))
    
    if not file.filename.endswith('.csv'):
        flash('Please upload a CSV file.', 'error')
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
    questions = Question.query.filter_by(is_active=True).all()
    workers = User.query.filter_by(role='worker').all()
    
    if request.method == 'POST':
        worker_ids = request.form.getlist('workers')
        
        if not worker_ids:
            flash('Please select at least one worker.', 'error')
            return redirect(url_for('inspector_inspect', customer_id=customer_id))
        
        inspection = Inspection(
            customer_id=customer_id,
            inspector_id=current_user.id
        )
        db.session.add(inspection)
        db.session.flush()
        
        total_score = 0
        max_score = 0
        
        for question in questions:
            if question.type == 'scale_1_10':
                score = int(request.form.get(f'question_{question.id}', 0))
                answer = Answer(
                    inspection_id=inspection.id,
                    question_id=question.id,
                    score_value=score
                )
                total_score += score * question.weight
                max_score += 10 * question.weight
            elif question.type == 'boolean':
                score = 10 if request.form.get(f'question_{question.id}') == 'yes' else 0
                answer = Answer(
                    inspection_id=inspection.id,
                    question_id=question.id,
                    score_value=score
                )
                total_score += score * question.weight
                max_score += 10 * question.weight
            else:
                answer = Answer(
                    inspection_id=inspection.id,
                    question_id=question.id,
                    text_value=request.form.get(f'question_{question.id}', '')
                )
            
            db.session.add(answer)
        
        if max_score > 0:
            inspection.total_score = (total_score / max_score) * 100
        
        for worker_id in worker_ids:
            team_member = InspectionTeam(
                inspection_id=inspection.id,
                worker_id=int(worker_id)
            )
            db.session.add(team_member)
        
        customer.status = 'inspected'
        db.session.commit()
        
        flash('Inspection submitted successfully!', 'success')
        return redirect(url_for('inspector_tasks'))
    
    return render_template('inspector/inspect.html', customer=customer, questions=questions, workers=workers)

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

@app.route('/team-analysis')
@login_required
@role_required('admin', 'planner', 'inspector')
def team_analysis():
    team_combinations = db.session.query(
        db.func.group_concat(User.full_name).label('team_names'),
        db.func.avg(Inspection.total_score).label('avg_score'),
        db.func.count(Inspection.id).label('inspection_count')
    ).select_from(InspectionTeam)\
     .join(User, InspectionTeam.worker_id == User.id)\
     .join(Inspection, InspectionTeam.inspection_id == Inspection.id)\
     .group_by(InspectionTeam.inspection_id)\
     .subquery()
    
    teams = db.session.query(
        team_combinations.c.team_names,
        db.func.avg(team_combinations.c.avg_score).label('avg_score'),
        db.func.sum(team_combinations.c.inspection_count).label('total_inspections')
    ).group_by(team_combinations.c.team_names)\
     .order_by(db.desc('avg_score'))\
     .all()
    
    return render_template('team_analysis.html', teams=teams)

@app.route('/api/dashboard-stats')
@login_required
def api_dashboard_stats():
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

def seed_data():
    if User.query.count() > 0:
        return
    
    admin = User(username='admin', role='admin', full_name='Administrator')
    admin.set_password('admin123')
    
    planner = User(username='gerda', role='planner', full_name='Gerda Planner', 
                   photo_url='https://ui-avatars.com/api/?name=Gerda+Planner&background=6366f1&color=fff')
    planner.set_password('gerda123')
    
    inspector1 = User(username='inspector1', role='inspector', full_name='John Inspector',
                      photo_url='https://ui-avatars.com/api/?name=John+Inspector&background=10b981&color=fff')
    inspector1.set_password('inspect123')
    
    inspector2 = User(username='inspector2', role='inspector', full_name='Sarah Inspector',
                      photo_url='https://ui-avatars.com/api/?name=Sarah+Inspector&background=10b981&color=fff')
    inspector2.set_password('inspect123')
    
    workers = [
        User(username='worker_a', role='worker', full_name='Alex Worker',
             photo_url='https://ui-avatars.com/api/?name=Alex+Worker&background=f59e0b&color=fff'),
        User(username='worker_b', role='worker', full_name='Bob Worker',
             photo_url='https://ui-avatars.com/api/?name=Bob+Worker&background=f59e0b&color=fff'),
        User(username='worker_c', role='worker', full_name='Carol Worker',
             photo_url='https://ui-avatars.com/api/?name=Carol+Worker&background=f59e0b&color=fff'),
        User(username='worker_d', role='worker', full_name='David Worker',
             photo_url='https://ui-avatars.com/api/?name=David+Worker&background=f59e0b&color=fff')
    ]
    for w in workers:
        w.set_password('worker123')
    
    questions = [
        Question(text='Technical Quality of Insulation', type='scale_1_10', weight=3, is_active=True),
        Question(text='Cleanliness of Work Area', type='scale_1_10', weight=2, is_active=True),
        Question(text='Safety Compliance', type='boolean', weight=3, is_active=True),
        Question(text='Material Usage Efficiency', type='scale_1_10', weight=2, is_active=True),
        Question(text='Additional Comments', type='text', weight=0, is_active=True)
    ]
    
    customers = [
        Customer(name='Smith Residence', address='123 Oak Street, Springfield', status='pending'),
        Customer(name='Johnson Family', address='456 Maple Avenue, Riverside', status='pending'),
        Customer(name='Williams House', address='789 Pine Road, Lakewood', status='pending'),
        Customer(name='Brown Estate', address='321 Elm Boulevard, Hillside', status='pending'),
        Customer(name='Davis Property', address='654 Cedar Lane, Greenfield', status='pending'),
        Customer(name='Miller Home', address='987 Birch Court, Oakdale', status='pending'),
        Customer(name='Wilson Residence', address='147 Spruce Drive, Meadowbrook', status='pending'),
        Customer(name='Moore Family', address='258 Willow Way, Sunnyvale', status='pending'),
        Customer(name='Taylor House', address='369 Aspen Circle, Fairview', status='pending'),
        Customer(name='Anderson Property', address='741 Redwood Path, Clearwater', status='pending')
    ]
    
    db.session.add(admin)
    db.session.add(planner)
    db.session.add(inspector1)
    db.session.add(inspector2)
    for w in workers:
        db.session.add(w)
    for q in questions:
        db.session.add(q)
    for c in customers:
        db.session.add(c)
    
    db.session.commit()
    print("Seed data created successfully!")

with app.app_context():
    db.create_all()
    seed_data()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
