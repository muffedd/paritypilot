#!/usr/bin/env python3
"""Generate the fixed-width sample input file for the payroll COBOL demo.
Record layout: EMP-ID X(5) | space | EMP-NAME X(20) | space | EMP-HOURS 9(3) | space | EMP-RATE 9(3)V99 (5 digits)
Rates are stored without the decimal point: '12550' means 125.50.
Employee E0003 (45h @ 33.33) gives gross 1499.85, so 10% tax is 149.985 -
the classic rounding trap: COBOL ROUNDED gives 149.99, naive Python round() gives 149.98.
"""
records = [
    ("E0001", "ALICE JOHNSON", 40, "12550"),   # 125.50/hr
    ("E0002", "BOB KUMAR", 38, "9800"),        #  98.00/hr
    ("E0003", "CAROL DEEPAK", 45, "3333"),     #  33.33/hr  -> 1499.85 gross, 149.985 tax
    ("E0004", "DAVID RAJ", 40, "11025"),       # 110.25/hr
    ("E0005", "PRIYA MENON", 36, "15000"),     # 150.00/hr
    ("E0006", "ARUN VIJAY", 42, "8775"),       #  87.75/hr
]
with open("employees.dat", "w") as f:
    for emp_id, name, hours, rate in records:
        line = f"{emp_id} {name:<20} {hours:03d} {rate.zfill(5)}"
        assert len(line) == 36, (len(line), line)
        f.write(line + "\n")
print("employees.dat written:", len(records), "records")
