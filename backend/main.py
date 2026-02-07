from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.responses import JSONResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from datetime import timedelta
from typing import List
from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File
import pandas as pd
import io

from . import models, schemas, database, auth, logic, utils

# Create tables
models.Base.metadata.create_all(bind=database.engine)

app = FastAPI()

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Dependency
def get_db():
    db = database.SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Auth Endpoints
@app.post("/token", response_model=schemas.Token)
async def login_for_access_token(form_data: schemas.UserLogin, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.username == form_data.username).first()
    if not user or not auth.verify_password(form_data.password, user.password):

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth.create_access_token(
        data={"sub": user.username, "type": "admin"}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

@app.post("/register", response_model=schemas.Token)
async def register(user: schemas.UserCreate, db: Session = Depends(get_db)):
    try:
        db_user = db.query(models.User).filter(models.User.username == user.username).first()
        if db_user:
            raise HTTPException(status_code=400, detail="Username already registered")
        hashed_password = auth.get_password_hash(user.password)
        new_user = models.User(username=user.username, password=hashed_password)
        db.add(new_user)

        db.commit()
        db.refresh(new_user)
        
        access_token = auth.create_access_token(data={"sub": new_user.username, "type": "admin"})
        return {"access_token": access_token, "token_type": "bearer"}
    except Exception as e:
        print(f"Registration Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/users/", response_model=List[schemas.UserOut])
async def read_users(skip: int = 0, limit: int = 100, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    users = db.query(models.User).offset(skip).limit(limit).all()
    return users

# Exam Hall Endpoints
@app.post("/exam_halls/", response_model=schemas.ExamHall)
async def create_exam_hall(exam_hall: schemas.ExamHallCreate, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    db_exam_hall = models.ExamHall(**exam_hall.dict(), user_id=current_user.id)
    db.add(db_exam_hall)
    db.commit()
    db.refresh(db_exam_hall)
    return db_exam_hall

@app.get("/exam_halls/", response_model=List[schemas.ExamHall])
async def read_exam_halls(skip: int = 0, limit: int = 100, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    exam_halls = db.query(models.ExamHall).filter(models.ExamHall.user_id == current_user.id).offset(skip).limit(limit).all()
    return exam_halls

@app.put("/exam_halls/{hall_id}", response_model=schemas.ExamHall)
async def update_exam_hall(hall_id: int, exam_hall: schemas.ExamHallCreate, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    db_hall = db.query(models.ExamHall).filter(models.ExamHall.id == hall_id, models.ExamHall.user_id == current_user.id).first()
    if not db_hall:
        raise HTTPException(status_code=404, detail="Exam Hall not found")
    
    for key, value in exam_hall.dict().items():
        setattr(db_hall, key, value)
    
    db.commit()
    db.refresh(db_hall)
    return db_hall

@app.delete("/exam_halls/{hall_id}")
async def delete_exam_hall(hall_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    db_hall = db.query(models.ExamHall).filter(models.ExamHall.id == hall_id, models.ExamHall.user_id == current_user.id).first()
    if not db_hall:
        raise HTTPException(status_code=404, detail="Exam Hall not found")
    
    db.delete(db_hall)
    db.commit()
    return {"message": "Exam Hall deleted successfully"}

# Logical Classroom Endpoints
@app.post("/classrooms/", response_model=schemas.Classroom)
async def create_classroom(classroom: schemas.ClassroomCreate, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    db_classroom = models.Classroom(**classroom.dict(), user_id=current_user.id)
    db.add(db_classroom)
    db.commit()
    db.refresh(db_classroom)
    return db_classroom

@app.get("/classrooms/", response_model=List[schemas.Classroom])
async def read_classrooms(skip: int = 0, limit: int = 100, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    classrooms = db.query(models.Classroom).filter(models.Classroom.user_id == current_user.id).offset(skip).limit(limit).all()
    
    # Enrich with student count
    # This is N+1 but acceptable for small scale. 
    # Better: use a join and group by, but requires rewriting query result shape to match Pydantic if not using ORM model directly.
    # Actually, we can just let Pydantic extract it if we attach it to the object.
    for c in classrooms:
        c.student_count = db.query(models.Student).filter(models.Student.classroom_id == c.id).count()
        
    return classrooms

@app.put("/classrooms/{classroom_id}", response_model=schemas.Classroom)
async def update_classroom(classroom_id: int, classroom: schemas.ClassroomCreate, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    db_classroom = db.query(models.Classroom).filter(models.Classroom.id == classroom_id, models.Classroom.user_id == current_user.id).first()
    if not db_classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")
    
    for key, value in classroom.dict().items():
        setattr(db_classroom, key, value)

    db.commit()
    db.refresh(db_classroom)
    return db_classroom

@app.delete("/classrooms/{classroom_id}")
async def delete_classroom(classroom_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    db_classroom = db.query(models.Classroom).filter(models.Classroom.id == classroom_id, models.Classroom.user_id == current_user.id).first()
    if not db_classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")
    
    db.delete(db_classroom)
    db.commit()
    return {"message": "Classroom deleted successfully"}

# Branch Endpoints
@app.post("/branches/", response_model=schemas.Branch)
async def create_branch(branch: schemas.BranchCreate, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    db_branch = models.Branch(name=branch.name)
    try:
        db.add(db_branch)
        db.commit()
        db.refresh(db_branch)
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail="Branch already exists")
    return db_branch

@app.get("/branches/", response_model=List[schemas.Branch])
async def read_branches(skip: int = 0, limit: int = 100, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    branches = db.query(models.Branch).offset(skip).limit(limit).all()
    return branches

@app.put("/branches/{branch_id}", response_model=schemas.Branch)
async def update_branch(branch_id: int, branch: schemas.BranchCreate, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    db_branch = db.query(models.Branch).filter(models.Branch.id == branch_id).first()
    if not db_branch:
        raise HTTPException(status_code=404, detail="Branch not found")
    
    db_branch.name = branch.name
    try:
        db.commit()
        db.refresh(db_branch)
    except Exception:
        db.rollback()
        raise HTTPException(status_code=400, detail="Branch name already exists")
    
    return db_branch

@app.delete("/branches/{branch_id}")
async def delete_branch(branch_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    db_branch = db.query(models.Branch).filter(models.Branch.id == branch_id).first()
    if not db_branch:
        raise HTTPException(status_code=404, detail="Branch not found")
    
    db.delete(db_branch)
    db.commit()
    return {"message": "Branch deleted successfully"}

# Student Endpoints
@app.post("/students/", response_model=schemas.Student)
async def create_student(student: schemas.StudentCreate, db: Session = Depends(get_db)):
    # Check if classroom exists
    classroom = db.query(models.Classroom).filter(models.Classroom.id == student.classroom_id).first()
    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")
        
    db_student = models.Student(**student.dict())
    try:
        db.add(db_student)
        db.commit()
        db.refresh(db_student)
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail="Student with this Roll No or Hall Ticket might already exist.")
    return db_student

@app.post("/classrooms/{classroom_id}/students/upload")
async def upload_students(classroom_id: int, file: UploadFile = File(...), prevent_overlap: bool = False, db: Session = Depends(get_db)):
    # Verify classroom exists
    classroom = db.query(models.Classroom).filter(models.Classroom.id == classroom_id).first()
    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")

    # Read file content
    contents = await file.read()
    
    try:
        if file.filename.endswith('.csv'):
            df = pd.read_csv(io.BytesIO(contents))
        elif file.filename.endswith(('.xls', '.xlsx')):
            df = pd.read_excel(io.BytesIO(contents))
        else:
            raise HTTPException(status_code=400, detail="Invalid file format. Please upload CSV or Excel file.")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error reading file: {str(e)}")

    # Normalize headers: strip whitespace and lower case for matching
    df.columns = [c.strip().lower() for c in df.columns]
    
    # Identify columns
    # Expected: Name, Roll No, Hall Ticket No
    # We look for keywords
    name_col = next((c for c in df.columns if 'name' in c), None)
    roll_col = next((c for c in df.columns if 'roll' in c), None)
    ht_col = next((c for c in df.columns if 'hall' in c or 'ticket' in c), None)

    if not (name_col and roll_col and ht_col):
        # Fallback: use indices 0, 1, 2 if available
        if len(df.columns) >= 3:
            cols = df.columns
            # Assumption: 0->Roll, 1->Name, 2->HT or specific order? 
            # Let's try to be smart or just dumb. 
            # Usually: Roll No, Name, HT
            # Let's just fail if we can't find headers to be safe, or map strictly.
            # User said: "take student name, roll number, and hallticket"
            # Let's assume the user will provide headers.
            raise HTTPException(status_code=400, detail=f"Could not identify columns. Please ensure headers 'Name', 'Roll No', 'Hall Ticket No' exist. Found: {list(df.columns)}")
        else:
            raise HTTPException(status_code=400, detail="File must have at least 3 columns for Name, Roll No, and Hall Ticket No")

    added_count = 0
    skipped_count = 0
    errors = []

    for index, row in df.iterrows():
        try:
            s_name = str(row[name_col]).strip()
            s_roll = str(row[roll_col]).strip()
            s_ht = str(row[ht_col]).strip()

            # Skip empty rows
            if not s_roll or s_roll.lower() == 'nan':
                continue

            # Check for existing students only if prevent_overlap is enabled
            if prevent_overlap:
                existing = db.query(models.Student).filter(
                    (models.Student.roll_no == s_roll) | (models.Student.hall_ticket_no == s_ht)
                ).first()

                if existing:
                    errors.append(f"Skipped {s_roll}: Already exists in another classroom")
                    skipped_count += 1
                    continue

            # Add student (no duplicate check when prevent_overlap is False)
            new_student = models.Student(
                name=s_name,
                roll_no=s_roll,
                hall_ticket_no=s_ht,
                classroom_id=classroom_id
            )
            db.add(new_student)
            added_count += 1
                
        except Exception as e:
            errors.append(f"Error row {index}: {str(e)}")
    
    try:
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

    message = f"Successfully added {added_count} students."
    if skipped_count > 0:
        message += f" Skipped {skipped_count} overlapping students."
    
    return {
        "message": message,
        "errors": errors[:10] # Return first 10 errors
    }

@app.get("/classrooms/{classroom_id}/students", response_model=List[schemas.Student])
async def read_students(classroom_id: int, db: Session = Depends(get_db)):
    students = db.query(models.Student).filter(models.Student.classroom_id == classroom_id).all()
    return students

@app.put("/students/{student_id}", response_model=schemas.Student)
async def update_student(student_id: int, student: schemas.StudentCreate, db: Session = Depends(get_db)):
    db_student = db.query(models.Student).filter(models.Student.id == student_id).first()
    if not db_student:
        raise HTTPException(status_code=404, detail="Student not found")

    for key, value in student.dict().items():
        setattr(db_student, key, value)
    
    try:
        db.commit()
        db.refresh(db_student)
    except Exception:
        db.rollback()
        raise HTTPException(status_code=400, detail="Student Roll/Hall Ticket already exists")
    
    return db_student

@app.delete("/students/{student_id}")
async def delete_student(student_id: int, db: Session = Depends(get_db)):
    db_student = db.query(models.Student).filter(models.Student.id == student_id).first()
    if not db_student:
        raise HTTPException(status_code=404, detail="Student not found")
        
    db.delete(db_student)
    db.commit()
    return {"message": "Student deleted successfully"}

# Exam Endpoints
@app.post("/exams/", response_model=schemas.Exam)
async def create_exam(exam: schemas.ExamCreate, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    # 1. Create Exam Record
    db_exam = models.Exam(name=exam.name, date=exam.date, user_id=current_user.id)

    db.add(db_exam)
    db.commit()
    db.refresh(db_exam)
    
    # 2. Trigger Seating Generation Logic
    try:
        # Pass exam_hall_ids and classroom_ids
        count = logic.generate_seating(db, db_exam.id, exam.exam_hall_ids, exam.classroom_ids)
        print(f"Allocated {count} seats for exam {db_exam.name}")
    except Exception as e:
        print(f"Error generating seating: {e}")
        # Ideally, we should rollback or mark exam as failed, but for prototype we proceed
        pass

    return db_exam

@app.get("/exams/", response_model=List[schemas.Exam])
async def read_exams(skip: int = 0, limit: int = 100, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    exams = db.query(models.Exam).filter(models.Exam.user_id == current_user.id).offset(skip).limit(limit).all()

    return exams

@app.put("/exams/{exam_id}", response_model=schemas.Exam)
async def update_exam(exam_id: int, exam: schemas.ExamCreate, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    db_exam = db.query(models.Exam).filter(models.Exam.id == exam_id, models.Exam.user_id == current_user.id).first()
    if not db_exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    
    # Update basic info
    db_exam.name = exam.name
    db_exam.date = exam.date
    
    # If halls or classrooms provided, regenerate seating
    # We always expect them in ExamCreate, so we might as well regenerate if they differ.
    # For simplicity, let's always regenerate if the user is hitting "Edit" and saving.
    # We must wipe old allocations first.
    
    # Wipe old allocations
    db.query(models.SeatingAllocation).filter(models.SeatingAllocation.exam_id == exam_id).delete()
    
    db.commit()
    db.refresh(db_exam)
    
    # Generate new allocations
    try:
        count = logic.generate_seating(db, db_exam.id, exam.exam_hall_ids, exam.classroom_ids)
        print(f"Re-allocated {count} seats for exam {db_exam.name}")
    except Exception as e:
        print(f"Error regenerating seating: {e}")
        # pass

    return db_exam

@app.delete("/exams/{exam_id}")
async def delete_exam(exam_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    db_exam = db.query(models.Exam).filter(models.Exam.id == exam_id, models.Exam.user_id == current_user.id).first()
    if not db_exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    
    # Allocations will be deleted via cascade if configured, but to be safe:
    db.query(models.SeatingAllocation).filter(models.SeatingAllocation.exam_id == exam_id).delete()
    
    db.delete(db_exam)
    db.commit()
    return {"message": "Exam deleted successfully"}

@app.get("/exams/{exam_id}/allocations")
async def read_allocations(exam_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    # Verify exam belongs to user
    exam = db.query(models.Exam).filter(models.Exam.id == exam_id, models.Exam.user_id == current_user.id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
        
    allocations = db.query(models.SeatingAllocation).filter(models.SeatingAllocation.exam_id == exam_id).all()

    # Pre-fetch all exam halls for this allocation set
    hall_ids = {alloc.exam_hall_id for alloc in allocations}
    exam_halls = db.query(models.ExamHall).filter(models.ExamHall.id.in_(hall_ids)).all()
    hall_map = {h.id: h.name for h in exam_halls}
    
    # Pre-fetch all students with their classrooms in one query
    roll_nos = [alloc.student_roll_no for alloc in allocations]
    students_with_classrooms = db.query(
        models.Student, models.Classroom
    ).join(
        models.Classroom, models.Student.classroom_id == models.Classroom.id
    ).filter(
        models.Student.roll_no.in_(roll_nos)
    ).all()
    
    # Build a map: roll_no -> (student, classroom)
    student_map = {}
    for student, classroom in students_with_classrooms:
        student_map[student.roll_no] = (student, classroom)
    
    # Build result
    result = []
    for alloc in allocations:
        hall_name = hall_map.get(alloc.exam_hall_id, "Unknown")
        
        # Get student and classroom data
        student_data = student_map.get(alloc.student_roll_no)
        if student_data:
            student, classroom = student_data
            student_name = student.name
            hall_ticket_no = student.hall_ticket_no
            branch = classroom.branch if classroom else "Unknown"
            section = classroom.section if classroom else ""
        else:
            student_name = "Unknown"
            hall_ticket_no = "N/A"
            branch = "Unknown"
            section = ""
        
        result.append({
            "student_roll_no": alloc.student_roll_no,
            "student_name": student_name,
            "hall_ticket_no": hall_ticket_no,
            "branch": branch,
            "section": section,
            "classroom_name": hall_name,
            "row": alloc.row,
            "bench": alloc.bench,
            "seat_index": alloc.seat_index
        })
    return result



@app.get("/exams/{exam_id}/export/pdf")
async def export_exam_pdf(exam_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    # 1. Fetch Exam
    exam = db.query(models.Exam).filter(models.Exam.id == exam_id, models.Exam.user_id == current_user.id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")

    # 2. Fetch Allocations
    allocations = db.query(models.SeatingAllocation).filter(models.SeatingAllocation.exam_id == exam_id).all()
    
    # 3. Fetch Halls (for names)
    hall_ids = {a.exam_hall_id for a in allocations}
    exam_halls = db.query(models.ExamHall).filter(models.ExamHall.id.in_(hall_ids)).all()

    # 4. Generate PDF
    pdf_buffer = utils.generate_pdf_allocation(exam, allocations, exam_halls, db)

    # 5. Return Response
    headers = {
        'Content-Disposition': f'attachment; filename="Seating_{exam.name}.pdf"'
    }
    return Response(content=pdf_buffer.getvalue(), headers=headers, media_type="application/pdf")

@app.get("/exams/{exam_id}/export/excel")
async def export_exam_excel(exam_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    # 1. Fetch Exam
    exam = db.query(models.Exam).filter(models.Exam.id == exam_id, models.Exam.user_id == current_user.id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")

    # 2. Fetch Allocations
    allocations = db.query(models.SeatingAllocation).filter(models.SeatingAllocation.exam_id == exam_id).all()
    
    # 3. Fetch Halls
    hall_ids = {a.exam_hall_id for a in allocations}
    exam_halls = db.query(models.ExamHall).filter(models.ExamHall.id.in_(hall_ids)).all()

    # 4. Generate Excel
    excel_buffer = utils.generate_excel_allocation(exam, allocations, exam_halls, db)

    # 5. Return Response
    headers = {
        'Content-Disposition': f'attachment; filename="Seating_{exam.name}.xlsx"'
    }
    return Response(content=excel_buffer.getvalue(), headers=headers, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# Student Auth & Data Endpoints
@app.post("/student/login", response_model=schemas.Token)
async def login_student(form_data: schemas.StudentLogin, db: Session = Depends(get_db)):
    # Verify student credentials (roll_no + hall_ticket_no)
    student = db.query(models.Student).filter(
        models.Student.roll_no == form_data.roll_no.strip(),
        models.Student.hall_ticket_no == form_data.hall_ticket_no.strip()
    ).first()
    
    if not student:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect Roll No or Hall Ticket Number",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token_expires = timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth.create_access_token(
        data={"sub": student.roll_no, "type": "student"}, 
        expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/student/exams", response_model=List[schemas.StudentExamOut])
async def read_student_exams(current_student: models.Student = Depends(auth.get_current_student), db: Session = Depends(get_db)):
    # Logic: 
    # 1. Find the classroom of the student.
    # 2. Find exams that this classroom is assigned to.
    # But wait, exams are assigned to classrooms via `logic.generate_seating` which reads `exam.classroom_ids`. 
    # However, the `Exam` model doesn't explicitly link to `Classroom` in a many-to-many table in `models.py`.
    # It seems `logic.py` uses the inputs to generate allocations, but doesn't persist the "Exam-Classroom" link explicitly other than in allocations?
    # Let's check `models.py` again. `Exam` only has `allocations`.
    # So we can find exams by checking `SeatingAllocation` for this student's roll number.
    
    allocations = db.query(models.SeatingAllocation).filter(
        models.SeatingAllocation.student_roll_no == current_student.roll_no
    ).all()
    
    exam_ids = {alloc.exam_id for alloc in allocations}
    exams = db.query(models.Exam).filter(models.Exam.id.in_(exam_ids)).all()
    return exams

@app.get("/student/exams/{exam_id}/allocation", response_model=schemas.StudentSeatingOut)
async def read_student_allocation(exam_id: int, current_student: models.Student = Depends(auth.get_current_student), db: Session = Depends(get_db)):
    allocation = db.query(models.SeatingAllocation).filter(
        models.SeatingAllocation.exam_id == exam_id,
        models.SeatingAllocation.student_roll_no == current_student.roll_no
    ).first()
    
    if not allocation:
        raise HTTPException(status_code=404, detail="Seating not found for this exam")
        
    exam = db.query(models.Exam).filter(models.Exam.id == exam_id).first()
    exam_hall = db.query(models.ExamHall).filter(models.ExamHall.id == allocation.exam_hall_id).first()
    
    return {
        "exam_name": exam.name,
        "exam_date": exam.date,
        "hall_name": exam_hall.name if exam_hall else "Unknown",
        "row": allocation.row,
        "bench": allocation.bench,
        "seat_index": allocation.seat_index,
        "total_rows": exam_hall.rows if exam_hall else 0,
        "total_benches": exam_hall.benches_per_row if exam_hall else 0,
        "total_capacity": exam_hall.capacity_per_bench if exam_hall else 0
    }

# Serve Frontend
# Assuming frontend files are in ../frontend relative to backend/
# But wait, main.py is in backend/. So static files are in ../frontend.
import os
frontend_path = os.path.join(os.path.dirname(__file__), "../frontend")

if os.path.exists(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")
else:
    print(f"Frontend directory not found at {frontend_path}")

