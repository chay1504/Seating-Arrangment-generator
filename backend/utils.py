import io
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
import pandas as pd
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from . import models

# Constants for colors
COLOR_OCCUPIED_BG = colors.HexColor("#1e3a8a")
COLOR_OCCUPIED_TEXT = colors.white
COLOR_EMPTY_BG = colors.HexColor("#d1e7dd")
COLOR_EMPTY_BORDER = colors.HexColor("#a3cfbb")
COLOR_EMPTY_TEXT = colors.HexColor("#0f5132") 

# Excel Colors
XL_FILL_OCCUPIED = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
XL_FONT_OCCUPIED = Font(color="FFFFFF", bold=True)
XL_FILL_EMPTY = PatternFill(start_color="D1E7DD", end_color="D1E7DD", fill_type="solid")
XL_FONT_EMPTY = Font(color="0F5132", bold=True)
XL_BORDER = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))


def generate_pdf_allocation(exam: models.Exam, allocations: list, exam_halls: list, db):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), rightMargin=20, leftMargin=20, topMargin=20, bottomMargin=20)
    
    elements = []
    styles = getSampleStyleSheet()
    title_style = styles["Title"]
    heading_style = styles["Heading2"]
    
    # Build a map of roll_no -> (branch, section) for quick lookup
    roll_to_info = {}
    for alloc in allocations:
        student = db.query(models.Student).filter(models.Student.roll_no == alloc.student_roll_no).first()
        if student and student.classroom:
            roll_to_info[alloc.student_roll_no] = {
                "branch": student.classroom.branch,
                "section": student.classroom.section
            }
        else:
            roll_to_info[alloc.student_roll_no] = {"branch": "?", "section": "?"}
    
    # Title
    elements.append(Paragraph(f"Seating Arrangement - {exam.name}", title_style))
    elements.append(Paragraph(f"Date: {exam.date}", styles["Normal"]))
    elements.append(Spacer(1, 12))
    
    # Process each hall
    for i, hall in enumerate(exam_halls):
        if i > 0:
            elements.append(PageBreak())
            
        elements.append(Paragraph(f"Exam Hall: {hall.name}", heading_style))
        elements.append(Spacer(1, 12))
        
        # Dimensions
        rows = hall.rows
        benches = hall.benches_per_row
        capacity = hall.capacity_per_bench
        
        # Filter allocations for this hall
        hall_allocs = [a for a in allocations if a.exam_hall_id == hall.id]
        
        hall_table_data = []
        
        for r in range(1, rows + 1):
            row_data = []
            for b in range(1, benches + 1):
                # Build Bench Table
                bench_data = [[]] # 1 Row of seats
                
                seat_styles = []
                for s in range(1, capacity + 1):
                    # Find allocation
                    alloc = next((a for a in hall_allocs if a.row == r and a.bench == b and a.seat_index == s), None)
                    
                    if alloc:
                        # Occupied - show branch abbrev + section + roll
                        info = roll_to_info.get(alloc.student_roll_no, {"branch": "?", "section": "?"})
                        branch = info["branch"][:3].upper()
                        section = info["section"][:1].upper() if info["section"] else ""
                        text = f"{branch}-{section}\n{alloc.student_roll_no[-3:]}"
                        bench_data[0].append(text)
                        # Style (col, row)
                        seat_styles.append(('BACKGROUND', (s-1, 0), (s-1, 0), COLOR_OCCUPIED_BG))
                        seat_styles.append(('TEXTCOLOR', (s-1, 0), (s-1, 0), COLOR_OCCUPIED_TEXT))
                    else:
                        # Empty
                        text = f"{r}-{b}-{s}"
                        bench_data[0].append(text)
                        seat_styles.append(('BACKGROUND', (s-1, 0), (s-1, 0), COLOR_EMPTY_BG))
                        seat_styles.append(('TEXTCOLOR', (s-1, 0), (s-1, 0), COLOR_EMPTY_TEXT))
                        
                # Bench Table
                # Size: Let's optimize. A4 Landscape ~ 11 inch width.
                # If 4 benches, each bench ~ 2.5 inch.
                # If 2 seats, each seat ~ 1.25 inch.
                seat_width = 15*mm # Small boxes
                
                bench_table = Table(bench_data, colWidths=[seat_width]*capacity)
                
                # Base Style for Seats
                base_styles = [
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('GRID', (0, 0), (-1, -1), 1, COLOR_EMPTY_BORDER),
                    ('FONTSIZE', (0, 0), (-1, -1), 8),
                    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 2),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 2),
                ]
                bench_table.setStyle(TableStyle(base_styles + seat_styles))
                
                row_data.append(bench_table)
            
            hall_table_data.append(row_data)
            
        # Create Hall Table
        # We need spacing between benches (cols) and rows.
        # ReportLab Table doesn't support "gap" easily, but we can use padding in cells.
        
        hall_table = Table(hall_table_data)
        hall_table.setStyle(TableStyle([
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
            ('RIGHTPADDING', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
            # No grid for the hall table, just spacing
        ]))
        
        elements.append(hall_table)
        
    doc.build(elements)
    buffer.seek(0)
    return buffer

def generate_excel_allocation(exam: models.Exam, allocations: list, exam_halls: list, db):
    buffer = io.BytesIO()
    
    # Build a map of roll_no -> (branch, section) for quick lookup
    roll_to_info = {}
    for alloc in allocations:
        student = db.query(models.Student).filter(models.Student.roll_no == alloc.student_roll_no).first()
        if student and student.classroom:
            roll_to_info[alloc.student_roll_no] = {
                "branch": student.classroom.branch,
                "section": student.classroom.section
            }
        else:
            roll_to_info[alloc.student_roll_no] = {"branch": "?", "section": "?"}

    # We use openpyxl directly for styling


    import openpyxl
    wb = openpyxl.Workbook()
    
    # Remove default sheet
    if 'Sheet' in wb.sheetnames:
        del wb['Sheet']
        
    for hall in exam_halls:
        ws = wb.create_sheet(title=f"{hall.name[:30]}") # 31 char max
        
        ws.cell(row=1, column=1, value=f"Exam: {exam.name}").font = Font(size=14, bold=True)
        ws.cell(row=2, column=1, value=f"Date: {exam.date}").font = Font(size=11)
        ws.cell(row=3, column=1, value=f"Hall: {hall.name}").font = Font(size=12, bold=True)
        
        # Dimensions
        rows = hall.rows
        benches = hall.benches_per_row
        capacity = hall.capacity_per_bench
        
        hall_allocs = [a for a in allocations if a.exam_hall_id == hall.id]
        
        start_row = 5
        start_col = 2
        
        # Gap between benches (columns) = 1 empty column
        
        current_excel_row = start_row
        
        for r in range(1, rows + 1):
            current_excel_col = start_col
            
            for b in range(1, benches + 1):
                
                for s in range(1, capacity + 1):
                    cell = ws.cell(row=current_excel_row, column=current_excel_col)
                    
                    # Find allocation
                    alloc = next((a for a in hall_allocs if a.row == r and a.bench == b and a.seat_index == s), None)
                    
                    if alloc:
                        info = roll_to_info.get(alloc.student_roll_no, {"branch": "?", "section": "?"})
                        branch = info["branch"][:3].upper()
                        section = info["section"][:1].upper() if info["section"] else ""
                        cell.value = f"{branch}-{section}\n{str(alloc.student_roll_no)[-3:]}"
                        cell.fill = XL_FILL_OCCUPIED
                        cell.font = XL_FONT_OCCUPIED
                    else:
                        cell.value = f"{r}-{b}-{s}"
                        cell.fill = XL_FILL_EMPTY
                        cell.font = XL_FONT_EMPTY
                        
                    cell.alignment = Alignment(horizontal='center', vertical='center')
                    cell.border = XL_BORDER
                    
                    current_excel_col += 1
                
                # Gap after bench
                current_excel_col += 1 
                
            # Gap after row
            current_excel_row += 2 # Skip 1 row
            
    wb.save(buffer)
    buffer.seek(0)
    return buffer
