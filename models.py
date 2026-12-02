from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import datetime
import os  # Added for environment variable

Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    face_embedding = Column(Text)  # Store as JSON string (e.g., list of floats)
    enrollment_date = Column(DateTime, default=datetime.datetime.utcnow)

class Attendance(Base):
    __tablename__ = 'attendance'
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False)
    check_in_time = Column(DateTime, default=datetime.datetime.utcnow)
    status = Column(String(20), default='present')  # 'present', 'late', 'absent'
    date = Column(String(10))  # YYYY-MM-DD for easy querying

# Updated engine line for production
engine = create_engine(os.getenv('DATABASE_URL', 'sqlite:///attendance.db'))
Session = sessionmaker(bind=engine)
Base.metadata.create_all(engine)