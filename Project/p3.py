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

OUTFILE = "different_reaction.csv"

HEADER = [
    "Question Number", "Question", "Option 1", "Option 2", "Option 3", "Option 4", "Correct Option",
    "Requirement", "Valid Click", "Option Selected", "Button Clicked", "Correct Response",
    "Question Popup ISO", "Question Popup Epoch", "Question Popup HR",
    "Option Selection ISO", "Option Selection Epoch", "Option Selection HR",
    "Reaction Time in ms", "Click X coords", "Click Y Coords"
]

first_time = not os.path.exists(OUTFILE)
csvfile = open(OUTFILE, 'a', newline="", encoding="utf-8")
writer = csv.writer(csvfile)
if first_time:
    writer.writerow(HEADER)
else:
    writer.writerow("")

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
            while not self._q.empty():
                self._file.write(self._q.get())
            if self._file:
                self._file.close()
            self._stream = None
            self._file = None
            self._writer_thread = None

def iso_now_utc():
    return datetime.now(timezone.utc).isoformat()

def epoch_ms_now():
    return int(time.time() * 1000)

def hr_now():
    return time.perf_counter()

BTN_MAP = {1: "Left", 2: "Middle", 3: "Right"}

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

state = {
    "trial_number": 0,       
    "current_q_index": None,   
    "popup_time": None,        
    "current_requirement": None,   
    "audio_started": False,
    "audio_path": None,
}

recorder = AudioRecorder()

def next_audio_path():
    outdir = Path("audio")
    outdir.mkdir(exist_ok=True)
    i = 1
    while True:
        candidate = outdir / f"trial_{i:03d}.wav"
        if not candidate.exists():
            return str(candidate)
        i += 1

root = tk.Tk()
root.title("Quiz")
root.attributes("-fullscreen", True)
root.attributes("-topmost", True)
root.configure(bg="#494949")

frame = ttk.Frame(root, padding=20)
frame.place(relx=0.5, rely=0.5, relwidth=0.7, relheight=0.8, anchor="center")

lbl_question = ttk.Label(frame, text="", font=("Times New Roman", 40), wraplength=1400, justify="center")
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

def write_row(qnum, question_text, options, correct_option, requirement_text,
              valid_click, option_selected, button_clicked, correct_response,
              popup_time, click_time, click_epoch, click_hr, reaction_ms, x, y):
    row = [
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
        y if y is not None else ""
    ]
    writer.writerow(row)
    csvfile.flush()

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
    Rules.remove((must_choose_correct, required_button))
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
                        foreground= "#FFD166")

def advance_trial():
    next_seq = state["trial_number"] + 1
    if next_seq >= Q_num:
        finish_and_exit()
    else:
        start_trial(next_seq)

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

if not state["audio_started"]:
    state["audio_path"] = next_audio_path()
    try:
        recorder.start(state["audio_path"])
        state["audio_started"] = True
    except Exception as e:
        print("Audio start failed:", e)

start_trial(0)
root.mainloop()
