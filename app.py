
import os
import sqlite3
import psycopg
from psycopg.rows import dict_row

from flask import (
    Flask, render_template, request,
    redirect, url_for, flash, session
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

# 1. Create Flask application
app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "careerconnect-development-key"
)


# 2. Database configuration
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATABASE_FOLDER = os.path.join(BASE_DIR, "database")

DATABASE = os.path.join(
    DATABASE_FOLDER, "careerconnect.db"
)


# 3. Database connection
def get_db_connection():

    database_url = os.environ.get("DATABASE_URL")

    if database_url:
        connection = psycopg.connect(
            database_url,
            row_factory=dict_row
        )
    else:
        os.makedirs(DATABASE_FOLDER, exist_ok=True)

        connection = sqlite3.connect(DATABASE)
        connection.row_factory = sqlite3.Row

    return connection

# 4. Create database tables
def create_tables():

    connection = get_db_connection()

    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL
        )
    """)   
        # Create jobs table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employer_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            location TEXT NOT NULL,
            job_type TEXT NOT NULL,
            salary TEXT,
            skills TEXT,
            description TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (employer_id) REFERENCES users(id)
        )
    """)
        # Create applications table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            cover_letter TEXT,
            status TEXT DEFAULT 'Pending',
            applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (job_id) REFERENCES jobs(id),
            FOREIGN KEY (user_id) REFERENCES users(id),

            UNIQUE(job_id, user_id)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE NOT NULL,
            phone TEXT,
            education TEXT,
            skills TEXT,
            projects TEXT,
            location TEXT,
            about TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    connection.execute("""
    
    CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    message TEXT NOT NULL,
    is_read INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
)
""")
    connection.execute("""
    CREATE TABLE IF NOT EXISTS saved_jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        job_id INTEGER NOT NULL,
        saved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (job_id) REFERENCES jobs(id),

        UNIQUE(user_id, job_id)
    )
""")
    # Database indexes for faster queries

    connection.execute("""
    CREATE INDEX IF NOT EXISTS idx_jobs_employer
    ON jobs(employer_id)
""")

    connection.execute("""
    CREATE INDEX IF NOT EXISTS idx_applications_user
    ON applications(user_id)
""")

    connection.execute("""
    CREATE INDEX IF NOT EXISTS idx_applications_job
    ON applications(job_id)
""")

    connection.execute("""
    CREATE INDEX IF NOT EXISTS idx_notifications_user
    ON notifications(user_id)
""")

    connection.execute("""
    CREATE INDEX IF NOT EXISTS idx_saved_jobs_user
    ON saved_jobs(user_id)
""")
    connection.commit()
    connection.close()

    print("Database tables created successfully!")


# 5. Home page
@app.route("/")
def home():

    return render_template("index.html")


# 6. Registration
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        role_input = request.form.get("role", "").strip().lower()

    allowed_roles = {
    "seeker": "Job Seeker",
    "employer": "Employer"
    }

    if role_input not in allowed_roles:
        flash("Invalid role selected!")
        return redirect(url_for("register"))

    role = allowed_roles[role_input]

    if not all([
            full_name, email, password,
            confirm_password, role
        ]):

            flash("Please fill in all fields!")

            return redirect(url_for("register"))

    if password != confirm_password:

            flash("Passwords do not match!")

            return redirect(url_for("register"))

    if len(password) < 8:

            flash("Password must contain at least 8 characters!")

            return redirect(url_for("register"))

    password_hash = generate_password_hash(password)

    connection = get_db_connection()

    try:

            connection.execute("""
                INSERT INTO users
                (full_name, email, password_hash, role)
                VALUES (?, ?, ?, ?)
            """, (
                full_name,
                email,
                password_hash,
                role
            ))

            connection.commit()

            flash("Registration successful! Please login.")

            return redirect(url_for("login"))

    except sqlite3.IntegrityError:

            flash("Email already registered!")

            return redirect(url_for("register"))

    finally:

            connection.close()

    return render_template("register.html")


