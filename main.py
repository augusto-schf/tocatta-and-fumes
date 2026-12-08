from src.data import diary_data_mean, qtd_days, p
from src.config import *
from src.audio import *
import numpy as np

TEST_START = 40          # a partir de qual segundo da música
TEST_DURATION = 40      # quantos segundos gerar (None = música inteira)

if TEST_DURATION is not None:
    d0 = int(TEST_START / DAY)                   # segundo → dia
    d1 = d0 + int(TEST_DURATION / DAY)
    diary_data_mean = diary_data_mean.iloc[d0:d1]
    qtd_days = len(diary_data_mean)

# phase 1, setting duration and time
duration = qtd_days * DAY
time_audio = np.arange(int(duration * SR)) / SR
time_days = np.arange(qtd_days) * DAY

# phase 2, setting the volume by days without rain
volume = np.interp(time_audio, time_days, diary_data_mean["DiaSemChuva"])
volume = MIN_VOL + (1 - MIN_VOL) * volume
volume = volume ** 2

# phase 3 background sound (harmony)
dur_bloco = DAYS_PER_CHORD * DAY                    # 8 × 0,5 = 4 s
n_blocos = int(np.ceil(qtd_days / DAYS_PER_CHORD))

blocos = []
for i in range(n_blocos):
    notes = BACKGROUND_CHORDS[i % len(BACKGROUND_CHORDS)]
    bloco = notes2chord(notes, dur_bloco)
    bloco = bloco * envelope(len(bloco), 0.001, 0.9)
    blocos.append(bloco)

background_sound = np.concatenate(blocos)

# phase 4 melody
focos = diary_data_mean["Volume"].to_numpy()
frp = diary_data_mean["FRP"].to_numpy()

q25, q50, q80, q95 = np.quantile(focos, [0.25, 0.5, 0.8, 0.95])
def notas_no_dia(v):
    if v < q25: return 0
    if v < q50: return 0
    if v < q80: return 1
    if v < q95: return 2
    return 4

def notas_permitidas(dia, intensidade):
    acorde = BACKGROUND_CHORDS[(dia // DAYS_PER_CHORD) % len(BACKGROUND_CHORDS)]
    escada = sorted(n + 12 * o for n in acorde for o in (1, 2, 3))   # 9 notas
    inicio = int(round(intensidade * 3))                             # 0, 1, 2 ou 3
    return escada[inicio:inicio + 6]

rng = np.random.default_rng(0)
partitura = []

for dia in range(qtd_days):
    k = notas_no_dia(focos[dia])
    opcoes = notas_permitidas(dia, focos[dia])
    alvo = int(round(frp[dia] * (len(opcoes) - 1)))

    for j in range(k):
        idx = np.clip(alvo + rng.integers(-1, 2), 0, len(opcoes) - 1)
        instante = dia * DAY + j * DAY / k
        forca = 0.4 + 0.6 * frp[dia]
        partitura.append((opcoes[idx], instante, forca))

SOAR = 0.8                                    # cada nota ressoa por 0,8 s
melodia = np.zeros(len(time_audio) + int(SOAR * SR))

for nota, instante, forca in partitura:
    som = forca * piano(midi_hz(nota), SOAR)
    inicio = int(instante * SR)
    melodia[inicio:inicio + len(som)] += som

# phase 5 the pan
if TEST_DURATION is not None:
    p = p[d0:d1]

pan = np.interp(time_audio, time_days, p)        # uma posição por amostra
theta = (pan + 1) * np.pi / 4
mel = melodia[:len(time_audio)]

mel_L = mel * np.cos(theta)
mel_R = mel * np.sin(theta)

fundo = background_sound[:len(time_audio)] * 0.707

L = fundo + mel_L
R = fundo + mel_R

# playing the sound
sound = np.stack([L, R], axis=1)
sound = sound * volume[:, None]       # volume da seca nos dois canais
sound = reverb(sound)
sound = 0.9 * sound / np.max(np.abs(sound)) # normalize
import time
import sounddevice as sd
sd.play(sound, SR)

# ---------- mostra no console os focos de cada dia, junto com a música ----------
from src.data import data as dados_brutos
focos_dia = (dados_brutos.set_index("DataHora").resample("D").size()   # nº real de focos por dia
             .reindex(diary_data_mean.index, fill_value=0))           # só os dias que estão tocando
escala = max(focos_dia.max(), 1) / 50                                 # maior barra = 50 caracteres

t0 = time.perf_counter()                                              # momento em que a música começou
for dia, (data_dia, qtd) in enumerate(focos_dia.items()):
    espera = t0 + dia * DAY - time.perf_counter()
    if espera > 0:
        time.sleep(espera)
    barra = "█" * int(qtd / escala)
    print(f"{data_dia:%d/%m/%Y}  {qtd:5d} focos  {barra}")
sd.wait()