from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, login_user, logout_user, login_required, current_user, UserMixin
from datetime import datetime
import pytz, os, uuid, shutil
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['SECRET_KEY']                     = 'image-immunizer-secret-key-2024'
app.config['SQLALCHEMY_DATABASE_URI']        = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['MAX_CONTENT_LENGTH']             = 10 * 1024 * 1024

db            = SQLAlchemy(app)
bcrypt        = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view             = 'login'
login_manager.login_message          = 'Please login first.'
login_manager.login_message_category = 'warning'

IST = pytz.timezone('Asia/Kolkata')

def now_ist():
    return datetime.now(IST).replace(tzinfo=None)

class User(db.Model, UserMixin):
    id            = db.Column(db.Integer, primary_key=True)
    username      = db.Column(db.String(80),  unique=True, nullable=False)
    email         = db.Column(db.String(120), unique=True, nullable=False)
    password      = db.Column(db.String(200), nullable=False)
    is_admin      = db.Column(db.Boolean, default=False)
    created_at    = db.Column(db.DateTime, default=now_ist)
    posts         = db.relationship('Post',         backref='author',    lazy=True)
    notifications = db.relationship('Notification', backref='recipient', lazy=True)

class Post(db.Model):
    id                = db.Column(db.Integer, primary_key=True)
    user_id           = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    caption           = db.Column(db.String(300), default='')
    original_image    = db.Column(db.String(200), nullable=False)
    vaccinated_image  = db.Column(db.String(200), nullable=True)
    edge_map          = db.Column(db.String(200), nullable=True)
    shared_image      = db.Column(db.String(200), nullable=True)
    tamper_mask       = db.Column(db.String(200), nullable=True)
    highlighted_image = db.Column(db.String(200), nullable=True)
    recovered_image   = db.Column(db.String(200), nullable=True)
    is_vaccinated     = db.Column(db.Boolean, default=False)
    is_tampered       = db.Column(db.Boolean, default=False)
    attack_type       = db.Column(db.String(50),  default='None')
    tamper_percent    = db.Column(db.Float,  nullable=True)
    psnr_value        = db.Column(db.Float,  nullable=True)
    recovery_quality  = db.Column(db.Float,  nullable=True)
    timestamp         = db.Column(db.DateTime, default=now_ist)

class Notification(db.Model):
    id        = db.Column(db.Integer, primary_key=True)
    user_id   = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    message   = db.Column(db.String(300), nullable=False)
    is_read   = db.Column(db.Boolean, default=False)
    timestamp = db.Column(db.DateTime, default=now_ist)

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def get_upload_folder():
    path = os.path.join(app.root_path, 'static', 'uploads')
    os.makedirs(path, exist_ok=True)
    return path

# ── Routes ─────────────────────────────────────────────────────

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('feed'))
    return redirect(url_for('signup'))

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for('feed'))
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email    = request.form.get('email',    '').strip()
        password = request.form.get('password', '')
        confirm  = request.form.get('confirm',  '')
        error = None
        if not username or not email or not password:
            error = 'All fields are required.'
        elif password != confirm:
            error = 'Passwords do not match.'
        elif len(password) < 6:
            error = 'Password must be at least 6 characters.'
        elif User.query.filter_by(username=username).first():
            error = 'Username already taken.'
        elif User.query.filter_by(email=email).first():
            error = 'Email already registered.'
        if error:
            flash(error, 'danger')
            return render_template('signup.html')
        hashed = bcrypt.generate_password_hash(password).decode('utf-8')
        # First user is admin
        is_admin = User.query.count() == 0
        db.session.add(User(username=username, email=email,
                            password=hashed, is_admin=is_admin))
        db.session.commit()
        flash('Account created! Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('feed'))
    if request.method == 'POST':
        email    = request.form.get('email',    '').strip()
        password = request.form.get('password', '')
        remember = request.form.get('remember') == 'on'
        user = User.query.filter_by(email=email).first()
        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user, remember=remember)
            flash(f'Welcome back, {user.username}! 👋', 'success')
            return redirect(url_for('feed'))
        flash('Invalid email or password.', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('login'))

@app.route('/feed')
@login_required
def feed():
    posts        = Post.query.order_by(Post.timestamp.desc()).all()
    unread_count = Notification.query.filter_by(
        user_id=current_user.id, is_read=False).count()
    return render_template('feed.html', posts=posts, unread_count=unread_count)