# 7. Login
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()

        password = request.form.get("password", "")

        connection = get_db_connection()

        user = connection.execute("""
            SELECT * FROM users
            WHERE email = ?
        """, (email,)).fetchone()

        connection.close()

        if user and check_password_hash(
            user["password_hash"], password
        ):

            session["user_id"] = user["id"]

            session["full_name"] = user["full_name"]

            session["role"] = user["role"]
            print("LOGIN ROLE:", repr(user["role"]))
            print("SESSION ROLE:", repr(session["role"]))

            flash("Login successful!")

            return redirect(url_for("dashboard"))

        flash("Invalid email or password!")

        return redirect(url_for("login"))

    return render_template("login.html")


# 8. Dashboard


@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    connection = get_db_connection()

    # 1. Count unread notifications
    unread_count = connection.execute("""
        SELECT COUNT(*)
        FROM notifications
        WHERE user_id = ?
        AND is_read = 0
    """, (session["user_id"],)).fetchone()[0]

    # 2. Application statistics
    application_stats = connection.execute("""
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END) AS pending,
            SUM(CASE WHEN status = 'Accepted' THEN 1 ELSE 0 END) AS accepted,
            SUM(CASE WHEN status = 'Rejected' THEN 1 ELSE 0 END) AS rejected
        FROM applications
        WHERE user_id = ?
    """, (session["user_id"],)).fetchone()

    # 3. Close connection AFTER both queries
    connection.close()

    # 4. Display dashboard
    return render_template(
        "dashboard.html",
        full_name=session["full_name"],
        role=session["role"],
        unread_count=unread_count,
        application_stats=application_stats
    )





@app.route("/profile")
def profile():

    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    connection = get_db_connection()

    profile_data = connection.execute("""
        SELECT
            users.full_name,
            users.email,
            users.role,
            profiles.phone,
            profiles.education,
            profiles.skills,
            profiles.projects,
            profiles.location,
            profiles.about
        FROM users
        LEFT JOIN profiles
        ON users.id = profiles.user_id
        WHERE users.id = ?
    """, (session["user_id"],)).fetchone()

    # Calculate profile completion
    fields = [
        "phone",
        "education",
        "skills",
        "projects",
        "location",
        "about"
    ]

    completed_fields = sum(
        1 for field in fields
        if profile_data[field] and str(profile_data[field]).strip()
    )

    profile_completion = int(
        (completed_fields / len(fields)) * 100
    )

    connection.close()

    return render_template(
        "profile.html",
        profile=profile_data,
        profile_completion=profile_completion
    )


# 10. Edit Profile
@app.route("/edit-profile", methods=["GET", "POST"])
def edit_profile():

    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    connection = get_db_connection()

    if request.method == "POST":

        phone = request.form.get("phone", "").strip()
        education = request.form.get("education", "").strip()
        skills = request.form.get("skills", "").strip()
        projects = request.form.get("projects", "").strip()
        location = request.form.get("location", "").strip()
        about = request.form.get("about", "").strip()

        connection.execute("""
            INSERT INTO profiles
            (user_id, phone, education, skills,
             projects, location, about)

            VALUES (?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(user_id)
            DO UPDATE SET

                phone = excluded.phone,
                education = excluded.education,
                skills = excluded.skills,
                projects = excluded.projects,
                location = excluded.location,
                about = excluded.about

        """, (
            session["user_id"],
            phone,
            education,
            skills,
            projects,
            location,
            about
        ))

        connection.commit()
        connection.close()

        flash("Profile updated successfully!")

        return redirect(url_for("profile"))

    profile_data = connection.execute("""
        SELECT * FROM profiles
        WHERE user_id = ?
    """, (session["user_id"],)).fetchone()

    connection.close()

    return render_template(
        "edit_profile.html",
        profile=profile_data
    )

# CAREER ROADMAP

