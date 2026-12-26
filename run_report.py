"""Xuất Test Report: python run_report.py v1|v2 (module API, thư mục reports/<tag>)."""
import sys
from requirements import REQUIREMENTS
from test_report import build_report

tag = sys.argv[1]
module = sys.argv[2] if len(sys.argv) > 2 else "canteen_api"
tests = ["test_dishes.py", "test_staff.py", "test_orders.py"]
df, summary, trace = build_report(f"EduCanteen API {tag}", module, tests, REQUIREMENTS, f"reports/{tag}")
print(summary.to_string(index=False))
print(df[df.status != "PASS"][["test_id", "requirement", "test_name", "message"]].to_string(index=False))
