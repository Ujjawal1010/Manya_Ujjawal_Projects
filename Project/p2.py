import tkinter as tk
from datetime import datetime, timezone
import time
import csv
import os
import sys

OUTFILE = "reaction2.csv"

HEADER = [
    "popup_iso", "popup_epoch_ms", "popup_hr",
    "click_iso", "click_epoch_ms", "click_hr",
    "reaction_ms",
    "click_x_screen", "click_y_screen", "click_button"
]

#Check for first time
first_time = not os.path.exists(OUTFILE)
csvfile = open(OUTFILE, "a", newline="", encoding="utf-8")
writer = csv.writer(csvfile)
if first_time:
    writer.writerow(HEADER)

recorded = {"done": False}

def iso_now_utc():
    return datetime.now(timezone.utc).isoformat()

def epoch_ms_now():
    return int(time.time() * 1000)

def hr_now():
    return time.perf_counter()

def on_first_click(event):
    if recorded["done"]:
        return
    recorded["done"] = True

    click_iso = iso_now_utc()
    click_epoch = epoch_ms_now()
    click_hr = hr_now()

    popup_hr = recorded.get("popup_hr", None)
    reaction_ms = (click_hr - popup_hr) * 1000.0

    x_screen = event.x_root
    y_screen = event.y_root
    button = getattr(event, "num", None)  # 1=left, 2=middle, 3=right

    row = [
        recorded.get("popup_iso"),
        recorded.get("popup_epoch"),
        f"{popup_hr:.6f}" if popup_hr is not None else "",
        click_iso,
        click_epoch,
        f"{click_hr:.6f}",
        f"{reaction_ms:.3f}",
        x_screen,
        y_screen,
        button
    ]
    writer.writerow(row)
    csvfile.flush()

    print("Recorded first click:")
    print(f"  Popup time (ISO) : {recorded.get('popup_iso')}")
    print(f"  Click time (ISO) : {click_iso}")
    print(f"  Click coords     : ({x_screen}, {y_screen})")
    print(f"  Click button     : {button}")
    print(f"  Reaction (ms)    : {reaction_ms:.3f}")

    try:
        root.destroy()
    finally:
        try:
            csvfile.close()
        except Exception:
            pass
        sys.exit(0)

def on_esc(event=None):
    print("ESC pressed — exiting without recording.")
    try:
        csvfile.close()
    except Exception:
        pass
    try:
        root.destroy()
    except Exception:
        pass
    sys.exit(0)

root = tk.Tk()
root.title("Reaction Test")
root.attributes("-fullscreen", True)
root.attributes("-topmost", True)
root.configure(bg="grey")  

recorded["popup_iso"] = iso_now_utc()
recorded["popup_epoch"] = epoch_ms_now()
recorded["popup_hr"] = hr_now()

root.bind("<Button>", on_first_click)

root.bind("<Escape>", on_esc)

try:
    print("Showing fullscreen popup. Click anywhere on the screen to record first click.")
    print("Press ESC to exit without recording.")
    root.mainloop()
except KeyboardInterrupt:
    try:
        csvfile.close()
    except Exception:
        pass
    sys.exit(0)
