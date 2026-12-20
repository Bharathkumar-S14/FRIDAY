# make_schedule_pdf.py
# Builds a PDF of your weekly timetable and upcoming plan items.
# Reads the local planner database. The PDF is saved outside the repo.

import sqlite3
from datetime import date
from pathlib import Path

from fpdf import FPDF

DB = Path(__file__).resolve().parent / "friday_planner.db"
OUT = Path.home() / "FRIDAY_workspace" / "notes" / "my_schedule.pdf"
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday"]


def clean(text):
    return str(text).encode("latin-1", "replace").decode("latin-1")


def fmt(hhmm):
    hour, minute = map(int, hhmm.split(":"))
    suffix = "AM" if hour < 12 else "PM"
    return f"{hour % 12 or 12}:{minute:02d} {suffix}"


def main():
    if not DB.exists():
        print("No planner data yet. Start FRIDAY and say: "
              "add student timetable template")
        return

    try:
        with sqlite3.connect(DB) as conn:
            slots = conn.execute(
                "SELECT days, start, end, title FROM timetable "
                "ORDER BY start").fetchall()
            plans = conn.execute(
                "SELECT plan_date, text, at FROM day_plan "
                "WHERE plan_date >= ? AND done = 0 "
                "ORDER BY plan_date, COALESCE(at, '99:99')",
                (date.today().isoformat(),)).fetchall()
    except sqlite3.OperationalError:
        slots, plans = [], []

    if not slots:
        print("Your timetable is empty. Start FRIDAY and say: "
              "add student timetable template")
        return

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    def line(text, style="", size=11, height=7):
        pdf.set_font("Helvetica", style, size)
        pdf.multi_cell(0, height, clean(text),
                       new_x="LMARGIN", new_y="NEXT")

    line("My Weekly Study Schedule", "B", 18, 10)
    line(f"Created on {date.today().strftime('%d %B %Y')} "
         "from my FRIDAY planner.", "", 10)
    pdf.ln(3)

    for number, name in enumerate(DAYS):
        line(name, "B", 14, 9)
        todays = [s for s in slots if str(number) in s[0].split(",")]

        if todays:
            for _, start, end, title in todays:
                line(f"  {fmt(start)} to {fmt(end)}: {title}")
        else:
            line("  Nothing scheduled.")

        pdf.ln(2)

    if plans:
        line("Planned items", "B", 14, 9)
        for plan_date, text, at in plans:
            when = f" at {fmt(at)}" if at else ""
            line(f"  {plan_date}: {text}{when}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(OUT))
    print("Saved:", OUT)


main()