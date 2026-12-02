from flask import Flask, render_template, request, redirect, url_for, flash, Response
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
import sqlite3
import os
from werkzeug.utils import secure_filename
import face_recognition
import pickle
import plotly.express as px
import pandas as pd
import smtplib
from email.mime.text import MIMEText
from twilio.rest import Client
import csv
import io

# Flask app setup
app = Flask(__name__)
app.secret_key = 'your_secret_key_here'  # Change to a random string
# Upload folder
UPLOAD_FOLDER = 'uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}

# Load face encodings
try:
    with open('face_encodings.pkl', 'rb') as f:
        encodings_data = pickle.load(f)
    if isinstance(encodings_data, tuple):
        # Convert old format to new dict
        encodings_data = {'UnknownClass_UnknownSection': {'encodings': encodings_data[0], 'names': encodings_data[1]}}
        with open('face_encodings.pkl', 'wb') as f:
            pickle.dump(encodings_data, f)
    known_face_encodings = encodings_data
except FileNotFoundError:
    known_face_encodings = {}

# Flask-Login setup
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

class User(UserMixin):
    def __init__(self, id):
        self.id = id

@login_manager.user_loader
def load_user(user_id):
    return User(user_id)

# Helper functions
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def send_email(to_email, subject, body):
    sender_email = 'your_gmail@gmail.com'  # Replace with your Gmail
    sender_password = 'your_app_password'  # Replace with Gmail app password
    msg = MIMEText(body)
    msg['Subject'] = subject
    msg['From'] = sender_email
    msg['To'] = to_email
    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, to_email, msg.as_string())
        server.quit()
        return True
    except Exception as e:
        print(f"Email error: {e}")
        return False

def send_whatsapp(to_number, message):
    account_sid = 'your_twilio_sid'  # Replace with Twilio SID
    auth_token = 'your_twilio_token'  # Replace with Twilio Auth Token
    twilio_number = 'whatsapp:+your_twilio_number'  # Replace with Twilio WhatsApp number
    client = Client(account_sid, auth_token)
    try:
        client.messages.create(body=message, from_=twilio_number, to=f'whatsapp:{to_number}')
        return True
    except Exception as e:
        print(f"WhatsApp error: {e}")
        return False

def check_absences_and_notify():
    absences_found = False  # <-- NEW

    # Get all students from database
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    c.execute("SELECT name, class, section, parent_email, parent_whatsapp FROM attendance")
    students = c.fetchall()
    conn.close()
    
    # Get today's attendance
    from datetime import date
    today = date.today().isoformat()
    
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    c.execute("SELECT name FROM attendance WHERE date = ? AND status = 'Present'", (today,))
    present_students = [row[0] for row in c.fetchall()]
    conn.close()
    
    # Check for absences and notify
    for student in students:
        name, class_, section, email, whatsapp = student
        if name not in present_students:
            absences_found = True  # <-- NEW

            message = (
                f"Dear Parent, your child {name} (Class {class_}, Section {section}) "
                f"was absent today ({today}). Please contact the school."
            )
            if email:
                send_email(email, "Student Absence Notification", message)
            if whatsapp:
                send_whatsapp(whatsapp, message)

    return absences_found   # <-- NEW return

# Routes
@app.route('/')
@login_required
def index():
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    c.execute("SELECT name, class, section, date, time, status, penalty FROM attendance ORDER BY date DESC, time DESC")
    records = c.fetchall()
    conn.close()
    return render_template('index.html', records=records)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if username == 'admin' and password == 'password':
            user = User(username)
            login_user(user)
            return redirect(url_for('index'))
        else:
            flash('Invalid credentials')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/report', methods=['GET', 'POST'])
