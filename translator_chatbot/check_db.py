import sqlite3
conn = sqlite3.connect('db.sqlite3')
cursor = conn.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
print("Tables:", [t[0] for t in cursor.fetchall()])

# Try to get users
try:
    cursor.execute("SELECT email, username, is_staff, is_superuser FROM users")
    print("Users:")
    for row in cursor.fetchall():
        print(row)
except Exception as e:
    print(f"Error accessing users table: {e}")

# Check sessions
try:
    cursor.execute("SELECT * FROM django_session")
    print("\nSessions:")
    sessions = cursor.fetchall()
    print(f"Number of sessions: {len(sessions)}")
    for s in sessions:
        print(s[0], s[1])
except Exception as e:
    print(f"Error accessing sessions: {e}")

# Check if there are any superusers
try:
    cursor.execute("SELECT email, username, is_staff, is_superuser FROM users WHERE is_superuser=1")
    print("\nSuperusers:")
    for row in cursor.fetchall():
        print(row)
except Exception as e:
    print(f"Error: {e}")

conn.close()

