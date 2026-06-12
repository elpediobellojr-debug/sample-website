from flask import Flask, request, redirect, session, render_template_string, send_from_directory
import sqlite3, datetime, secrets, random, smtplib, os
from werkzeug.utils import secure_filename
from email.mime.text import MIMEText
from datetime import timedelta

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
app.permanent_session_lifetime = timedelta(minutes=10)
DB = 'secure_records.db'
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'pdf', 'jpg', 'jpeg', 'png'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB max

CATEGORIES = [
    'ATM', 'CTM', 'INCOMING COMMUNICATIONS', 'INTER OFFICE MEMORANDA',
    'IPMR', 'MINISTRY ORDER', 'OCM-BTA MEMORANDA',
    'OUTGOING COMMUNICATIONS', 'FINANCE-NTA-NCA-MFBM-COA-E.BIR-BTO'
]

ADMIN_EMAIL = 'elpediobellojr@gmail.com'
GMAIL_USER = 'elpediobellojr@gmail.com'
GMAIL_PASS = 'rqiqtbqxtqopxlcv'

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)
for cat in CATEGORIES:
    folder = os.path.join(UPLOAD_FOLDER, cat.replace(' ', '_').replace('/', '_'))
    if not os.path.exists(folder):
        os.makedirs(folder)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_db():
    conn = sqlite3.connect(DB, timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        c = conn.cursor()
        c.execute('CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT UNIQUE, username TEXT, password TEXT, role TEXT, date_created TEXT)')
        c.execute('CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY, filename TEXT, original_name TEXT, category TEXT, uploaded_by TEXT, upload_date TEXT, size INTEGER, side TEXT)')
        c.execute('CREATE TABLE IF NOT EXISTS logs(id INTEGER PRIMARY KEY, user TEXT, action TEXT, details TEXT, time TEXT)')
        c.execute('CREATE TABLE IF NOT EXISTS login_history(id INTEGER PRIMARY KEY, user TEXT, login_time TEXT, ip_address TEXT, status TEXT)')
        c.execute('CREATE TABLE IF NOT EXISTS activity_history(id INTEGER PRIMARY KEY, user TEXT, activity_type TEXT, description TEXT, timestamp TEXT)')
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        c.execute("INSERT OR IGNORE INTO users(id, email, username, password, role, date_created) VALUES(1,?, 'Admin', 'admin123', 'admin',?)",
                  (ADMIN_EMAIL, now))
        conn.commit()

def migrate_side_column():
    """Add 'side' column if it doesn't exist"""
    try:
        with get_db() as conn:
            c = conn.cursor()
            c.execute("PRAGMA table_info(files)")
            columns = [col[1] for col in c.fetchall()]
            
            if 'side' not in columns:
                c.execute("ALTER TABLE files ADD COLUMN side TEXT DEFAULT NULL")
                conn.commit()
                print("✓ Added 'side' column to files table")
    except Exception as e:
        print(f"Migration note: {e}")

def log_action(user, action, details):
    try:
        with get_db() as conn:
            conn.execute("INSERT INTO logs(user, action, details, time) VALUES(?,?,?,?)",
                        (user, action, details, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            conn.commit()
    except: pass

def log_login(user, ip_address, status='SUCCESS'):
    try:
        with get_db() as conn:
            conn.execute("INSERT INTO login_history(user, login_time, ip_address, status) VALUES(?,?,?,?)",
                        (user, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), ip_address, status))
            conn.commit()
    except: pass

def log_activity(user, activity_type, description):
    try:
        with get_db() as conn:
            conn.execute("INSERT INTO activity_history(user, activity_type, description, timestamp) VALUES(?,?,?,?)",
                        (user, activity_type, description, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            conn.commit()
    except: pass

def get_client_ip():
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0].strip()
    return request.remote_addr

def send_otp(otp, email):
    try:
        msg = MIMEText(f"Admin OTP: {otp}\nExpires in 10 min")
        msg['Subject'] = 'Admin OTP'
        msg['From'] = GMAIL_USER
        msg['To'] = email
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(GMAIL_USER, GMAIL_PASS)
            server.send_message(msg)
        print(f"OTP: {otp}")
        return True
    except Exception as e:
        print(f"Email Error: {e}")
        return False

# Run migration on startup
init_db()
migrate_side_column()

CSS = """<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:'Segoe UI',Arial;background:#0f172a;color:#e2e8f0;padding:20px}
.nav{background:#1e293b;padding:18px;border-radius:15px;margin-bottom:25px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px}
.nav-left{display:flex;gap:10px;flex-wrap:wrap}
.nav-left a{color:#38bdf8;text-decoration:none;font-weight:600;padding:10px 18px;border-radius:10px;transition:all 0.2s ease}
.nav-left a:hover{background:#38bdf8;color:#0f172a}
.nav-left a.active{background:#38bdf8;color:#0f172a}
.card{background:#1e293b;border-radius:15px;padding:30px;margin-bottom:25px;border:1px solid #334155}
h2{color:#38bdf8;margin-bottom:20px}
input,select,button{padding:14px;border-radius:10px;border:none;font-size:15px;margin:8px 0;width:100%}
input,select{background:#334155;color:#e2e8f0;border:1px solid #475569;transition:all 0.2s ease}
input:focus,select:focus{border-color:#38bdf8;box-shadow:0 0 10px rgba(56,189,248,0.2)}
button{background:#38bdf8;color:#0f172a;cursor:pointer;font-weight:700;transition:all 0.2s ease}
button:hover{background:#0ea5e9;transform:translateY(-1px)}
.cat-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:15px;margin:20px 0}
.cat-btn{background:#334155;color:#38bdf8;border:2px solid #38bdf8;padding:20px;text-align:center;font-weight:700;text-decoration:none;border-radius:10px;display:block;position:relative;cursor:pointer;transition:all 0.2s ease}
.cat-btn:hover{background:#38bdf8;color:#0f172a;transform:translateY(-2px);box-shadow:0 5px 15px rgba(56,189,248,0.2)}
.cat-btn.active{background:#22c55e;color:white;border-color:#22c55e;box-shadow:0 0 15px rgba(34,197,85,0.3)}
.upload-area{border:3px dashed #38bdf8;border-radius:15px;padding:40px;text-align:center;background:#0f172a}
.file-box{padding:15px;background:#334155;border-radius:10px;margin:10px 0;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px}
.file-info{flex:1;min-width:200px}
.btn-group{display:flex;gap:8px;flex-wrap:wrap}
.btn-small{padding:8px 15px;border-radius:8px;text-decoration:none;font-size:13px;font-weight:600;display:inline-block;transition:all 0.2s ease}
.btn-preview{background:#10b981;color:white}
.btn-preview:hover{background:#059669;transform:scale(1.05)}
.btn-download{background:#38bdf8;color:#0f172a}
.btn-download:hover{background:#0ea5e9;transform:scale(1.05)}
.btn-delete{background:#ef4444;color:white}
.btn-delete:hover{background:#dc2626;transform:scale(1.05)}
.back-btn{background:#f59e0b;color:#0f172a;padding:12px 20px;border-radius:10px;text-decoration:none;font-weight:700;display:inline-block;transition:all 0.2s ease;margin-bottom:20px}
.back-btn:hover{background:#d97706;transform:translateY(-1px)}
.preview-modal{display:none;position:fixed;top:0;left:0;width:100%;height:100%;background:rgba(0,0,0,0.9);z-index:9999;padding:20px;animation:fade-in 0.3s ease-out}
@keyframes fade-in{0%{opacity:0}100%{opacity:1}}
.preview-content{background:#1e293b;border-radius:15px;padding:20px;height:100%;display:flex;flex-direction:column;box-shadow:0 0 30px rgba(56,189,248,0.3)}
.preview-header{display:flex;justify-content:space-between;align-items:center;margin-bottom:15px}
.preview-body{flex:1;overflow:hidden}
.preview-body iframe{width:100%;height:100%;border:none;border-radius:10px}
.close-btn{background:#ef4444;color:white;border:none;padding:10px 20px;border-radius:8px;cursor:pointer;font-weight:700;transition:all 0.2s ease}
.close-btn:hover{background:#dc2626;transform:scale(1.05)}
.error{color:#f87171;text-align:center;padding:12px;background:#ef444420;border-radius:10px;margin:10px 0}
.success{color:#4ade80;text-align:center;padding:12px;background:#22c55e20;border-radius:10px;margin:10px 0}
.badge{padding:6px 12px;border-radius:8px;font-size:12px;font-weight:700;background:#f59e0b;color:#0f172a}
.upload-buttons{display:flex;gap:15px;flex-wrap:wrap;margin-top:15px}
.upload-buttons button{flex:1;min-width:150px;background:#10b981}
.upload-buttons button:hover{background:#059669}
.upload-buttons button.secondary{background:#f59e0b}
.upload-buttons button.secondary:hover{background:#d97706}
.side-badge{display:inline-block;padding:4px 10px;border-radius:6px;font-size:11px;font-weight:700;margin-left:8px}
.side-front{background:#10b981;color:white}
.side-back{background:#f59e0b;color:#0f172a}
.side-single{background:#6366f1;color:white}
.file-list{max-height:500px;overflow-y:auto}
.upload-status{padding:15px;background:#334155;border-radius:10px;margin:15px 0;display:none;animation:slide-in 0.3s ease-out}
@keyframes slide-in{0%{opacity:0;transform:translateX(-20px)}100%{opacity:1;transform:translateX(0)}}
.upload-status.show{display:block}
.upload-status.success{background:#22c55e20;color:#4ade80;border-left:4px solid #22c55e}
.upload-status.error{background:#ef444420;color:#f87171;border-left:4px solid #ef4444}
.search-box{display:flex;gap:10px;margin-bottom:20px;flex-wrap:wrap;align-items:center}
.search-box input{flex:1;min-width:200px;background:#334155;color:#e2e8f0;padding:12px;border-radius:10px;border:1px solid #475569}
.search-box input::placeholder{color:#94a3b8}
.search-box button{background:#38bdf8;color:#0f172a;padding:12px 20px;min-width:100px;font-weight:700}
.clear-search{background:#ef4444;color:white;padding:12px 20px;border-radius:10px;text-decoration:none;font-weight:700;text-align:center;display:inline-block;transition:all 0.2s ease}
.clear-search:hover{background:#dc2626;transform:scale(1.05)}
.search-results-info{color:#4ade80;font-size:13px;margin-bottom:10px;padding:10px;background:#22c55e20;border-radius:8px;border-left:3px solid #22c55e}
.no-results{text-align:center;padding:40px;color:#94a3b8;font-size:14px}
.category-header{display:flex;justify-content:space-between;align-items:center;margin-bottom:20px}
.category-header h1{color:#22c55e;font-size:28px}
.history-table{width:100%;border-collapse:collapse;margin-top:15px}
.history-table th{background:#334155;padding:12px;text-align:left;font-weight:700;border-bottom:2px solid #475569}
.history-table td{padding:12px;border-bottom:1px solid #475569}
.history-table tr:hover{background:#334155}
.history-table .success-status{color:#4ade80}
.history-table .failed-status{color:#f87171}
.table-scroll{overflow-x:auto}
.login-welcome{text-align:center;margin-bottom:30px;animation:fade-slide 0.5s ease-out}
@keyframes fade-slide{0%{opacity:0;transform:translateY(-20px)}100%{opacity:1;transform:translateY(0)}}
.welcome-title{color:#22c55e;font-size:32px;font-weight:700;margin-bottom:10px;text-shadow:0 0 10px rgba(34,197,85,0.3)}
.welcome-subtitle{color:#94a3b8;font-size:14px;letter-spacing:2px}
.login-divider{height:2px;background:linear-gradient(90deg,transparent,#38bdf8,transparent);margin:30px 0}
</style>"""

LOGIN_HTML = CSS + """<div style='max-width:500px;margin:60px auto'>
<div class='login-welcome'>
<h1 class='welcome-title'>🏢 WELCOME TO MIPA-RECORDS SYSTEM</h1>
<p class='welcome-subtitle'>Document Management Portal</p>
</div>
<div class='login-divider'></div>
<div class='card'><h2>Login</h2>
<form method='POST'><input name='email' type='email' placeholder='📧 Email' required>
<select name='role' required onchange='document.getElementById("p").style.display=this.value=="user"?"block":"none"'>
<option value=''>👤 Select Role</option><option value='admin'>🔐 Admin - OTP</option><option value='user'>👥 User - Password</option>
</select><div id='p' style='display:none'><input name='password' type='password' placeholder='🔑 Password'></div>
<button style='margin-top:15px'>🚀 Login</button></form>{% if error %}<p class='error'>{{error}}</p>{% endif %}</div>
<div style='text-align:center;margin-top:20px;color:#94a3b8;font-size:12px'>
<p>© 2026 MIPA Records Management System | Secure Document Portal</p>
</div>
</div>"""

VERIFY_HTML = CSS + """<div style='max-width:500px;margin:60px auto'>
<div class='login-welcome'>
<h1 class='welcome-title'>🔐 MIPA-RECORDS SYSTEM</h1>
<p class='welcome-subtitle'>Two-Factor Authentication</p>
</div>
<div class='login-divider'></div>
<div class='card'><h2>Enter OTP Code</h2>
<p style='text-align:center;color:#94a3b8;margin-bottom:20px'>One-time password sent to {{email}}</p>
<form method='POST'><input name='otp' placeholder='🔢 4-digit OTP' maxlength='4' required>
<button style='margin-top:15px'>✅ Verify</button></form>{% if error %}<p class='error'>{{error}}</p>{% endif %}</div>
<div style='text-align:center;margin-top:20px;color:#94a3b8;font-size:12px'>
<p>© 2026 MIPA Records Management System | Secure Document Portal</p>
</div>
</div>"""

def NAV_ADMIN(p):
    return f"<div class='nav'><div class='nav-left'><a href='/dashboard' class='{'active' if p=='home' else ''}'>Home</a><a href='/login_history' class='{'active' if p=='login' else ''}'>Login History</a><a href='/activity_log' class='{'active' if p=='activity' else ''}'>Activity Log</a><a href='/about' class='{'active' if p=='about' else ''}'>About</a><a href='/contact' class='{'active' if p=='contact' else ''}'>Contact Us</a><a href='/create_user' class='{'active' if p=='create' else ''}'>Create Account</a></div><div><span class='badge'>ADMIN</span> | <a href='/logout' style='color:#ef4444'>Logout</a></div></div>"

def NAV_USER(p):
    return f"<div class='nav'><div class='nav-left'><a href='/user_dashboard' class='{'active' if p=='home' else ''}'>Home</a><a href='/user_about' class='{'active' if p=='about' else ''}'>About</a><a href='/user_contact' class='{'active' if p=='contact' else ''}'>Contact Us</a></div><div><span class='badge' style='background:#10b981'>USER: {session.get('user','')}</span> | <a href='/logout' style='color:#ef4444'>Logout</a></div></div>"

def get_side_badge(side):
    """Helper function to safely get side badge"""
    if side == 'FRONT':
        return '<span class="side-badge side-front">📄 FRONT</span>'
    elif side == 'BACK':
        return '<span class="side-badge side-back">🔙 BACK</span>'
    else:
        return '<span class="side-badge side-single">📋 SINGLE</span>'

@app.route('/', methods=['GET', 'POST'])
def login():
    if session.get('role')=='admin': return redirect('/dashboard')
    if session.get('role')=='user': return redirect('/user_dashboard')
    if request.method == 'POST':
        email = request.form['email'].strip().lower()
        role = request.form['role']
        pwd = request.form.get('password','')
        ip = get_client_ip()
        
        with get_db() as conn:
            user = conn.execute("SELECT * FROM users WHERE email=? AND role=?", (email, role)).fetchone()
        
        if not user:
            log_login(email, ip, 'FAILED - Account not found')
            return render_template_string(LOGIN_HTML, error="Account not found")
        
        if role == 'admin':
            otp = f"{random.randint(1000,9999)}"
            session['t_otp'] = otp; session['t_email'] = email; session['t_time'] = datetime.datetime.now().timestamp()
            if send_otp(otp, email):
                log_login(email, ip, 'OTP_SENT')
                return redirect('/verify')
            log_login(email, ip, 'FAILED - OTP send error')
            return render_template_string(LOGIN_HTML, error="OTP failed")
        else:
            if pwd == user['password']:
                session['user'] = user['username']; session['role'] = 'user'
                log_login(user['username'], ip, 'SUCCESS')
                log_activity(user['username'], 'LOGIN', f'User logged in from {ip}')
                return redirect('/user_dashboard')
            log_login(email, ip, 'FAILED - Wrong password')
            return render_template_string(LOGIN_HTML, error="Wrong password")
    return render_template_string(LOGIN_HTML)

@app.route('/verify', methods=['GET', 'POST'])
def verify():
    if 't_otp' not in session: return redirect('/')
    if request.method == 'POST':
        if datetime.datetime.now().timestamp() - session['t_time'] > 600:
            session.clear()
            log_login(session.get('t_email', 'unknown'), get_client_ip(), 'FAILED - OTP Expired')
            return render_template_string(LOGIN_HTML, error="OTP Expired")
        if request.form['otp'] == session['t_otp']:
            with get_db() as conn:
                u = conn.execute("SELECT * FROM users WHERE email=?", (session['t_email'],)).fetchone()
            session['user'] = u['username']; session['role'] = 'admin'
            log_login(u['username'], get_client_ip(), 'SUCCESS')
            log_activity(u['username'], 'LOGIN', f'Admin logged in from {get_client_ip()}')
            session.pop('t_otp'); session.pop('t_time')
            return redirect('/dashboard')
        return render_template_string(VERIFY_HTML, email=session['t_email'], error="Wrong OTP")
    return render_template_string(VERIFY_HTML, email=session['t_email'])

@app.route('/login_history')
def login_history():
    if session.get('role')!='admin': return redirect('/')
    with get_db() as conn:
        history = conn.execute("SELECT * FROM login_history ORDER BY id DESC LIMIT 100").fetchall()
    
    table_html = "<table class='history-table'><thead><tr><th>User</th><th>Login Time</th><th>IP Address</th><th>Status</th></tr></thead><tbody>"
    for h in history:
        status_class = 'success-status' if 'SUCCESS' in h['status'] or 'OTP' in h['status'] else 'failed-status'
        table_html += f"<tr><td>{h['user']}</td><td>{h['login_time']}</td><td>{h['ip_address']}</td><td class='{status_class}'>{h['status']}</td></tr>"
    table_html += "</tbody></table>"
    
    html = f"""{NAV_ADMIN('login')}
    <div class='card'><h2>📋 Login History</h2>
    <p style='color:#94a3b8;margin-bottom:15px'>Last 100 login attempts</p>
    <div class='table-scroll'>{table_html}</div>
    </div>"""
    return render_template_string(CSS + html)

@app.route('/activity_log')
def activity_log():
    if session.get('role')!='admin': return redirect('/')
    with get_db() as conn:
        activity = conn.execute("SELECT * FROM activity_history ORDER BY id DESC LIMIT 100").fetchall()
    
    table_html = "<table class='history-table'><thead><tr><th>User</th><th>Activity Type</th><th>Description</th><th>Timestamp</th></tr></thead><tbody>"
    for a in activity:
        table_html += f"<tr><td>{a['user']}</td><td>{a['activity_type']}</td><td>{a['description']}</td><td>{a['timestamp']}</td></tr>"
    table_html += "</tbody></table>"
    
    html = f"""{NAV_ADMIN('activity')}
    <div class='card'><h2>📊 Activity Log</h2>
    <p style='color:#94a3b8;margin-bottom:15px'>Last 100 user activities</p>
    <div class='table-scroll'>{table_html}</div>
    </div>"""
    return render_template_string(CSS + html)

@app.route('/dashboard')
def dashboard():
    if session.get('role')!='admin': return redirect('/')
    with get_db() as conn:
        total = conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]

    buttons = ''.join([f"<a href='/category/{c.replace(' ', '_')}' class='cat-btn'>{c}</a>" for c in CATEGORIES])

    html = f"""{NAV_ADMIN('home')}
    <div class='card' style='text-align:center'><h2>📊 Total Files: {total}</h2></div>
    <div class='card'><h2>📂 Select a Document Category</h2><p style='color:#94a3b8;margin-bottom:20px'>Click any category to enter its dashboard</p><div class='cat-grid'>{buttons}</div></div>"""
    return render_template_string(CSS + html)

@app.route('/category/<cat_name>')
def category_dashboard(cat_name):
    if session.get('role')!='admin': return redirect('/')
    cat = cat_name.replace('_', ' ')
    
    if cat not in CATEGORIES:
        return redirect('/dashboard')
    
    search_query = request.args.get('search', '').strip().lower()
    
    with get_db() as conn:
        if search_query:
            files = conn.execute(
                "SELECT * FROM files WHERE category=? AND (LOWER(original_name) LIKE ? OR LOWER(uploaded_by) LIKE ?) ORDER BY id DESC",
                (cat, f'%{search_query}%', f'%{search_query}%')
            ).fetchall()
        else:
            files = conn.execute("SELECT * FROM files WHERE category=? ORDER BY id DESC", (cat,)).fetchall()
        cat_count = conn.execute("SELECT COUNT(*) FROM files WHERE category=?", (cat,)).fetchone()[0]

    search_section = ""
    if files or search_query:
        search_section = f"""<div class='card'><h2>🔍 Search in {cat}</h2>
        <form method='GET' class='search-box'>
        <input type='text' name='search' placeholder='🔎 Search by filename or uploader...' value='{search_query}' autofocus>
        <button type='submit'>🔍 Search</button>
        {'<a href="/category/' + cat_name + '" class="clear-search">✖ Clear</a>' if search_query else ''}
        </form>
        {'<p class="search-results-info">✅ Found ' + str(len(files)) + ' file(s) matching &quot;' + search_query + '&quot;</p>' if search_query else ''}
        </div>"""

    if files:
        files_html = ''.join([f"""<div class='file-box'>
        <div class='file-info'>
        <div style='font-weight:600;font-size:16px'>📄 {f['original_name']}{get_side_badge(f['side'] if f['side'] else None)}</div>
        <div style='font-size:12px;color:#94a3b8;margin-top:5px'>By: {f['uploaded_by']} | {f['upload_date']} | {round(f['size']/1024,1)}KB</div>
        </div>
        <div class='btn-group'>
        <a href='javascript:void(0)' onclick='previewFile({f['id']})' class='btn-small btn-preview'>👁️ Preview</a>
        <a href='/download/{f['id']}' class='btn-small btn-download'>⬇️ Download</a>
        <a href='/delete_file/{f['id']}' onclick='return confirm("Delete?")' class='btn-small btn-delete'>🗑️ Delete</a>
        </div>
        </div>""" for f in files])
    else:
        if search_query:
            files_html = f"<div class='no-results'>📭 No files found matching <strong>\"{search_query}\"</strong></div>"
        else:
            files_html = f"<div class='no-results'>📭 No files in this category yet</div>"

    html = f"""{NAV_ADMIN('home')}
    <a href='/dashboard' class='back-btn'>⬅️ Back to Categories</a>
    <div class='card'>
    <div class='category-header'>
    <div>
    <h1>📁 {cat}</h1>
    <p style='color:#94a3b8;margin-top:5px'>Total files in this category: {cat_count}</p>
    </div>
    </div>
    </div>
    {search_section}
    <div class='card'><h2>⬆️ Upload Documents</h2>
    <div class='upload-area' id='uploadArea'>
    <p style='color:#e2e8f0;margin-bottom:15px;font-weight:600'>📄 Upload both sides of a document</p>
    <form method='POST' action='/upload' enctype='multipart/form-data' id='uploadForm'>
    <input type='hidden' name='category' value='{cat}'>
    <input type='file' id='fileInput' name='file' accept='.pdf,.jpg,.jpeg,.png' multiple style='cursor:pointer'>
    <p style='color:#94a3b8;margin:15px 0'>PDF/JPG/PNG | Upload unlimited documents back-to-back</p>
    <div class='upload-buttons'>
    <button type='button' onclick='uploadWithSide("FRONT")' class='secondary'>📄 Upload FRONT</button>
    <button type='button' onclick='uploadWithSide("BACK")' class='secondary'>🔙 Upload BACK</button>
    <button type='button' onclick='uploadWithoutSide()'>📤 Upload Single</button>
    </div>
    </form>
    <div class='upload-status' id='uploadStatus'></div>
    </div></div>
    <div class='card'><h2>📋 Documents</h2><div class='file-list'>{files_html}</div></div>
    <div id='previewModal' class='preview-modal'>
        <div class='preview-content'>
            <div class='preview-header'>
                <h2 id='previewTitle' style='margin:0'>Document Preview</h2>
                <button class='close-btn' onclick='closePreview()'>✖ Close</button>
            </div>
            <div class='preview-body'>
                <iframe id='previewFrame' src=''></iframe>
            </div>
        </div>
    </div>
    <script>
    function showUploadStatus(msg, isSuccess){{
        const status = document.getElementById('uploadStatus');
        status.textContent = msg;
        status.className = 'upload-status show ' + (isSuccess ? 'success' : 'error');
        setTimeout(() => status.classList.remove('show'), 5000);
    }}
    
    function uploadWithSide(side){{
        const files = document.getElementById('fileInput').files;
        if(files.length === 0){{
            showUploadStatus('❌ Please select a file first', false);
            return;
        }}
        const form = document.getElementById('uploadForm');
        const formData = new FormData(form);
        formData.append('side', side);
        formData.set('file', files[0]);
        
        fetch('/upload', {{method: 'POST', body: formData}})
            .then(r => r.json())
            .then(data => {{
                if(data.success){{
                    showUploadStatus('✅ ' + side + ' uploaded! Upload more files or refresh.', true);
                    document.getElementById('fileInput').value = '';
                    setTimeout(() => location.reload(), 2000);
                }} else {{
                    showUploadStatus('❌ ' + (data.error || 'Upload failed'), false);
                }}
            }})
            .catch(e => showUploadStatus('❌ ' + e.toString(), false));
    }}
    
    function uploadWithoutSide(){{
        const files = document.getElementById('fileInput').files;
        if(files.length === 0){{
            showUploadStatus('❌ Please select a file first', false);
            return;
        }}
        const form = document.getElementById('uploadForm');
        const formData = new FormData(form);
        formData.append('side', 'SINGLE');
        formData.set('file', files[0]);
        
        fetch('/upload', {{method: 'POST', body: formData}})
            .then(r => r.json())
            .then(data => {{
                if(data.success){{
                    showUploadStatus('✅ Uploaded! Upload more files or refresh.', true);
                    document.getElementById('fileInput').value = '';
                    setTimeout(() => location.reload(), 2000);
                }} else {{
                    showUploadStatus('❌ ' + (data.error || 'Upload failed'), false);
                }}
            }})
            .catch(e => showUploadStatus('❌ ' + e.toString(), false));
    }}
    
    function previewFile(id){{
        document.getElementById('previewFrame').src = '/view/'+id;
        document.getElementById('previewModal').style.display = 'block';
        document.body.style.overflow = 'hidden';
    }}
    function closePreview(){{
        document.getElementById('previewModal').style.display = 'none';
        document.getElementById('previewFrame').src = '';
        document.body.style.overflow = 'auto';
    }}
    </script>"""
    return render_template_string(CSS + html)

@app.route('/user_dashboard')
def user_dashboard():
    if session.get('role')!='user': return redirect('/')
    with get_db() as conn:
        total = conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]

    buttons = ''.join([f"<a href='/user_category/{c.replace(' ', '_')}' class='cat-btn'>{c}</a>" for c in CATEGORIES])

    html = f"""{NAV_USER('home')}
    <div class='card' style='text-align:center'><h2>📊 Total Files: {total}</h2></div>
    <div class='card'><h2>📂 Select a Document Category</h2><p style='color:#94a3b8;margin-bottom:20px'>Click any category to view its documents</p><div class='cat-grid'>{buttons}</div></div>"""
    return render_template_string(CSS + html)

@app.route('/user_category/<cat_name>')
def user_category_dashboard(cat_name):
    if session.get('role')!='user': return redirect('/')
    cat = cat_name.replace('_', ' ')
    
    if cat not in CATEGORIES:
        return redirect('/user_dashboard')
    
    search_query = request.args.get('search', '').strip().lower()
    
    with get_db() as conn:
        if search_query:
            files = conn.execute(
                "SELECT * FROM files WHERE category=? AND (LOWER(original_name) LIKE ? OR LOWER(uploaded_by) LIKE ?) ORDER BY id DESC",
                (cat, f'%{search_query}%', f'%{search_query}%')
            ).fetchall()
        else:
            files = conn.execute("SELECT * FROM files WHERE category=? ORDER BY id DESC", (cat,)).fetchall()
        cat_count = conn.execute("SELECT COUNT(*) FROM files WHERE category=?", (cat,)).fetchone()[0]

    search_section = ""
    if files or search_query:
        search_section = f"""<div class='card'><h2>🔍 Search in {cat}</h2>
        <form method='GET' class='search-box'>
        <input type='text' name='search' placeholder='🔎 Search by filename or uploader...' value='{search_query}' autofocus>
        <button type='submit'>🔍 Search</button>
        {'<a href="/user_category/' + cat_name + '" class="clear-search">✖ Clear</a>' if search_query else ''}
        </form>
        {'<p class="search-results-info">✅ Found ' + str(len(files)) + ' file(s) matching &quot;' + search_query + '&quot;</p>' if search_query else ''}
        </div>"""

    if files:
        files_html = ''.join([f"""<div class='file-box'>
        <div class='file-info'>
        <div style='font-weight:600;font-size:16px'>📄 {f['original_name']}{get_side_badge(f['side'] if f['side'] else None)}</div>
        <div style='font-size:12px;color:#94a3b8;margin-top:5px'>By: {f['uploaded_by']} | {f['upload_date']} | {round(f['size']/1024,1)}KB</div>
        </div>
        <div class='btn-group'>
        <a href='javascript:void(0)' onclick='previewFile({f['id']})' class='btn-small btn-preview'>👁️ Preview</a>
        <a href='/download/{f['id']}' class='btn-small btn-download'>⬇️ Download</a>
        </div>
        </div>""" for f in files])
    else:
        if search_query:
            files_html = f"<div class='no-results'>📭 No files found matching <strong>\"{search_query}\"</strong></div>"
        else:
            files_html = f"<div class='no-results'>📭 No documents in this category yet</div>"

    html = f"""{NAV_USER('home')}
    <a href='/user_dashboard' class='back-btn'>⬅️ Back to Categories</a>
    <div class='card'>
    <div class='category-header'>
    <div>
    <h1>📁 {cat}</h1>
    <p style='color:#94a3b8;margin-top:5px'>Total files in this category: {cat_count}</p>
    </div>
    </div>
    </div>
    {search_section}
    <div class='card'><h2>📋 Documents</h2><div class='file-list'>{files_html}</div></div>
    <div id='previewModal' class='preview-modal'>
        <div class='preview-content'>
            <div class='preview-header'>
                <h2 id='previewTitle' style='margin:0'>Document Preview</h2>
                <button class='close-btn' onclick='closePreview()'>✖ Close</button>
            </div>
            <div class='preview-body'>
                <iframe id='previewFrame' src=''></iframe>
            </div>
        </div>
    </div>
    <script>
    function previewFile(id){{
        document.getElementById('previewFrame').src = '/view/'+id;
        document.getElementById('previewModal').style.display = 'block';
        document.body.style.overflow = 'hidden';
    }}
    function closePreview(){{
        document.getElementById('previewModal').style.display = 'none';
        document.getElementById('previewFrame').src = '';
        document.body.style.overflow = 'auto';
    }}
    </script>"""
    return render_template_string(CSS + html)

@app.route('/view/<int:file_id>')
def view_file(file_id):
    if 'user' not in session: return redirect('/')
    with get_db() as conn:
        f = conn.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
    if f:
        folder = os.path.join(UPLOAD_FOLDER, f['category'].replace(' ', '_').replace('/', '_'))
        log_activity(session['user'], 'VIEW', f'Viewed {f["original_name"]} in {f["category"]}')
        return send_from_directory(folder, f['filename'])
    return "File not found", 404

@app.route('/upload', methods=['POST'])
def upload():
    if session.get('role')!='admin': 
        return {'success': False, 'error': 'Unauthorized'}, 401
    
    file = request.files.get('file')
    cat = request.form.get('category')
    side = request.form.get('side', 'SINGLE')
    
    if not file or not cat:
        return {'success': False, 'error': 'Missing file or category'}, 400
    
    if not allowed_file(file.filename):
        return {'success': False, 'error': 'File type not allowed'}, 400
    
    try:
        fname = secure_filename(file.filename)
        newname = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_") + fname
        folder = os.path.join(UPLOAD_FOLDER, cat.replace(' ', '_').replace('/', '_'))
        
        if not os.path.exists(folder):
            os.makedirs(folder)
        
        file_path = os.path.join(folder, newname)
        file.save(file_path)
        size = os.path.getsize(file_path)
        
        with get_db() as conn:
            conn.execute("INSERT INTO files(filename, original_name, category, uploaded_by, upload_date, size, side) VALUES(?,?,?,?,?,?,?)",
                        (newname, fname, cat, session['user'], 
                         datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), 
                         size, side if side in ['FRONT', 'BACK', 'SINGLE'] else None))
            conn.commit()
        
        log_activity(session['user'], 'UPLOAD', f'Uploaded {fname} ({side}) to {cat}')
        return {'success': True, 'side': side}
    except Exception as e:
        print(f"Upload error: {e}")
        return {'success': False, 'error': str(e)}, 500

