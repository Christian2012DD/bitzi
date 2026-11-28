import tkinter as tk
import signal
import random
import sys
import time

CELL = 14      # so groß ist ein "Bitzi-Pixel" auf dem Bildschirm
OFF = 7        # Bitzi beginnt 7 Zeilen von oben (oben ist Platz für Herzen und Sprechblase)
ROWS = 22      # Höhe der Zeichenfläche in Bitzi-Pixeln
SLEEP_AFTER = 25  # nach so vielen Sekunden Ruhe schläft Bitzi ein

COLORS = {"O": "#4A2A1B", "B": "#E8825A", "L": "#F6B08F", "C": "#F29AA5"}
BODY = [
    "................",
    ".......OO.......",
    ".......OO.......",
    "....OOOOOOOO....",
    "...OBBBBBBBBO...",
    "..OBLLBBBBBBBO..",
    "..OBBBBBBBBBBO..",
    "..OBBBBBBBBBBO..",
    "..OBBBBBBBBBBO..",
    "..OBCBBBBBBCBO..",
    "..OBBBBOOBBBBO..",
    "...OBBBBBBBBO...",
    "....OOOOOOOO....",
    "....OO....OO....",
]
DARK, WHITE = "#2A1A12", "#FFFFFF"
YELLOW, PALE = "#F5C542", "#FAE3A0"
RED, PINK, LIGHTPINK = "#E5534B", "#F5B5B1", "#F4C0D1"
PURPLE = "#7F77DD"
CHEEK, CHEEK_LOVE = "#F29AA5", "#EE5F78"
HEART = [".#.#.",
         "#####",
         ".###.",
         "..#.."]
HP = 6  # Größe eines Herz-Pixels in echten Pixeln

# ---------------------------------------------------------------- Fenster
root = tk.Tk()
root.title("Bitzi")
root.overrideredirect(True)        # kein Rahmen, keine Titelleiste
root.attributes("-topmost", True)  # immer über den anderen Fenstern

TRANSPARENT = "#010203"            # diese Farbe wird auf Windows durchsichtig
canvas_bg = "white"
try:
    root.attributes("-transparentcolor", TRANSPARENT)  # klappt nur auf Windows
    canvas_bg = TRANSPARENT
except tk.TclError:
    pass                           # andere Systeme: weißer Hintergrund

W, H = 16 * CELL, ROWS * CELL
canvas = tk.Canvas(root, width=W, height=H, bg=canvas_bg, highlightthickness=0)
canvas.pack()
# Startposition: unten rechts auf dem Bildschirm
root.geometry(f"+{root.winfo_screenwidth() - W - 60}+{root.winfo_screenheight() - H - 100}")

# Schatten am Boden (kein "pet"-Tag, bleibt beim Hüpfen stehen)
canvas.create_rectangle(4 * CELL, (ROWS - 1) * CELL, 12 * CELL, ROWS * CELL,
                        fill="#9A9A9A", outline="")


def pixel(col, row, color, tag="", pet=True):
    x, y = col * CELL, (row + OFF) * CELL
    tags = [t for t in (tag, "pet" if pet else "") if t]
    return canvas.create_rectangle(x, y, x + CELL, y + CELL,
                                   fill=color, outline="", tags=tuple(tags))


# ---------------------------------------------------------------- Bitzi zeichnen
for row, line in enumerate(BODY):
    for col, ch in enumerate(line):
        if ch != ".":
            pixel(col, row, COLORS[ch], "cheek" if ch == "C" else "")

for col, row in [(6, 7), (5, 8), (6, 8), (10, 7), (9, 8), (10, 8)]:
    pixel(col, row, DARK, "eyes")
pixel(5, 7, WHITE, "eyes")
pixel(9, 7, WHITE, "eyes")
# Lidschlag / Schlafaugen: zwei dünne Striche
for col, row in [(5, 8), (6, 8), (9, 8), (10, 8)]:
    pixel(col, row, DARK, "closed")
# Freudenaugen: ^ ^
for col, row in [(5, 8), (6, 7), (7, 8), (9, 8), (10, 7), (11, 8)]:
    pixel(col, row, DARK, "happy")
# Funke an der Antenne
for col, row in [(7, -1), (8, -1), (7, 0), (8, 0), (7, -2), (8, -2),
                 (6, -1), (6, 0), (9, -1), (9, 0)]:
    pixel(col, row, YELLOW, "spark")
# Dinge, die NICHT mit Bitzi hüpfen (pet=False)
for col, row in [(12, -2), (13, -2), (14, -2), (14, -1), (13, 0), (13, 2)]:
    pixel(col, row, PURPLE, "q", pet=False)
