from flask import Flask, render_template, redirect, url_for, request, session, flash,jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date, timedelta
import calendar



app = Flask(__name__)

# -------------------- BASIC CONFIG --------------------

app.secret_key = "lifetrack_secret_key"

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///lifetrack.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# -------------------- DATABASE MODELS --------------------

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)


class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    completed = db.Column(db.Boolean, default=False)
    category = db.Column(db.String(50))   # 👈 ADD THIS
    focus_hours = db.Column(db.Float, default=0)
    created_at = db.Column(db.DateTime, default=datetime.now)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)


class Schedule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    start_time = db.Column(db.String(10), nullable=False)
    title = db.Column(db.String(100), nullable=False)
    duration = db.Column(db.String(50))
    category = db.Column(db.String(100))
    color=db.Column(db.String(50))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)


class Habit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    icon = db.Column(db.String(10))
    days = db.Column(db.PickleType)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

class Note(db.Model):

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False)
    title = db.Column(db.String(200))
    content = db.Column(db.Text)
    style = db.Column(db.String(20))
    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

# -------------------- HOME --------------------

@app.route('/')
def home():
    return render_template("home.html")


# -------------------- REGISTER --------------------

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':

        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        if not username or not email or not password:
            flash("All fields are required!")
            return redirect(url_for('signup'))

        if password != confirm_password:
            flash("Passwords do not match!")
            return redirect(url_for('signup'))

        user_exists = User.query.filter(
            (User.username == username) | (User.email == email)
        ).first()

        if user_exists:
            flash("User already exists!")
            return redirect(url_for('signup'))

        hashed_password = generate_password_hash(password)

        new_user = User(
            username=username,
            email=email,
            password=hashed_password
        )

        db.session.add(new_user)
        db.session.commit()

        
        return redirect(url_for('signin'))

    return render_template("signup.html")


# -------------------- LOGIN --------------------

@app.route('/signin', methods=['GET', 'POST'])
def signin():

    error = None

    if request.method == 'POST':

        email = request.form.get('email').strip().lower()
        password = request.form.get('password')

        user = User.query.filter_by(email=email).first()

        # ❌ User does not exist
        if not user:
            error = "No account found with this email. Please sign up."

        # ❌ Wrong password
        elif not check_password_hash(user.password, password):
            error = "Incorrect password."

        # ✅ Login success
        else:
            session.clear()
            session['user_id'] = user.id
            session['username'] = user.username
            session['is_admin'] = user.is_admin

            if user.is_admin:
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('user_dashboard'))

    return render_template("signin.html", error=error)

# -------------------- create admin --------------------

@app.route('/create_admin')
def create_admin():

    hashed_password = generate_password_hash("admin123")

    admin = User(
        username="admin",
        email="admin@lifetrack.com",
        password=hashed_password,
        is_admin=True
    )

    db.session.add(admin)
    db.session.commit()

    return "Admin created!"


# -------------------- USER DASHBOARD --------------------

