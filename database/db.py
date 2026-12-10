
'''import sqlite3
from pathlib import Path

# Get the current database folder
BASE_DIR = Path(__file__).resolve().parent

# Get the database file location
DB_PATH = BASE_DIR / "careerconnect.db"

# Connect Python with SQLite
connection = sqlite3.connect(DB_PATH)

# Create cursor
cursor = connection.cursor()

# Create users table
cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL
)
""")


from werkzeug.security import generate_password_hash

# User information
full_name = "Ravi Kumar"
email = "ravi@gmail.com"
password_hash = generate_password_hash("DemoPass123!")
role = "seeker"

# Insert user into database
cursor.execute("""
INSERT OR IGNORE INTO users
(full_name, email, password_hash, role)
VALUES (?, ?, ?, ?)
""", (full_name, email, password_hash, role))

# Display user records
cursor.execute("SELECT id, full_name, email, role FROM users")

users = cursor.fetchall()

print("Registered users:")

for user in users:
    print(user)



# Save changes
connection.commit()

# Check available tables
cursor.execute(
    "SELECT name FROM sqlite_master WHERE type='table'"
)

print("Tables:", cursor.fetchall())

# Close connection
connection.close()

print("Users table created successfully!")'''

import sqlite3
from pathlib import Path

# Get database folder location
BASE_DIR = Path(__file__).resolve().parent

# Database file path
DB_PATH = BASE_DIR / "careerconnect.db"


# Database connection function
def get_db_connection():

    connection = sqlite3.connect(DB_PATH)

    connection.row_factory = sqlite3.Row

    return connection


# Create users table
def create_tables():

    connection = get_db_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL
        )
    """)

    connection.commit()
    connection.close()


# Run only when db.py is executed directly
if __name__ == "__main__":

    create_tables()

    print("CareerConnect database is ready!")