dot_ids = [pixel(col, -1, PALE, "dots", pet=False) for col in (11, 13, 15)]
for col, row, color in [(1, -3, RED), (14, -4, "#3AA9A0"), (3, -4, YELLOW),
                        (12, -5, "#5B8DEF"), (0, 4, CHEEK), (15, 3, YELLOW),
                        (4, -1, "#3AA9A0"), (11, -3, RED)]:
    pixel(col, row, color, "conf", pet=False)
canvas.create_text(11 * CELL, (OFF + 1) * CELL, text="", anchor="w",
                   font=("Arial", 14, "bold"), fill=PURPLE, tags="zzz")

# ---------------------------------------------------------------- Zustände
STATES = {  # name: (Menütext, Sprechblase)
    "idle":    ("Ruhe", ""),
    "working": ("Arbeitet", "Ich arbeite ..."),
    "waiting": ("Wartet", "Ich warte auf dich ..."),
    "done":    ("Fertig", "Fertig! Gut gemacht!"),
    "bomb":    ("Bombe", "Hilfe, ich brenne!"),
    "love":    ("Verliebt", "Hab dich lieb!"),
    "sleep":   ("Schläft", ""),
}
ORDER = list(STATES)
PERIOD = {"idle": 8, "working": 2, "waiting": 4, "done": 3, "bomb": 1, "love": 3}

state = "idle"
frame = 0
spark_on = True
blinking = False
offset_x = offset_y = 0
eye_dx = eye_dy = 0
hearts = []           # Liste von [tag, y]
heart_count = 0
love_job = None
bubble_job = None
last_activity = time.monotonic()


def say(text, ms=2200):
    global bubble_job
    hide_bubble()
    if not text:
        return
    t = canvas.create_text(8 * CELL, 2 * CELL, text=text, width=200,
                           font=("Arial", 10, "bold"), fill=DARK, tags="bubble")
    x1, y1, x2, y2 = canvas.bbox(t)
    r = canvas.create_rectangle(x1 - 6, y1 - 4, x2 + 6, y2 + 4,
                                fill=WHITE, outline=DARK, tags="bubble")
    canvas.tag_lower(r, t)
    bubble_job = root.after(ms, hide_bubble)


def hide_bubble():
    global bubble_job
    if bubble_job is not None:
        root.after_cancel(bubble_job)
        bubble_job = None
    canvas.delete("bubble")


def spawn_heart():
    global heart_count
    heart_count += 1
    tag = f"h{heart_count}"
    x = random.randint(4 * CELL, 10 * CELL)
    y = (OFF + 2) * CELL
    color = random.choice(["#E5536B", "#F28BA0", "#F5B5B1"])
    for r, line in enumerate(HEART):
        for c, ch in enumerate(line):
            if ch == "#":
                canvas.create_rectangle(x + c * HP, y + r * HP,
                                        x + (c + 1) * HP, y + (r + 1) * HP,
                                        fill=color, outline="", tags=("heart", tag))
    hearts.append([tag, y])


def apply_eyes():
    # genau EINE der drei Augen-Varianten ist sichtbar
    if state in ("done", "love"):
        mode = "happy"
    elif state == "sleep" or blinking:
        mode = "closed"
    else:
        mode = "eyes"
    for name in ("eyes", "closed", "happy"):
        canvas.itemconfigure(name, state="normal" if name == mode else "hidden")


def set_state(name):
    global state, frame, last_activity, love_job, spark_on
    if love_job is not None:
        root.after_cancel(love_job)
        love_job = None
    state = name
    frame = 0
    last_activity = time.monotonic()
    for t in ("q", "dots", "conf", "zzz"):
        canvas.itemconfigure(t, state="hidden")
    canvas.itemconfigure("cheek", fill=CHEEK_LOVE if name == "love" else CHEEK)
    if name == "working":
        canvas.itemconfigure("dots", state="normal")
    elif name == "waiting":
        canvas.itemconfigure("q", state="normal")
    elif name == "done":
        canvas.itemconfigure("conf", state="normal")
    elif name == "sleep":
        canvas.itemconfigure("zzz", state="normal")
    spark_on = True
    canvas.itemconfigure("spark", fill=spark_color(True))
    apply_eyes()
    say(STATES[name][1])


def spark_color(on):
    if state in ("bomb", "waiting"):
        return RED if on else PINK
    if state == "love":
        return PINK if on else LIGHTPINK
    if state == "sleep":
        return PALE
    return YELLOW if on else PALE


def pet_bitzi():
    # Bitzi wurde angeklickt -> Liebe!
    set_state("love")
    for _ in range(3):
        spawn_heart()
    global love_job
    love_job = root.after(4000, lambda: set_state("idle"))