@login_required
def report():
    name_filter = request.args.get('name', '')
    class_filter = request.args.get('class', '')
    section_filter = request.args.get('section', '')
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    query = "SELECT name, class, section, date, time, status, penalty FROM attendance WHERE 1=1"
    params = []
    if name_filter:
        query += " AND name LIKE ?"
        params.append(f'%{name_filter}%')
    if class_filter:
        query += " AND class = ?"
        params.append(class_filter)
    if section_filter:
        query += " AND section = ?"
        params.append(section_filter)
    query += " ORDER BY date DESC, time DESC"
    c.execute(query, params)
    records = c.fetchall()
    conn.close()
    return render_template('report.html', records=records, name_filter=name_filter, class_filter=class_filter, section_filter=section_filter)

@app.route('/charts')
@login_required
def charts():
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    c.execute("SELECT date, SUM(penalty) as total_penalty FROM attendance GROUP BY date ORDER BY date")
    data = c.fetchall()
    conn.close()
    if data:
        df = pd.DataFrame(data, columns=['Date', 'Total Penalty'])
        fig = px.bar(df, x='Date', y='Total Penalty', title='Penalties by Date')
        chart_html = fig.to_html(full_html=False)
    else:
        chart_html = '<p>No data available for charts.</p>'
    return render_template('charts.html', chart_html=chart_html)

@app.route('/add_student', methods=['GET', 'POST'])
@login_required
def add_student():
    if request.method == 'POST':
        name = request.form['name']
        class_ = request.form['class']
        section = request.form['section']
        parent_email = request.form['parent_email']
        parent_whatsapp = request.form['parent_whatsapp']
        file = request.files['file']
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            image = face_recognition.load_image_file(filepath)
            face_encodings = face_recognition.face_encodings(image)
            if face_encodings:
                new_encoding = face_encodings[0]
                key = f"{class_}_{section}"
                if key not in known_face_encodings:
                    known_face_encodings[key] = {'encodings': [], 'names': []}
                known_face_encodings[key]['encodings'].append(new_encoding)
                known_face_encodings[key]['names'].append(name)
                with open('face_encodings.pkl', 'wb') as f:
                    pickle.dump(known_face_encodings, f)
                # Save to DB
                conn = sqlite3.connect('attendance.db')
                c = conn.cursor()
                c.execute("INSERT INTO attendance (name, class, section, parent_email, parent_whatsapp) VALUES (?, ?, ?, ?, ?)", 
                          (name, class_, section, parent_email, parent_whatsapp))
                conn.commit()
                conn.close()
                flash(f'Student {name} added successfully!')
                os.remove(filepath)
            else:
                flash('No face detected in the image. Please upload a clearer photo.')
                os.remove(filepath)
        else:
            flash('Invalid file type. Please upload a PNG, JPG, or JPEG image.')
        return redirect(url_for('add_student'))
    return render_template('add_student.html')

@app.route('/run_attendance')
@login_required
def run_attendance():
    absences = check_absences_and_notify()

    if absences:
        flash('Absences found. Notifications sent.')
    else:
        flash('No absences today.')

    return redirect(url_for('index'))

@app.route('/admin_data', methods=['GET', 'POST'])
@login_required
def admin_data():
    if current_user.id != 'admin':
        flash('Access denied. Admin only.')
        return redirect(url_for('index'))
    
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    c.execute("SELECT name, class, section, date, time, status, penalty FROM attendance ORDER BY date DESC, time DESC")
    records = c.fetchall()
    conn.close()
    
    if request.method == 'POST' and 'export' in request.form:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Name', 'Class', 'Section', 'Date', 'Time', 'Status', 'Penalty'])
        writer.writerows(records)
        output.seek(0)
        return Response(output.getvalue(), mimetype='text/csv', headers={'Content-Disposition': 'attachment; filename=attendance_data.csv'})
    
    return render_template('admin_data.html', records=records)

@app.route('/timetable')
@login_required
def timetable():
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    c.execute("SELECT id, class, section, subject, day, start_time, end_time FROM timetable ORDER BY day, start_time")
    records = c.fetchall()
    conn.close()
    return render_template('timetable.html', records=records)