@app.route('/user_dashboard')
def user_dashboard():

    if 'user_id' not in session:
        return redirect(url_for('signin'))

    user_id = session['user_id']
    username = session['username']
    
    user = User.query.get(user_id)  

    today = date.today()
    start = datetime.combine(today, datetime.min.time())
    end = start + timedelta(days=1)

    # 🔹 Today's tasks
    today_tasks = Task.query.filter_by(user_id=user_id).all()

    # 🔹 Habits
    habits = Habit.query.filter_by(user_id=user_id).all()

    def calculate_streak(days):

        if not days:
            return 0

        streak = 0

        for d in days:
            if d:
                streak += 1

        return streak

    habit_data = []

    for habit in habits:
        habit_data.append({
            "id": habit.id,
            "name": habit.name,
            "icon": habit.icon if habit.icon else "🔁",
            "days": habit.days,
            "streak": calculate_streak(habit.days)
        })

    # 🔥 Habit progress (done habits / total habits)
    habits_done = sum(1 for h in habit_data if any(h["days"]))
    habits_total = len(habit_data)

    total_streak = sum(h["streak"] for h in habit_data)

    # 🔹 Task progress
    total_tasks = len(today_tasks)

    completed_tasks = len([
        t for t in today_tasks if t.completed
    ])

    remaining_tasks = total_tasks - completed_tasks

    # 🔹 Focus hours
    total_focus_hours = sum(
        t.focus_hours or 0 for t in today_tasks
    )

    # 🔹 Productivity calculation
    task_score = completed_tasks / total_tasks if total_tasks > 0 else 0
    habit_score = habits_done / habits_total if habits_total > 0 else 0

    focus_target = 8
    focus_score = min(total_focus_hours / focus_target, 1)

    productivity = int(
        (task_score * 0.5 +
         habit_score * 0.3 +
         focus_score * 0.2) * 100
    )


    notes = Note.query.filter_by(
        user_id=user_id
    ).order_by(Note.created_at.desc()).limit(6).all()

    # 📅 Calendar
    year = today.year
    month = today.month
    cal = calendar.monthcalendar(year, month)
    month_name = calendar.month_name[month]

    # 🔹 All tasks
    all_tasks = Task.query.filter_by(
        user_id=user_id
    ).order_by(Task.created_at.desc()).all()

    # 🔹 Events
    events = Schedule.query.filter_by(
        user_id=user_id
    ).order_by(Schedule.start_time).all()

    return render_template(
        "user_dashboard.html",
        username=username,
        email=user.email,
        total_tasks=total_tasks,
        completed_tasks=completed_tasks,
        remaining_tasks=remaining_tasks,
        total_focus_hours=total_focus_hours,
        productivity=productivity,
        events=events,
        calendar=cal,
        month_name=month_name,
        year=year,
        today=today.day,
        tasks=all_tasks,
        habits=habit_data,
        streak=total_streak,
        notes=notes,
        habits_done=habits_done,
        habits_total=habits_total
    )

@app.route('/save_focus', methods=['POST'])
def save_focus():

    if 'user_id' not in session:
        return {"status": "error"}

    user_id = session['user_id']

    minutes = request.json.get("minutes", 0)

    task = Task.query.filter_by(user_id=user_id)\
        .order_by(Task.created_at.desc()).first()

    if task:
        task.focus_hours = (task.focus_hours or 0) + minutes/60
        db.session.commit()

    return {"status": "success"}

@app.route("/add_task", methods=["GET", "POST"])
def add_task():

    if request.method == "POST":

        new_task = Task(
            title=request.form['title'],
            category=request.form['category'],
            focus_hours=float(request.form.get("focus_hours", 0)),
            completed=False,
            user_id=session['user_id']
        )

        db.session.add(new_task)
        db.session.commit()

        return redirect(url_for("user_dashboard"))

    return render_template("tasks.html")

@app.route("/task")
def task_page():

    if 'user_id' not in session:
        return redirect(url_for('signin'))

    return render_template("tasks.html")

@app.route("/delete_task/<int:task_id>", methods=["POST"])
def delete_task(task_id):

    if 'user_id' not in session:
        return redirect(url_for('signin'))

    task = Task.query.get_or_404(task_id)

    # Security check (VERY IMPORTANT)
    if task.user_id != session['user_id']:
        return redirect(url_for('user_dashboard'))

    db.session.delete(task)
    db.session.commit()

    return redirect(url_for('user_dashboard'))


@app.route('/complete_task/<int:task_id>', methods=['POST'])
def complete_task(task_id):

    task = Task.query.get(task_id)

    if task:
        if task.completed:
            task.completed = False
        else:
            task.completed = True

        db.session.commit()

    return redirect(url_for('user_dashboard'))

# -------------------- ADD SCHEDULE EVENT --------------------

@app.route("/schedule", methods=["GET", "POST"])
def schedule():

    if 'user_id' not in session:
        return redirect(url_for('signin'))

    user_id = session['user_id']

    if request.method == "POST":

        new_event = Schedule(
            start_time=request.form["time"],
            title=request.form["task"],
            duration=request.form["duration"],
            category=request.form["section"],
            color = request.form['color'] ,
            user_id=user_id
        )

        db.session.add(new_event)
        db.session.commit()

        return redirect(url_for("user_dashboard"))

    events = Schedule.query.filter_by(user_id=user_id)\
        .order_by(Schedule.start_time).all()

    return render_template("schedule.html", events=events)


