import numpy as np
import sounddevice as sd

sr = 44100          # amostras por segundo
dur = 2.0           # duração em segundos
f = 110             # frequência (Lá 440 Hz)

t = np.linspace(0, dur, int(sr * dur), endpoint=False)
onda = 0.5 * np.sin(2 * np.pi * f * t)

print(f"Tocando {f} Hz por {dur} s...")
sd.play(onda, sr)
sd.wait()   # espera terminar antes de seguir
print("Fim.")