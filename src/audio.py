import numpy as np
from src.config import SR, DAY

def midi_hz(n : int) -> float:
    return 440 * 2 ** ((n - 69) / 12)

def envelope(n, a, s):
    env = np.ones(n)
    a, r = min(int(a * SR), n // 2), min(int(s * SR), n // 2)
    if a: env[:a] = np.linspace(0, 1, a)
    if r: env[n - r:] = np.linspace(1, 0, r)
    return env

def freq2note(f : float, time : np.ndarray) -> np.ndarray:
    return np.sin(2 * np.pi * f * time)

def notes2chord(notes : list[int], dur : float) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    return sum(piano(midi_hz(n), dur) for n in notes)

def piano(freq, dur, harmonicos=12, tau=1.2, B=0.0004):
    t = np.arange(int(dur * SR)) / SR
    y = np.zeros_like(t)
    for desafino in (-0.0008, 0.0, 0.0008):           # 3 cordas por tecla
        f0 = freq * (1 + desafino)
        for k in range(1, harmonicos + 1):
            fk = k * f0 * np.sqrt(1 + B * k**2)       # inarmonicidade
            if fk > SR / 2:                           # limite de Nyquist
                break
            amp = 1 / k**1.5                          # harmônicos mais fracos
            y += amp * np.exp(-t * k / tau) * np.sin(2 * np.pi * fk * t)

    # ataque de 2 ms (evita clique) e corte suave no final
    y *= envelope(len(t), 0.002, 0.05)
    return y

def resposta_sala(rt60=2.0, seed=0):
    rng = np.random.default_rng(seed)
    n = int(rt60 * SR)
    t = np.arange(n) / SR

    cauda = rng.standard_normal(n) * np.exp(-6.9 * t / rt60)   # cauda que decai

    ecos = np.zeros(n)
    for _ in range(10):                                         # ecos iniciais
        pos = int(rng.uniform(0.01, 0.08) * SR)
        ecos[pos] += rng.uniform(0.3, 0.7)

    pre = np.zeros(int(0.02 * SR))                              # 20 ms de pré-atraso
    return np.concatenate([pre, ecos + 0.1 * cauda])

def convolver(x, h):
    n = len(x) + len(h) - 1
    nfft = 1 << (n - 1).bit_length()          # próxima potência de 2 (FFT mais rápida)
    X = np.fft.rfft(x, nfft)
    H = np.fft.rfft(h, nfft)
    return np.fft.irfft(X * H, nfft)[:n]

def reverb(x, rt60=2.0, mistura=0.3, seed=0):
    if x.ndim == 2:                                   # estéreo: um reverb por canal
        return np.stack([reverb(x[:, c], rt60, mistura, seed + c + 1)
                         for c in range(x.shape[1])], axis=1)
    h = resposta_sala(rt60)
    x = np.concatenate([x, np.zeros(len(h))])   # espaço para a cauda soar
    molhado = convolver(x, h)[:len(x)]
    molhado /= np.max(np.abs(molhado))
    seco = x / np.max(np.abs(x))
    return (1 - mistura) * seco + mistura * molhado
















def crepitar(taxa, seed=0, corte=500, decaimento=0.008):
    """
    Som de brasa: estalos graves e abafados em instantes aleatórios (processo de Poisson).
    taxa:       array com um valor por amostra = estalos por segundo naquele instante
    corte:      frequência (Hz) acima da qual o estalo é abafado (menor = mais grave)
    decaimento: quanto tempo (s) cada estalo leva para sumir (maior = mais encorpado)
    """
    rng = np.random.default_rng(seed)
    n = len(taxa)

    # 1) quando: em cada amostra, a chance de um estalo é taxa / SR
    acontece = rng.random(n) < taxa / SR

    # 2) quanto: muitos estalos fracos e poucos fortes
    forca = rng.random(n) ** 3
    impulsos = acontece * forca * rng.choice([-1, 1], n)

    # 3) como: 3 variações de estalo, todas graves (ruído filtrado + um "tum" grave)
    k = np.arange(int(0.06 * SR)) / SR
    f = np.fft.rfftfreq(len(k), 1 / SR)
    som = np.zeros(n)
    grupo = rng.integers(0, 3, n)                         # cada estalo usa uma das 3 variações
    for v, fator in enumerate((0.6, 1.0, 1.5)):
        ruido = rng.standard_normal(len(k))
        ruido = np.fft.irfft(np.fft.rfft(ruido) / (1 + (f / (corte * fator)) ** 4), len(k))  # tira os agudos
        tum = np.sin(2 * np.pi * rng.uniform(70, 140) * k) * np.exp(-k / 0.02)                # corpo grave
        estalo = (ruido / np.max(np.abs(ruido)) + 0.6 * tum) * np.exp(-k / (decaimento * fator))
        som += convolver(impulsos * (grupo == v), estalo)[:n]
    return som

def fogo(intensidade, seed=0, corte=180):
    """
    Ronco grave e contínuo de fogo: ruído filtrado que "respira" (oscila devagar).
    intensidade: array com um valor por amostra, de 0 a 1 (quanto fogo naquele instante)
    corte:       frequência (Hz) acima da qual o som é abafado (menor = mais grave)
    """
    rng = np.random.default_rng(seed)
    n = len(intensidade)

    # ruído com só os graves: corta acima de `corte` e abaixo de 35 Hz (inaudível)
    f = np.fft.rfftfreq(n, 1 / SR)
    filtro = 1 / (1 + (f / corte) ** 4) / (1 + (35 / np.maximum(f, 1)) ** 4)
    ronco = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * filtro, n)
    ronco /= np.max(np.abs(ronco))

    # "respiração" das chamas: o volume oscila devagar e de forma irregular (~2 vezes por segundo)
    pontos = int(n / SR * 2) + 2
    respiro = np.interp(np.arange(n), np.linspace(0, n, pontos), rng.uniform(0.6, 1.0, pontos))

    return ronco * respiro * intensidade

