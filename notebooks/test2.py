import numpy as np
import sounddevice as sd
from scipy.io import wavfile

# >>> ajuste para o nome do seu arquivo/módulo
from src.data import diary_data_mean

df = diary_data_mean

# ---------------- parâmetros ----------------
SR = 44100          # amostras por segundo
DIA = 0.5           # segundos por dia (0.25 = teste mais rápido)
COL_SECA = "DiaSemChuva"
COL_MEL = "focos" if "focos" in df.columns else "DiaSemChuva"

# acordes: (nota grave, notas do acorde) em números MIDI
ACORDES = [
    (45, [57, 60, 64]),  # Lá menor
    (41, [53, 57, 60]),  # Fá
    (48, [55, 60, 64]),  # Dó
    (43, [55, 59, 62]),  # Sol
]
DIAS_POR_ACORDE = 8
PENTATONICA = [69, 72, 74, 76, 79, 81, 84, 86, 88]  # Lá menor pentatônica, oitavas 4–5

# ---------------- funções ----------------
def normalizar(s, log=False):
    x = s.astype(float).interpolate().fillna(0).to_numpy()
    if log:
        x = np.log1p(np.clip(x, 0, None))
    lo, hi = x.min(), x.max()
    return (x - lo) / (hi - lo) if hi > lo else np.zeros_like(x)

def midi_hz(n):
    return 440 * 2 ** ((n - 69) / 12)

def nota_longa(freq, dur, fade=0.3):
    """Nota sustentada (fundo) com entrada e saída suaves."""
    t = np.arange(int(SR * dur)) / SR
    y = np.sin(2*np.pi*freq*t) + 0.3*np.sin(2*np.pi*2*freq*t) + 0.1*np.sin(2*np.pi*3*freq*t)
    n, f = len(t), min(int(fade * SR), len(t) // 2)
    env = np.ones(n)
    env[:f] = np.linspace(0, 1, f)
    env[n-f:] = np.linspace(1, 0, f)
    return y * env

def nota_curta(freq, dur):
    """Nota dedilhada (melodia): ataque rápido e decaimento."""
    t = np.arange(int(SR * dur)) / SR
    y = np.sin(2*np.pi*freq*t) + 0.4*np.sin(2*np.pi*2*freq*t) + 0.2*np.sin(2*np.pi*3*freq*t)
    env = np.exp(-4 * t / dur)
    a = min(int(0.005 * SR), len(t))
    env[:a] *= np.linspace(0, 1, a)
    return y * env

def somar(buf, inicio, som):
    fim = min(len(buf), inicio + len(som))
    buf[inicio:fim] += som[:fim - inicio]

# ---------------- dados ----------------
seca = normalizar(df[COL_SECA])
mel = normalizar(df[COL_MEL], log=(COL_MEL == "focos"))
n_dias = len(df)
total = int(n_dias * DIA * SR) + SR          # + 1 s de folga no final

# ---------------- fundo ----------------
fundo = np.zeros(total)
for i, d0 in enumerate(range(0, n_dias, DIAS_POR_ACORDE)):
    grave, acorde = ACORDES[i % len(ACORDES)]
    dur = min(DIAS_POR_ACORDE, n_dias - d0) * DIA + 0.3   # leve sobreposição
    som = 1.2 * nota_longa(midi_hz(grave), dur)
    for m in acorde:
        som += 0.5 * nota_longa(midi_hz(m), dur)
    somar(fundo, int(d0 * DIA * SR), som)

# volume do fundo segue a seca (com volume mínimo de 0.2)
t_dias = np.arange(n_dias) * DIA + DIA / 2
t_amostras = np.arange(total) / SR
fundo *= np.interp(t_amostras, t_dias, 0.2 + 0.8 * seca)

# ---------------- melodia ----------------
melodia = np.zeros(total)
rng = np.random.default_rng(0)
q50, q75 = np.quantile(mel, [0.5, 0.75])

for d, v in enumerate(mel):
    k = 4 if v > q75 else (2 if v > q50 else 1)          # notas neste dia
    alvo = int(round(v * (len(PENTATONICA) - 1)))         # região da altura
    for j in range(k):
        idx = int(np.clip(alvo + rng.integers(-1, 2), 0, len(PENTATONICA) - 1))
        inicio = int((d * DIA + j * DIA / k) * SR)
        som = (0.5 + 0.5 * v) * nota_curta(midi_hz(PENTATONICA[idx]), max(DIA / k, 0.25))
        somar(melodia, inicio, som)

# ---------------- mixagem e saída ----------------
mix = 0.6 * fundo / np.max(np.abs(fundo)) + 0.4 * melodia / np.max(np.abs(melodia))
mix = 0.9 * mix / np.max(np.abs(mix))

wavfile.write("teste_queimadas.wav", SR, (mix * 32767).astype(np.int16))
print(f"Melodia guiada por: {COL_MEL} | duração: {len(mix)/SR:.0f} s")
sd.play(mix, SR)
sd.wait()