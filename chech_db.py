import sqlite3

conn = sqlite3.connect('database.db')

print("\n--- USERS ---")
users = conn.execute('SELECT * FROM users').fetchall()
for u in users:
    print(u)

print("\n--- POSTS ---")
posts = conn.execute('SELECT * FROM posts').fetchall()
for p in posts:
    print(p)

conn.close()