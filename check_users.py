import sqlite3

DB_FILE = "data/users.db"

conn = sqlite3.connect(DB_FILE)
c = conn.cursor()

c.execute("SELECT id, username, created_at FROM users")
users = c.fetchall()

if users:
    print("Daftar user terdaftar:")
    for u in users:
        print(f"ID: {u[0]}, Username: {u[1]}, Dibuat: {u[2]}")
else:
    print("Belum ada user terdaftar.")

conn.close()
