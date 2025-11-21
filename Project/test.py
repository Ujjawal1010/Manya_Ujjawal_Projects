# updated_quiz_with_user_popup.py
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime, timezone
import time
import csv
import os
import sys
import random
import sounddevice as sd
import soundfile as sf
import queue
import threading
from pathlib import Path

# Try to use openpyxl for excel; if not available fallback to CSV
try:
    from openpyxl import load_workbook, Workbook
    OPENPYXL_AVAILABLE = True
except Exception:
    OPENPYXL_AVAILABLE = False

# ---------------------------
# Files and headers
# ---------------------------
OUTFILE = "reaction_and_audio.csv"
USER_DETAILS_XLSX = "user_details.xlsx"
# CSV fallback names if openpyxl not available
USER_DETAILS_PAT_CSV = "user_details_patient.csv"
USER_DETAILS_NORM_CSV = "user_details_normal.csv"

# Reaction CSV header extended with User Code and Audio Path
HEADER = [
    "Date", "Time", "User Code",
    "Question Number", "Question", "Option 1", "Option 2", "Option 3", "Option 4", "Correct Option",
    "Requirement", "Valid Click", "Option Selected", "Button Clicked", "Correct Response",
    "Question Popup ISO", "Question Popup Epoch", "Question Popup HR",
    "Option Selection ISO", "Option Selection Epoch", "Option Selection HR",
    "Reaction Time in ms", "Click X coords", "Click Y Coords",
    "Popup Audio Offset (ms)", "Click Audio Offset (ms)",
    "Audio Path"
]


first_time = not os.path.exists(OUTFILE)
csvfile = open(OUTFILE, 'a', newline="", encoding="utf-8")
writer = csv.writer(csvfile)
if first_time:
    writer.writerow(HEADER)
# (Do not write a blank line if file exists; keep existing behavior minimal)

# ---------------------------
# Audio recorder helper
# ---------------------------
class AudioRecorder:
    def __init__(self, samplerate=44100, channels=1, subtype="PCM_16"):
        self.samplerate = samplerate
        self.channels = channels
        self.subtype = subtype
        self._q = queue.Queue()
        self._stream = None
        self._file = None
        self._writer_thread = None
        self._running = False

    def _callback(self, indata, frames, time_info, status):
        if status:
            print(status, file=sys.stderr)
        self._q.put(indata.copy())

    def start(self, filename: str):
        if self._running:
            return
        # open file for writing
        self._file = sf.SoundFile(
            filename, mode="w",
            samplerate=self.samplerate, channels=self.channels,
            subtype=self.subtype
        )
        self._stream = sd.InputStream(
            samplerate=self.samplerate, channels=self.channels,
            callback=self._callback
        )
        self._stream.start()
        self._running = True
        self._writer_thread = threading.Thread(target=self._writer_loop, daemon=True)
        self._writer_thread.start()

    def _writer_loop(self):
        while self._running:
            data = self._q.get()
            self._file.write(data)

    def stop(self):
        if not self._running:
            return
        self._running = False
        try:
            if self._stream:
                self._stream.stop()
                self._stream.close()
        finally:
            # flush remaining
            while not self._q.empty():
                self._file.write(self._q.get())
            if self._file:
                self._file.close()
            self._stream = None
            self._file = None
            self._writer_thread = None

# ---------------------------
# Time helpers & constants
# ---------------------------
def iso_now_utc():
    return datetime.now(timezone.utc).isoformat()

def epoch_ms_now():
    return int(time.time() * 1000)

def hr_now():
    return time.perf_counter()

def split_date_time(iso_str: str):
    try:
        # Works for ISO with timezone; converts ‘Z’ to +00:00 if present
        dt = datetime.fromisoformat(iso_str.replace('Z', '+00:00'))
        date_str = dt.date().isoformat()
        time_str = dt.time().isoformat(timespec="milliseconds")
        return date_str, time_str
    except Exception:
        return "", ""

BTN_MAP = {1: "Left", 2: "Middle", 3: "Right"}

# ---------------------------
# Quiz data (unchanged)
# ---------------------------
Questions = [
    {"text": "Which of these is an asymptotic notation?",
     "options": ["Alpha", "Beta", "Gamma", "Theta"], "correct": 3},
    {"text": "What is the time complexity of Merge Sort?",
     "options": ["n", "n^2", "nlogn", "Constant"], "correct": 2},
    {"text": "Which of these storages is closest to the CPU?",
     "options": ["Cache Memory", "Registers", "RAM", "SSD"], "correct": 1},
    {"text": "Which of these is a Preemptive CPU Scheduling Algorithm?",
     "options": ["First Come First Serve", "Shortest Job First", "Round Robin", "Longest Job First"], "correct": 2}
]