# ---------------------------------------------------------------- Takt
def tick():
    global frame, spark_on, offset_x, offset_y, eye_dx, eye_dy
    frame += 1

    # Funke
    p = PERIOD.get(state, 0)
    if p and frame % p == 0:
        spark_on = not spark_on
        canvas.itemconfigure("spark", fill=spark_color(spark_on))

    # Bewegung von Bitzi
    wx, wy = 0, 0
    if state == "idle":
        wy = -1 if (frame // 8) % 2 else 0
        if time.monotonic() - last_activity > SLEEP_AFTER:
            set_state("sleep")
    elif state == "working":
        wx = 0.5 if (frame // 2) % 2 else 0
        for i, d in enumerate(dot_ids):
            canvas.itemconfigure(d, fill=YELLOW if i == (frame // 4) % 3 else PALE)
    elif state == "waiting":
        wy = -2 if frame % 12 in (2, 3) else 0
    elif state == "done":
        wy = (0, -1, -2, -1, 0, 0)[frame % 6]
        canvas.itemconfigure("conf", state="normal" if (frame // 3) % 2 else "hidden")
    elif state == "bomb":
        wx = 0.5 if frame % 2 else 0
    elif state == "love":
        wy = (0, -1, 0, 0)[(frame // 2) % 4]
        if frame % 4 == 0:
            spawn_heart()
    elif state == "sleep":
        wy = -1 if (frame // 15) % 2 else 0
        canvas.itemconfigure("zzz", text=("z", "zZ", "zZZ")[(frame // 8) % 3])
    canvas.move("pet", (wx - offset_x) * CELL, (wy - offset_y) * CELL)
    offset_x, offset_y = wx, wy

    # Augen schauen zum Mauszeiger (nur in Ruhe)
    tx = ty = 0
    if state == "idle":
        px = root.winfo_pointerx() - (root.winfo_rootx() + 8 * CELL)
        py = root.winfo_pointery() - (root.winfo_rooty() + (OFF + 7) * CELL)
        tx = 1 if px > 3 * CELL else -1 if px < -3 * CELL else 0
        ty = 1 if py > 3 * CELL else -1 if py < -3 * CELL else 0
    if (tx, ty) != (eye_dx, eye_dy):
        for t in ("eyes", "closed"):
            canvas.move(t, (tx - eye_dx) * CELL, (ty - eye_dy) * CELL)
        eye_dx, eye_dy = tx, ty

    # Herzen steigen auf und verschwinden oben
    for h in hearts[:]:
        canvas.move(h[0], 2 if (frame // 3) % 2 else -2, -4)
        h[1] -= 4
        if h[1] < -40:
            canvas.delete(h[0])
            hearts.remove(h)

    root.after(100, tick)


def blink():
    global blinking
    blinking = True
    apply_eyes()
    root.after(150, open_eyes)


def open_eyes():
    global blinking
    blinking = False
    apply_eyes()
    root.after(random.randint(2000, 5000), blink)


# ---------------------------------------------------------------- Maus & Menü
drag = {"x": 0, "y": 0, "wx": 0, "wy": 0, "moved": False}


def on_press(event):
    global last_activity
    last_activity = time.monotonic()
    root.focus_force()
    drag.update(x=event.x_root, y=event.y_root,
                wx=root.winfo_x(), wy=root.winfo_y(), moved=False)


def on_motion(event):
    dx, dy = event.x_root - drag["x"], event.y_root - drag["y"]
    if abs(dx) + abs(dy) > 4:
        drag["moved"] = True
    if drag["moved"]:
        root.geometry(f"+{drag['wx'] + dx}+{drag['wy'] + dy}")


def on_release(event):
    if not drag["moved"]:
        pet_bitzi()


def quit_bitzi(*_):
    root.quit()


menu = tk.Menu(root, tearoff=0)
for n in ORDER:
    menu.add_command(label=STATES[n][0], command=lambda n=n: set_state(n))
menu.add_separator()
menu.add_command(label="Beenden", command=quit_bitzi)

canvas.bind("<ButtonPress-1>", on_press)
canvas.bind("<B1-Motion>", on_motion)
canvas.bind("<ButtonRelease-1>", on_release)
canvas.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))
root.bind("<Escape>", quit_bitzi)
for i, n in enumerate(ORDER, start=1):
    root.bind(str(i), lambda event, n=n: set_state(n))


# ---------------------------------------------------------------- Strg+C
def stop(signum, frame_):
    print("Bitzi schläft jetzt ein ...")
    root.quit()


signal.signal(signal.SIGINT, stop)


def keepalive():
    root.after(100, keepalive)


keepalive()
set_state("idle")
say("Hallo, ich bin Bitzi!", 2500)
tick()
root.after(3000, blink)
root.mainloop()
root.destroy()
