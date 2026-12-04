# Translated from payroll.cob - attempt 1 (naive floats, Python round()).
# ParityPilot should CATCH this translation: round() uses banker's rounding,
# COBOL ROUNDED is round-half-up. Record E0003 (tax 149.985) exposes it.

def main():
    total_net = 0.0
    count = 0
    with open("employees.dat") as f, open("report_python.txt", "w") as out:
        for line in f:
            emp_id = line[0:5]
            name = line[6:26]
            hours = int(line[27:30])
            rate = int(line[31:36]) / 100.0
            gross = round(hours * rate, 2)
            tax = round(gross * 0.10, 2)
            net = gross - tax
            total_net += net
            count += 1
            out.write(f"{emp_id} {name} {gross:8.2f} {tax:8.2f} {net:8.2f}\n")
    print(f"EMPLOYEES: {count}")
    print(f"TOTAL NET: {total_net:.2f}")

main()