@app.route('/add_timetable', methods=['GET', 'POST'])
@login_required
def add_timetable():
    if request.method == 'POST':
        class_ = request.form['class']
        section = request.form['section']
        subject = request.form['subject']
        day = request.form['day']
        start_time = request.form['start_time']
        end_time = request.form['end_time']
        conn = sqlite3.connect('attendance.db')
        c = conn.cursor()
        c.execute("INSERT INTO timetable (class, section, subject, day, start_time, end_time) VALUES (?, ?, ?, ?, ?, ?)", 
                  (class_, section, subject, day, start_time, end_time))
        conn.commit()
        conn.close()
        flash('Timetable entry added successfully!')
        return redirect(url_for('timetable'))
    return render_template('add_timetable.html')

@app.route('/delete_timetable/<int:id>')
@login_required
def delete_timetable(id):
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    c.execute("DELETE FROM timetable WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash('Timetable entry deleted!')
    return redirect(url_for('timetable'))

@app.route('/timetable_report', methods=['GET', 'POST'])
@login_required
def timetable_report():
    class_filter = request.args.get('class', '')
    section_filter = request.args.get('section', '')
    subject_filter = request.args.get('subject', '')
    day_filter = request.args.get('day', '')
    
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    query = "SELECT class, section, subject, day, start_time, end_time FROM timetable WHERE 1=1"
    params = []
    if class_filter:
        query += " AND class = ?"
        params.append(class_filter)
    if section_filter:
        query += " AND section = ?"
        params.append(section_filter)
    if subject_filter:
        query += " AND subject = ?"
        params.append(subject_filter)
    if day_filter:
        query += " AND day = ?"
        params.append(day_filter)
    c.execute(query, params)
    timetable_entries = c.fetchall()
    
    attendance_records = []
    for entry in timetable_entries:
        class_, section, subject, day, start_time, end_time = entry
        c.execute("""
            SELECT name, date, time, status, penalty 
            FROM attendance 
            WHERE class = ? AND section = ? AND date LIKE ? AND time BETWEEN ? AND ?
            ORDER BY date DESC, time DESC
        """, (class_, section, f'%{day}%', start_time, end_time))
        records = c.fetchall()
        for record in records:
            attendance_records.append((class_, section, subject, day, start_time, end_time) + record)
    
    conn.close()
    
    if request.method == 'POST' and 'export' in request.form:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Class', 'Section', 'Subject', 'Day', 'Start Time', 'End Time', 'Name', 'Date', 'Time', 'Status', 'Penalty'])
        writer.writerows(attendance_records)
        output.seek(0)
        return Response(output.getvalue(), mimetype='text/csv', headers={'Content-Disposition': 'attachment; filename=timetable_attendance_report.csv'})
    
    return render_template('timetable_report.html', records=attendance_records, class_filter=class_filter, section_filter=section_filter, subject_filter=subject_filter, day_filter=day_filter)

@app.route('/clear_database')
@login_required
def clear_database():
    if current_user.id != 'admin':
        flash('Access denied. Admin only.')
        return redirect(url_for('index'))
    
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    c.execute("DELETE FROM attendance")
    c.execute("DELETE FROM timetable")
    conn.commit()
    conn.close()
    flash('Database cleared!')
    return redirect(url_for('index'))

# In app.py, add this to create tables if they don't exist
def create_tables():
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS attendance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT,
                    class TEXT,
                    section TEXT,
                    date TEXT,
                    time TEXT,
                    status TEXT,
                    penalty INTEGER DEFAULT 0,
                    parent_email TEXT,
                    parent_whatsapp TEXT
                )''')
    c.execute('''CREATE TABLE IF NOT EXISTS timetable (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    class TEXT,
                    section TEXT,
                    subject TEXT,
                    day TEXT,
                    start_time TEXT,
                    end_time TEXT
                )''')
    conn.commit()
    conn.close()

# Call it at the start of app.py
create_tables()

c.execute('''CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                class TEXT,
                section TEXT,
                subject TEXT,  # <-- Add this
                date TEXT,
                time TEXT,
                status TEXT,
                penalty INTEGER DEFAULT 0,
                parent_email TEXT,
                parent_whatsapp TEXT
            )''')

if __name__ == '__main__':
    app.run(debug=True)