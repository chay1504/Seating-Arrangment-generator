from pydantic import BaseModel
from typing import List, Optional
from datetime import date

class UserCreate(BaseModel):
    username: str
    password: str

class UserLogin(BaseModel):
    username: str
    password: str

class UserOut(BaseModel):
    id: int
    username: str

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None


# Branch Schemas
class BranchBase(BaseModel):
    name: str

class BranchCreate(BranchBase):
    pass

class Branch(BranchBase):
    id: int

    class Config:
        from_attributes = True


# Exam Hall Schemas
class ExamHallBase(BaseModel):
    name: str
    rows: int
    benches_per_row: int
    capacity_per_bench: int

class ExamHallCreate(ExamHallBase):
    pass

class ExamHall(ExamHallBase):
    id: int

    class Config:
        from_attributes = True

# Logical Classroom Schemas
class ClassroomBase(BaseModel):
    branch: str
    year: str
    section: str
    name: str

class ClassroomCreate(ClassroomBase):
    pass

class Classroom(ClassroomBase):
    id: int
    student_count: int = 0
    
    class Config:
        from_attributes = True

# Student Schemas
class StudentBase(BaseModel):
    name: str
    roll_no: str
    hall_ticket_no: str
    classroom_id: int

class StudentCreate(StudentBase):
    pass

class Student(StudentBase):
    id: int
    
    class Config:
        from_attributes = True

class ExamBase(BaseModel):
    name: str
    date: date

class ExamCreate(ExamBase):
    exam_hall_ids: List[int]
    classroom_ids: List[int]

class Exam(ExamBase):
    id: int
    
    class Config:
        from_attributes = True

class SeatingAllocationSchema(BaseModel):
    exam_id: int
    student_roll_no: str
    exam_hall_id: int
    row: int
    bench: int
    seat_index: int

    class Config:
        from_attributes = True

class StudentLogin(BaseModel):
    roll_no: str
    hall_ticket_no: str

class StudentExamOut(BaseModel):
    id: int
    name: str
    date: date
    
    class Config:
        from_attributes = True

class StudentSeatingOut(BaseModel):
    exam_name: str
    exam_date: date
    hall_name: str
    row: int
    bench: int
    seat_index: int
    total_rows: int
    total_benches: int
    total_capacity: int