@app.route("/roadmap")
def roadmap():

    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    career = request.args.get(
        "career",
        "Python Full Stack Developer"
    )

    roadmaps = {

        "Python Full Stack Developer": {
            "description": "Develop complete web applications using Python and frontend technologies.",
            "skills": [
                "HTML and CSS",
                "JavaScript",
                "Python Programming",
                "SQL and SQLite",
                "Flask or Django",
                "React JS",
                "Git and GitHub"
            ],
            "projects": [
                "Personal Portfolio Website",
                "Student Management System",
                "CareerConnect Web Application"
            ],
            "interview": [
                "Python interview questions",
                "SQL queries and joins",
                "Flask concepts",
                "JavaScript and React basics"
            ]
        },

        "Frontend Developer": {
            "description": "Build attractive and responsive websites.",
            "skills": [
                "HTML",
                "CSS",
                "JavaScript",
                "Responsive Design",
                "React JS",
                "Git and GitHub"
            ],
            "projects": [
                "Portfolio Website",
                "E-commerce Website",
                "Weather Application"
            ],
            "interview": [
                "HTML and CSS questions",
                "JavaScript concepts",
                "React interview questions"
            ]
        },

        "Backend Developer": {
            "description": "Build server-side applications and APIs.",
            "skills": [
                "Python",
                "SQL",
                "SQLite or MySQL",
                "Flask or Django",
                "REST APIs",
                "Git and GitHub"
            ],
            "projects": [
                "Login and Registration System",
                "Employee Management System",
                "REST API Project"
            ],
            "interview": [
                "Python OOP",
                "Database queries",
                "API concepts",
                "Backend development questions"
            ]
        },

        "Data Analyst": {
            "description": "Analyze data and create useful business reports.",
            "skills": [
                "Python",
                "SQL",
                "NumPy",
                "Pandas",
                "Excel",
                "Power BI",
                "Data Visualization"
            ],
            "projects": [
                "Sales Analysis",
                "Student Performance Analysis",
                "Customer Data Analysis"
            ],
            "interview": [
                "SQL queries",
                "Python and Pandas",
                "Excel questions",
                "Data analysis concepts"
            ]
        },

        "AI/ML Engineer": {
            "description": "Build intelligent applications using artificial intelligence and machine learning.",
            "skills": [
                "Python",
                "NumPy and Pandas",
                "Statistics",
                "Machine Learning",
                "Scikit-learn",
                "Deep Learning",
                "AI APIs"
            ],
            "projects": [
                "Spam Detection System",
                "House Price Prediction",
                "AI Chatbot"
            ],
            "interview": [
                "Python programming",
                "Statistics basics",
                "Machine Learning algorithms",
                "AI and ML concepts"
            ]
        }
    }

    if career not in roadmaps:
        career = "Python Full Stack Developer"

    selected_roadmap = roadmaps[career]

    return render_template(
        "roadmap.html",
        career=career,
        roadmap=selected_roadmap
    )

# CAREER GUIDANCE

