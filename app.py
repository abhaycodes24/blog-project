from flask import Flask, render_template, request, redirect, session
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
import os
from functools import wraps
from datetime import timedelta

# ---------- APP SETUP ----------
app = Flask(__name__)
app.secret_key = "my_super_secret_key_2026"
app.permanent_session_lifetime = timedelta(minutes=30)

# ---------- DB PATH ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")


# ---------- DB ----------
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ---------- LOGIN REQUIRED ----------
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            return redirect('/login')
        return f(*args, **kwargs)
    return wrapper


# ---------- INIT ----------
def init_db():
    conn = get_db()

    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            role TEXT DEFAULT 'user'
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

    conn.execute('''
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT,
            user_id INTEGER,
            post_id INTEGER
        )
    ''')

    conn.execute('''
        CREATE TABLE IF NOT EXISTS likes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            post_id INTEGER
        )
    ''')

    conn.commit()
    conn.close()


init_db()


# ---------- HOME ----------
@app.route('/')
@login_required
def home():

    conn = get_db()

    user = conn.execute(
        'SELECT * FROM users WHERE id=?',
        (session['user_id'],)
    ).fetchone()

    if not user:
        session.clear()
        conn.close()
        return redirect('/login')

    posts = conn.execute('''
        SELECT posts.*, users.username
        FROM posts
        JOIN users ON posts.user_id = users.id
        ORDER BY posts.id DESC
    ''').fetchall()

    comments = conn.execute('''
        SELECT comments.*, users.username
        FROM comments
        JOIN users ON comments.user_id = users.id
    ''').fetchall()

    likes = conn.execute('''
        SELECT post_id, COUNT(*) as count
        FROM likes
        GROUP BY post_id
    ''').fetchall()

    conn.close()

    return render_template(
        "index.html",
        user=user['username'],
        posts=posts,
        comments=comments,
        likes=likes
    )


# ---------- SIGNUP ----------
@app.route('/signup', methods=['GET', 'POST'])
def signup():

    if request.method == 'POST':

        username = request.form['username'].strip()
        password = request.form['password']

        if not username or not password:
            return "⚠️ Fill all fields"

        hashed = generate_password_hash(password)

        try:
            conn = get_db()

            conn.execute(
                '''
                INSERT INTO users
                (username, password, role)
                VALUES (?, ?, ?)
                ''',
                (username, hashed, 'user')
            )

            conn.commit()
            conn.close()

            return redirect('/login')

        except sqlite3.IntegrityError:
            return "⚠️ Username already exists"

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

        if user and check_password_hash(
            user['password'],
            password
        ):

            session['user_id'] = user['id']
            session['role'] = user['role']
            session.permanent = True

            return redirect('/')

        return "❌ Invalid login"

    return render_template("login.html")


# ---------- PROFILE ----------
@app.route('/profile/<username>')
@login_required
def profile(username):

    conn = get_db()

    user = conn.execute(
        'SELECT * FROM users WHERE username=?',
        (username,)
    ).fetchone()

    if not user:
        conn.close()
        return "❌ User not found"

    posts = conn.execute('''
        SELECT posts.*, users.username
        FROM posts
        JOIN users ON posts.user_id = users.id
        WHERE users.id=?
        ORDER BY posts.id DESC
    ''', (user['id'],)).fetchall()

    conn.close()

    return render_template(
        "profile.html",
        user=user,
        posts=posts
    )


# ---------- CREATE ----------
@app.route('/create', methods=['GET', 'POST'])
@login_required
def create_post():

    if request.method == 'POST':

        title = request.form['title']
        content = request.form['content']

        if not title.strip():
            return "⚠️ Title required"

        conn = get_db()

        conn.execute(
            '''
            INSERT INTO posts
            (title, content, user_id)
            VALUES (?, ?, ?)
            ''',
            (
                title,
                content,
                session['user_id']
            )
        )

        conn.commit()
        conn.close()

        return redirect('/')

    return render_template("create_post.html")


# ---------- DELETE OWN POST ----------
@app.route('/delete/<int:id>')
@login_required
def delete_post(id):

    conn = get_db()

    conn.execute(
        "DELETE FROM comments WHERE post_id=?",
        (id,)
    )

    conn.execute(
        "DELETE FROM likes WHERE post_id=?",
        (id,)
    )

    conn.execute(
        '''
        DELETE FROM posts
        WHERE id=? AND user_id=?
        ''',
        (
            id,
            session['user_id']
        )
    )

    conn.commit()
    conn.close()

    return redirect('/')


# ---------- EDIT ----------
@app.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_post(id):

    conn = get_db()

    if request.method == 'POST':

        title = request.form['title']
        content = request.form['content']

        conn.execute(
            '''
            UPDATE posts
            SET title=?, content=?
            WHERE id=? AND user_id=?
            ''',
            (
                title,
                content,
                id,
                session['user_id']
            )
        )

        conn.commit()
        conn.close()

        return redirect('/')

    post = conn.execute(
        '''
        SELECT * FROM posts
        WHERE id=? AND user_id=?
        ''',
        (
            id,
            session['user_id']
        )
    ).fetchone()

    conn.close()

    return render_template(
        "edit_post.html",
        post=post
    )