@app.route('/download/<int:id>')
def download(id):
    if 'user' not in session: return redirect('/')
    with get_db() as conn:
        f = conn.execute("SELECT * FROM files WHERE id=?", (id,)).fetchone()
    if f:
        log_activity(session['user'], 'DOWNLOAD', f'Downloaded {f["original_name"]} from {f["category"]}')
        folder = os.path.join(UPLOAD_FOLDER, f['category'].replace(' ', '_').replace('/', '_'))
        return send_from_directory(folder, f['filename'], as_attachment=True, download_name=f['original_name'])
    return redirect('/')

@app.route('/delete_file/<int:id>')
def delete_file(id):
    if session.get('role')!='admin': return redirect('/')
    with get_db() as conn:
        f = conn.execute("SELECT * FROM files WHERE id=?", (id,)).fetchone()
        if f:
            folder = os.path.join(UPLOAD_FOLDER, f['category'].replace(' ', '_').replace('/', '_'))
            file_path = os.path.join(folder, f['filename'])
            if os.path.exists(file_path):
                os.remove(file_path)
            conn.execute("DELETE FROM files WHERE id=?", (id,))
            conn.commit()
            log_activity(session['user'], 'DELETE', f'Deleted {f["original_name"]} from {f["category"]}')
    return redirect(request.referrer)