@app.route("/guidance")
def guidance():

    # Check user login
    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    # Get selected career
    career = request.args.get(
        "career",
        "Python Full Stack Developer"
    )

    # Career guidance information
    guidance_data = {

        "Python Full Stack Developer": {

            "description":
            "Build complete web applications using frontend and backend technologies.",

            "skills": [
                "Python",
                "HTML",
                "CSS",
                "JavaScript",
                "React JS",
                "Flask",
                "SQL",
                "Git and GitHub"
            ],

            "learning": [
                "Improve Python programming",
                "Practice Flask and database integration",
                "Learn REST API development",
                "Improve React JS skills",
                "Understand Git and GitHub"
            ],

            "projects": [
                "Personal Portfolio Website",
                "Student Management System",
                "CareerConnect Job Portal"
            ],

            "interview": [
                "Practice Python coding questions",
                "Understand SQL joins and queries",
                "Prepare Flask interview questions",
                "Practice JavaScript fundamentals",
                "Explain your projects confidently"
            ],

            "job_tips": [
                "Create a professional resume",
                "Upload projects to GitHub",
                "Build a LinkedIn profile",
                "Apply for Python developer internships",
                "Practice technical interviews"
            ]
        },

        "Frontend Developer": {

            "description":
            "Create attractive, responsive and user-friendly websites.",

            "skills": [
                "HTML",
                "CSS",
                "JavaScript",
                "React JS",
                "Responsive Design",
                "Git and GitHub"
            ],

            "learning": [
                "Practice HTML semantic elements",
                "Improve CSS layouts",
                "Learn JavaScript DOM",
                "Understand React components",
                "Build responsive websites"
            ],

            "projects": [
                "Portfolio Website",
                "E-commerce Website",
                "Weather Application"
            ],

            "interview": [
                "Prepare HTML questions",
                "Understand CSS Flexbox and Grid",
                "Practice JavaScript coding",
                "Learn React hooks",
                "Explain your frontend projects"
            ],

            "job_tips": [
                "Build a strong portfolio",
                "Upload frontend projects to GitHub",
                "Create a LinkedIn profile",
                "Apply for frontend internships",
                "Practice UI development"
            ]
        },

        "Backend Developer": {

            "description":
            "Develop server-side applications, APIs and database systems.",

            "skills": [
                "Python",
                "Flask or Django",
                "SQL",
                "SQLite or MySQL",
                "REST APIs",
                "Git and GitHub"
            ],

            "learning": [
                "Improve Python programming",
                "Learn backend architecture",
                "Practice database operations",
                "Understand REST APIs",
                "Learn authentication and security"
            ],

            "projects": [
                "Login System",
                "Employee Management System",
                "REST API Application"
            ],

            "interview": [
                "Practice Python OOP",
                "Prepare SQL queries",
                "Understand API methods",
                "Learn database relationships",
                "Explain backend project logic"
            ],

            "job_tips": [
                "Build backend projects",
                "Learn API testing",
                "Maintain GitHub repositories",
                "Apply for backend internships",
                "Practice coding problems"
            ]
        },

        "Data Analyst": {

            "description":
            "Analyze data and create meaningful business insights.",

            "skills": [
                "Python",
                "SQL",
                "NumPy",
                "Pandas",
                "Excel",
                "Power BI",
                "Data Visualization"
            ],

            "learning": [
                "Practice SQL queries",
                "Learn Pandas data cleaning",
                "Understand NumPy arrays",
                "Practice data visualization",
                "Learn Excel and Power BI"
            ],

            "projects": [
                "Sales Data Analysis",
                "Student Performance Analysis",
                "Customer Data Analysis"
            ],

            "interview": [
                "Practice SQL joins",
                "Prepare Python questions",
                "Understand Pandas operations",
                "Learn data cleaning concepts",
                "Explain your analysis results"
            ],

            "job_tips": [
                "Create data analysis projects",
                "Upload notebooks to GitHub",
                "Build a Power BI portfolio",
                "Apply for data analyst internships",
                "Practice SQL interviews"
            ]
        },

        "AI/ML Engineer": {

            "description":
            "Develop intelligent applications using artificial intelligence and machine learning.",

            "skills": [
                "Python",
                "NumPy",
                "Pandas",
                "Statistics",
                "Machine Learning",
                "Scikit-learn",
                "Deep Learning"
            ],

            "learning": [
                "Strengthen Python programming",
                "Learn statistics and probability",
                "Practice data preprocessing",
                "Understand machine learning algorithms",
                "Build simple ML models"
            ],

            "projects": [
                "House Price Prediction",
                "Spam Detection System",
                "AI Chatbot"
            ],

            "interview": [
                "Practice Python questions",
                "Understand statistics",
                "Learn ML algorithms",
                "Understand model evaluation",
                "Explain your ML projects"
            ],

            "job_tips": [
                "Build beginner ML projects",
                "Understand model performance",
                "Upload projects to GitHub",
                "Apply for AI/ML internships",
                "Practice Python and ML interviews"
            ]
        }
    }

    # Handle invalid career selection
    if career not in guidance_data:
        career = "Python Full Stack Developer"

    # Get selected career information
    selected_guidance = guidance_data[career]

    # Display guidance page
    return render_template(
        "guidance.html",
        career=career,
        guidance=selected_guidance
    )
# Job Listings with Search and Filters
@app.route("/jobs")
def jobs():

    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))


    # Get search and filter values
    search = request.args.get("search", "").strip()
    location = request.args.get("location", "").strip()
    job_type = request.args.get("job_type", "").strip()
    skills = request.args.get("skills", "").strip()
    sort = request.args.get("sort", "newest")

    # Start SQL query
    query = """
        SELECT jobs.*, users.full_name
        FROM jobs
        JOIN users ON jobs.employer_id = users.id
        WHERE 1=1
    """

    parameters = []

    # Search by job title or company
    if search:
        query += """
            AND (
                jobs.title LIKE ?
                OR jobs.company LIKE ?
            )
        """
        search_value = f"%{search}%"
        parameters.extend([search_value, search_value])

    # Filter by location
    if location:
        query += " AND jobs.location LIKE ?"
        parameters.append(f"%{location}%")

    # Filter by job type
    if job_type:
        query += " AND jobs.job_type = ?"
        parameters.append(job_type)

    # Filter by skills
    if skills:
        query += " AND jobs.skills LIKE ?"
        parameters.append(f"%{skills}%")

    if sort == "oldest":
        query += " ORDER BY jobs.id ASC"
    elif sort == "salary_high":
        query += " ORDER BY CAST(jobs.salary AS REAL) DESC"
    elif sort == "salary_low":
       query += " ORDER BY CAST(jobs.salary AS REAL) ASC"
    else:
        query += " ORDER BY jobs.id DESC"

    connection = get_db_connection()

    job_list = connection.execute(
        query,
        parameters
    ).fetchall()

    connection.close()

    return render_template(
        "jobs.html",
        jobs=job_list,
        search=search,
        location=location,
        job_type=job_type,
        skills=skills,
        sort=sort
    )
