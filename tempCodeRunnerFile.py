from flask import Flask, render_template, request, redirect, session
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
import os

# ---------- APP SETUP ----------
app = Flask(__name__)
app.secret_key = "secret123"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")

# ---------- DB CONNECTION ----------
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # 👈 access like dict (cleaner)
    return conn

# ---------- DATABASE SETUP ----------
def init_db():
    conn = get_db()

    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT
        )
    ''')

    conn.execute('''
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            content TEXT,
            user_id INTEGER
        )
    ''')

    conn.commit()
    conn.close()

init_db()

# ---------- HOME ----------
@app.route('/')
def home():
    if 'user' not in session:
        return redirect('/login')

    conn = get_db()

    user = conn.execute(
        'SELECT * FROM users WHERE username=?',
        (session['user'],)
    ).fetchone()

    posts = conn.execute(
        'SELECT * FROM posts WHERE user_id=?',
        (user['id'],)
    ).fetchall()

    conn.close()

    return render_template("index.html", user=session['user'], posts=posts)

# ---------- SIGNUP ----------
@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        password = generate_password_hash(request.form['password'])

        try:
            conn = get_db()
            conn.execute(
                'INSERT INTO users (username, password) VALUES (?, ?)',
                (username, password)
            )
            conn.commit()
            conn.close()

            return redirect('/login')
        except:
            return "⚠️ Username already exists!"

    return render_template("signup.html")

# ---------- LOGIN ----------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db()
        user = conn.execute(
            'SELECT * FROM users WHERE username=?',
            (username,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['user'] = username
            return redirect('/')
        else:
            return "❌ Invalid username or password"

    return render_template("login.html")

# ---------- CREATE POST ----------
@app.route('/create', methods=['GET', 'POST'])
def create_post():
    if 'user' not in session:
        return redirect('/login')

    if request.method == 'POST':
        title = request.form['title']
        content = request.form['content']

        conn = get_db()

        user = conn.execute(
            'SELECT * FROM users WHERE username=?',
            (session['user'],)
        ).fetchone()

        conn.execute(
            'INSERT INTO posts (title, content, user_id) VALUES (?, ?, ?)',
            (title, content, user['id'])
        )

        conn.commit()
        conn.close()

        return redirect('/')

    return render_template("create_post.html")

# ---------- DELETE ----------
@app.route('/delete/<int:id>')
def delete_post(id):
    if 'user' not in session:
        return redirect('/login')

    conn = get_db()

    user = conn.execute(
        'SELECT * FROM users WHERE username=?',
        (session['user'],)
    ).fetchone()

    # ✅ secure delete
    conn.execute(
        'DELETE FROM posts WHERE id=? AND user_id=?',
        (id, user['id'])
    )

    conn.commit()
    conn.close()

    return redirect('/')

# ---------- EDIT ----------
@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit_post(id):
    if 'user' not in session:
        return redirect('/login')

    conn = get_db()

    user = conn.execute(
        'SELECT * FROM users WHERE username=?',
        (session['user'],)
    ).fetchone()

    if request.method == 'POST':
        title = request.form['title']
        content = request.form['content']

        # ✅ secure update
        conn.execute(
            'UPDATE posts SET title=?, content=? WHERE id=? AND user_id=?',
            (title, content, id, user['id'])
        )

        conn.commit()
        conn.close()

        return redirect('/')

    post = conn.execute(
        'SELECT * FROM posts WHERE id=? AND user_id=?',
        (id, user['id'])
    ).fetchone()

    conn.close()

    return render_template("edit_post.html", post=post)

# ---------- LOGOUT ----------
@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect('/login')

# ---------- RUN ----------
if __name__ == '__main__':
    app.run(debug=True)