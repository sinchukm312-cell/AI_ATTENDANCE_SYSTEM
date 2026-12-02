from models import Session, User, Attendance, engine  # Added 'engine' here
import json
import datetime
import pandas as pd

def add_user(name, face_embedding_list):
    session = Session()
    embedding_str = json.dumps(face_embedding_list)
    new_user = User(name=name, face_embedding=embedding_str)
    session.add(new_user)
    session.commit()
    user_id = new_user.id
    session.close()
    return user_id

def mark_attendance(user_id, check_in_time=None):
    if not check_in_time:
        check_in_time = datetime.datetime.now()
    session = Session()
    schedule_time = datetime.datetime.combine(check_in_time.date(), datetime.time(9, 0))
    status = 'late' if check_in_time > schedule_time + datetime.timedelta(minutes=15) else 'present'
    date_str = check_in_time.strftime('%Y-%m-%d')
    attendance = Attendance(user_id=user_id, check_in_time=check_in_time, status=status, date=date_str)
    session.add(attendance)
    session.commit()
    session.close()
    return status

def get_user_by_embedding(embedding_list):
    session = Session()
    users = session.query(User).all()
    session.close()
    for user in users:
        stored = json.loads(user.face_embedding)
        if len(stored) == len(embedding_list) and all(abs(a - b) < 0.1 for a, b in zip(stored, embedding_list)):
            return user
    return None

def get_attendance_report(user_id=None, date=None):
    session = Session()
    query = session.query(Attendance)
    if user_id:
        query = query.filter(Attendance.user_id == user_id)
    if date:
        query = query.filter(Attendance.date == date)
    results = query.all()
    session.close()
    return [{'user_id': r.user_id, 'time': r.check_in_time, 'status': r.status} for r in results]

def generate_report():
    session = Session()
    df = pd.read_sql('SELECT * FROM attendance', engine)  # Now 'engine' is imported
    session.close()
    if not df.empty:
        late_count = df[df['status'] == 'late'].groupby('user_id').size()
        return late_count.to_dict()
    return {}