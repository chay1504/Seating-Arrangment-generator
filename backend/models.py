from sqlalchemy import Column, Integer, String, ForeignKey, Date
from sqlalchemy.orm import relationship
from .database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    password = Column(String)


class Branch(Base):
    __tablename__ = "branches"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)


class ExamHall(Base):
    __tablename__ = "exam_halls"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    rows = Column(Integer)
    benches_per_row = Column(Integer)
    capacity_per_bench = Column(Integer)
    user_id = Column(Integer, ForeignKey("users.id")) # Link to User


class Classroom(Base):
    __tablename__ = "classrooms"

    id = Column(Integer, primary_key=True, index=True)
    branch = Column(String)
    year = Column(String)
    section = Column(String)
    # Computed name could be stored or generated: e.g. "CSE-3-A"
    name = Column(String, index=True) 
    user_id = Column(Integer, ForeignKey("users.id"))

    students = relationship("Student", back_populates="classroom")


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    roll_no = Column(String, index=True)  # Removed unique=True to allow same student in multiple classrooms
    hall_ticket_no = Column(String, index=True)  # Removed unique=True
    classroom_id = Column(Integer, ForeignKey("classrooms.id"))
    
    classroom = relationship("Classroom", back_populates="students")


class Exam(Base):
    __tablename__ = "exams"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    date = Column(Date)
    user_id = Column(Integer, ForeignKey("users.id")) # Link to User

    allocations = relationship("SeatingAllocation", back_populates="exam")

class SeatingAllocation(Base):
    __tablename__ = "seating_allocations"

    id = Column(Integer, primary_key=True, index=True)
    exam_id = Column(Integer, ForeignKey("exams.id"))
    student_roll_no = Column(String)
    exam_hall_id = Column(Integer, ForeignKey("exam_halls.id"))
    row = Column(Integer)
    bench = Column(Integer)
    seat_index = Column(Integer)

    exam = relationship("Exam", back_populates="allocations")
