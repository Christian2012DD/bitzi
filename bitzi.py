import tkinter as tk
import signal  # damit können wir auf Strg+C reagieren
import random  # für zufällige Wartezeiten

CELL = 14
OFF = 5  # Bitzi beginnt 5 Zeilen von oben (oben ist Platz für Funken und Springen)

# Jeder Buchstabe in der Karte steht für eine Farbe
# O = Umriss, B = Körper, L = Glanzlicht, C = Wangen
COLORS = {"O": "#4A2A1B", "B": "#F8825A", "L": "#F6B08F", "C": "#F29AA5"}

# Die Karte: eine Zeile pro Pixelreihe, 16 Zeichen breit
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

root = tk.Tk()
root.title("Bitzi")

canvas = tk.Canvas(root, width=16 * CELL, height=20 * CELL,
                   bg="white", highlightthickness=0)
canvas.pack()
# Schatten: liegt in Zeile 19, also unter Bitzis Füßen
canvas.create_rectangle(4 * CELL, 19 * CELL, 12 * CELL, 20 * CELL,
                        fill="#E6E6E6", outline="")

def pixel(col, row, color, tag=""):
    x = col * CELL
    y = (row + OFF) * CELL
    # Ein Tuple (feste Liste) mit zwei Tags: "pet" für ALLE Pixel, dazu der Einzel-Tag
    tags = ("pet", tag) if tag else ("pet",)
    canvas.create_rectangle(x, y, x + CELL, y + CELL,
                            fill=color, outline="", tags=tags)
# enumerate() gibt uns bei jeder Zeile die Nummer (row) UND den Text (line)
for row, line in enumerate(BODY):
    for col, ch in enumerate(line):
        if ch != ".":                      # nur zeichnen, wenn da etwas ist
            pixel(col, row, COLORS[ch])    # unsere neue Funktion


DARK = "#2A1A12"   # Augenfarbe
WHITE = "#FFFFFF"  # kleiner Lichtpunkt im Auge

# Jedes Auge besteht aus 3 dunklen Pixeln und 1 weißen
# Ein Eintrag ist (Spalte, Zeile) -- gleiche Zählung wie in der Karte BODY
left_eye = [(6, 7), (5, 8), (6, 8)]
right_eye = [(10, 7), (9, 8), (10, 8)]

for col, row in left_eye + right_eye:   # + hängt zwei Listen aneinander
    pixel(col, row, DARK, "eyes")       # Tag "eyes" für später

pixel(5, 7, WHITE, "eyes")  # Lichtpunkt links
pixel(9, 7, WHITE, "eyes")  # Lichtpunkt rechts

YELLOW = "#F5C542"
PALE = "#FAE3A0"  # blasses Gelb, für den "Aus"-Moment beim Blinken

# Der Funke ist ein kleines Plus: Mitte, oben, links, rechts
# Die Zeilen sind negativ/null, weil er über der Antenne sitzt (Zeile 0 = OFF)
spark = [(7, -1), (8, -1), (7, 0), (8, 0),   # die 2x2-Mitte
         (7, -2), (8, -2),                   # Spitze oben
         (6, -1), (6, 0),                    # Arm links
         (9, -1), (9, 0)]                    # Arm rechts

for col, row in spark:
    pixel(col, row, YELLOW, "spark")  # Tag "spark" für das Blinken

bright = True  # merkt sich, ob der Funke gerade hell ist

def pulse():
    global bright                # global = wir ändern die Variable von draußen
    bright = not bright          # True wird False und umgekehrt
    color = YELLOW if bright else PALE
    # itemconfigure ändert ALLE Rechtecke mit dem Tag "spark" auf einmal
    canvas.itemconfigure("spark", fill=color)
    root.after(500, pulse)       # in 500 ms ruft sich pulse() selbst nochmal auf

pulse()  # einmal anstoßen, danach läuft es von allein
def stop(signum, frame):
    # Wird aufgerufen, sobald du im Terminal Strg+C drückst
    # (signum und frame bekommt Python automatisch mitgeliefert, wir brauchen sie nicht)
    print("Bitzi schläft jetzt ein ...")
    root.quit()  # beendet mainloop() sauber


def blink():
    # state="hidden" macht alle Rechtecke mit dem Tag "eyes" unsichtbar
    canvas.itemconfigure("eyes", state="hidden")
    root.after(150, open_eyes)  # nach 150 ms (kurzer Lidschlag) wieder aufmachen

def open_eyes():
    canvas.itemconfigure("eyes", state="normal")  # wieder sichtbar
    # Zufällige Pause bis zum nächsten Blinzeln, 2 bis 5 Sekunden
    # Bitzi blinzelt dadurch nicht wie ein Roboter im Takt
    root.after(random.randint(2000, 5000), blink)

root.after(3000, blink)  # das erste Blinzeln nach 3 Sekunden
up = False  # steht Bitzi gerade oben?

def bob():
    global up
    up = not up
    # move(tag, dx, dy): verschiebt ALLE Rechtecke mit dem Tag
    # y wird nach oben kleiner, deshalb -CELL = eine Zeile hoch
    canvas.move("pet", 0, -CELL if up else CELL)
    root.after(800, bob)  # alle 800 ms zwischen oben und unten wechseln

bob()

signal.signal(signal.SIGINT, stop)  # "Wenn Strg+C kommt, ruf stop() auf"

def keepalive():
    # Ein Trick: Python prüft Signale nur, wenn gerade Python-Code läuft.
    # Dieser leere Aufruf alle 100 ms gibt Python die Chance dazu.
    root.after(150, keepalive)

keepalive()
root.mainloop()
root.destroy()  # schließt das Fenster, nachdem die Schleife beendet wurde