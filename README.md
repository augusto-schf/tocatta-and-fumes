# Toccata and Fumes

*A year of wildfires in Brazil, turned into music.*

**Author:** Augusto Schaefer Huff ([@augusto-schf](https://github.com/augusto-schf))

**▶ Live:** [augusto-schf.github.io/tocatta-and-fumes](https://augusto-schf.github.io/tocatta-and-fumes/) (best with headphones)

---

## About

Toccata and Fumes is a data sonification project. Satellite fire detections in Brazil drive a piece of music generated entirely in Python: harmony, melody, piano timbre, room reverb and the sound of burning embers. A web page plays the track alongside an animated map, where each fire lights up in sync with the sound.

## How it works

Each day of the year lasts **0.5 s**, so the whole year plays in about 3 minutes.

| Data | Sound |
|---|---|
| Days without rain | Volume of the background chords (the drought builds tension) |
| Number of fires per day | Melody density (0–4 notes/day), melody register, ember crackles, low fire rumble |
| Fire Radiative Power (FRP) | Melody pitch and loudness |
| Mean longitude of the fires | Stereo position of the melody (west = left, east = right) |

- **Harmony:** a loop of Am – F – C – G, one chord every 8 days. The melody uses only notes from the current chord, so it always fits the harmony.
- **Synthesis:** everything is built from scratch with NumPy:
  - piano (harmonics, string inharmonicity, decay);
  - convolution reverb (FFT);
  - ember crackles (a Poisson process of filtered noise bursts);
  - a low, breathing fire rumble.
- **Data pipeline:** invalid values removed (`-999`), daily resampling, linear interpolation, 7-day rolling mean, log scaling and min-max normalization.
- **Website** (`docs/`): a canvas map driven by the audio's current time, so pausing or seeking never breaks the sync. Fires spread west to east within each day, and the ring size follows FRP. The menu plays an ambient fire generated live with the Web Audio API.

## Data

- **Fire detections:** [INPE, Programa Queimadas (BDQueimadas)](https://queimadas.dgi.inpe.br/queimadas/bdqueimadas). Reference satellite AQUA_M-T, Brazil, Jan 1 – Dec 7, 2026: **140,393 fire detections**.
- **Map:** Brazilian state boundaries from [click_that_hood](https://github.com/codeforgermany/click_that_hood), simplified.

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
sudo apt install libportaudio2 ffmpeg   # audio playback and MP3 export (Linux)

python3 -m main
```

`main.py` renders the full track, saves it to `docs/audio/musica.mp3` and plays it. To render only an excerpt, set `TEST_START` and `TEST_DURATION` at the top of the file. The main parameters (seconds per day, chords, minimum volume) are in `src/config.py`.

To run the website locally:

```bash
python3 docs/gerar_dados.py      # rebuild the map data from the CSV
cd docs && python3 -m http.server
# open http://localhost:8000
```

## Structure

```
├── main.py              builds the music (harmony, melody, pan, fire, reverb)
├── src/
│   ├── config.py        parameters
│   ├── data.py          loading and processing the fire data
│   └── audio.py         synthesis: piano, reverb, crackles, fire, export
├── assets/              raw data (BDQueimadas CSV)
└── docs/                website (GitHub Pages)
```

Code comments are in Portuguese.

## AI disclaimer

AI (Claude, by Anthropic) was used **only as an assistive tool**: explaining concepts (sound synthesis, signal processing, music theory), debugging, and helping write parts of the code, including the website. The project idea and creative direction are the author's.

## License

- **Code:** [MIT License](LICENSE)
- **Music and visuals** (`docs/audio/musica.mp3`, website design): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), free to use and share with credit to the author.
- **Fire data:** INPE, Programa Queimadas (BDQueimadas). Open data, not covered by this project's licenses; please cite the source.
- **State boundaries:** derived from [click_that_hood](https://github.com/codeforgermany/click_that_hood), MIT License.