@app.route("/save-job/<int:job_id>", methods=["POST"])
def save_job(job_id):

    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    connection = get_db_connection()

    job = connection.execute(
        "SELECT id FROM jobs WHERE id = ?",
        (job_id,)
    ).fetchone()

    if job is None:
        connection.close()
        flash("Job not found!")
        return redirect(url_for("jobs"))

    try:
        connection.execute("""
            INSERT INTO saved_jobs (user_id, job_id)
            VALUES (?, ?)
        """, (session["user_id"], job_id))

        connection.commit()
        flash("Job saved successfully!")

    except sqlite3.IntegrityError:
        flash("You have already saved this job!")

    connection.close()

    return redirect(url_for("jobs"))
@app.route("/my-saved-jobs")
def my_saved_jobs():

    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    connection = get_db_connection()

    saved_jobs = connection.execute("""
        SELECT
            jobs.*,
            saved_jobs.id AS saved_id,
            saved_jobs.saved_at
        FROM saved_jobs
        JOIN jobs
            ON saved_jobs.job_id = jobs.id
        WHERE saved_jobs.user_id = ?
        ORDER BY saved_jobs.id DESC
    """, (session["user_id"],)).fetchall()

    connection.close()

    return render_template(
        "my_saved_jobs.html",
        saved_jobs=saved_jobs
    )
@app.route("/remove-saved-job/<int:saved_id>", methods=["POST"])
def remove_saved_job(saved_id):

    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    connection = get_db_connection()

    cursor = connection.execute("""
        DELETE FROM saved_jobs
        WHERE id = ?
        AND user_id = ?
    """, (saved_id, session["user_id"]))

    connection.commit()
    connection.close()

    if cursor.rowcount == 1:
        flash("Saved job removed successfully!")
    else:
        flash("Saved job not found!")

    return redirect(url_for("my_saved_jobs"))

