import cv2
import face_recognition
import pickle
import sqlite3
from datetime import datetime

# Load face encodings
try:
    with open('face_encodings.pkl', 'rb') as f:
        known_face_encodings = pickle.load(f)
except FileNotFoundError:
    print("No face encodings found. Please add students first.")
    exit()

# Database connection
conn = sqlite3.connect('attendance.db')
c = conn.cursor()

# Create/update table if not exists
c.execute('''CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                class TEXT,
                section TEXT,
                subject TEXT,
                date TEXT,
                time TEXT,
                status TEXT,
                penalty INTEGER DEFAULT 0,
                parent_email TEXT,
                parent_whatsapp TEXT
            )''')
conn.commit()

# Get current day and time
now = datetime.now()
current_day = now.strftime('%A')  # e.g., 'Monday'
current_time = now.strftime('%H:%M:%S')
current_date = now.strftime('%Y-%m-%d')

# Query active timetable entries for current day and time
c.execute("""
    SELECT class, section, subject, start_time, end_time 
    FROM timetable 
    WHERE day = ? AND start_time <= ? AND end_time >= ?
""", (current_day, current_time, current_time))
active_entries = c.fetchall()

if not active_entries:
    print(f"No active classes found for {current_day} at {current_time}. Check timetable.")
    conn.close()
    exit()

print(f"Active classes at {current_time} on {current_day}:")
for entry in active_entries:
    print(f"  - {entry[0]} {entry[1]}: {entry[2]} ({entry[3]} - {entry[4]})")

# Initialize webcam
video_capture = cv2.VideoCapture(0)
if not video_capture.isOpened():
    print("Error: Could not open webcam.")
    exit()

# Check if already logged today for each active entry
logged_today = {}
for entry in active_entries:
    class_, section, subject, _, _ = entry
    key = f"{class_}_{section}"
    c.execute("SELECT name FROM attendance WHERE date = ? AND class = ? AND section = ? AND subject = ?", 
              (current_date, class_, section, subject))
    logged_today[key] = [row[0] for row in c.fetchall()]

recognized_names = set()

while True:
    ret, frame = video_capture.read()
    if not ret:
        break

    # Convert to RGB
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    # Find faces
    face_locations = face_recognition.face_locations(rgb_frame)
    face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)

    for face_encoding, face_location in zip(face_encodings, face_locations):
        name = "Unknown"

        # Check against all active entries
        for entry in active_entries:
            class_, section, subject, _, _ = entry
            key = f"{class_}_{section}"
            if key in known_face_encodings:
                encodings = known_face_encodings[key]['encodings']
                names_list = known_face_encodings[key]['names']
                matches = face_recognition.compare_faces(encodings, face_encoding)

                if True in matches:
                    first_match_index = matches.index(True)
                    name = names_list[first_match_index]

                    if name not in logged_today[key] and name not in recognized_names:
                        # Log attendance with subject
                        c.execute("INSERT INTO attendance (name, class, section, subject, date, time, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                  (name, class_, section, subject, current_date, current_time, 'Present'))
                        conn.commit()
                        recognized_names.add(name)
                        print(f"Logged: {name} - Present in {class_} {section} for {subject} at {current_time}")
                    break  # Stop checking other entries for this face

        # Draw rectangle and name
        top, right, bottom, left = face_location
        cv2.rectangle(frame, (left, top), (right, bottom), (0, 255, 0), 2)
        cv2.putText(frame, name, (left, top - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 255, 0), 2)

    cv2.imshow('Attendance System', frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

video_capture.release()
cv2.destroyAllWindows()
conn.close()
print("Attendance session ended.")