Rules = [
    (True, "Left"),
    (False, "Left"),
    (True, "Right"),
    (False, "Right"),
]

Q_num = len(Questions)

# ---------------------------
# State
# ---------------------------
state = {
    "trial_number": 0,
    "current_q_index": None,
    "popup_time": None,
    "current_requirement": None,
    "audio_started": False,
    "audio_path": None,
    "user_code": None,   # will hold Pxxxx or Nxxxx
    "user_info": None    # dict of submitted user details
}

recorder = AudioRecorder()

def next_audio_path(user_code: str):
    outdir = Path("audio")
    outdir.mkdir(exist_ok=True)
    base = outdir / f"Audio_{user_code}.wav"
    if not base.exists():
        return str(base)
    # if already exists, add numeric suffix
    i = 1
    while True:
        candidate = outdir / f"Audio_{user_code}_{i}.wav"
        if not candidate.exists():
            return str(candidate)
        i += 1

# ---------------------------
# User details storage helpers
# ---------------------------
def format_code(prefix: str, num: int) -> str:
    return f"{prefix}{num:04d}"

def _find_last_index_in_sheet_rows(rows, prefix):
    # rows is iterable of rows that contain codes in first column
    max_n = 0
    for row in rows:
        if not row:
            continue
        code = str(row[0]).strip()
        if code.startswith(prefix) and len(code) >= 5:
            try:
                n = int(code[1:])
                if n > max_n:
                    max_n = n
            except Exception:
                pass
    return max_n

def save_user_details_excel(name, age, gender, height, weight, is_patient):
    """
    Uses openpyxl to append to USER_DETAILS_XLSX workbook with two sheets:
    'Normal person' and 'Patient'. Returns the generated code string.
    """
    sheet_name = "Patient" if is_patient else "Normal person"
    prefix = "P" if is_patient else "N"
    timestamp = iso_now_utc()
    # Create or load workbook
    if os.path.exists(USER_DETAILS_XLSX):
        wb = load_workbook(USER_DETAILS_XLSX)
    else:
        wb = Workbook()
    # Ensure both sheets exist
    if "Normal person" not in wb.sheetnames:
        ws = wb.create_sheet("Normal person")
        ws.append(["Code","Name","Age","Gender","Height","Weight","Timestamp"])
    if "Patient" not in wb.sheetnames:
        ws = wb.create_sheet("Patient")
        ws.append(["Code","Name","Age","Gender","Height","Weight","Timestamp"])
    # Get target sheet
    ws = wb[sheet_name]
    # Find last code in this sheet (first column)
    rows = list(ws.iter_rows(values_only=True))
    last_idx = _find_last_index_in_sheet_rows(rows[1:], prefix)  # skip header
    new_idx = last_idx + 1
    code = format_code(prefix, new_idx)
    # Append row
    ws.append([code, name, age, gender, height, weight, timestamp])
    # ensure workbook saved
    wb.save(USER_DETAILS_XLSX)
    return code

