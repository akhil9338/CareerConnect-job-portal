import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATABASE = os.path.join(
    BASE_DIR,
    "database",
    "careerconnect.db"
)

email = input("Enter your registered email: ").strip().lower()

connection = sqlite3.connect(DATABASE)

cursor = connection.cursor()

cursor.execute("""
    UPDATE users
    SET role = 'Admin'
    WHERE email = ?
""", (email,))

connection.commit()

if cursor.rowcount == 1:
    print("Admin access granted successfully!")
else:
    print("Email not found. Please check your registered email.")

connection.close()