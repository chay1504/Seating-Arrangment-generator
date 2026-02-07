import random
from sqlalchemy.orm import Session
from . import models, schemas

def generate_seating(db: Session, exam_id: int, exam_hall_ids: list, classroom_ids: list):
    # 1. Fetch Exam Halls and generate all available seats
    exam_halls = db.query(models.ExamHall).filter(models.ExamHall.id.in_(exam_hall_ids)).all()
    
    all_seats = []
    # Sort halls by capacity to fill larger halls first? or just order by ID
    for hall in exam_halls:
        for r in range(1, hall.rows + 1):
            for b_idx in range(1, hall.benches_per_row + 1):
                for s_idx in range(1, hall.capacity_per_bench + 1):
                   all_seats.append({
                       "exam_hall_id": hall.id,
                       "row": r,
                       "bench": b_idx,
                       "seat_index": s_idx,
                       "occupied": False,
                       "student": None,
                       "student_branch": None
                   })

    # 2. Fetch Students and their Branches
    students = db.query(models.Student).filter(models.Student.classroom_id.in_(classroom_ids)).all()
    
    # We need to map student -> branch
    # Classroom has branch string
    classrooms = db.query(models.Classroom).filter(models.Classroom.id.in_(classroom_ids)).all()
    class_map = {c.id: c.branch for c in classrooms}
    
    student_data = []
    for s in students:
        student_data.append({
            "roll_no": s.roll_no,
            "branch": class_map.get(s.classroom_id, "Unknown"),
            "obj": s
        })

    # 3. Sort Students: Interleave branches to maximize probability of fitting
    # Heuristic: Sort by Branch, then shuffle constraints?
    # Better Heuristic: Group by branch, then pick one from each branch in round-robin fashion
    
    from collections import defaultdict
    branch_groups = defaultdict(list)
    for s in student_data:
        branch_groups[s["branch"]].append(s)
    
    # Shuffle each group for randomness
    for b in branch_groups:
        random.shuffle(branch_groups[b])
        
    # Interleave
    sorted_students = []
    max_len = max([len(g) for g in branch_groups.values()]) if branch_groups else 0
    
    branches = list(branch_groups.keys())
    for i in range(max_len):
        for b in branches:
            if i < len(branch_groups[b]):
                sorted_students.append(branch_groups[b][i])

    # 4. Allocation with Strict Neighbor Constraints
    allocations = []
    
    # Flatten seats to a list is already done: all_seats
    # We DO NOT shuffle seats. We fill them sequentially to maximize "Checkerboard" pattern efficiency
    # combined with the Interleaved student list.
    # Sort seats by Row, Bench, Seat
    all_seats.sort(key=lambda x: (x["exam_hall_id"], x["row"], x["bench"], x["seat_index"]))

    # Helper to check neighbors
    # We need a quick lookup for neighbors. 
    # Since seats are in different halls, only seats in SAME hall matter.
    # Coordinates: (row, bench, seat_index)
    # But wait, "bench" is physical object. "seat_index" is position on bench.
    # User said: "front, back, right side, and left side, and crosses to him" (Diagonals)
    # So 8 neighbors grid.
    # We need to map (hall, row, bench, seat) -> occupied_branch
    
    # Let's build a spatial map for checking
    seat_map = {} # (hall_id, row, bench, seat_index) -> seat_dict
    for seat in all_seats:
        seat_map[(seat["exam_hall_id"], seat["row"], seat["bench"], seat["seat_index"])] = seat

    def get_seat(h, r, b, s):
        return seat_map.get((h, r, b, s))

    # We need to map "logical coordinates" to neighbors.
    # Assumption: 
    # - Rows are sequential (1, 2, 3...)
    # - Benches are sequential (1, 2, 3...) - this is "Left/Right" of benches? 
    #   Usually benches are arranged in columns. "Benches per row" means columns.
    #   So Bench 1 is Left, Bench 2 is Right of Bench 1.
    # - Seat Index is on the bench. Usually 1 is Left, 2 is Right on the same bench.
    
    # This is complex geometry. 
    # Simplified Grid: 
    # Global Col X = (Bench - 1) * Capacity + Seat
    # Global Row Y = Row
    
    # Or just check:
    # 1. Same Bench Neighbors: (r, b, s-1), (r, b, s+1)
    # 2. Adjacent Benches (Side): (r, b-1, any_s), (r, b+1, any_s) ?? 
    #    User: "right side, and left side". 
    #    If benches are far apart, maybe not? 
    #    "no one should sit in his branch... near him"
    #    Let's assume "Near" means:
    #    - Same Bench (Immediate Left/Right)
    #    - Row Front/Back (Same Bench Index, Same Seat Index)
    #    - Diagonals (Row +/- 1, Bench +/- 1 or same bench seat +/- 1?)
    
    # Let's enforce the strictest 8-neighbor rule on a "Virtual Grid" where:
    # A Hall is a grid of Seats. 
    # Col = (Bench-1)*Capacity + Seat
    # Row = Row
    
    for s_data in sorted_students:
        student_branch = s_data["branch"]
        
        best_seat = None
        min_score = float('inf')
        
        # Helper to check neighbors
        # We define costs:
        # Same Bench (Side) = 100
        # Front/Back = 100
        # Diagonal = 10  (Lower priority, accept if necessary)
        
        # Optimization: We only check `all_seats`.
        # Taking a seat out of `all_seats` when occupied? 
        # No, we just check `occupied` flag.
        
        candidate_seats = [s for s in all_seats if not s["occupied"]]
        
        if not candidate_seats:
            print("No seats left!")
            break

        # Check only first N empty seats? 
        # No, check all to find optimal.
        
        for seat in candidate_seats:
            stage_score = 0
            
            h_id = seat["exam_hall_id"]
            r = seat["row"]
            b = seat["bench"]
            s_idx = seat["seat_index"]
            
            def check_collision_type(target_r, target_b, target_s):
                neighbor = get_seat(h_id, target_r, target_b, target_s)
                if neighbor and neighbor["occupied"] and neighbor["student_branch"] == student_branch:
                    return True
                return False

            # Side (same bench)
            if check_collision_type(r, b, s_idx - 1): stage_score += 100
            if check_collision_type(r, b, s_idx + 1): stage_score += 100
            
            # Front/Back (same bench, same seat position)
            if check_collision_type(r - 1, b, s_idx): stage_score += 100
            if check_collision_type(r + 1, b, s_idx): stage_score += 100
            
            # Diagonals (same bench) - SAME penalty as direct neighbors
            if check_collision_type(r - 1, b, s_idx - 1): stage_score += 100
            if check_collision_type(r - 1, b, s_idx + 1): stage_score += 100
            if check_collision_type(r + 1, b, s_idx - 1): stage_score += 100
            if check_collision_type(r + 1, b, s_idx + 1): stage_score += 100
            
            # Cross-bench neighbors: 
            # Student at seat 1 of bench B is adjacent to last seat of bench B-1
            # Student at last seat of bench B is adjacent to seat 1 of bench B+1
            # We need to know capacity per bench for this hall
            hall = next((h for h in exam_halls if h.id == h_id), None)
            if hall:
                cap = hall.capacity_per_bench
                # If this is seat 1, check rightmost seat of previous bench
                if s_idx == 1:
                    if check_collision_type(r, b - 1, cap): stage_score += 100
                    # Diagonals to previous bench's rightmost seat
                    if check_collision_type(r - 1, b - 1, cap): stage_score += 100
                    if check_collision_type(r + 1, b - 1, cap): stage_score += 100
                # If this is last seat, check seat 1 of next bench
                if s_idx == cap:
                    if check_collision_type(r, b + 1, 1): stage_score += 100
                    # Diagonals to next bench's first seat
                    if check_collision_type(r - 1, b + 1, 1): stage_score += 100
                    if check_collision_type(r + 1, b + 1, 1): stage_score += 100
            
            if stage_score == 0:
                best_seat = seat
                min_score = 0
                break # Found perfect seat, take it.
            
            if stage_score < min_score:
                min_score = stage_score
                best_seat = seat
        
        if best_seat:
            best_seat["occupied"] = True
            best_seat["student"] = s_data["roll_no"]
            best_seat["student_branch"] = student_branch
            
            allocations.append(models.SeatingAllocation(
                exam_id=exam_id,
                student_roll_no=s_data["roll_no"],
                exam_hall_id=best_seat["exam_hall_id"],
                row=best_seat["row"],
                bench=best_seat["bench"],
                seat_index=best_seat["seat_index"]
            ))
            
            if min_score > 0:
                 print(f"Placed {s_data['roll_no']} ({student_branch}) with violation score {min_score}")
    
    # Bulk save
    db.add_all(allocations)
    db.commit()
    return len(allocations)
