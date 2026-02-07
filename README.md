# Exam Seating Arrangement System

A comprehensive web-based application designed to streamline the process of managing and generating exam seating arrangements. This system provides distinct portals for administrators to manage resources and generate plans, and for students to check their seat allocations.

## 🚀 Features

### for Administrators:
- **Dashboard:** At-a-glance overview of system status.
- **Manage Exam Halls:** Create and configure exam halls with specific row/bench capacities.
- **Manage Classrooms:** Organize students into logical classrooms (Branch, Year, Section).
- **Manage Exams:** Schedule exams and select participating classrooms and exam halls.
- **Generate Seating:** Automated algorithm to distribute students across selected halls, ensuring:
    - Randomized seating.
    - No two students from the same branch sit adjacent to each other.
- **Export:** Download seating arrangements in **PDF** and **Excel** formats.

### for Students:
- **Student Portal:** Login with Roll Number and Hall Ticket.
- **Seat View:** Visual representation of their assigned seat in the exam hall.

## 🛠️ Technology Stack

- **Backend:** Python (FastAPI)
- **Frontend:** HTML5, CSS3, JavaScript (Vanilla)
- **Database:** SQLite (Lightweight, file-based)
- **Styling:** Custom Neo-Brutalism Design System

## 📋 Prerequisites

- **Python 3.8** or higher installed on your system.
- A modern web browser (Chrome, Edge, Firefox).

## 📥 Installation

1. **Clone the Repository**
   ```bash
   git clone https://github.com/chay1504/Seating-Arrangment-generator.git
   cd Seating-Arrangment-generator
   ```

2. **Run the Application (Windows)**
   Simply double-click the `run_app.bat` file in the root directory. 
   
   This script will automatically:
   - Check if Python is installed.
   - Install all necessary dependencies (`requirements.txt`).
   - Open the application in your default web browser.
   - Start the backend server.

   **OR** (Manual Setup)

   ```bash
   # Create a virtual environment (optional but recommended)
   python -m venv venv
   .\venv\Scripts\activate

   # Install dependencies
   pip install -r requirements.txt

   # Run the server
   python -m uvicorn backend.main:app --reload
   ```

3. **Access the Application**
   - Frontend: `http://127.0.0.1:8000/frontend/landing.html` (Opened automatically by bat script)
   - API Docs: `http://127.0.0.1:8000/docs`

## 💡 Usage Guide

1. **Registration/Login:** 
   - Open the app.
   - Register a new Admin account.
   - Login to access the dashboard.

2. **Setup Data:**
   - Go to **Exam Halls** -> Create halls (e.g., Hall A, Hall B).
   - Go to **Classrooms** -> Create classrooms -> Add Students (or Import from CSV/Excel).

3. **Create Exam:**
   - Go to **Exams** -> New Exam.
   - Select the classrooms taking the exam.
   - Select the exam halls to use.
   - Click **Generate Seating**.

4. **View & Export:**
   - Click "View Seating" on the exam card.
   - See the visual map.
   - Click "Download PDF" or "Download Excel" for hard copies.

## 🤝 Contributing

Contributions, issues, and feature requests are welcome!

## 📄 License

[MIT](https://choosealicense.com/licenses/mit/)
