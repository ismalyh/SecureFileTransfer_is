from flask import Flask, render_template, request, redirect, url_for, send_from_directory, session, flash
import os, uuid, json, hashlib, datetime, sqlite3

#Tambahan untuk email
from flask_mail import Mail, Message

# ==============================
# ⚙️ Konfigurasi dasar
# ==============================
app = Flask(__name__, template_folder="pages")
app.secret_key = "rahasia123"  # ganti ke string acak

# 📂 Folder upload
UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# 📂 Metadata file (pakai JSON)
DATA_FILE = "data/files.json"
os.makedirs("data", exist_ok=True)
if not os.path.exists(DATA_FILE):
    with open(DATA_FILE, "w") as f:
        json.dump({}, f)

# 📂 Database user (SQLite)
DB_FILE = "data/securefiletransfer.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    )''')
    conn.commit()
    conn.close()

init_db()

# ==============================
# Konfigurasi Flask-Mail
# ==============================
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'emailkamu@gmail.com'      # ganti ke email kamu
app.config['MAIL_PASSWORD'] = 'app_password_gmail'       # ganti ke App Password Gmail
app.config['MAIL_DEFAULT_SENDER'] = ('File Transfer', 'emailkamu@gmail.com')

mail = Mail(app)

# ==============================
# 🔧 Helper Functions
# ==============================
def load_metadata():
    with open(DATA_FILE, "r") as f:
        return json.load(f)

def save_metadata(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def get_user(email):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT id, email, password FROM users WHERE email=?", (email,))
    user = c.fetchone()
    conn.close()
    return user

def add_user(email, password):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO users (email, password) VALUES (?, ?)",
              (email, hash_password(password)))
    conn.commit()
    conn.close()

# ==============================
# 🏠 ROUTES
# ==============================
@app.route('/')
def index():
    if "user" in session:
        return render_template("upload.html", user=session["user"])
    return redirect(url_for("login"))

# 📝 Register
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        password = request.form.get('password', '').strip()
        email = request.form.get('email', '').strip()

        if not email or not password:
            return render_template("register.html", error="Email & Password wajib diisi!")

        if get_user(email):  
            return render_template("register.html", error="Email sudah dipakai!")

        add_user(email, password)  
        flash("Registrasi berhasil, silakan login!", "success")
        return redirect(url_for("login"))

    return render_template("register.html")

# 📝 Login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()

        # Validasi input
        if not email or not password:
            return render_template("login.html", error="Email & Password wajib diisi!")

        # Cari user berdasarkan email
        user = get_user(email)

        if user:
            db_password = user[2]  # kolom password
            if hash_password(password) == db_password:
                session['user'] = email
                flash("Login berhasil!", "success")
                return redirect(url_for("index"))
        
        # Kalau gagal login
        return render_template("login.html", error="Email atau password salah!")

    return render_template("login.html")


# 🚪 Logout
@app.route('/logout')
def logout():
    session.clear()
    flash("Logout berhasil!", "info")
    return redirect(url_for("login"))

# ⬆️ Upload file
@app.route('/upload', methods=['POST'])
def upload_file():
    if "user" not in session:
        return redirect(url_for("login"))

    if 'file' not in request.files:
        return "Tidak ada file"
    file = request.files['file']
    if file.filename == '':
        return "Nama file kosong"

    filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
    file.save(filepath)

    password = request.form.get("password")
    expire_hours = request.form.get("expire", 0, type=int)

    token = str(uuid.uuid4())[:8]

    metadata = load_metadata()
    metadata[token] = {
        "filename": file.filename,
        "password": hash_password(password) if password else None,
        "expire_at": (datetime.datetime.now() + datetime.timedelta(hours=expire_hours)).isoformat()
        if expire_hours > 0 else None
    }
    save_metadata(metadata)

    link = url_for("download_file", token=token, _external=True)
    return render_template("success.html", filename=file.filename, link=link)

