from pynput import mouse, keyboard
from datetime import datetime, timezone
import time
import csv
import os
import sys

OUTFILE = "clicks.csv"

first_time = not os.path.exists(OUTFILE)
csvfile = open(OUTFILE, "a", newline="", encoding="utf-8")
writer = csv.writer(csvfile)
if first_time:
    writer.writerow(["clientX", "clientY", "button", "timestamp_iso_utc", "epoch_ms", "hr_time"])

def on_click(x, y, button, pressed):
    if pressed: 
        now = datetime.now(timezone.utc)
        iso = now.isoformat()
        epoch_ms = int(time.time() * 1000)
        hr = time.perf_counter()  
        writer.writerow([x, y, str(button), iso, epoch_ms, f"{hr:.6f}"])
        csvfile.flush()
        print(f"Recorded: x={x}, y={y}, button={button}, time={iso}")


def on_press(key):
    try:
        if key == keyboard.Key.esc:
            print("ESC pressed — stopping listeners and exiting.")
            return False
    except Exception:
        pass

def main():
    print("Starting click recorder. Click anywhere on the screen to record. Press ESC to stop.")
    with mouse.Listener(on_click=on_click) as mlistener, \
         keyboard.Listener(on_press=on_press) as klistener:
        klistener.join()

    csvfile.close()
    print(f"Saved clicks to {OUTFILE}")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        csvfile.close()
        print("\nInterrupted by user. CSV saved (if any).")
        sys.exit(0)
