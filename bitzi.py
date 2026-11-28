import tkinter as tk  # tkinter ist in Python schon eingebaut, du musst nichts installieren

CELL = 25  # so groß ist ein "Bitzi-Pixel" auf deinem Bildschirm (in echten Pixeln)

root = tk.Tk()  # das Hauptfenster
root.title("Bitzi")

# Canvas = eine Zeichenfläche. Bitzi hat 16 x 20 Felder, also rechnen wir mal CELL
canvas = tk.Canvas(root, width=16 * CELL, height=20 * CELL,
                   bg="white", highlightthickness=0)
canvas.pack()  # pack() setzt die Zeichenfläche ins Fenster

# Ein Rechteck von (x1, y1) oben links bis (x2, y2) unten rechts
canvas.create_rectangle(0, 0, CELL, CELL, fill="#E8825A", outline="")

root.mainloop()  # hält das Fenster offen und wartet auf Klicks, bis du es schließt