# ---------- COMMENT ----------
@app.route('/comment/<int:post_id>', methods=['POST'])
@login_required
def add_comment(post_id):

    content = request.form['content']

    if not content.strip():
        return redirect('/')

    conn = get_db()

    conn.execute(
        '''
        INSERT INTO comments
        (content, user_id, post_id)
        VALUES (?, ?, ?)
        ''',
        (
            content,
            session['user_id'],
            post_id
        )
    )

    conn.commit()
    conn.close()

    return redirect('/')


# ---------- LIKE ----------
@app.route('/like/<int:post_id>')
@login_required
def like(post_id):

    conn = get_db()

    exists = conn.execute(
        '''
        SELECT * FROM likes
        WHERE user_id=? AND post_id=?
        ''',
        (
            session['user_id'],
            post_id
        )
    ).fetchone()

    if exists:
        conn.execute(
            '''
            DELETE FROM likes
            WHERE user_id=? AND post_id=?
            ''',
            (
                session['user_id'],
                post_id
            )
        )
    else:
        conn.execute(
            '''
            INSERT INTO likes
            (user_id, post_id)
            VALUES (?, ?)
            ''',
            (
                session['user_id'],
                post_id
            )
        )

    conn.commit()
    conn.close()

    return redirect('/')


# ---------- SEARCH ----------
@app.route('/search')
@login_required
def search():

    query = request.args.get('q', '')

    conn = get_db()

    current_user = conn.execute(
        'SELECT * FROM users WHERE id=?',
        (session['user_id'],)
    ).fetchone()

    posts = conn.execute('''
        SELECT posts.*, users.username
        FROM posts
        JOIN users ON posts.user_id = users.id
        WHERE posts.title LIKE ?
        OR posts.content LIKE ?
    ''',
    (
        f'%{query}%',
        f'%{query}%'
    )).fetchall()

    comments = conn.execute('''
        SELECT comments.*, users.username
        FROM comments
        JOIN users ON comments.user_id = users.id
    ''').fetchall()

    likes = conn.execute('''
        SELECT post_id,
        COUNT(*) as count
        FROM likes
        GROUP BY post_id
    ''').fetchall()

    conn.close()

    return render_template(
        "index.html",
        user=current_user['username'],
        posts=posts,
        comments=comments,
        likes=likes
    )


# ---------- ADMIN ----------
@app.route('/admin')
@login_required
def admin():

    if session.get('role') != 'admin':
        return "❌ Access Denied"

    conn = get_db()

    users = conn.execute(
        "SELECT * FROM users"
    ).fetchall()

    posts = conn.execute('''
        SELECT posts.*, users.username
        FROM posts
        JOIN users ON posts.user_id = users.id
    ''').fetchall()

    comments = conn.execute('''
        SELECT comments.*, users.username
        FROM comments
        JOIN users ON comments.user_id = users.id
    ''').fetchall()

    total_users = conn.execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]

    total_posts = conn.execute(
        "SELECT COUNT(*) FROM posts"
    ).fetchone()[0]

    conn.close()

    return render_template(
        'admin.html',
        users=users,
        posts=posts,
        comments=comments,
        total_users=total_users,
        total_posts=total_posts
    )


# ---------- ADMIN DELETE POST ----------
@app.route('/admin/delete_post/<int:id>')
@login_required
def admin_delete_post(id):

    if session.get('role') != 'admin':
        return "❌ Access Denied"

    conn = get_db()

    conn.execute(
        "DELETE FROM comments WHERE post_id=?",
        (id,)
    )

    conn.execute(
        "DELETE FROM likes WHERE post_id=?",
        (id,)
    )

    conn.execute(
        "DELETE FROM posts WHERE id=?",
        (id,)
    )

    conn.commit()
    conn.close()

    return redirect('/admin')


# ---------- MAKE ADMIN ----------
@app.route('/make_admin/<int:id>')
@login_required
def make_admin(id):

    if session.get('role') != 'admin':
        return "❌ Access Denied"

    conn = get_db()

    conn.execute(
        "UPDATE users SET role='admin' WHERE id=?",
        (id,)
    )

    conn.commit()
    conn.close()

    return redirect('/admin')


# ---------- REMOVE ADMIN ----------
@app.route('/remove_admin/<int:id>')
@login_required
def remove_admin(id):

    if session.get('role') != 'admin':
        return "❌ Access Denied"

    conn = get_db()

    conn.execute(
        "UPDATE users SET role='user' WHERE id=?",
        (id,)
    )

    conn.commit()
    conn.close()

    return redirect('/admin')


# ---------- DELETE USER ----------
@app.route('/delete_user/<int:id>')
@login_required
def delete_user(id):

    if session.get('role') != 'admin':
        return "❌ Access Denied"

    conn = get_db()

    conn.execute(
        "DELETE FROM comments WHERE user_id=?",
        (id,)
    )

    conn.execute(
        "DELETE FROM likes WHERE user_id=?",
        (id,)
    )

    conn.execute(
        "DELETE FROM posts WHERE user_id=?",
        (id,)
    )

    conn.execute(
        "DELETE FROM users WHERE id=?",
        (id,)
    )

    conn.commit()
    conn.close()

    return redirect('/admin')


# ---------- LOGOUT ----------
@app.route('/logout')
@login_required
def logout():
    session.clear()
    return redirect('/login')


# ---------- RUN ----------
if __name__ == '__main__':
    app.run(debug=True)