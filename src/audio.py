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