import subprocess
import wave
from pathlib import Path

def salvar_mp3(sound, caminho="saida/musica.mp3", bitrate="192k", manter_wav=True):
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)    # cria a pasta se não existir
    wav = caminho.with_suffix(".wav")

    # 1) salva o .wav em 16 bits (formato universal)
    pcm = (np.clip(sound, -1, 1) * 32767).astype(np.int16)
    canais = 1 if pcm.ndim == 1 else pcm.shape[1]         # mono ou estéreo
    with wave.open(str(wav), "wb") as f:
        f.setnchannels(canais)
        f.setsampwidth(2)                                 # 2 bytes = 16 bits
        f.setframerate(SR)
        f.writeframes(pcm.tobytes())

    # 2) converte para .mp3 com o ffmpeg
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-b:a", bitrate, str(caminho)],
        check=True,
    )
import matplotlib.pyplot as plt
def plotar_onda(sound, inicio=0.0, dur=None, zoom=0.02):
    """
    sound:  array mono (n,) ou estéreo (n, 2)
    inicio: segundo onde começa a análise
    dur:    duração do trecho em segundos (None = até o fim)
    zoom:   duração da janela de zoom em segundos (0.02 = 20 ms)
    """
    if sound.ndim == 2:                       # estéreo → usa a média dos canais
        sound = sound.mean(axis=1)

    a = int(inicio * SR)
    b = len(sound) if dur is None else min(len(sound), a + int(dur * SR))
    trecho = sound[a:b]
    t = inicio + np.arange(len(trecho)) / SR

    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(14, 10))

    # 1) visão geral (pula amostras para não travar com milhões de pontos)
    passo = max(1, len(trecho) // 200_000)
    ax1.plot(t[::passo], trecho[::passo], linewidth=0.5)
    ax1.set_title("Visão geral")
    ax1.set_xlabel("Tempo (s)")
    ax1.set_ylabel("Amplitude")
    ax1.grid(alpha=0.3)

    # 2) zoom no início do trecho
    nz = min(len(trecho), int(zoom * SR))
    ax2.plot(t[:nz] * 1000, trecho[:nz], linewidth=1)
    ax2.set_title(f"Zoom: {zoom * 1000:.0f} ms a partir de {inicio:.2f} s")
    ax2.set_xlabel("Tempo (ms)")
    ax2.set_ylabel("Amplitude")
    ax2.grid(alpha=0.3)

    # 3) espectro (FFT) do trecho
    n_fft = min(len(trecho), SR)              # até 1 s de som
    janela = np.hanning(n_fft)                # suaviza as bordas para a FFT
    espectro = np.abs(np.fft.rfft(trecho[:n_fft] * janela))
    freqs = np.fft.rfftfreq(n_fft, 1 / SR)
    db = 20 * np.log10(espectro / np.max(espectro) + 1e-10)
    ax3.plot(freqs[1:], db[1:], linewidth=0.8)
    ax3.set_xscale("log")
    ax3.set_xlim(20, SR / 2)
    ax3.set_ylim(-80, 5)
    ax3.set_title("Espectro (frequências presentes)")
    ax3.set_xlabel("Frequência (Hz)")
    ax3.set_ylabel("Intensidade (dB)")
    ax3.grid(alpha=0.3, which="both")

    plt.tight_layout()
    plt.show()