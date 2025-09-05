from flask import Flask, render_template, redirect, url_for, request, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, login_required, logout_user, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os

# ----- App Setup -----
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///data.db'
app.config['SECRET_KEY'] = 'secret'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5MB max file size

# create upload folder if it doesn't exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db = SQLAlchemy(app)

# ----- Flask-Login -----
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# ----- Models -----
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(50), nullable=False)

class Issue(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(50), default="Pending")
    resolver_remark = db.Column(db.Text)
    image = db.Column(db.String(200))  # <-- image path
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

# ----- User Loader -----
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ---------------- ROUTES ----------------

# Dashboard
@app.route('/')
@login_required
def dashboard():
    if current_user.role == 'resolver':
        # show only unresolved issues
        issues = Issue.query.filter(Issue.status != "Resolved").all()
    else:
        issues = Issue.query.filter_by(user_id=current_user.id).all()
    return render_template('dashboard.html', issues=issues)

# Register
@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = generate_password_hash(request.form['password'], method='pbkdf2:sha256', salt_length=8)
        role = request.form.get('role', 'user')

        # Check if username already exists
        if User.query.filter_by(username=username).first():
            flash('Username already exists. Please choose another.')
            return redirect(url_for('register'))

        user = User(username=username, password=password, role=role)
        db.session.add(user)
        db.session.commit()
        flash('Registration successful! Please login.')
        return redirect(url_for('login'))
    return render_template('register.html')

# Login
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password')
            return redirect(url_for('login'))

    return render_template('login.html')

# Logout
@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# Report Issue
@app.route('/report', methods=['GET','POST'])
@login_required
def report_issue():
    if request.method == 'POST':
        title = request.form['title']
        desc = request.form['description']
        file = request.files.get('image')
        filename = None
        if file:
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        issue = Issue(title=title, description=desc, user_id=current_user.id, image=filename)
        db.session.add(issue)
        db.session.commit()
        flash('Issue reported successfully!')
        return redirect(url_for('dashboard'))
    return render_template('report_issue.html')

# View / Update Issue
@app.route('/issue/<int:id>', methods=['GET','POST'])
@login_required
def view_issue(id):
    issue = Issue.query.get_or_404(id)
    if request.method == 'POST' and current_user.role == 'resolver':
        issue.resolver_remark = request.form['remark']
        issue.status = request.form['status']
        db.session.commit()
        flash('Issue updated successfully!')
        return redirect(url_for('dashboard'))
    return render_template('view_issue.html', issue=issue)

# ---------------- RUN APP ----------------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