def save_user_details_csv(name, age, gender, height, weight, is_patient):
    """
    Fallback if openpyxl not available: append to per-group CSV files.
    Returns generated code.
    """
    prefix = "P" if is_patient else "N"
    target = USER_DETAILS_PAT_CSV if is_patient else USER_DETAILS_NORM_CSV
    header = ["Code","Name","Age","Gender","Height","Weight","Timestamp"]
    # find last index
    last_idx = 0
    if os.path.exists(target):
        with open(target, newline="", encoding="utf-8") as f:
            r = csv.reader(f)
            next(r, None)  # skip header
            for row in r:
                if row:
                    code = row[0].strip()
                    if code.startswith(prefix):
                        try:
                            n = int(code[1:])
                            if n > last_idx:
                                last_idx = n
                        except:
                            pass
    new_idx = last_idx + 1
    code = format_code(prefix, new_idx)
    # append
    first = not os.path.exists(target)
    with open(target, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if first:
            w.writerow(header)
        w.writerow([code, name, age, gender, height, weight, iso_now_utc()])
    return code

def save_user_details(name, age, gender, height, weight, is_patient):
    if OPENPYXL_AVAILABLE:
        try:
            return save_user_details_excel(name, age, gender, height, weight, is_patient)
        except Exception as e:
            print("Excel save failed, falling back to CSV:", e)
            return save_user_details_csv(name, age, gender, height, weight, is_patient)
    else:
        return save_user_details_csv(name, age, gender, height, weight, is_patient)

root = tk.Tk()
root.title("Quiz")
root.attributes("-fullscreen", True)
root.attributes("-topmost", True)
root.configure(bg="#494949")

frame = ttk.Frame(root, padding=20)
frame.place(relx=0.5, rely=0.5, relwidth=0.7, relheight=0.8, anchor="center")

lbl_question = ttk.Label(frame, text="", font=("Times New Roman", 35), wraplength=1000, justify="center")
lbl_question.pack(pady=(0, 12))

lbl_instruction = ttk.Label(frame, text="", font=("Times New Roman", 30))
lbl_instruction.pack(pady=(0, 16))

btn_frame = ttk.Frame(frame)
btn_frame.pack()

style = ttk.Style()
style.configure("TButton", font=("Times New Roman", 20), padding=10)

option_buttons = []
for i in range(4):
    b = ttk.Button(btn_frame, text=f"Option {i+1}")
    b.grid(row=i//2, column=i%2, ipadx=45, ipady=18, padx=40, pady=25, sticky="nsew")
    option_buttons.append(b)

for r in range(2):
    btn_frame.rowconfigure(r, weight=1)
for c in range(2):
    btn_frame.columnconfigure(c, weight=1)

lbl_feedback = ttk.Label(frame, text="", font=("Times New Roman", 25), foreground="white")
lbl_feedback.pack(pady=(16, 0))

# ---------------------------
# Reaction CSV logging (now includes user_code and audio path)
# ---------------------------
def write_row(qnum, question_text, options, correct_option, requirement_text,
              valid_click, option_selected, button_clicked, correct_response,
              popup_time, click_time, click_epoch, click_hr, reaction_ms, x, y):
    audio_path = state.get("audio_path")
    audio_abs = os.path.abspath(audio_path) if audio_path else ""
    user_code = state.get("user_code", "")

    # Date/time from click timestamp (option selection moment)
    date_str, time_str = split_date_time(click_time) if click_time else ("", "")

    # Audio start epoch (ms), if recording started
    audio_start_epoch = state.get("audio_start_epoch", None)

    # Compute popup & click audio offsets (ms) relative to audio start
    popup_audio_offset = ""
    click_audio_offset = ""
    if audio_start_epoch is not None and popup_time and popup_time[1]:
        try:
            popup_audio_offset = int(popup_time[1] - audio_start_epoch)
        except Exception:
            popup_audio_offset = ""
    if audio_start_epoch is not None and click_epoch:
        try:
            click_audio_offset = int(click_epoch - audio_start_epoch)
        except Exception:
            click_audio_offset = ""

    row = [
        # Date, Time, User Code
        date_str, time_str, user_code,

        # quiz columns
        qnum,
        question_text,
        options[0], options[1], options[2], options[3],
        correct_option,
        requirement_text,
        valid_click,
        option_selected if option_selected is not None else "",
        button_clicked,
        correct_response,
        popup_time[0] if popup_time else "",
        popup_time[1] if popup_time else "",
        f"{popup_time[2]:.6f}" if popup_time else "",
        click_time if click_time else "",
        click_epoch if click_epoch else "",
        f"{click_hr:.6f}" if click_hr else "",
        f"{reaction_ms:.3f}" if reaction_ms is not None else "",
        x if x is not None else "",
        y if y is not None else "",

        # NEW: audio offsets (ms)
        popup_audio_offset,
        click_audio_offset,

        # Audio path
        audio_abs
    ]
    writer.writerow(row)
    csvfile.flush()

# ---------------------------
# Quiz flow (kept same, with small changes to use state["user_code"])
# ---------------------------
random_question = list(range(Q_num))

def start_trial(trial_number):
    if not random_question:
        finish_and_exit()
        return

    state["trial_number"] = trial_number

    q_index = random.choice(random_question)
    random_question.remove(q_index)
    state["current_q_index"] = q_index

    must_choose_correct, required_button = random.choice(Rules)
    # remove used rule so variety decreases similarly to your old logic
    try:
        Rules.remove((must_choose_correct, required_button))
    except ValueError:
        pass
    state["current_requirement"] = (must_choose_correct, required_button)

    q = Questions[q_index]

    lbl_question.config(text=q["text"])
    instruction_text = ("Click the CORRECT option with " if must_choose_correct
                        else "Click a WRONG option with ")
    instruction_text += f"{required_button} click"
    lbl_instruction.config(text=instruction_text)

    lbl_feedback.config(text="", foreground="white")

    for idx, opt_text in enumerate(q["options"]):
        option_buttons[idx].config(text=opt_text)

        def make_handler(i):
            def handler(event):
                on_option_click(i, event)
            return handler

        option_buttons[idx].bind("<Button-1>", make_handler(idx))
        option_buttons[idx].bind("<Button-3>", make_handler(idx))

    popup_iso = iso_now_utc()
    popup_epoch = epoch_ms_now()
    popup_hr = hr_now()
    state["popup_time"] = (popup_iso, popup_epoch, popup_hr)

def on_option_click(option_index, event):
    click_iso = iso_now_utc()
    click_epoch = epoch_ms_now()
    click_hr = hr_now()
    x = event.x_root
    y = event.y_root
    btn_num = getattr(event, "num", None)
    button_name = BTN_MAP.get(btn_num, f"Btn{btn_num}")

    trial_number = state["trial_number"]
    q_index = state["current_q_index"]
    q = Questions[q_index]
    popup_time = state["popup_time"]
    reaction_ms = (click_epoch - popup_time[1]) if popup_time else None

    option_label = q["options"][option_index]
    correct_label = q["options"][q["correct"]]
    clicked_is_correct = (option_index == q["correct"])

    must_choose_correct, required_button = state["current_requirement"]
    requirement_text = ("Correct" if must_choose_correct else "Wrong") + f" option & {required_button} click"

    correctness_match = (clicked_is_correct == must_choose_correct)
    button_match = (button_name == required_button)
    attempt_met = correctness_match and button_match

    write_row(
        qnum=trial_number + 1,
        question_text=q["text"],
        options=q["options"],
        correct_option=correct_label,
        requirement_text=requirement_text,
        valid_click=True,
        option_selected=option_label,
        button_clicked=button_name,
        correct_response=attempt_met,
        popup_time=popup_time,
        click_time=click_iso,
        click_epoch=click_epoch,
        click_hr=click_hr,
        reaction_ms=reaction_ms,
        x=x, y=y
    )

    if attempt_met:
        lbl_feedback.config(text="✅ Correct response!", foreground="#08C908")
        root.after(600, advance_trial)
    else:
        reasons = []
        if not correctness_match:
            if must_choose_correct:
                reasons.append("You didn't pick the CORRECT option.")
            else:
                reasons.append("You picked the CORRECT option (should pick a WRONG one).")
        if not button_match:
            reasons.append(f"Use a {required_button} click (you used {button_name}).")
        lbl_feedback.config(text="❌ " + " ".join(reasons), foreground="#B71313")

def on_background_click(event):
    if event.widget in option_buttons:
        return

    click_iso = iso_now_utc()
    click_epoch = epoch_ms_now()
    click_hr = hr_now()
    x = event.x_root
    y = event.y_root
    btn_num = getattr(event, "num", None)
    button_name = BTN_MAP.get(btn_num, f"Btn{btn_num}")

    trial_number = state["trial_number"]
    q_index = state["current_q_index"]
    q = Questions[q_index]
    popup_time = state["popup_time"]
    reaction_ms = (click_epoch - popup_time[1]) if popup_time else None
    correct_label = q["options"][q["correct"]]
    must_choose_correct, required_button = state["current_requirement"]
    requirement_text = ("Correct" if must_choose_correct else "Wrong") + f" option & {required_button} click"

    write_row(
        qnum=trial_number + 1,
        question_text=q["text"],
        options=q["options"],
        correct_option=correct_label,
        requirement_text=requirement_text,
        valid_click=False,
        option_selected="",
        button_clicked=button_name,
        correct_response=False,
        popup_time=popup_time,
        click_time=click_iso,
        click_epoch=click_epoch,
        click_hr=click_hr,
        reaction_ms=reaction_ms,
        x=x, y=y
    )

    lbl_feedback.config(text=f" Click on one of the four options (you clicked at {x},{y}).",
                        foreground="#FFD166")

def advance_trial():
    next_seq = state["trial_number"] + 1
    if next_seq >= Q_num:
        finish_and_exit()
    else:
        start_trial(next_seq)

# ---------------------------
# Finish/cleanup (stop recording & close files)
# ---------------------------
def finish_and_exit():
    try:
        recorder.stop()
    except Exception:
        pass
    messagebox.showinfo("Done", "All trials completed. Thank you!")
    try:
        csvfile.close()
    except Exception:
        pass
    root.destroy()
    sys.exit(0)

def on_esc(event=None):
    if messagebox.askokcancel("Quit", "Exit early? Progress saved."):
        try:
            recorder.stop()
        except Exception:
            pass
        try:
            csvfile.close()
        except Exception:
            pass
        root.destroy()
        sys.exit(0)

root.bind("<Escape>", on_esc)
root.bind("<Button>", on_background_click)

# ---------------------------
# User info popup (modal) before quiz start
# ---------------------------
def ask_user_details_and_type():
    """
    Shows a modal Toplevel asking if Patient or Normal person and collects details.
    Returns a dict with keys: is_patient (bool), name, age, gender, height, weight, assigned_code
    """
    result = {"submitted": False}

    win = tk.Toplevel(root)
    win.title("Participant Details")
    win.transient(root)
    win.grab_set()
    win.geometry("600x520")

    # Type: Patient or Normal
    tk.Label(win, text="Are you a Patient or a Normal person?", font=("Arial", 14)).pack(pady=(12,8))
    choice_var = tk.StringVar(value="Normal")
    rb_frame = ttk.Frame(win)
    rb_frame.pack()
    ttk.Radiobutton(rb_frame, text="Normal person", variable=choice_var, value="Normal").grid(row=0, column=0, padx=12)
    ttk.Radiobutton(rb_frame, text="Patient", variable=choice_var, value="Patient").grid(row=0, column=1, padx=12)

    # Entries
    entries = {}
    def add_field(label_text, varname):
        ttk.Label(win, text=label_text).pack(anchor="w", padx=20, pady=(8,2))
        ent = ttk.Entry(win)
        ent.pack(fill="x", padx=20)
        entries[varname] = ent

    add_field("Full Name", "name")
    add_field("Age (years)", "age")
    add_field("Gender (M/F/O)", "gender")
    add_field("Height (cm)", "height")
    add_field("Weight (kg)", "weight")

    msg = ttk.Label(win, text="", foreground="red")
    msg.pack(pady=(8,0))

    def submit():
        name = entries["name"].get().strip()
        age = entries["age"].get().strip()
        gender = entries["gender"].get().strip()
        height = entries["height"].get().strip()
        weight = entries["weight"].get().strip()
        typ = choice_var.get()
        # basic validation
        if not name:
            msg.config(text="Please enter a name.")
            return
        if not age.isdigit():
            msg.config(text="Please enter a numeric age.")
            return
        try:
            float(height)  # allow float
            float(weight)
        except Exception:
            msg.config(text="Please enter valid height and weight numbers.")
            return

        is_patient = (typ == "Patient")
        # Save user details and get code
        try:
            code = save_user_details(name, age, gender, height, weight, is_patient)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save user details: {e}")
            return

        result.update({
            "submitted": True,
            "is_patient": is_patient,
            "name": name,
            "age": age,
            "gender": gender,
            "height": height,
            "weight": weight,
            "assigned_code": code
        })
        win.destroy()

    ttk.Button(win, text="Submit", command=submit).pack(pady=(14,6))
    ttk.Button(win, text="Cancel", command=win.destroy).pack()

    root.wait_window(win)
    return result

# ---------------------------
# Start flow: ask user -> start audio -> trials
# ---------------------------
def start_session():
    # Ask user details first
    res = ask_user_details_and_type()
    if not res.get("submitted"):
        # user cancelled; exit gracefully
        messagebox.showinfo("Cancelled", "User details not provided. Exiting.")
        try:
            csvfile.close()
        except Exception:
            pass
        root.destroy()
        sys.exit(0)

    # store info in state
    state["user_code"] = res.get("assigned_code")
    state["user_info"] = res

    # start audio recording for whole session
    if not state["audio_started"]:
        state["audio_path"] = next_audio_path(state["user_code"])
        try:
            recorder.start(state["audio_path"])
            state["audio_started"] = True
            # record audio-start timestamp for offset calculations
            state["audio_start_epoch"] = epoch_ms_now()
            state["audio_start_iso"] = iso_now_utc()
        except Exception as e:
            print("Audio start failed:", e)


    # start first trial
    start_trial(0)

# ---------------------------
# Launch
# ---------------------------
start_session()
root.mainloop()