# -------------------- DELETE EVENT --------------------

@app.route('/delete_event/<int:event_id>')
def delete_event(event_id):

    if 'user_id' not in session:
        return redirect(url_for('signin'))

    event = Schedule.query.get_or_404(event_id)

    if event.user_id == session['user_id']:
        db.session.delete(event)
        db.session.commit()

    return redirect(url_for('user_dashboard'))


# -------------------- HABITS --------------------
@app.route("/manage", methods=["GET", "POST"])
def manage():
    if request.method == "POST":
        name = request.form["name"]
        icon = request.form.get("icon")
        days = request.form.getlist("days")

        new_habit = Habit(
            name=name,
            icon=icon,
            days=days,
            user_id=session["user_id"]
        )

        db.session.add(new_habit)
        db.session.commit()

        return redirect(url_for("manage"))

    habits = Habit.query.filter_by(user_id=session["user_id"]).all()

    return render_template("manage_habits.html", habits=habits)

@app.route("/delete/<int:id>")
def delete(id):
    habit = Habit.query.get_or_404(id)
    db.session.delete(habit)
    db.session.commit()
    return redirect(url_for("manage"))

@app.route('/toggle/<int:habit_id>/<int:day>', methods=['POST'])
def toggle(habit_id, day):
    habit = Habit.query.get_or_404(habit_id)

    # Ensure list has 7 days
    if len(habit.days) < 7:
        habit.days = habit.days + [False] * (7 - len(habit.days))

    # Copy list so SQLAlchemy detects change
    days = list(habit.days)
    days[day] = not days[day]
    habit.days = days

    db.session.commit()

    # Calculate streak
    streak = 0
    for i in range(day, -1, -1):
        if habit.days[i]:
            streak += 1
        else:
            break

    return jsonify({"day_value": habit.days[day], "streak": streak})

@app.route('/notes')
def notes():

    if 'user_id' not in session:
        return redirect(url_for('signin'))

    return render_template("notes.html")


@app.route('/notes/add', methods=['POST'])
def add_note():

    if 'user_id' not in session:
        return '', 401

    data = request.get_json()

    note = Note(
        user_id=session['user_id'],
        title=data.get('title'),
        content=data.get('content'),
        style=data.get('style')
    )

    db.session.add(note)
    db.session.commit()

    return render_template("tasks.html")


@app.route('/notes/delete/<int:note_id>', methods=['POST'])
def delete_note(note_id):

    if 'user_id' not in session:
        return '', 401

    note = Note.query.filter_by(
        id=note_id,
        user_id=session['user_id']
    ).first()

    if note:
        db.session.delete(note)
        db.session.commit()

    return redirect(url_for('user_dashboard'))

# -------------------- ADMIN DASHBOARD --------------------

@app.route('/admin')
def admin_dashboard():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('signin'))

    total_habits = Habit.query.count()
    total_tasks = Task.query.count()
    total_schedules = Schedule.query.count()

    # Sum of focus hours from tasks
    total_focus_sessions = db.session.query(db.func.sum(Task.focus_hours)).scalar() or 0

    total = total_habits + total_tasks + total_schedules + total_focus_sessions

    if total == 0:
        usage = {
            "habit": 0,
            "task": 0,
            "schedule": 0,
            "focus": 0
        }
    else:
        usage = {
            "habit": round((total_habits / total) * 100),
            "task": round((total_tasks / total) * 100),
            "schedule": round((total_schedules / total) * 100),
            "focus": round((total_focus_sessions / total) * 100)
        }

    print(usage)  # Add this to check the output

    return render_template("admin_dashboard.html", usage=usage)
# -------------------- LOGOUT --------------------

from flask import session, redirect, url_for

@app.route('/logout', methods=['POST'])
def logout():
    # Clear session data
    session.pop('user_id', None)
    session.pop('is_admin', None)
    session.pop('username', None)  # Add any other session variables you are using

    # Redirect to the login page
    return redirect(url_for('signin'))


# -------------------- RUN APP --------------------

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)