@app.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    if request.method == 'POST':
        if 'image' not in request.files or request.files['image'].filename == '':
            flash('Please select an image file.', 'danger')
            return redirect(url_for('upload'))
        file = request.files['image']
        ext  = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else ''
        if ext not in {'png', 'jpg', 'jpeg', 'gif', 'webp'}:
            flash('Only image files allowed.', 'danger')
            return redirect(url_for('upload'))
        folder    = get_upload_folder()
        uid       = uuid.uuid4().hex[:10]
        safe      = secure_filename(file.filename.rsplit('.', 1)[0])
        orig_name = f"orig_{safe}_{uid}.{ext}"
        vacc_name = f"vacc_{safe}_{uid}.png"
        edge_name = f"edge_{safe}_{uid}.png"
        orig_path = os.path.join(folder, orig_name)
        vacc_path = os.path.join(folder, vacc_name)
        edge_path = os.path.join(folder, edge_name)
        file.save(orig_path)
        psnr = 0.0
        try:
            from modules.vaccinator import apply_vaccine, get_edge_map, compute_psnr
            apply_vaccine(orig_path, vacc_path)
            get_edge_map(orig_path, edge_path)
            psnr = compute_psnr(orig_path, vacc_path)
        except Exception as e:
            print(f"Vaccinator error: {e}")
            shutil.copy(orig_path, vacc_path)
        try:
            from modules.validator import validate_vaccine
            result        = validate_vaccine(vacc_path)
            is_vaccinated = result['is_vaccinated']
        except Exception as e:
            print(f"Validator error: {e}")
            is_vaccinated = False
        caption = request.form.get('caption', '').strip()
        post = Post(
            user_id=current_user.id, caption=caption,
            original_image=orig_name, vaccinated_image=vacc_name,
            edge_map=edge_name, is_vaccinated=is_vaccinated,
            psnr_value=psnr, timestamp=now_ist()
        )
        db.session.add(post)
        db.session.commit()
        flash(f'✅ Image vaccinated and posted! PSNR = {psnr} dB', 'success')
        return redirect(url_for('feed'))
    return render_template('upload.html')

@app.route('/simulate_attack/<int:post_id>', methods=['GET', 'POST'])
@login_required
def simulate_attack(post_id):
    post = Post.query.get_or_404(post_id)
    if request.method == 'POST':
        if 'image' not in request.files or request.files['image'].filename == '':
            flash('Please select a tampered image.', 'danger')
            return redirect(url_for('simulate_attack', post_id=post_id))
        file = request.files['image']
        ext  = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else ''
        if ext not in {'png', 'jpg', 'jpeg', 'gif', 'webp'}:
            flash('Only image files allowed.', 'danger')
            return redirect(url_for('simulate_attack', post_id=post_id))
        folder         = get_upload_folder()
        uid            = uuid.uuid4().hex[:10]
        atk_name       = f"atk_{uid}.{ext}"
        mask_name      = f"mask_{uid}.png"
        highlight_name = f"hl_{uid}.png"
        recovered_name = f"rec_{uid}.{ext}"
        atk_path       = os.path.join(folder, atk_name)
        mask_path      = os.path.join(folder, mask_name)
        hl_path        = os.path.join(folder, highlight_name)
        rec_path       = os.path.join(folder, recovered_name)
        vacc_path      = os.path.join(folder, post.vaccinated_image)
        file.save(atk_path)
        try:
            from modules.forward_pass import detect_tamper
            fp            = detect_tamper(vacc_path, atk_path, mask_path, hl_path)
            is_tampered   = fp['is_tampered']
            attack_type   = fp['attack_type']
            tamper_percent= fp['tamper_percent']
        except Exception as e:
            print(f"Forward pass error: {e}")
            is_tampered    = True
            attack_type    = 'unknown'
            tamper_percent = 0.0
            shutil.copy(atk_path, hl_path)
            shutil.copy(atk_path, mask_path)
        recovery_quality = 0.0
        try:
            from modules.backward_pass import auto_recover
            bp               = auto_recover(vacc_path, mask_path, rec_path)
            recovery_quality = bp['recovery_quality']
        except Exception as e:
            print(f"Backward pass error: {e}")
            shutil.copy(vacc_path, rec_path)
        post.shared_image      = atk_name
        post.tamper_mask       = mask_name
        post.highlighted_image = highlight_name
        post.recovered_image   = recovered_name
        post.is_tampered       = is_tampered
        post.attack_type       = attack_type
        post.tamper_percent    = tamper_percent
        post.recovery_quality  = recovery_quality
        db.session.commit()
        if is_tampered:
            notif = Notification(
                user_id=post.user_id,
                message=f'⚠️ Your image (Post #{post.id}) was tampered! '
                        f'Attack: {attack_type} | '
                        f'{tamper_percent}% modified | '
                        f'Recovery: {recovery_quality} dB',
                timestamp=now_ist()
            )
            db.session.add(notif)
            db.session.commit()
            flash(f'⚠️ Tampering detected! Attack: {attack_type} | '
                  f'{tamper_percent}% tampered | Recovery: {recovery_quality} dB',
                  'warning')
        else:
            flash('✅ No significant tampering detected.', 'success')
        return redirect(url_for('recover', post_id=post_id))
    return render_template('simulate_attack.html', post=post)

