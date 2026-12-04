# Translated from payroll.cob - attempt 2 (repaired).
# ParityPilot's diff showed attempt 1 rounding mismatches mapped to
# PROCESS-EMPLOYEE. Repair: decimal arithmetic with ROUND_HALF_UP, which
# matches COBOL's ROUNDED for these values.

from decimal import Decimal, ROUND_HALF_UP

CENTS = Decimal("0.01")

def main():
    total_net = Decimal("0")
    count = 0
    with open("employees.dat") as f, open("report_python.txt", "w") as out:
        for line in f:
            emp_id = line[0:5]
            name = line[6:26]
            hours = Decimal(line[27:30])
            rate = Decimal(line[31:36]) / Decimal(100)
            gross = (hours * rate).quantize(CENTS, rounding=ROUND_HALF_UP)
            tax = (gross * Decimal("0.10")).quantize(CENTS, rounding=ROUND_HALF_UP)
            net = gross - tax
            total_net += net
            count += 1
            out.write(f"{emp_id} {name} {gross:8.2f} {tax:8.2f} {net:8.2f}\n")
    print(f"EMPLOYEES: {count}")
    print(f"TOTAL NET: {total_net:.2f}")

main()
