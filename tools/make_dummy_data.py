"""Real MIS xlsx -> safe dummy CSV. Mobile/email/alt number FAKE kar deta hai (real lead ko message na jaaye).
Usage: python tools/make_dummy_data.py <input.xlsx> data/mis_dummy.csv"""
import csv
import sys
import openpyxl

src, dst = sys.argv[1], sys.argv[2]
rows = list(openpyxl.load_workbook(src, data_only=True).active.iter_rows(values_only=True))
h = list(rows[0]) + ["Alternate Mobile"]
out = []
for i, r in enumerate(rows[1:], start=1):
    r = ["" if c is None else (c.strftime("%d-%m-%Y") if hasattr(c, "strftime") else c) for c in r]
    d = dict(zip(rows[0], r))
    if str(d["Lead Id"]).lower() != "total":
        d["Mobile"] = f"90000{i:05d}"                     # fake, 9000000001...
        d["Alternate Mobile"] = f"80000{i:05d}"
        d["Email"] = f"lead{d['Lead Id']}@example.test"   # fake
    else:
        d["Alternate Mobile"] = ""
    out.append(d)
with open(dst, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=h)
    w.writeheader()
    w.writerows(out)
print(len(out), "rows ->", dst)