@app.route('/recover/<int:post_id>')
@login_required
def recover(post_id):
    post = Post.query.get_or_404(post_id)
    return render_template('recover.html', post=post)

@app.route('/profile/<int:user_id>')
@login_required
def profile(user_id):
    user  = User.query.get_or_404(user_id)
    posts = Post.query.filter_by(user_id=user_id)\
                      .order_by(Post.timestamp.desc()).all()
    total_posts     = len(posts)
    vaccinated_posts= sum(1 for p in posts if p.is_vaccinated)
    tampered_posts  = sum(1 for p in posts if p.is_tampered)
    avg_psnr        = round(sum(p.psnr_value for p in posts
                                if p.psnr_value) / max(total_posts,1), 2)
    return render_template('profile.html', user=user, posts=posts,
                           total_posts=total_posts,
                           vaccinated_posts=vaccinated_posts,
                           tampered_posts=tampered_posts,
                           avg_psnr=avg_psnr)

@app.route('/notifications')
@login_required
def notifications():
    notifs = Notification.query\
               .filter_by(user_id=current_user.id)\
               .order_by(Notification.timestamp.desc()).all()
    for n in notifs:
        n.is_read = True
    db.session.commit()
    return render_template('notifications.html', notifications=notifs, unread_count=0)

@app.route('/delete_post/<int:post_id>', methods=['POST'])
@login_required
def delete_post(post_id):
    post = Post.query.get_or_404(post_id)
    if post.user_id != current_user.id:
        flash('You can only delete your own posts.', 'danger')
        return redirect(url_for('feed'))
    db.session.delete(post)
    db.session.commit()
    flash('Post deleted.', 'info')
    return redirect(url_for('feed'))

# ── WEEK 4: Admin Panel ────────────────────────────────────────
@app.route('/admin')
@login_required
def admin():
    if not current_user.is_admin:
        flash('Admin access only!', 'danger')
        return redirect(url_for('feed'))
    users         = User.query.all()
    posts         = Post.query.order_by(Post.timestamp.desc()).all()
    total_users   = len(users)
    total_posts   = len(posts)
    vaccinated    = sum(1 for p in posts if p.is_vaccinated)
    tampered      = sum(1 for p in posts if p.is_tampered)
    recovered     = sum(1 for p in posts if p.recovered_image)
    attack_types  = {}
    for p in posts:
        if p.is_tampered and p.attack_type:
            attack_types[p.attack_type] = attack_types.get(p.attack_type, 0) + 1
    psnr_data = [{'id': p.id, 'psnr': round(p.psnr_value, 2),
                  'user': p.author.username}
                 for p in posts if p.psnr_value]
    return render_template('admin.html',
                           users=users, posts=posts,
                           total_users=total_users, total_posts=total_posts,
                           vaccinated=vaccinated, tampered=tampered,
                           recovered=recovered, attack_types=attack_types,
                           psnr_data=psnr_data)

@app.route('/admin/delete_user/<int:user_id>', methods=['POST'])
@login_required
def admin_delete_user(user_id):
    if not current_user.is_admin:
        flash('Admin access only!', 'danger')
        return redirect(url_for('feed'))
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash('Cannot delete yourself!', 'danger')
        return redirect(url_for('admin'))
    db.session.delete(user)
    db.session.commit()
    flash(f'User {user.username} deleted.', 'info')
    return redirect(url_for('admin'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        print("✅ Database tables created.")
    app.run(debug=True)