# akun 
@app.route("/account")
def account():
    user = {
        "nama": "ISMALIYAH",
        "email": "ismaliyah897@email.com",
        "no_hp": "+62 812-3456-7890",
        "bergabung": " 27 Juli 2025"
    }
    return render_template("account.html", user=user)


@app.route("/edit_account", methods=["GET", "POST"])
def edit_account():
    # contoh dummy data
    user = {
        "nama": "Ismaliyah",
        "email": "ismaliyah897@gmail.com",
        "no_hp": "08123456789",
        "bergabung": "2025-01-15"
    }

    if request.method == "POST":
        # logika update profil
        user["nama"] = request.form["nama"]
        user["email"] = request.form["email"]
        user["no_hp"] = request.form["no_hp"]
        # simpan ke database di sini

        flash("Profil berhasil diperbarui!")
        return redirect(url_for("account"))

    return render_template("edit_account.html", user=user)

# 📂 List file
@app.route('/files')
def list_files():
    if "user" not in session:
        return redirect(url_for("login"))

    metadata = load_metadata()
    files_list = []
    now = datetime.datetime.now()

    for token, info in metadata.items():
        expire_at = info.get("expire_at")
        expired = False
        expire_display = "Tidak ada"

        if expire_at:
            try:
                expire_dt = datetime.datetime.fromisoformat(expire_at)
                expire_display = expire_dt.strftime("%Y-%m-%d %H:%M")
                expired = now > expire_dt
            except Exception:
                expire_display = expire_at

        files_list.append({
            "token": token,
            "filename": info.get("filename"),
            "expire_display": expire_display,
            "expired": expired,
            "has_password": bool(info.get("password"))
        })

    return render_template("files.html", files=files_list)

# ⬇️ Download
@app.route('/download/<token>', methods=['GET', 'POST'])
def download_file(token):
    metadata = load_metadata()
    if token not in metadata:
        return "Link tidak valid!"

    info = metadata[token]

    if info["expire_at"]:
        expire_time = datetime.datetime.fromisoformat(info["expire_at"])
        if datetime.datetime.now() > expire_time:
            return "Link sudah kadaluarsa!"

    if info["password"]:
        if request.method == "POST":
            entered = request.form["password"]
            if hash_password(entered) == info["password"]:
                return send_from_directory(app.config['UPLOAD_FOLDER'], info["filename"], as_attachment=True)
            else:
                flash("Password salah!", "danger")
        return render_template("download.html", need_password=True, token=token)

    return send_from_directory(app.config['UPLOAD_FOLDER'], info["filename"], as_attachment=True)

# 🗑️ Delete file
@app.route('/delete/<token>')
def delete_file(token):
    if "user" not in session:
        return redirect(url_for("login"))

    metadata = load_metadata()
    if token in metadata:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], metadata[token]["filename"])
        if os.path.exists(file_path):
            os.remove(file_path)
        del metadata[token]
        save_metadata(metadata)
    return redirect(url_for("list_files"))


# 📧 Kirim link via email
@app.route('/send_link', methods=['POST'])
def send_link():
    if "user" not in session:
        return redirect(url_for("login"))

    email_penerima = request.form.get('email')
    file_token = request.form.get('token')

    if not email_penerima or not file_token:
        return "Email & token wajib diisi!"

    # bikin link download
    download_url = url_for('download_file', token=file_token, _external=True)

    # kirim email
    msg = Message("Link Download File",
                  recipients=[email_penerima])
    msg.body = f"""
Hai, ada file yang dibagikan ke kamu.
Klik link berikut untuk download: {download_url}

(Link mungkin punya password / masa berlaku)
"""
    try:
        mail.send(msg)
        flash("Link berhasil dikirim ke email penerima!", "success")
    except Exception as e:
        flash(f"Gagal mengirim email: {e}", "danger")

    return redirect(url_for("list_files"))

# ==============================
# 🚀 Run
# ==============================
if __name__ == "__main__":
    app.run(debug=True)