# Post a Job
@app.route("/post-job", methods=["GET", "POST"])
def post_job():
    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))
    
    if session.get("role", "").strip().lower() != "employer":
        flash("Only Employers can post jobs!")
        return redirect(url_for("dashboard"))
    
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        company = request.form.get("company", "").strip()
        location = request.form.get("location", "").strip()
        job_type = request.form.get("job_type", "").strip()
        salary = request.form.get("salary", "").strip()
        skills = request.form.get("skills", "").strip()

        description = request.form.get("description", "").strip()

        if not all([title, company, location, job_type, description]):
            flash("Please fill in all required fields!")
            return redirect(url_for("post_job"))

        connection = get_db_connection()

        connection.execute("""
            INSERT INTO jobs
            (employer_id, title, company, location,
             job_type, salary, skills, description)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            session["user_id"],
            title,
            company,
            location,
            job_type,
            salary,
            skills,
            description
        ))

        connection.commit()
        connection.close()

        flash("Job posted successfully!")
        return redirect(url_for("jobs"))

    return render_template("post_job.html")


# Job Details
@app.route("/job/<int:job_id>")
def job_details(job_id):

    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    connection = get_db_connection()

    # Get selected job
    job = connection.execute("""
        SELECT jobs.*, users.full_name
        FROM jobs
        JOIN users ON jobs.employer_id = users.id
        WHERE jobs.id = ?
    """, (job_id,)).fetchone()

    if job is None:
        connection.close()
        flash("Job not found!")
        return redirect(url_for("jobs"))

    # Find similar jobs using job type or location
    similar_jobs = connection.execute("""
        SELECT *
        FROM jobs
        WHERE id != ?
        AND (
            job_type = ?
            OR location = ?
        )
        ORDER BY id DESC
        LIMIT 4
    """, (
        job_id,
        job["job_type"],
        job["location"]
    )).fetchall()

    connection.close()

    return render_template(
        "job_details.html",
        job=job,
        similar_jobs=similar_jobs
    )

# Apply for a Job
@app.route("/apply/<int:job_id>", methods=["POST"])
def apply_job(job_id):

    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    cover_letter = request.form.get("cover_letter", "").strip()

    connection = get_db_connection()

    # Check whether the job exists
    job = connection.execute("""
        SELECT * FROM jobs WHERE id = ?
    """, (job_id,)).fetchone()

    if job is None:
        connection.close()
        flash("Job not found!")
        return redirect(url_for("jobs"))

    # Prevent users from applying to their own job
    if job["employer_id"] == session["user_id"]:
        connection.close()
        flash("You cannot apply for your own job!")
        return redirect(url_for("job_details", job_id=job_id))

    try:
        connection.execute("""
            INSERT INTO applications
            (job_id, user_id, cover_letter)
            VALUES (?, ?, ?)
        """, (job_id, session["user_id"], cover_letter))

        connection.commit()
        flash("Your job application was submitted successfully!")

    except sqlite3.IntegrityError:
        flash("You have already applied for this job!")

    finally:
        connection.close()

    return redirect(url_for("my_applications"))


# My Applications
@app.route("/my-applications")
def my_applications():


    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    connection = get_db_connection()

    application_list = connection.execute("""
        SELECT
            applications.id,
            applications.cover_letter,
            applications.status,
            applications.applied_at,
            jobs.title,
            jobs.company,
            jobs.location,
            jobs.job_type
        FROM applications
        JOIN jobs ON applications.job_id = jobs.id
        WHERE applications.user_id = ?
        ORDER BY applications.id DESC
    """, (session["user_id"],)).fetchall()
    print("APPLICATION DATA:")

    for application in application_list:
        print(
            application["id"],
            application["title"],
            application["status"]
        )

    connection.close()

    return render_template(
        "my_applications.html",
        applications=application_list
    )

# ==================================
# NOTIFICATIONS
# ==================================

@app.route("/notifications")
def notifications():

    # Check login
    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    connection = get_db_connection()

    # Get logged-in user's notifications
    notification_list = connection.execute("""
        SELECT *
        FROM notifications
        WHERE user_id = ?
        ORDER BY id DESC
    """, (session["user_id"],)).fetchall()

    connection.close()

    return render_template(
        "notifications.html",
        notifications=notification_list
    )



# ==================================
# MARK NOTIFICATION AS READ
# ==================================

@app.route("/mark-notification-read/<int:notification_id>",
           methods=["POST"])
def mark_notification_read(notification_id):

    # Check login
    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    connection = get_db_connection()

    # Mark only this user's notification as read
    connection.execute("""
        UPDATE notifications
        SET is_read = 1
        WHERE id = ?
        AND user_id = ?
    """, (notification_id, session["user_id"]))

    connection.commit()
    connection.close()

    flash("Notification marked as read!")

    return redirect(url_for("notifications"))

# DELETE NOTIFICATION
@app.route("/delete-notification/<int:notification_id>",
           methods=["POST"])
def delete_notification(notification_id):

    # Check login
    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    connection = get_db_connection()

    # Delete only the logged-in user's notification
    cursor = connection.execute("""
        DELETE FROM notifications
        WHERE id = ?
        AND user_id = ?
    """, (notification_id, session["user_id"]))

    connection.commit()
    connection.close()

    if cursor.rowcount == 1:
        flash("Notification deleted successfully!")
    else:
        flash("Notification not found!")

    return redirect(url_for("notifications"))



# ==================================
# EMPLOYER DASHBOARD
# ==================================

@app.route("/employer-dashboard")
def employer_dashboard():

    # Check login
    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    # Check employer permission
    if session.get("role", "").strip().lower() != "employer":
        flash("Only employers can access this page!")
        return redirect(url_for("dashboard"))

    connection = get_db_connection()

    # Get employer's posted jobs
    job_list = connection.execute("""
        SELECT
            jobs.*,
            COUNT(applications.id) AS total_applications
        FROM jobs
        LEFT JOIN applications
            ON jobs.id = applications.job_id
        WHERE jobs.employer_id = ?
        GROUP BY jobs.id
        ORDER BY jobs.id DESC
    """, (session["user_id"],)).fetchall()

    # Get applications for employer's jobs
    application_list = connection.execute("""
        SELECT
            applications.id AS application_id,
            applications.cover_letter,
            applications.status,
            applications.applied_at,
            jobs.title,
            jobs.company,
            users.full_name,
            users.email
        FROM applications
        JOIN jobs
            ON applications.job_id = jobs.id
        JOIN users
            ON applications.user_id = users.id
        WHERE jobs.employer_id = ?
        ORDER BY applications.id DESC
    """, (session["user_id"],)).fetchall()

    connection.close()

    return render_template(
        "employer_dashboard.html",
        jobs=job_list,
        applications=application_list
    )


# ==================================
# UPDATE APPLICATION STATUS
# ==================================

@app.route("/update-application/<int:application_id>", methods=["POST"])
def update_application(application_id):
    print("UPDATE APPLICATION ROUTE WORKING")

    # Check login
    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    # Check employer permission
    if session.get("role", "").strip().lower() != "employer":
        flash("Only employers can update applications!")
        return redirect(url_for("dashboard"))

    # Get selected status
    new_status = request.form.get("status", "").strip()

    if new_status not in ["Pending", "Accepted", "Rejected"]:
        flash("Invalid application status!")
        return redirect(url_for("employer_dashboard"))

    connection = get_db_connection()

    # Update application status
    cursor = connection.execute("""
        UPDATE applications
        SET status = ?
        WHERE id = ?
        AND job_id IN (
            SELECT id
            FROM jobs
            WHERE employer_id = ?
        )
    """, (
        new_status,
        application_id,
        session["user_id"]
    ))

    if cursor.rowcount == 1:

        # Find the job seeker
        application = connection.execute("""
            SELECT user_id
            FROM applications
            WHERE id = ?
        """, (application_id,)).fetchone()

        # Create notification
        if application:
            connection.execute("""
                INSERT INTO notifications (user_id, message)
                VALUES (?, ?)
            """, (
                application["user_id"],
                "Your job application status has been updated to " + new_status
            ))

        flash("Application status updated successfully!")

    else:
        flash("Application not found or you are not authorized!")

    connection.commit()
    connection.close()

    return redirect(url_for("employer_dashboard"))




# Admin Dashboard
@app.route("/admin-dashboard")
def admin_dashboard():

    # Check login
    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    # Check admin permission
    if session.get("role") != "Admin":
        flash("Access denied! Admin permission required.")
        return redirect(url_for("dashboard"))

    connection = get_db_connection()

    # Count registered users
    total_users = connection.execute("""
        SELECT COUNT(*) FROM users
    """).fetchone()[0]

    # Count posted jobs
    total_jobs = connection.execute("""
        SELECT COUNT(*) FROM jobs
    """).fetchone()[0]

    # Count applications
    total_applications = connection.execute("""
        SELECT COUNT(*) FROM applications
    """).fetchone()[0]

    total_jobs_seekers =connection.execute("""
       SELECT COUNT(*) FROM users
       WHERE role = 'Job Seeker'
    """).fetchone()[0]

    total_employers = connection.execute("""
        SELECT COUNT(*) FROM users
        WHERE role = 'Employer'
    """).fetchone()[0]

    
    

    # Get registered users
    user_list = connection.execute("""
        SELECT id, full_name, email, role
        FROM users
        ORDER BY id DESC
    """).fetchall()

    # Get all posted jobs
    job_list = connection.execute("""
        SELECT
            jobs.id,
            jobs.title,
            jobs.company,
            jobs.location,
            jobs.job_type,
            users.full_name
        FROM jobs
        JOIN users ON jobs.employer_id = users.id
        ORDER BY jobs.id DESC
    """).fetchall()

    connection.close()

    return render_template(
        "admin-dashboard.html",
        total_users=total_users,
        total_jobs=total_jobs,
        total_applications=total_applications,
        total_jobs_seekers=total_jobs_seekers,
        total_employers=total_employers,
        users=user_list,
        jobs=job_list
    )



# Admin - Delete Job
@app.route("/admin/delete-job/<int:job_id>", methods=["POST"])
def delete_job(job_id):

    # Check login
    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    # Check admin permission
    if session.get("role") != "Admin":
        flash("Access denied! Admin permission required.")
        return redirect(url_for("dashboard"))

    connection = get_db_connection()

    try:
        # Check whether job exists
        job = connection.execute("""
            SELECT id FROM jobs WHERE id = ?
        """, (job_id,)).fetchone()

        if job is None:
            flash("Job not found!")
            return redirect(url_for("admin_dashboard"))

        # Delete applications related to this job first
        connection.execute("""
            DELETE FROM applications
            WHERE job_id = ?
        """, (job_id,))

        # Delete the job
        connection.execute("""
            DELETE FROM jobs
            WHERE id = ?
        """, (job_id,))

        connection.commit()

        flash("Job and related applications deleted successfully!")

    except sqlite3.Error:
        connection.rollback()
        flash("Database error! Job could not be deleted.")

    finally:
        connection.close()

    return redirect(url_for("admin_dashboard"))

@app.route("/admin/update-role/<int:user_id>", methods=["POST"])
def update_user_role(user_id):

    # Check login
    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    # Check Admin permission
    if session.get("role") != "Admin":
        flash("Access denied! Admin permission required.")
        return redirect(url_for("dashboard"))

    # Prevent changing your own role
    if user_id == session["user_id"]:
        flash("You cannot change your own role!")
        return redirect(url_for("admin_dashboard"))

    # Get selected role
    new_role = request.form.get("role", "")

    # Allow only these roles
    if new_role not in ["Job Seeker", "Employer"]:
        flash("Invalid role selected!")
        return redirect(url_for("admin_dashboard"))

    connection = get_db_connection()

    cursor = connection.execute("""
        UPDATE users
        SET role = ?
        WHERE id = ?
    """, (new_role, user_id))

    connection.commit()

    if cursor.rowcount == 1:
        flash("User role updated successfully!")
    else:
        flash("User not found!")

    connection.close()

    return redirect(url_for("admin_dashboard"))

@app.route("/admin/delete-user/<int:user_id>", methods=["POST"])
def delete_user(user_id):

    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    if session.get("role") != "Admin":
        flash("Access denied! Admin permission required.")
        return redirect(url_for("dashboard"))

    if user_id == session["user_id"]:
        flash("You cannot delete your own account!")
        return redirect(url_for("admin_dashboard"))

    connection = get_db_connection()

    try:
        user = connection.execute(
            "SELECT id FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()

        if user is None:
            flash("User not found!")
            return redirect(url_for("admin_dashboard"))

        # Delete applications submitted by this user
        connection.execute(
            "DELETE FROM applications WHERE user_id = ?",
            (user_id,)
        )

        # Delete applications received for this user's jobs
        connection.execute("""
            DELETE FROM applications
            WHERE job_id IN (
                SELECT id FROM jobs WHERE employer_id = ?
            )
        """, (user_id,))

        # Delete jobs posted by this user
        connection.execute(
            "DELETE FROM jobs WHERE employer_id = ?",
            (user_id,)
        )

        # Delete user's profile
        connection.execute(
            "DELETE FROM profiles WHERE user_id = ?",
            (user_id,)
        )

        # Delete user account
        connection.execute(
            "DELETE FROM users WHERE id = ?",
            (user_id,)
        )

        connection.commit()
        flash("User account deleted successfully!")

    except sqlite3.Error:
        connection.rollback()
        flash("Database error! User could not be deleted.")

    finally:
        connection.close()

    return redirect(url_for("admin_dashboard"))



# 10. Display registered users

@app.route("/users")
def users():
    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    if session.get("role", "").strip().lower() != "admin":
        flash("Only Admin can access this page!")
        return redirect(url_for("dashboard"))    
    connection = get_db_connection()

    registered_users = connection.execute("""
        SELECT id, full_name, email, role
        FROM users
        ORDER BY id DESC
    """).fetchall()

    connection.close()

    return render_template(
        "users.html",
        users=registered_users
    )


# 11. Logout
@app.route("/logout")
def logout():

    session.clear()

    flash("You have logged out successfully!")

    return redirect(url_for("login"))


# 12. Test database
@app.route("/test-db")
def test_db():
    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    if session.get("role", "").strip().lower() != "admin":
        flash("Only Admin can access this page!")
        return redirect(url_for("dashboard"))

    connection = get_db_connection()

    tables = connection.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
    """).fetchall()

    connection.close()

    return render_template(
        "test_db.html",
        tables=tables
    )


# 13. Run application
if __name__ == "__main__":

    create_tables()

    app.run(debug=True)
