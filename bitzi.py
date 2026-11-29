import tkinter as tk
import signal
import random
import time
import queue
import math
import os
import sys
import json
import threading
from collections import deque

try:
    import winsound   # in Windows eingebaut: einfache Töne, ohne Dateien
except ImportError:
    winsound = None   # Linux/Mac: dann bleibt Bitzi stumm

# pynput hört auf Tastatur und Maus AUSSERHALB des Programms.
# Installieren mit:  python -m pip install pynput
try:
    from pynput import keyboard, mouse
    HAVE_PYNPUT = True
except Exception:
    HAVE_PYNPUT = False

CELL = 8          # so groß ist ein "Bitzi-Pixel" auf dem Bildschirm (14 = groß, 8 = klein)
OFF = 9           # Bitzi beginnt 9 Zeilen von oben (oben: Platz für Herzen und Blase)
ROWS = OFF + 15   # Höhe der Zeichenfläche in Bitzi-Pixeln
V = max(1, CELL // 7)   # Tempo-Einheit für Herzen, Funken und Laufen: wächst mit CELL
SLEEP_AFTER = 45  # nach so vielen Sekunden ohne Aktivität schläft Bitzi ein
SAD_AFTER = 1200  # nach 20 Minuten ohne Streicheln wird Bitzi kurz wehmütig


def save_path():
    # Als .exe liegt __file__ in einem temporären Ordner, der bei jedem Start gelöscht wird.
    # Deshalb speichern wir dort in deinem Benutzerordner. Beim normalen Start bleibt es neben dem Skript.
    if getattr(sys, "frozen", False):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        folder = os.path.join(base, "Bitzi")
        os.makedirs(folder, exist_ok=True)
        return os.path.join(folder, "bitzi_save.json")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "bitzi_save.json")


SAVE = save_path()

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
PURPLE, TEAR = "#7F77DD", "#7DB8F0"
CHEEK_LOVE = "#EE5F78"
HEART = [".#.#.",
         "#####",
         ".###.",
         "..#.."]
