from pynput import keyboard, mouse
import time

count = 0  # zählt Tastendrücke

def on_press(key):
    global count
    count += 1
    print("Taste erkannt, Nummer", count)  # nur die Zahl, nicht welche Taste

def on_click(x, y, button, pressed):
    if pressed:  # nur beim Runterdrücken, nicht beim Loslassen
        print("Klick bei", x, y)

kl = keyboard.Listener(on_press=on_press)
ml = mouse.Listener(on_click=on_click)
kl.start()  # startet den Hintergrund-Thread, der mithört
ml.start()
print("Hör zu für 5 Sekunden ...")
time.sleep(5)
print("Fertig. Tasten:", count)