import numpy as np
import pandas as pd
import sounddevice as sd
from scipy.io import wavfile
from scipy.signal import fftconvolve

from src.data import diary_data_mean
# alternativa: diary_data_mean = pd.read_csv("dados/diario_mean.csv", index_col=0, parse_dates=True)

df = diary_data_mean

# ================= parâmetros =================
SR = 44100
DIA = 0.5                       # segundos por dia
COL_SECA = "DiaSemChuva"
COL_MEL = "focos" if "focos" in df.columns else "DiaSemChuva"
DIAS_POR_ACORDE = 8

# (nota grave, notas do acorde) em MIDI — Lá menor, Fá, Ré menor, Mi maior
ACORDES = [
    (33, [57, 60, 64]),   # Am
    (29, [57, 60, 65]),   # F
    (38, [57, 62, 65]),   # Dm
    (28, [56, 59, 64]),   # E (tensão)
]

rng = np.random.default_rng(0)

# ================= funções =================
def normalizar(s, log=False):
    x = s.astype(float).interpolate().fillna(0).to_numpy()
    if log:
        x = np.log1p(np.clip(x, 0, None))
    lo, hi = x.min(), x.max()
    return (x - lo) / (hi - lo) if hi > lo else np.zeros_like(x)

def norm(x):
    m = np.max(np.abs(x))
    return x / m if m > 0 else x

def midi_hz(n):
    return 440 * 2 ** ((n - 69) / 12)

def envelope(n, ataque, soltura):
    env = np.ones(n)
    a, r = min(int(ataque * SR), n // 2), min(int(soltura * SR), n // 2)
    if a: env[:a] = np.linspace(0, 1, a)
    if r: env[n - r:] = np.linspace(1, 0, r)
    return env

def cordas(freq, dur, harmonicos=6):
    """Timbre de cordas: harmônicos + 3 vozes levemente desafinadas."""
    t = np.arange(int(SR * dur)) / SR
    y = np.zeros_like(t)
    for d in (-0.004, 0.0, 0.004):
        f = freq * (1 + d)
        for k in range(1, harmonicos + 1):
            y += np.sin(2 * np.pi * f * k * t) / k ** 1.5
    return y * envelope(len(t), 0.8, 0.8)

def dedilhado(freq, dur):
    """Nota de melodia: harmônicos agudos somem mais rápido (tipo piano/harpa)."""
    t = np.arange(int(SR * dur)) / SR
    y = sum(np.sin(2 * np.pi * freq * k * t) * np.exp(-t * k * 1.5) / k for k in range(1, 6))
    env = np.exp(-t * 2.5)
    a = min(int(0.005 * SR), len(t))
    env[:a] *= np.linspace(0, 1, a)
    return y * env

def tambor(dur=1.4):
    """Tímpano grave: frequência caindo + estalo de ataque."""
    t = np.arange(int(SR * dur)) / SR
    f = 45 + 70 * np.exp(-t * 12)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3)
    y += 0.3 * rng.standard_normal(len(t)) * np.exp(-t * 60)
    return y

def somar(buf, inicio, som):
    fim = min(len(buf), inicio + len(som))
    if fim > inicio:
        buf[inicio:fim] += som[:fim - inicio]

def reverb(x, dur=3.0, seed=1):
    t = np.arange(int(SR * dur)) / SR
    ir = np.random.default_rng(seed).standard_normal(len(t)) * np.exp(-6.9 * t / dur)
    return norm(fftconvolve(x, ir)[:len(x)])

# ================= dados =================
seca = normalizar(df[COL_SECA])
mel = normalizar(df[COL_MEL], log=(COL_MEL == "focos"))
n_dias = len(df)
total = int(n_dias * DIA * SR) + 4 * SR          # folga para o reverb
t_dias = np.arange(n_dias) * DIA + DIA / 2
t_amostras = np.arange(total) / SR

print("Gerando fundo...")
fundo = np.zeros(total)
for i, d0 in enumerate(range(0, n_dias, DIAS_POR_ACORDE)):
    grave, acorde = ACORDES[i % len(ACORDES)]
    dur = min(DIAS_POR_ACORDE, n_dias - d0) * DIA + 0.8
    som = 1.0 * cordas(midi_hz(grave), dur) + 0.7 * cordas(midi_hz(grave + 12), dur)
    for m in acorde:
        som += 0.45 * cordas(midi_hz(m), dur)
    somar(fundo, int(d0 * DIA * SR), som)
fundo *= np.interp(t_amostras, t_dias, 0.05 + 0.95 * seca ** 1.5)   # contraste maior

print("Gerando melodia e percussão...")
melodia = np.zeros(total)
percussao = np.zeros(total)
q15, q50, q80, q90, q95 = np.quantile(mel, [0.15, 0.5, 0.8, 0.9, 0.95])
um_tambor = tambor()

for d, v in enumerate(mel):
    _, acorde = ACORDES[(d // DIAS_POR_ACORDE) % len(ACORDES)]
    notas = sorted(m + 12 * o for m in acorde for o in (1, 2))   # notas do acorde, 2 oitavas
    k = 0 if v < q15 else 1 if v < q50 else 2 if v < q80 else 4 if v < q95 else 8
    alvo = int(round(v * (len(notas) - 1)))
    for j in range(k):
        idx = int(np.clip(alvo + rng.integers(-1, 2), 0, len(notas) - 1))
        inicio = int((d * DIA + j * DIA / k) * SR)
        amp = 0.25 + 0.75 * v ** 1.5
        somar(melodia, inicio, amp * dedilhado(midi_hz(notas[idx]), max(2 * DIA / k, 0.6)))

    # tambores: no início de cada compasso se intenso; em todo dia se muito intenso
    if d % 4 == 0 and v > q50:
        somar(percussao, int(d * DIA * SR), v ** 2 * um_tambor)
    elif v > q90:
        somar(percussao, int(d * DIA * SR), 0.5 * v ** 2 * um_tambor)

print("Gerando fogo...")
taxa = 1 + 80 * mel ** 2                                   # estalos por segundo
p = np.interp(t_amostras, t_dias, taxa) / SR
impulsos = (rng.random(total) < p) * rng.random(total) ** 2
kt = np.arange(int(0.01 * SR)) / SR
estalo = rng.standard_normal(len(kt)) * np.exp(-kt / 0.0015)
fogo = fftconvolve(impulsos, estalo)[:total]

print("Mixando e aplicando reverb...")
seco = norm(0.50 * norm(fundo) + 0.35 * norm(melodia) + 0.35 * norm(percussao) + 0.15 * norm(fogo))
L = 0.75 * seco + 0.40 * reverb(seco, seed=1)
R = 0.75 * seco + 0.40 * reverb(seco, seed=2)
saida = np.stack([L, R], axis=1)
saida *= envelope(len(saida), 1.0, 4.0)[:, None]
saida = 0.9 * saida / np.max(np.abs(saida))

wavfile.write("queimadas_dramatico.wav", SR, (saida * 32767).astype(np.int16))
print(f"Melodia guiada por: {COL_MEL} | duração: {len(saida)/SR:.0f} s")
sd.play(saida, SR)
sd.wait()