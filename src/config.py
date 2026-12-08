from pathlib import Path

DATA_PATH = Path("assets/data_incendio.csv")

SR = 44100 # sample rate
DAY = 0.5 # day = 0.5s
MIN_VOL = 0.05
DAYS_PER_CHORD = 8

BACKGROUND_CHORDS = [
    [57, 60, 64],   # Lá menor (Lá 3, Dó 4, Mi 4)
    [53, 57, 60],   # Fá       (Fá 3, Lá 3, Dó 4)
    [55, 60, 64],   # Dó       (Sol 3, Dó 4, Mi 4)
    [55, 59, 62],   # Sol      (Sol 3, Si 3, Ré 4)
]