@app.route('/about')
def about():
    if session.get('role')!='admin': return redirect('/')
    return render_template_string(CSS + f"{NAV_ADMIN('about')}<div class='card'><h2>About</h2><p>Records Management System v7.1 with Login & Activity History Tracking</p><p>Admin can now monitor all user activities and login attempts!</p></div>")

@app.route('/contact')
def contact():
    if session.get('role')!='admin': return redirect('/')
    return render_template_string(CSS + f"{NAV_ADMIN('contact')}<div class='card'><h2>Contact</h2><p>Admin: {ADMIN_EMAIL}</p></div>")

@app.route('/user_about')
def user_about():
    if session.get('role')!='user': return redirect('/')
    return render_template_string(CSS + f"{NAV_USER('about')}<div class='card'><h2>About</h2><p>User Portal - Secure Document Management</p></div>")

@app.route('/user_contact')
def user_contact():
    if session.get('role')!='user': return redirect('/')
    return render_template_string(CSS + f"{NAV_USER('contact')}<div class='card'><h2>Contact</h2><p>Admin: {ADMIN_EMAIL}</p></div>")

@app.route('/create_user', methods=['GET', 'POST'])
def create_user():
    if session.get('role')!='admin': return redirect('/')
    msg = ""
    if request.method == 'POST':
        try:
            with get_db() as conn:
                conn.execute("INSERT INTO users(email, username, password, role, date_created) VALUES(?,?,?,?,?)",
                           (request.form['email'], request.form['username'], request.form['password'], request.form['role'], datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
                conn.commit()
            msg = "<p class='success'>Account created!</p>"
            log_activity(session['user'], 'CREATE_USER', f'Created new {request.form["role"]} account: {request.form["username"]}')
        except:
            msg = "<p class='error'>Email exists</p>"
    html = f"{NAV_ADMIN('create')}<div class='card'><h2>Create User</h2>{msg}<form method='POST'><input name='email' type='email' placeholder='Email' required><input name='username' placeholder='Username' required><input name='password' type='password' placeholder='Password' required><select name='role'><option value='user'>User</option><option value='admin'>Admin</option></select><button>Create</button></form></div>"
    return render_template_string(CSS + html)

@app.route('/logout')
def logout():
    if session.get('user'):
        log_activity(session['user'], 'LOGOUT', f'User logged out')
    session.clear()
    return redirect('/')

if __name__ == '__main__':
    print(f"\nServer: http://127.0.0.1:5000")
    print(f"Admin: {ADMIN_EMAIL} / admin123\n")
    app.run(host='0.0.0.0', port=5000, debug=False)
