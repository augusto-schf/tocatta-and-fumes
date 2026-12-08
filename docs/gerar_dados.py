"""
Gera website/data/focos.json a partir de assets/data_incendio.csv.

Rode da raiz do projeto:
    python3 website/gerar_dados.py

O arquivo tem, para cada dia: o número real de focos e uma amostra de até
MAX_PONTOS focos (latitude, longitude, FRP), ordenados de oeste para leste.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
CSV = RAIZ / "assets" / "data_incendio.csv"
SAIDA = Path(__file__).resolve().parent / "data" / "focos.json"

# usa o mesmo DAY da música, para o site ficar sincronizado
sys.path.insert(0, str(RAIZ))
try:
    from src.config import DAY
except Exception:
    DAY = 0.5

MAX_PONTOS = 80        # focos desenhados por dia (os mais intensos + uma amostra)
MAIS_INTENSOS = 35     # quantos dos MAX_PONTOS são os de maior FRP


def main():
    df = pd.read_csv(CSV)
    df = df.replace(-999.0, np.nan)
    df["DataHora"] = pd.to_datetime(df["DataHora"])
    df = df.dropna(subset=["Latitude", "Longitude"])
    df["FRP"] = df["FRP"].fillna(0)
    df["Dia"] = df["DataHora"].dt.normalize()

    rng = np.random.default_rng(0)
    dias = pd.date_range(df["Dia"].min(), df["Dia"].max(), freq="D")
    grupos = dict(tuple(df.groupby("Dia")))

    saida_dias = []
    for dia in dias:
        g = grupos.get(dia)
        if g is None or len(g) == 0:
            saida_dias.append({"n": 0, "p": []})
            continue

        g = g.sort_values("FRP", ascending=False)
        topo = g.iloc[:MAIS_INTENSOS]
        resto = g.iloc[MAIS_INTENSOS:]
        k = min(len(resto), MAX_PONTOS - len(topo))
        if k > 0:
            resto = resto.iloc[rng.choice(len(resto), size=k, replace=False)]
            escolhidos = pd.concat([topo, resto])
        else:
            escolhidos = topo

        escolhidos = escolhidos.sort_values("Longitude")      # varre de oeste para leste
        pontos = []
        for lat, lon, frp in escolhidos[["Latitude", "Longitude", "FRP"]].itertuples(index=False):
            pontos += [round(float(lat), 2), round(float(lon), 2), int(round(float(frp)))]

        saida_dias.append({"n": int(len(g)), "p": pontos})

    dados = {
        "day": DAY,
        "start": dias[0].strftime("%Y-%m-%d"),
        "maxCount": max(d["n"] for d in saida_dias),
        "maxFrp": float(df["FRP"].quantile(0.995)),   # ignora outliers extremos na escala
        "days": saida_dias,
    }

    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    with open(SAIDA, "w") as f:
        json.dump(dados, f, separators=(",", ":"))

    total = sum(d["n"] for d in saida_dias)
    print(f"{len(saida_dias)} dias, {total} focos -> {SAIDA} ({SAIDA.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
