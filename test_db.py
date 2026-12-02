from db_operations import add_user, mark_attendance, get_attendance_report
import datetime

add_user("John Doe", [0.1, 0.2, 0.3])
mark_attendance(1, datetime.datetime(2023, 10, 1, 9, 30))
report = get_attendance_report(user_id=1)
print(report)