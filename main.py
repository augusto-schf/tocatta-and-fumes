from src.data import diary_data_mean, qtd_days
from src.config import *
from src.audio import *

import numpy as np

duration = qtd_days * DAY
time_audio = np.arange(int(duration * SR)) / SR
time_days = np.arange(qtd_days) * DAY
volume = np.interp(time_audio, time_days, diary_data_mean["DiaSemChuva"])
volume = MIN_VOL + (1 - MIN_VOL) * volume

import sounddevice as sd

som = freq2note(midi_hz(48), time_audio)
som = som * volume
INICIO = 1                                             # segundos
trecho = som[int(INICIO * SR):]
trecho = trecho * envelope(len(trecho), 0.2, 0.5)
print(f"Tocando {len(trecho)/SR:.0f} s...")
sd.play(trecho, SR)
sd.wait()