HP = max(2, CELL * 6 // 14)  # Größe eines Herz-Pixels in echten Pixeln

# ================================================================ Freundschaft
# Bitzi merkt sich, wie gut ihr euch versteht. Das wird in einer kleinen
# Datei neben dem Programm gespeichert, damit er sich nach dem Neustart erinnert.
LEVELS = [(0, "Fremde"), (10, "Bekannte"), (30, "Freunde"), (60, "beste Freunde")]
CHEEK_BY_LEVEL = ["#F29AA5", "#F29AA5", "#F08A9A", "#EE7488"]  # je näher, desto roter
HOVER_TEXT = [["Oh! H-hallo ..."], ["Hihi!", "Oh, hallo!"],
              ["Hihi, das kitzelt!", "Da bist du ja!"], ["Ich mag dich so sehr!", "Bleib noch ein bisschen!"]]
LOVE_TEXT = [["Oh ... danke ..."], ["Das ist schön!"],
             ["Hab dich lieb!"], ["Du bist mein Lieblingsmensch!"]]


# ================================================================ Freunde
# Jeder Freund ist ein kleines Bild aus 7x6 Pixeln. Jeder Buchstabe ist eine Farbe.
# Bitzi findet seine Freunde nach und nach: ein neuer Freund pro Freundschaftsstufe.
FRIENDS = [
    ("Blubb", ["..BBB..", ".BLBBB.", "BBBBBBB", "BBEBEBB", "BBBBBBB", ".BBBBB."],
     {"B": "#5B8DEF", "L": "#A9C4F8", "E": "#2A1A12"}),
    ("Pilzi", ["..RRR..", ".RWRRR.", "RRRRWRR", "RWRRRRR", ".SESES.", "..SSS.."],
     {"R": "#E5534B", "W": "#FFFFFF", "S": "#F4E4C8", "E": "#2A1A12"}),
    ("Küken", ["..YYY..", ".YYYYY.", "YYEYEYY", "YYYOYYY", ".YYYYY.", "..O.O.."],
     {"Y": "#F5C542", "E": "#2A1A12", "O": "#E8825A"}),
]
FRIEND_NAMES = [f[0] for f in FRIENDS]


def load_save():
    try:
        with open(SAVE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}   # keine Datei oder kaputt -> wie beim allerersten Start


saved = load_save()
bond = float(saved.get("bond", 0))      # 0 bis 100
last_seen = saved.get("last_seen")      # wann Bitzi dich zuletzt gesehen hat
friends = [n for n in saved.get("friends", []) if n in FRIEND_NAMES]   # gefundene Freunde


def save():
    try:
        with open(SAVE, "w", encoding="utf-8") as f:
            json.dump({"bond": round(bond, 1), "last_seen": time.time(), "friends": friends,
                       "walk": walk_on.get(), "react": react_on.get(),
                       "care": care_on.get(), "sound": sound_on.get()}, f)
    except OSError:
        pass   # Speichern ist nett, aber nie ein Grund abzustürzen


def level():
    lv = 0
    for i, (need, _) in enumerate(LEVELS):
        if bond >= need:
            lv = i
    return lv


# ================================================================ Fenster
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
    pass

FC = max(3, CELL // 2)     # Größe eines Freund-Pixels (Freunde sind kleiner als Bitzi)
FW = 7 * FC                # Breite eines Freundes
W = max(16 * CELL + 2 * (FW + 8), 240)   # Platz für die Sprechblase UND Freunde seitlich
H = ROWS * CELL
X0 = (W - 16 * CELL) // 2  # Bitzi steht in der Mitte, X0 ist der Abstand links
SW, SH = root.winfo_screenwidth(), root.winfo_screenheight()
canvas = tk.Canvas(root, width=W, height=H, bg=canvas_bg, highlightthickness=0)
canvas.pack()
root.geometry(f"+{SW - W - 60}+{SH - H - 100}")

# Die Menü-Schalter merken sich ihren Wert: gespeichert wird in bitzi_save.json
walk_on = tk.BooleanVar(value=saved.get("walk", True))
react_on = tk.BooleanVar(value=saved.get("react", True))
care_on = tk.BooleanVar(value=saved.get("care", True))
sound_on = tk.BooleanVar(value=saved.get("sound", False))   # Töne sind erst mal aus

# ---------------------------------------------------------------- Töne
# Jeder Ton ist eine Liste aus (Frequenz in Hz, Dauer in ms). Das ist alles, was winsound.Beep braucht.
SOUNDS = {
    "pet":     [(880, 60), (1175, 90)],
    "levelup": [(523, 90), (659, 90), (784, 90), (1047, 220)],
    "friend":  [(659, 80), (880, 80), (784, 80), (1047, 160)],
    "hello":   [(784, 80), (988, 120)],
    "tick":    [(900, 80)],
    "boom":    [(300, 70), (220, 70), (160, 110), (110, 180), (80, 300)],
    "sneeze":  [(1200, 50), (1500, 50), (400, 130)],
    "shatter": [(500, 60), (350, 60), (250, 60), (180, 110)],
}
sound_lock = threading.Lock()


def _play(seq):
    # Läuft in einem eigenen Thread, denn Beep() wartet, bis der Ton fertig ist
    try:
        for freq, ms in seq:
            winsound.Beep(freq, ms)
    except Exception:
        pass                      # kein Ton ist besser als ein Absturz
    finally:
        sound_lock.release()


def sound(name):
    if winsound is None or not sound_on.get():
        return
    if not sound_lock.acquire(blocking=False):   # es spielt schon etwas: überspringen
        return
    threading.Thread(target=_play, args=(SOUNDS[name],), daemon=True).start()


canvas.create_rectangle(X0 + 4 * CELL, (ROWS - 1) * CELL, X0 + 12 * CELL, ROWS * CELL,
                        fill="#9A9A9A", outline="")


def pixel(col, row, color, tag="", pet=True):
    x, y = X0 + col * CELL, (row + OFF) * CELL
    tags = [t for t in (tag, "pet" if pet else "") if t]
    return canvas.create_rectangle(x, y, x + CELL, y + CELL,
                                   fill=color, outline="", tags=tuple(tags))


# ================================================================ Bitzi zeichnen
for row, line in enumerate(BODY):
    for col, ch in enumerate(line):
        if ch == ".":
            continue
        tag = ""
        if ch == "C":
            tag = "cheek"
        elif row == 13:
            tag = "footL" if col < 8 else "footR"  # Füße einzeln, fürs Laufen
        pixel(col, row, COLORS[ch], tag)

for col, row in [(6, 7), (5, 8), (6, 8), (10, 7), (9, 8), (10, 8)]:
    pixel(col, row, DARK, "eyes")
pixel(5, 7, WHITE, "eyes")
pixel(9, 7, WHITE, "eyes")
for col, row in [(5, 8), (6, 8), (9, 8), (10, 8)]:
    pixel(col, row, DARK, "closed")                 # Lidschlag / Schlafaugen
for col, row in [(5, 8), (6, 7), (7, 8), (9, 8), (10, 7), (11, 8)]:
    pixel(col, row, DARK, "happy")                  # Freudenaugen ^ ^
for col, row in [(7, 11), (8, 11)]:
    pixel(col, row, DARK, "yawn")                   # offener Mund
for col, row in [(7, -1), (8, -1), (7, 0), (8, 0), (7, -2), (8, -2),
                 (6, -1), (6, 0), (9, -1), (9, 0)]:
    pixel(col, row, YELLOW, "spark")
for col, row in [(12, -2), (13, -2), (14, -2), (14, -1), (13, 0), (13, 2)]:
    pixel(col, row, PURPLE, "q", pet=False)
dot_ids = [pixel(col, -1, PALE, "dots", pet=False) for col in (11, 13, 15)]
for col, row, color in [(1, -3, RED), (14, -4, "#3AA9A0"), (3, -4, YELLOW),
                        (12, -5, "#5B8DEF"), (0, 4, "#F29AA5"), (15, 3, YELLOW),
                        (4, -1, "#3AA9A0"), (11, -3, RED)]:
    pixel(col, row, color, "conf", pet=False)
tear = pixel(5, 9, TEAR, "tear", pet=False)         # Träne für den traurigen Zustand
canvas.create_text(X0 + 11 * CELL, (OFF + 1) * CELL, text="", anchor="w",
                   font=("Arial", 12, "bold"), fill=PURPLE, tags="zzz")
canvas.create_text(X0 + 8 * CELL, 4 * CELL, text="♪", font=("Arial", 14, "bold"),
                   fill=PURPLE, tags="note")
# Sonnenbrille: zwei Gläser (je 3x2 Pixel) und eine Brücke dazwischen
for col, row in [(c, r) for c in (4, 5, 6, 9, 10, 11) for r in (7, 8)] + [(7, 7), (8, 7)]:
    pixel(col, row, "#1B1B24", "shades")
pixel(4, 7, "#6C7BA8", "shades")                    # Glanz im linken Glas
pixel(9, 7, "#6C7BA8", "shades")                    # Glanz im rechten Glas
# Glitzer-Stern neben dem Kopf (blitzt kurz auf)
for col, row in [(14, 4), (13, 4), (15, 4), (14, 3), (14, 5)]:
    pixel(col, row, "#FFD84D", "glint")
# drei Kugeln, die später um die Antenne kreisen (kein "pet": sie wippen nicht mit)
orbs = [canvas.create_rectangle(0, 0, CELL, CELL, fill=c, outline="", tags="orb")
        for c in (YELLOW, PINK, "#5B8DEF")]
for t in ("yawn", "tear", "note", "shades", "glint", "orb"):
    canvas.itemconfigure(t, state="hidden")

# ================================================================ Freunde: Funktionen
def poof(cx, cy):
    # Kleine Wolke: acht Funken fliegen nach außen (tick() bewegt sie wie alle Funken)
    ps = max(2, CELL * 6 // 14)
    for _ in range(8):
        pid = canvas.create_rectangle(cx, cy, cx + ps, cy + ps, outline="", tags="part",
                                      fill=random.choice([WHITE, PALE, PINK]))
        parts.append([pid, random.choice([-2, -1, 1, 2]) * V,
                      random.choice([-2, -1, 1, 2]) * V, 6])


def spawn_friend(idx, side):
    # Zeichnet den Freund neben Bitzi (side -1 = links, 1 = rechts) und gibt seine Mitte zurück
    rows, colors = FRIENDS[idx][1], FRIENDS[idx][2]
    bottom = (OFF + 14) * CELL                   # auf Höhe von Bitzis Füßen
    top = bottom - 6 * FC
    x0 = X0 - FW - 4 if side < 0 else X0 + 14 * CELL + 4
    x0 = max(0, x0)
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            if ch != ".":
                canvas.create_rectangle(x0 + c * FC, top + r * FC, x0 + (c + 1) * FC,
                                        top + (r + 1) * FC, fill=colors[ch],
                                        outline="", tags="friend")
    pos = (x0 + 3.5 * FC, top + 3 * FC)
    poof(*pos)
    return pos


def friend_move(dx, dy):
    # Verschiebt den Freund auf die Position (dx, dy) relativ zu seinem Platz
    ox, oy = act["off"]
    if (dx, dy) != (ox, oy):
        canvas.move("friend", dx - ox, dy - oy)
        act["off"] = (dx, dy)


def pick_friend():
    # Gibt (Nummer, ist_neu) zurück, oder None, wenn Bitzi noch keine Freunde hat
    if len(friends) < min(level(), len(FRIENDS)):
        return len(friends), True                # ein neuer Freund wartet darauf, gefunden zu werden
    if friends:
        return FRIEND_NAMES.index(random.choice(friends)), False
    return None


# ================================================================ Zustände
STATES = {  # name: (Menütext, Sprechblase)
    "idle":    ("Ruhe", ""),
    "working": ("Arbeitet", "Ich arbeite ..."),
    "waiting": ("Wartet", "Ich warte auf dich ..."),
    "done":    ("Fertig", "Fertig! Gut gemacht!"),
    "bomb":    ("Bombe", "Hilfe, ich brenne!"),
    "love":    ("Verliebt", ""),            # Text hängt von der Freundschaft ab
    "sleep":   ("Schläft", ""),
    "sad":     ("Traurig", "Bist du noch da? ..."),
    "hover":   ("", ""),                    # automatisch: Maus ist auf Bitzi
    "typing":  ("", "Ich tippe mit!"),      # automatisch: du tippst irgendwo
    "held":    ("", "Wiiih!"),              # automatisch: du trägst ihn
}
MANUAL = ["idle", "working", "waiting", "done", "bomb", "love", "sleep", "sad"]
PERIOD = {"idle": 8, "working": 2, "waiting": 4, "done": 3, "bomb": 1,
          "love": 3, "hover": 3, "typing": 2, "held": 3}

state = "idle"
frame = 0            # Takte seit dem letzten Zustandswechsel
tick_n = 0           # alle Takte, wird nie zurückgesetzt
spark_on = True
blinking = False
shut = False         # Augen zu (gähnen, niesen)
hovered = False
offset_x = offset_y = 0
eye_dx = eye_dy = 0
hearts, parts = [], []
hover_block = 0       # bis zu diesem Takt wird Hover ignoriert (nach 'Aktion vorführen')
busy = False          # True während Explosion oder Abschied: dann steht die normale Logik still
quitting = False
heart_count = 0
return_job = bubble_job = None
sticky = False       # eine wichtige Sprechblase wird nicht von Zustandswechseln gelöscht
last_activity = time.monotonic()
last_company = time.monotonic()   # wann du zuletzt Bitzi selbst berührt hast
last_pet = 0.0
last_key = 0.0
last_fast_say = 0.0
last_input = 0.0
work_start = time.monotonic()
last_care = last_night = -1e9
typed = 0
kick = 0
keys = deque()
glance = (0, 0, 0)   # (x, y, bis welchem Takt)
act = None           # laufende Zufallsaktion
next_action = 100
walk_dir = 1
events = queue.SimpleQueue()   # hier landen Tasten und Klicks aus dem Hintergrund


def say(text, ms=2200, keep=False):
    global bubble_job, sticky
    if not text:
        if not sticky:          # leere Blase löscht nur unwichtige Blasen
            hide_bubble()
        return
    hide_bubble()
    sticky = keep
    # anchor="s": die Blase wächst von ihrer Unterkante nach oben, nie aus dem Fenster
    t = canvas.create_text(W // 2, (OFF - 3) * CELL, anchor="s", justify="center",
                           text=text, width=W - 30,
                           font=("Arial", 10, "bold"), fill=DARK, tags="bubble")
    x1, y1, x2, y2 = canvas.bbox(t)
    r = canvas.create_rectangle(x1 - 6, y1 - 4, x2 + 6, y2 + 4,
                                fill=WHITE, outline=DARK, tags="bubble")
    canvas.tag_lower(r, t)
    bubble_job = root.after(ms, hide_bubble)


def hide_bubble():
    global bubble_job, sticky
    if bubble_job is not None:
        root.after_cancel(bubble_job)
        bubble_job = None
    sticky = False
    canvas.delete("bubble")


def spawn_heart():
    global heart_count
    heart_count += 1
    tag = f"h{heart_count}"
    x = X0 + random.randint(4 * CELL, 10 * CELL)
    y = (OFF + 2) * CELL
    color = random.choice(["#E5536B", "#F28BA0", "#F5B5B1"])
    for r, line in enumerate(HEART):
        for c, ch in enumerate(line):
            if ch == "#":
                canvas.create_rectangle(x + c * HP, y + r * HP,
                                        x + (c + 1) * HP, y + (r + 1) * HP,
                                        fill=color, outline="", tags=("heart", tag))
    hearts.append([tag, y])


def spawn_particle():
    if len(parts) >= 20:
        return
    ps = max(2, CELL * 6 // 14)                  # Größe eines Funkens
    x = X0 + random.randint(5 * CELL, 11 * CELL)
    y = (OFF + 3) * CELL
    pid = canvas.create_rectangle(x, y, x + ps, y + ps, outline="", tags="part",
                                  fill=random.choice([YELLOW, PINK, WHITE, "#5B8DEF"]))
    parts.append([pid, random.choice([-1, 0, 1]) * V,
                  -random.randint(2, 4) * V, random.randint(6, 10)])


def apply_eyes():
    # genau EINE der drei Augen-Varianten ist sichtbar
    name_now = act["name"] if act is not None else ""
    happy = state in ("done", "love", "hover") or name_now == "dance"
    if name_now == "cool":
        mode = "shades"
    elif happy:
        mode = "happy"
    elif state == "sleep" or blinking or shut:
        mode = "closed"
    else:
        mode = "eyes"
    for name in ("eyes", "closed", "happy", "shades"):
        canvas.itemconfigure(name, state="normal" if name == mode else "hidden")


def set_shut(value):
    global shut
    shut = value
    apply_eyes()


def clear_action():
    global act, shut
    act = None
    shut = False
    canvas.delete("friend")
    for t in ("yawn", "note", "glint", "orb"):
        canvas.itemconfigure(t, state="hidden")
    canvas.itemconfigure("footL", state="normal")
    canvas.itemconfigure("footR", state="normal")
    apply_eyes()


ACTION_LEN = {"hop": 6, "look": 30, "wiggle": 10, "yawn": 22, "sneeze": 14,
              "dance": 24, "land": 6, "cool": 36, "juggle": 40, "meet": 70}


def start_action(name=None):
    global act
    if name is None:
        choices = ["hop", "look", "wiggle", "yawn", "sneeze", "dance", "cool", "juggle"]
        if friends:
            choices.append("meet")               # bekannte Freunde besuchen ihn
        if walk_on.get():
            choices.append("walk")
        name = random.choice(choices)
    length = random.randint(30, 60) if name == "walk" else ACTION_LEN[name]
    act = {"name": name, "t": 0, "len": length}
    apply_eyes()


def bubble_for(name):
    if name == "love":
        return random.choice(LOVE_TEXT[level()])
    if name == "hover":
        return random.choice(HOVER_TEXT[level()])
    return STATES[name][1]


def set_state(name):
    global state, frame, last_activity, return_job, spark_on, next_action
    if busy:
        return
    if return_job is not None:
        root.after_cancel(return_job)
        return_job = None
    clear_action()
    state = name
    frame = 0
    last_activity = time.monotonic()
    next_action = random.randint(40, 90)
    for t in ("q", "dots", "conf", "zzz", "tear"):
        canvas.itemconfigure(t, state="hidden")
    warm = name in ("love", "hover")
    canvas.itemconfigure("cheek", fill=CHEEK_LOVE if warm else CHEEK_BY_LEVEL[level()])
    if name == "working":
        canvas.itemconfigure("dots", state="normal")
    elif name == "waiting":
        canvas.itemconfigure("q", state="normal")
    elif name == "done":
        canvas.itemconfigure("conf", state="normal")
    elif name == "sleep":
        canvas.itemconfigure("zzz", state="normal")
    elif name == "sad":
        canvas.itemconfigure("tear", state="normal")
    spark_on = True
    canvas.itemconfigure("spark", fill=spark_color(True))
    apply_eyes()
    say(bubble_for(name), 1800 if name in ("hover", "typing", "held") else 2200)


def spark_color(on):
    if state in ("bomb", "waiting"):
        return RED if on else PINK
    if state in ("love", "hover"):
        return PINK if on else LIGHTPINK
    if state in ("sleep", "sad"):
        return PALE
    return YELLOW if on else PALE


def back_to_idle_later(ms):
    global return_job
    return_job = root.after(ms, lambda: set_state("idle"))


def gain(amount):
    global bond
    before = level()
    bond = min(100.0, bond + amount)
    if level() > before:
        level_up()


def level_up():
    # Ein kleiner Festmoment, wenn ihr euch näher kommt
    sound("levelup")
    set_state("done")
    for _ in range(6):
        spawn_heart()
    say(f"Wir sind jetzt {LEVELS[level()][1]}!", 4000, keep=True)
    back_to_idle_later(4500)
    save()


def pet_bitzi():
    global last_pet, last_company
    if busy:
        return
    now = time.monotonic()
    last_company = now
    was_bomb = state == "bomb"
    set_state("love")
    sound("pet")
    if was_bomb:
        say("Entschärft! Puh!", 2500)
    for _ in range(3):
        spawn_heart()
    back_to_idle_later(4000)
    if now - last_pet > 3:      # nur alle 3 Sekunden zählt ein Streicheln
        last_pet = now
        gain(1)                 # kann ein Level-Up auslösen und überschreibt dann alles


# ================================================================ Fürsorge
def is_late():
    h = time.localtime().tm_hour
    return h >= 23 or h < 5


def note_activity(now):
    global work_start, last_input, last_care, last_night
    if now - last_input > 300:  # 5 Minuten Pause -> neue Arbeitsphase
        work_start = now
    last_input = now
    if not care_on.get():
        return
    if now - work_start > 3600 and now - last_care > 3600:
        last_care = now
        say("Du bist schon über eine Stunde dran. Trink was, ich pass auf!", 5000, keep=True)
    elif is_late() and now - last_night > 1800:
        last_night = now
        say("Es ist schon spät ... schlaf bald, ja?", 5000, keep=True)


# ================================================================ Eingaben von außerhalb
def on_key():
    global last_key, typed, kick, last_fast_say
    now = time.monotonic()
    last_key = now
    typed += 1
    kick = 2
    gain(0.01)                  # gemeinsam arbeiten verbindet, ganz langsam
    keys.append(now)
    while keys and now - keys[0] > 1:
        keys.popleft()
    if state in ("idle", "hover", "sleep", "sad"):
        was_asleep = state == "sleep"
        set_state("typing")
        if was_asleep:
            say("Oh, du schreibst!", 1800)
    if state == "typing":
        spawn_particle()
        if len(keys) >= 8 and now - last_fast_say > 15:
            last_fast_say = now
            say("Wow, so schnell!", 1800)
    note_activity(now)


def on_click(x, y):
    global glance
    glance = (x, y, tick_n + 15)          # Bitzi schaut kurz dorthin
    if state == "idle" and act is None:
        start_action("hop")
    note_activity(time.monotonic())


def drain_events():
    global last_activity
    while True:
        try:
            ev = events.get_nowait()
        except queue.Empty:
            return
        if not react_on.get():
            continue
        last_activity = time.monotonic()
        if ev[0] == "k":
            on_key()
        else:
            on_click(ev[1], ev[2])


def start_listeners():
    # WICHTIG: Von jeder Taste wird NUR gezählt, dass etwas gedrückt wurde.
    # Welche Taste es war, wird nie angeschaut, gespeichert oder gedruckt.
    if not HAVE_PYNPUT:
        print("Tipp: 'python -m pip install pynput' installieren, dann reagiert Bitzi "
              "auch auf Tastatur und Maus außerhalb seines Fensters.")
        return []
    try:
        kl = keyboard.Listener(on_press=lambda key: events.put(("k",)))
        ml = mouse.Listener(
            on_click=lambda x, y, button, pressed: events.put(("c", x, y)) if pressed else None)
        kl.daemon = ml.daemon = True
        kl.start()
        ml.start()
        return [kl, ml]
    except Exception as e:
        print("Globale Eingaben nicht verfügbar:", e)
        return []


# ================================================================ Takt
def eye_dir(px, py):
    return (1 if px > 3 * CELL else -1 if px < -3 * CELL else 0,
            1 if py > 3 * CELL else -1 if py < -3 * CELL else 0)


def run_action(t):
    # Ein Schritt der laufenden Zufallsaktion. Gibt die Verschiebung (wx, wy) zurück.
    global walk_dir
    n = act["name"]
    wx = wy = 0
    force_tx = None
    if n == "hop":
        wy = (-1, -2, -3, -2, -1, 0)[min(t, 5)]
    elif n == "wiggle":
        wx = (0, 0.5, 0, -0.5)[t % 4]
    elif n == "look":
        force_tx = -1 if t < 10 else 1 if t < 20 else -1
    elif n == "land":
        wy = (1, 0, -1, 0, 0, 0)[min(t, 5)]     # kurz zusammenstauchen, dann hoch
    elif n == "yawn":
        now_yawn = 4 <= t < 16
        if now_yawn != shut:
            set_shut(now_yawn)
            canvas.itemconfigure("yawn", state="normal" if now_yawn else "hidden")
        wy = -1 if shut else 0
    elif n == "sneeze":
        if t < 8:                                # Luft holen: Augen zu, hochziehen
            if not shut:
                set_shut(True)
            wy = -(t // 3)
            wx = 0.5 if t % 2 else 0
        elif t == 8:                             # HATSCHI
            wx = 1
            say("Hatschi!", 1200)
            sound("sneeze")
            for _ in range(8):
                spawn_particle()
        elif t < 11:
            wx = 0.5
        elif shut:
            set_shut(False)
    elif n == "dance":
        wx = (-1, 0, 1, 0)[(t // 2) % 4]
        wy = -1 if t % 4 < 2 else 0
        if t % 6 == 0:                           # eine neue Note an neuer Stelle
            canvas.itemconfigure("note", state="normal", text=random.choice(["♪", "♫"]))
            canvas.coords("note", X0 + random.randint(2, 13) * CELL, (OFF - 2) * CELL)
    elif n == "cool":
        if t == 0:
            say("Cool.", 1500)
        wy = -1 if (t // 6) % 2 else 0           # lässig langsam wippen
        # das Glitzern blitzt zweimal kurz auf
        canvas.itemconfigure("glint", state="normal" if t in (12, 13, 14, 26, 27) else "hidden")
    elif n == "juggle":
        if t == 0:
            say("Hopp, hopp!", 1500)
        # drei Kugeln kreisen um die Antenne: x folgt cos(), y folgt sin()
        for i, orb in enumerate(orbs):
            angle = t * 0.5 + i * 2 * math.pi / 3
            ox = X0 + 8 * CELL + math.cos(angle) * 4 * CELL
            oy = (OFF - 1) * CELL + math.sin(angle) * 1.5 * CELL
            canvas.coords(orb, ox - CELL // 2, oy - CELL // 2, ox + CELL // 2, oy + CELL // 2)
            canvas.itemconfigure(orb, state="normal")
        force_tx = (-1, 0, 1, 0)[(t // 4) % 4]   # Bitzi schaut den Kugeln nach
    elif n == "meet":
        if t == 0:
            pick = pick_friend()
            if pick is None:                     # noch keine Freunde
                say("Noch keine Freunde ... aber ich finde bestimmt welche!", 3000)
                act["t"] = act["len"]            # Aktion sofort beenden
                return 0, 0, None
            idx, is_new = pick
            act.update(idx=idx, side=random.choice([-1, 1]), off=(0, 0))
            act["pos"] = spawn_friend(idx, act["side"])
            name = FRIENDS[idx][0]
            if is_new:
                friends.append(name)
                save()
                say(f"Ich hab einen Freund gefunden: {name}!", 3500, keep=True)
                sound("friend")
                for _ in range(4):
                    spawn_heart()
            else:
                say(f"Hallo, {name}!", 2000)
                sound("hello")
        force_tx = act["side"]                   # Bitzi schaut zum Freund
        hopping = 8 <= t < 48
        phase = (t // 6) % 2                     # abwechselnd: erst Bitzi, dann der Freund
        wy = -1 if (hopping and phase == 0) else 0
        friend_move(0, -2 * FC if (hopping and phase == 1) else 0)
        if hopping and t % 12 == 0:
            spawn_heart()
        if t == act["len"] - 10:
            say(f"Tschüss, {FRIENDS[act['idx']][0]}!", 1500)
        if t == act["len"] - 1:                  # letzter Takt: Freund verschwindet mit Puff
            poof(*act["pos"])
            canvas.delete("friend")
    elif n == "walk":
        speed = max(1, round(3 * CELL / 14))
        nx = root.winfo_x() + speed * walk_dir
        if nx < -X0 or nx > SW - W + X0:         # X0: der leere Rand zählt nicht
            walk_dir = -walk_dir
            nx = root.winfo_x() + speed * walk_dir
        root.geometry(f"+{nx}+{root.winfo_y()}")
        left = (t // 3) % 2 == 0
        canvas.itemconfigure("footL", state="hidden" if left else "normal")
        canvas.itemconfigure("footR", state="normal" if left else "hidden")
        wy = -1 if t % 6 < 3 else 0
    return wx, wy, force_tx


def tick():
    global frame, tick_n, spark_on, offset_x, offset_y, eye_dx, eye_dy
    global kick, next_action, typed, last_activity, last_company
    if busy:                                     # Explosion oder Abschied läuft
        root.after(100, tick)
        return
    frame += 1
    tick_n += 1
    now = time.monotonic()
    drain_events()

    # Maus über Bitzi?
    if hovered and state == "idle" and tick_n > hover_block:
        set_state("hover")
    elif hovered and state == "sad":
        pet_bitzi()                              # Trost! Er freut sich riesig
        say("Du bist wieder da!", 2500)
    elif not hovered and state == "hover":
        set_state("idle")

    # Tippen aufgehört?
    if state == "typing" and now - last_key > 2.5:
        tired = typed >= 30
        typed = 0
        set_state("idle")                        # set_state leert die Blase ...
        if tired:
            say("Puh, viel getippt!", 2000)      # ... deshalb erst danach sprechen

    # Funke
    p = PERIOD.get(state, 0)
    if p and frame % p == 0:
        spark_on = not spark_on
        canvas.itemconfigure("spark", fill=spark_color(spark_on))

    # Bewegung
    wx, wy = 0, 0
    force_tx = None
    if state == "idle":
        wy = -1 if (frame // 8) % 2 else 0
        if act is None and len(friends) < min(level(), len(FRIENDS)) and frame >= 30:
            start_action("meet")                 # ein neuer Freund wartet darauf, gefunden zu werden
        elif act is None and frame >= next_action:
            start_action()
        if act is not None:
            wx2, wy2, force_tx = run_action(act["t"])
            wx = wx2
            if wy2:                              # nur wenn die Aktion hoch/runter will,
                wy = wy2                         # sonst bleibt das ruhige Wippen
            act["t"] += 1
            if act["t"] >= act["len"]:
                clear_action()
                next_action = frame + random.randint(40, 90)
        if level() >= 2 and random.random() < 0.004:
            spawn_heart()                        # enge Freunde verschenken Herzen
        if now - last_activity > SLEEP_AFTER:
            set_state("sleep")
        elif level() >= 1 and now - last_company > SAD_AFTER and act is None:
            last_company = now                   # nur einmal pro Zeitraum, nie als Strafe
            set_state("sad")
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
        # Die Lunte brennt 10 Sekunden. Ab Sekunde 7 zittert er stärker und zählt runter.
        wx = (1 if frame > 70 else 0.5) if frame % 2 else 0
        if frame in (70, 80, 90):
            say(str((100 - frame) // 10), 900)   # 3 ... 2 ... 1
            sound("tick")
        if frame >= 100:
            explode()
            wx, wy = offset_x, offset_y          # in diesem Takt nichts mehr verschieben
    elif state == "love":
        wy = (0, -1, 0, 0)[(frame // 2) % 4]
        if frame % 4 == 0:
            spawn_heart()
    elif state == "hover":
        wy = -1 if (frame // 3) % 2 else 0
        last_activity = last_company = now
        if frame % 10 == 0:
            gain(0.1)                            # Nähe zählt, ganz sanft
        if frame > 30 and frame % 6 == 0:
            spawn_heart()
    elif state == "typing":
        wx = 0.5 if (frame // 2) % 2 else 0
        wy = -1 if kick > 0 else 0
        kick = max(0, kick - 1)
    elif state == "held":
        wx = 0.5 if (frame // 3) % 2 else -0.5   # baumelt hin und her
        wy = -1
        last_activity = last_company = now
        left = (frame // 3) % 2 == 0
        canvas.itemconfigure("footL", state="hidden" if left else "normal")
        canvas.itemconfigure("footR", state="normal" if left else "hidden")
    elif state == "sleep":
        wy = -1 if (frame // 15) % 2 else 0
        canvas.itemconfigure("zzz", text=("z", "zZ", "zZZ")[(frame // 8) % 3])
    elif state == "sad":
        wy = 1                                   # lässt den Kopf hängen
        row = 9 + (frame // 3) % 4               # Träne rollt nach unten
        canvas.coords(tear, X0 + 5 * CELL, (row + OFF) * CELL, X0 + 6 * CELL, (row + OFF + 1) * CELL)
        if frame > 200:
            set_state("idle")
    canvas.move("pet", (wx - offset_x) * CELL, (wy - offset_y) * CELL)
    offset_x, offset_y = wx, wy

    # Augen
    tx = ty = 0
    cx, cy = root.winfo_rootx() + X0 + 8 * CELL, root.winfo_rooty() + (OFF + 7) * CELL
    if state == "idle":
        if force_tx is not None:
            tx = force_tx
        elif tick_n < glance[2]:
            tx, ty = eye_dir(glance[0] - cx, glance[1] - cy)
        else:
            px, py = root.winfo_pointerx(), root.winfo_pointery()
            tx, ty = eye_dir(px - cx, py - cy)
    elif state in ("typing", "sad"):
        ty = 1                                   # schaut nach unten
    if (tx, ty) != (eye_dx, eye_dy):
        for t in ("eyes", "closed"):
            canvas.move(t, (tx - eye_dx) * CELL, (ty - eye_dy) * CELL)
        eye_dx, eye_dy = tx, ty

    # Herzen und Funken fliegen hoch
    for h in hearts[:]:
        canvas.move(h[0], V if (frame // 3) % 2 else -V, -2 * V)
        h[1] -= 2 * V
        if h[1] < -40:
            canvas.delete(h[0])
            hearts.remove(h)
    for pt in parts[:]:
        canvas.move(pt[0], pt[1], pt[2])
        pt[3] -= 1
        if pt[3] <= 0:
            canvas.delete(pt[0])
            parts.remove(pt)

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


def autosave():
    save()
    root.after(60000, autosave)


# ================================================================ Maus & Menü
drag = {"x": 0, "y": 0, "wx": 0, "wy": 0, "moved": False}


def on_press(event):
    global last_activity
    if busy:
        return
    last_activity = time.monotonic()
    clear_action()
    root.focus_force()
    drag.update(x=event.x_root, y=event.y_root,
                wx=root.winfo_x(), wy=root.winfo_y(), moved=False)


def on_motion(event):
    if busy:
        return
    dx, dy = event.x_root - drag["x"], event.y_root - drag["y"]
    if abs(dx) + abs(dy) > 4:
        drag["moved"] = True
    if drag["moved"]:
        if state != "held":
            set_state("held")                    # hochgehoben!
        root.geometry(f"+{drag['wx'] + dx}+{drag['wy'] + dy}")


def on_release(event):
    if busy:
        return
    if not drag["moved"]:
        pet_bitzi()
    else:
        set_state("idle")                        # wieder abgesetzt: kurz aufstampfen
        start_action("land")
        say("Puh!", 1200)


def set_hover(value):
    global hovered
    hovered = value


def shatter(boom=False, reassemble=False, done=None):
    # Jeder sichtbare Bitzi-Pixel wird zu einem Trümmerstück, das fliegt, fällt und abprallt.
    # boom=True: dazu Funken und ein Druckring. reassemble=True: die Teile fliegen zurück.
    global busy
    busy = True
    items = [i for i in canvas.find_withtag("pet") if canvas.itemcget(i, "state") != "hidden"]
    home = {i: canvas.coords(i) for i in items}  # so sah Bitzi vorher aus
    vel = {i: [random.uniform(-6, 6) * V, random.uniform(-12, -4) * V] for i in items}
    extras = []
    cx, cy = X0 + 8 * CELL, (OFF + 7) * CELL
    ring = None
    if boom:
        ps = max(3, CELL * 8 // 14)
        for _ in range(22):
            e = canvas.create_rectangle(cx, cy, cx + ps, cy + ps, outline="",
                                        fill=random.choice([YELLOW, "#F5A623", RED, WHITE]))
            extras.append(e)
            vel[e] = [random.uniform(-10, 10) * V, random.uniform(-11, 4) * V]
        ring = canvas.create_oval(cx, cy, cx, cy, outline=YELLOW, width=3)
    ground = (ROWS - 1) * CELL
    k = [0]

    def fly():
        k[0] += 1
        for i in items + extras:
            canvas.move(i, vel[i][0], vel[i][1])
            vel[i][1] += 0.9 * V                 # Schwerkraft
            y2 = canvas.coords(i)[3]
            if y2 > ground:                      # Aufprall: gedämpft nach oben abprallen
                canvas.move(i, 0, ground - y2)
                vel[i][1] = -abs(vel[i][1]) * 0.45
                vel[i][0] *= 0.7
        if ring is not None:
            if k[0] <= 8:
                r = k[0] * 7 * V                 # der Druckring wächst
                canvas.coords(ring, cx - r, cy - r, cx + r, cy + r)
            else:
                canvas.delete(ring)
        if k[0] < 36:
            root.after(30, fly)
        else:
            finish()

    def finish():
        global busy
        for e in extras:
            canvas.delete(e)
        if not reassemble:
            if done:
                root.after(500, done)            # Trümmer bleiben kurz liegen
            return
        start = {i: canvas.coords(i) for i in items}
        m = [0]

        def back():
            global busy
            m[0] += 1
            f = m[0] / 20
            f = f * f * (3 - 2 * f)              # sanft losfliegen, sanft ankommen
            for i in items:
                canvas.coords(i, *[a + (b - a) * f for a, b in zip(start[i], home[i])])
            if m[0] < 20:
                root.after(30, back)
            else:
                busy = False
                if done:
                    done()
        root.after(400, back)

    root.after(30, fly)


def explode():
    hide_bubble()
    say("BUUUM!", 1500)
    sound("boom")
    shatter(boom=True, reassemble=True, done=after_boom)


def after_boom():
    set_state("idle")
    say("Puh ... das war knapp!", 3000)


def quit_bitzi(*_):
    global quitting
    if quitting or busy:                         # zweiter Druck (oder mitten in der Explosion): sofort
        root.quit()
        return
    quitting = True
    for t in ("q", "dots", "conf", "zzz", "tear", "note", "orb", "glint"):
        canvas.itemconfigure(t, state="hidden")
    canvas.delete("friend")
    say("Tschüss!", 2000)
    sound("shatter")
    shatter(done=root.quit)


def show_menu(event):
    need = next((n for n, _ in LEVELS if n > bond), None)
    more = f", noch {int(need - bond) + 1} bis zur nächsten Stufe" if need else ""
    menu.entryconfigure(0, label=f"Freundschaft: {LEVELS[level()][1]}{more}")
    menu.entryconfigure(1, label="Freunde: " + (", ".join(friends) if friends else "noch keine"))
    menu.tk_popup(event.x_root, event.y_root)


menu = tk.Menu(root, tearoff=0)
menu.add_command(label="", state="disabled")     # Eintrag 0: Freundschaftsanzeige
menu.add_command(label="", state="disabled")     # Eintrag 1: gefundene Freunde
menu.add_separator()
for n in MANUAL:
    menu.add_command(label=STATES[n][0], command=lambda n=n: set_state(n))
ACTION_LABELS = {"hop": "Hüpfen", "look": "Umschauen", "wiggle": "Wackeln", "yawn": "Gähnen",
                 "sneeze": "Niesen", "dance": "Tanzen", "cool": "Sonnenbrille",
                 "juggle": "Kreisende Kugeln", "walk": "Spazieren",
                 "meet": "Freund besucht mich"}


def play(name):
    # Eine Aktion sofort starten (zum Ausprobieren)
    global hover_block
    if busy:
        return
    set_state("idle")
    start_action(name)
    hover_block = tick_n + ACTION_LEN.get(name, 60) + 5


actions_menu = tk.Menu(menu, tearoff=0)
# Alles aus ACTION_LEN kommt automatisch ins Menü, auch deine neue Aktion "shake"
for n in [a for a in ACTION_LEN if a != "land"] + ["walk"]:
    actions_menu.add_command(label=ACTION_LABELS.get(n, n), command=lambda n=n: play(n))
menu.add_cascade(label="Aktion vorführen", menu=actions_menu)
menu.add_separator()
menu.add_checkbutton(label="Spazieren gehen", variable=walk_on)
menu.add_checkbutton(label="Auf Tastatur und Maus reagieren", variable=react_on)
menu.add_checkbutton(label="Fürsorge-Hinweise (Pausen, spät)", variable=care_on)
menu.add_checkbutton(label="Töne (nur Windows)", variable=sound_on)
menu.add_separator()
menu.add_command(label="Beenden", command=quit_bitzi)

canvas.bind("<ButtonPress-1>", on_press)
canvas.bind("<B1-Motion>", on_motion)
canvas.bind("<ButtonRelease-1>", on_release)
canvas.bind("<Button-3>", show_menu)
canvas.bind("<Enter>", lambda e: set_hover(True))
canvas.bind("<Leave>", lambda e: set_hover(False))
root.bind("<Escape>", quit_bitzi)
for i, n in enumerate(MANUAL, start=1):
    root.bind(str(i), lambda event, n=n: set_state(n))


# ================================================================ Strg+C
def stop(signum, frame_):
    print("Bitzi schläft jetzt ein ...")
    root.after(0, quit_bitzi)                    # in der Tk-Schleife ausführen, nicht mitten im Takt


signal.signal(signal.SIGINT, stop)


def keepalive():
    root.after(100, keepalive)


# ================================================================ Begrüßung & Start
def greet():
    gap = None if last_seen is None else time.time() - last_seen
    if gap is None:
        say("Hallo, ich bin Bitzi!", 3000)
    elif gap > 86400:                            # lange nicht gesehen
        if level() >= 1:
            set_state("love")
            for _ in range(5):
                spawn_heart()
            back_to_idle_later(4000)
        say("Ich hab dich vermisst!", 4000)
    elif is_late():
        say("So spät noch hier? Ich bleib bei dir.", 4000)
    elif gap > 1800:
        say("Schön, dass du wieder da bist!", 3000)
    else:
        say("Da bist du ja wieder!", 2500)


keepalive()
listeners = start_listeners()
set_state("idle")
greet()
tick()
autosave()
root.after(3000, blink)
root.mainloop()
save()
for lst in listeners:
    lst.stop()
root.destroy()
