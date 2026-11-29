# Bitzi

Ein kleines Pixel-Wesen, das auf deinem Desktop lebt. Bitzi schwebt über deinen Fenstern,
reagiert auf dich, wird dein Freund, findet eigene Freunde und kann (auf Wunsch) sogar explodieren.

Geschrieben in Python mit `tkinter`, alles aus Pixeln gezeichnet, keine Bilddateien nötig.

## Starten

1. Python 3.10 oder neuer installieren (tkinter ist dabei).
2. Einmal installieren:

   ```
   python -m pip install -r requirements.txt
   ```

3. Starten:

   ```
   python bitzi.py
   ```

Ohne `pynput` läuft Bitzi auch, reagiert dann aber nur auf Maus und Tasten **in seinem eigenen Fenster**.

## Bedienung

| Aktion | Was passiert |
| --- | --- |
| Anklicken | Bitzi wird verliebt (zählt für die Freundschaft) |
| Mit der Maus darüberfahren | Er kichert |
| Festhalten und ziehen | Du trägst ihn herum |
| Rechtsklick | Menü: Freundschaft, Freunde, Zustände, Aktionen, Einstellungen, Beenden |
| Tasten `1` bis `8` | Zustände wechseln (nach einem Klick auf Bitzi) |
| `Esc` oder Strg+C | Beenden (er zerspringt dabei) |

Wenn du tippst oder klickst (auch in anderen Programmen), tippt und schaut er mit.

## Freundschaft

Je mehr ihr zusammen verbringt, desto näher kommt ihr euch: Fremde, Bekannte, Freunde, beste Freunde.
Mit jeder Stufe findet Bitzi einen neuen Freund (Blubb, Pilzi, Küken), der ihn danach immer wieder besucht.
Er merkt sich alles in einer kleinen Datei, `bitzi_save.json`.

## Datenschutz

- Bitzi zählt nur, **dass** eine Taste gedrückt wurde. **Welche** Taste, schaut er nie an, speichert es nicht und gibt es nicht aus.
- Gespeichert werden nur Freundschaftswert, Zeitpunkt, Freunde und deine Menü-Einstellungen.
- Alles bleibt auf deinem Computer.

## Wo liegt die Speicherdatei?

- Beim Start mit `python bitzi.py`: im selben Ordner wie `bitzi.py`.
- Als `.exe`: in `%APPDATA%\Bitzi\bitzi_save.json`.

Zum Zurücksetzen die Datei löschen.

## Eine .exe bauen (Windows)

```
python -m pip install pyinstaller pynput
python -m PyInstaller --onefile --noconsole --name Bitzi --hidden-import pynput.keyboard._win32 --hidden-import pynput.mouse._win32 bitzi.py
```

Die fertige `Bitzi.exe` liegt danach im Ordner `dist`.

## Größe ändern

Oben in `bitzi.py` steht `CELL = 8`. Das ist die Größe eines Bitzi-Pixels. Mit `14` wird er größer.

## Eigene Aktionen und Freunde

- Neue Aktion: Eintrag in `ACTION_LEN`, Eintrag in `start_action()` und ein `elif`-Block in `run_action()`.
- Neuer Freund: ein Eintrag in `FRIENDS` (Name, 6 Zeilen mit je 7 Zeichen, Farben).
