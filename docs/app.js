/*
  Toccata and Fumes — mapa animado sincronizado com a música.

  Ideia central: tudo o que aparece na tela é calculado a partir do
  TEMPO DA MÚSICA (audio.currentTime). Assim, pausar, pular ou voltar
  mantém o mapa sempre sincronizado com o som.
*/
(() => {
  "use strict";

  // ---------- elementos ----------
  const $ = (id) => document.getElementById(id);
  const cMapa = $("mapa");
  const ctx = cMapa.getContext("2d");
  const cFaixa = $("faixa");
  const fctx = cFaixa.getContext("2d");
  const audio = $("audio");
  const ui = {
    topo: $("topo"), hud: $("hud"), abertura: $("abertura"), final: $("final"),
    data: $("data"), contagem: $("contagem"), estado: $("estado"),
    btnComecar: $("btnComecar"), btnPlay: $("btnPlay"), btnDeNovo: $("btnDeNovo"),
    linha: $("linha"), cabeca: $("cabeca"), ano: $("ano"),
  };

  // ---------- parâmetros visuais ----------
  const COR_FUNDO = "#0b0908";
  const VIDA = 1.8;           // segundos que cada círculo leva para crescer e sumir
  const MEIA_VIDA_BRASA = 6;  // segundos para as brasas (rastros) apagarem
  const LON0 = -74.2, LON1 = -34.6, LAT0 = -33.9, LAT1 = 5.5;   // limites do Brasil
  const K = Math.cos((-14 * Math.PI) / 180);                     // corrige a largura dos graus

  // ---------- estado ----------
  let dados = null, mapa = null;
  let DAY = 0.5, nDias = 0, duracaoDias = 0, inicioAno = null;
  let W = 0, H = 0, DPR = 1, proj = null, escala = 1;
  let pontos = [];            // por dia: Float32Array [x, y, f, x, y, f, ...] já em pixels
  let iniciado = false, tocando = false, semAudio = false;
  let tUlt = 0, ultimoAT = 0, carimbo = 0;
  let relogio = { base: 0, inicio: 0 };
  let contagemExibida = 0, calor = 0, diaFaixa = -1;
  let pedirLimpeza = false;

  // camadas fora da tela
  const camadaMapa = document.createElement("canvas");
  const mctx = camadaMapa.getContext("2d");
  const camadaBrasa = document.createElement("canvas");
  const bctx = camadaBrasa.getContext("2d");
  const sprite = criarSprite();

  const fmtNum = new Intl.NumberFormat("pt-BR");
  const fmtData = new Intl.DateTimeFormat("pt-BR", { day: "numeric", month: "long", timeZone: "UTC" });

  // =====================================================================
  //  carregamento
  // =====================================================================
  // a música é baixada inteira e tocada a partir da memória (blob):
  // assim dá para pular na linha do tempo em qualquer servidor, até no python -m http.server
  const carregarMusica = fetch("audio/musica.mp3")
    .then((r) => { if (!r.ok) throw new Error("sem música"); return r.blob(); })
    .then((blob) => { audio.src = URL.createObjectURL(blob); })
    .catch(() => { semAudio = true; });

  Promise.all([
    fetch("data/focos.json").then((r) => r.json()),
    fetch("data/brasil.json").then((r) => r.json()),
    carregarMusica,
  ])
    .then(([focos, br]) => {
      dados = focos;
      mapa = br;
      DAY = dados.day;
      nDias = dados.days.length;
      duracaoDias = nDias * DAY;
      const [a, m, d] = dados.start.split("-").map(Number);
      inicioAno = Date.UTC(a, m - 1, d);
      ui.ano.textContent = a;
      $("finalAno").textContent = a;

      ajustarTela();
      ui.btnComecar.disabled = false;
      ui.estado.textContent = semAudio ? "sem música · só a animação" : "toque no play para começar";
      if (!iniciado) $("dica").textContent = "🎧 toque em qualquer lugar para ouvir o fogo";
      requestAnimationFrame(quadro);
    })
    .catch((e) => {
      console.error(e);
      ui.estado.textContent = "não consegui carregar os dados";
    });

  audio.addEventListener("error", () => { semAudio = true; });

  // =====================================================================
  //  projeção: latitude/longitude → pixels
  // =====================================================================
  function ajustarTela() {
    DPR = Math.min(window.devicePixelRatio || 1, 2);
    W = window.innerWidth;
    H = window.innerHeight;
    for (const c of [cMapa, camadaMapa, camadaBrasa]) {
      c.width = Math.round(W * DPR);
      c.height = Math.round(H * DPR);
    }

    const celular = W < 640;
    const topo = celular ? 78 : 96;
    const base = celular ? 200 : 190;
    const lado = celular ? 14 : 48;
    const areaW = W - 2 * lado;
    const areaH = Math.max(120, H - topo - base);
    const mw = (LON1 - LON0) * K;
    const mh = LAT1 - LAT0;
    const s = Math.min(areaW / mw, areaH / mh);
    proj = { s, ox: lado + (areaW - mw * s) / 2, oy: topo + (areaH - mh * s) / 2 };
    escala = Math.max(0.55, Math.min(1.3, s / 22));   // tamanho dos efeitos acompanha o mapa

    desenharMapa();
    projetarPontos();
    limparBrasas();
    if (!iniciado) desenharPrevia();
    ajustarFaixa();
  }

  const px = (lon) => (proj.ox + (lon - LON0) * K * proj.s) * DPR;
  const py = (lat) => (proj.oy + (LAT1 - lat) * proj.s) * DPR;

  function projetarPontos() {
    const logMax = Math.log1p(dados.maxFrp);
    pontos = dados.days.map((dia) => {
      const p = dia.p;
      const arr = new Float32Array(p.length);
      for (let i = 0; i < p.length; i += 3) {
        arr[i] = px(p[i + 1]);
        arr[i + 1] = py(p[i]);
        arr[i + 2] = Math.min(1, Math.log1p(p[i + 2]) / logMax);   // intensidade 0–1
      }
      return arr;
    });
  }

  function desenharMapa() {
    mctx.clearRect(0, 0, camadaMapa.width, camadaMapa.height);
    mctx.lineJoin = "round";
    mctx.beginPath();
    for (const estado of mapa.states) {
      for (const anel of estado.rings) {
        mctx.moveTo(px(anel[0]), py(anel[1]));
        for (let i = 2; i < anel.length; i += 2) mctx.lineTo(px(anel[i]), py(anel[i + 1]));
        mctx.closePath();
      }
    }
    mctx.fillStyle = "rgba(243, 233, 220, 0.028)";
    mctx.fill();
    mctx.strokeStyle = "rgba(243, 233, 220, 0.11)";
    mctx.lineWidth = 0.8 * DPR;
    mctx.stroke();
  }

  // prévia: o ano inteiro como uma "constelação" bem fraca
  function desenharPrevia() {
    bctx.globalCompositeOperation = "lighter";
    for (const arr of pontos) {
      for (let i = 0; i < arr.length; i += 3) {
        const r = (1.5 + 2.5 * arr[i + 2]) * escala * DPR;
        bctx.globalAlpha = 0.05 + 0.08 * arr[i + 2];
        bctx.drawImage(sprite, arr[i] - r, arr[i + 1] - r, 2 * r, 2 * r);
      }
    }
    bctx.globalAlpha = 1;
    bctx.globalCompositeOperation = "source-over";
  }

  function limparBrasas() {
    bctx.clearRect(0, 0, camadaBrasa.width, camadaBrasa.height);
  }

  function criarSprite() {
    const c = document.createElement("canvas");
    c.width = c.height = 64;
    const g = c.getContext("2d");
    const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    grad.addColorStop(0, "rgba(255, 246, 230, 1)");
    grad.addColorStop(0.18, "rgba(255, 196, 120, 0.9)");
    grad.addColorStop(0.45, "rgba(255, 104, 40, 0.35)");
    grad.addColorStop(1, "rgba(255, 60, 20, 0)");
    g.fillStyle = grad;
    g.fillRect(0, 0, 64, 64);
    return c;
  }

  // =====================================================================
  //  relógio (sempre o tempo da música)
  // =====================================================================
  function tempoAtual() {
    if (semAudio) {
      return tocando ? relogio.base + (performance.now() - relogio.inicio) / 1000 : relogio.base;
    }
    const at = audio.currentTime;
    if (!tocando) { ultimoAT = at; carimbo = performance.now(); return at; }
    const agora = performance.now();
    if (at !== ultimoAT) { ultimoAT = at; carimbo = agora; }
    // alguns navegadores atualizam currentTime "aos pulos": interpola entre as atualizações
    return ultimoAT + Math.min((agora - carimbo) / 1000, 0.25);
  }

  function irPara(t) {
    t = Math.max(0, Math.min(duracaoDias, t));
    if (semAudio) { relogio.base = t; relogio.inicio = performance.now(); }
    else { audio.currentTime = t; ultimoAT = t; carimbo = performance.now(); }
    pedirLimpeza = true;
    esconderFinal();
  }

  // percorre os focos que "nascem" entre os tempos a e b
  function cadaNascimento(a, b, fn) {
    const d0 = Math.max(0, Math.floor(a / DAY));
    const d1 = Math.min(nDias - 1, Math.floor(b / DAY));
    for (let d = d0; d <= d1; d++) {
      const arr = pontos[d];
      const n = arr.length / 3;
      for (let j = 0; j < n; j++) {
        const ts = d * DAY + (j / n) * DAY;          // espalha os focos ao longo do dia (oeste → leste)
        if (ts > a && ts <= b) fn(arr[3 * j], arr[3 * j + 1], arr[3 * j + 2]);
      }
    }
  }

  // percorre os focos que estão "vivos" (animando) no tempo t
  function cadaVivo(t, fn) {
    const d0 = Math.max(0, Math.floor((t - VIDA) / DAY));
    const d1 = Math.min(nDias - 1, Math.floor(t / DAY));
    for (let d = d0; d <= d1; d++) {
      const arr = pontos[d];
      const n = arr.length / 3;
      for (let j = 0; j < n; j++) {
        const idade = t - (d * DAY + (j / n) * DAY);
        if (idade >= 0 && idade < VIDA) fn(arr[3 * j], arr[3 * j + 1], arr[3 * j + 2], idade / VIDA);
      }
    }
  }

  // =====================================================================
  //  desenho de cada quadro
  // =====================================================================
  function quadro() {
    const t = tempoAtual();
    const dia = Math.max(0, Math.min(nDias - 1, Math.floor(t / DAY)));

    // --- brasas: rastros que ficam e apagam devagar ---
    if (iniciado) {
      let dt = t - tUlt;
      if (pedirLimpeza || dt < 0 || dt > 1.5) {
        limparBrasas();
        pedirLimpeza = false;
        dt = 0;
        tUlt = t;
      }
      if (dt > 0) {
        bctx.globalCompositeOperation = "destination-out";
        bctx.fillStyle = `rgba(0,0,0,${1 - Math.exp(-dt / MEIA_VIDA_BRASA)})`;
        bctx.fillRect(0, 0, camadaBrasa.width, camadaBrasa.height);
        bctx.globalCompositeOperation = "lighter";
        cadaNascimento(tUlt, t, (x, y, f) => {
          const r = (2 + 4 * f) * escala * DPR;
          bctx.globalAlpha = 0.25 + 0.35 * f;
          bctx.drawImage(sprite, x - r, y - r, 2 * r, 2 * r);
        });
        bctx.globalAlpha = 1;
        bctx.globalCompositeOperation = "source-over";
        tUlt = t;
      }
    }

    // --- fundo + brilho que esquenta com o número de focos ---
    ctx.globalCompositeOperation = "source-over";
    ctx.fillStyle = COR_FUNDO;
    ctx.fillRect(0, 0, cMapa.width, cMapa.height);

    const alvo = iniciado ? Math.sqrt(dados.days[dia].n / dados.maxCount) : 0.15;
    calor += (alvo - calor) * 0.04;
    const cx = cMapa.width / 2;
    const cy = (proj.oy + ((LAT1 - LAT0) * proj.s) / 2) * DPR;
    const raio = Math.max(cMapa.width, cMapa.height) * 0.6;
    const brilho = ctx.createRadialGradient(cx, cy, 0, cx, cy, raio);
    brilho.addColorStop(0, `rgba(255, 80, 30, ${0.16 * calor})`);
    brilho.addColorStop(1, "rgba(255, 80, 30, 0)");
    ctx.fillStyle = brilho;
    ctx.fillRect(0, 0, cMapa.width, cMapa.height);

    ctx.drawImage(camadaMapa, 0, 0);
    ctx.drawImage(camadaBrasa, 0, 0);

    // --- focos vivos: um clarão e um anel que cresce ---
    if (iniciado) {
      ctx.globalCompositeOperation = "lighter";
      cadaVivo(t, (x, y, f, p) => {
        const e = 1 - Math.pow(1 - p, 3);                                // começa rápido, desacelera
        const rMax = (8 + 30 * f) * escala * DPR;
        const r = (1.5 * escala * DPR) + rMax * e;

        // anel
        ctx.globalAlpha = Math.pow(1 - p, 1.6) * (0.35 + 0.65 * f);
        ctx.strokeStyle = f > 0.6 ? "#ff7a3a" : "#ffb15c";
        ctx.lineWidth = (0.6 + 1.2 * f) * DPR;
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.stroke();

        // clarão central
        const rc = (3 + 9 * f) * escala * DPR * (1 - 0.5 * p);
        ctx.globalAlpha = Math.pow(1 - p, 2.5);
        ctx.drawImage(sprite, x - rc, y - rc, 2 * rc, 2 * rc);
      });
      ctx.globalAlpha = 1;
      ctx.globalCompositeOperation = "source-over";
    }

    atualizarHud(t, dia);

    if (semAudio && tocando && t >= duracaoDias + 1) terminar();
    requestAnimationFrame(quadro);
  }

  // =====================================================================
  //  HUD: data, contagem e linha do tempo
  // =====================================================================
  function atualizarHud(t, dia) {
    if (!iniciado) return;
    ui.data.textContent = fmtData.format(new Date(inicioAno + dia * 86400000));

    const alvo = dados.days[dia].n;
    contagemExibida += (alvo - contagemExibida) * 0.18;
    if (Math.abs(alvo - contagemExibida) < 0.5) contagemExibida = alvo;
    ui.contagem.textContent = fmtNum.format(Math.round(contagemExibida));

    const frac = Math.max(0, Math.min(1, t / duracaoDias));
    ui.cabeca.style.transform = `translateX(${frac * ui.linha.clientWidth}px)`;
    ui.linha.setAttribute("aria-valuenow", Math.round(frac * 100));
    if (dia !== diaFaixa) { desenharFaixa(dia); diaFaixa = dia; }
  }

  function ajustarFaixa() {
    const w = ui.linha.clientWidth || 300;
    const h = ui.linha.clientHeight || 44;
    cFaixa.width = Math.round(w * DPR);
    cFaixa.height = Math.round(h * DPR);
    diaFaixa = -1;
    desenharFaixa(Math.floor(tempoAtual() / DAY));
  }

  // mini gráfico de barras com os focos de cada dia; a parte já tocada acende
  function desenharFaixa(diaAtual) {
    const w = cFaixa.width, h = cFaixa.height;
    fctx.clearRect(0, 0, w, h);
    const bw = w / nDias;
    for (let d = 0; d < nDias; d++) {
      const v = Math.sqrt(dados.days[d].n / dados.maxCount);
      const bh = Math.max(1 * DPR, v * h * 0.92);
      fctx.fillStyle = d <= diaAtual && iniciado ? "rgba(255, 140, 70, 0.9)" : "rgba(243, 233, 220, 0.16)";
      fctx.fillRect(d * bw, h - bh, Math.max(1, bw - 0.6 * DPR), bh);
    }
  }

  // =====================================================================
  //  som ambiente do fogo no menu (gerado ao vivo com a Web Audio API)
  //  Os navegadores só liberam som depois de um toque ou clique na página,
  //  então o fogo começa no primeiro toque em qualquer lugar.
  // =====================================================================
  let ambiente = null;

  function iniciarFogoAmbiente() {
    if (ambiente || iniciado) return;
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    const ac = new AC();
    const agora = ac.currentTime;

    // volume geral: entra devagar (3 s) e passa por um compressor para nunca estourar
    const mestre = ac.createGain();
    mestre.gain.setValueAtTime(0, agora);
    mestre.gain.linearRampToValueAtTime(1, agora + 3);
    const comp = ac.createDynamicsCompressor();
    mestre.connect(comp).connect(ac.destination);

    // --- ronco: ruído estéreo em loop, só com os graves (35 a 180 Hz) ---
    const seg = 6;
    const ruido = ac.createBuffer(2, ac.sampleRate * seg, ac.sampleRate);
    for (let c = 0; c < 2; c++) {
      const d = ruido.getChannelData(c);
      for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    }
    const fonte = ac.createBufferSource();
    fonte.buffer = ruido;
    fonte.loop = true;
    const lp1 = ac.createBiquadFilter(); lp1.type = "lowpass"; lp1.frequency.value = 180;
    const lp2 = ac.createBiquadFilter(); lp2.type = "lowpass"; lp2.frequency.value = 180;
    const hp = ac.createBiquadFilter();  hp.type = "highpass"; hp.frequency.value = 35;
    const respiro = ac.createGain();
    respiro.gain.value = 2.2;
    fonte.connect(lp1).connect(lp2).connect(hp).connect(respiro).connect(mestre);

    // "respiração" das chamas: duas oscilações lentas somadas no volume do ronco
    for (const [freq, prof] of [[0.37, 0.5], [0.83, 0.35]]) {
      const lfo = ac.createOscillator();
      const g = ac.createGain();
      lfo.frequency.value = freq;
      g.gain.value = prof;
      lfo.connect(g).connect(respiro.gain);
      lfo.start();
    }
    fonte.start();

    // --- estalos de brasa: graves, em instantes aleatórios (processo de Poisson) ---
    const estalos = [0.6, 1.0, 1.5].map((fator) => {
      const n = Math.floor(ac.sampleRate * 0.06);
      const b = ac.createBuffer(1, n, ac.sampleRate);
      const d = b.getChannelData(0);
      const freqTum = 70 + Math.random() * 70;
      for (let i = 0; i < n; i++) {
        const t = i / ac.sampleRate;
        const ruidoI = Math.random() * 2 - 1;
        const tum = 0.6 * Math.sin(2 * Math.PI * freqTum * t) * Math.exp(-t / 0.02);
        d[i] = (ruidoI + tum) * Math.exp(-t / (0.008 * fator));
      }
      return { buffer: b, corte: 500 * fator };
    });

    function estalar() {
      if (!ambiente) return;
      const e = estalos[Math.floor(Math.random() * estalos.length)];
      const s = ac.createBufferSource();
      s.buffer = e.buffer;
      const f = ac.createBiquadFilter(); f.type = "lowpass"; f.frequency.value = e.corte;
      const g = ac.createGain(); g.gain.value = 0.15 + 1.4 * Math.pow(Math.random(), 3);
      const pan = ac.createStereoPanner ? ac.createStereoPanner() : null;
      if (pan) { pan.pan.value = Math.random() * 1.6 - 0.8; s.connect(f).connect(g).connect(pan).connect(mestre); }
      else s.connect(f).connect(g).connect(mestre);
      s.start();
      // próximo estalo: intervalo exponencial com média de 1/3 s (cerca de 3 estalos por segundo)
      ambiente.timer = setTimeout(estalar, (-Math.log(1 - Math.random()) / 3) * 1000);
    }

    ambiente = { ac, mestre, timer: 0 };
    estalar();
    $("dica").textContent = "🎧 melhor com fones";
  }

  function pararFogoAmbiente() {
    if (!ambiente) return;
    const { ac, mestre, timer } = ambiente;
    clearTimeout(timer);
    ambiente = null;
    const agora = ac.currentTime;
    mestre.gain.cancelScheduledValues(agora);
    mestre.gain.setValueAtTime(mestre.gain.value, agora);
    mestre.gain.linearRampToValueAtTime(0, agora + 2);    // o fogo some enquanto a música entra
    setTimeout(() => ac.close(), 2300);
  }

  // primeiro toque/clique/tecla em qualquer lugar (menos no play) liga o fogo
  function primeiroToque(ev) {
    if (iniciado || !dados) return;
    if (ev.target && ev.target.closest && ev.target.closest("#btnComecar")) return;
    iniciarFogoAmbiente();
  }
  window.addEventListener("pointerdown", primeiroToque);
  window.addEventListener("keydown", primeiroToque);

  // =====================================================================
  //  controles
  // =====================================================================
  function tocar() {
    tocando = true;
    ui.btnPlay.classList.remove("pausado");
    ui.btnPlay.setAttribute("aria-label", "Pausar");
    if (semAudio) { relogio.inicio = performance.now(); return; }
    audio.play().catch(() => {
      semAudio = true;                                 // sem música: segue só com a animação
      relogio.base = audio.currentTime || 0;
      relogio.inicio = performance.now();
    });
  }

  function pausar() {
    if (semAudio) relogio.base = tempoAtual();
    tocando = false;
    ui.btnPlay.classList.add("pausado");
    ui.btnPlay.setAttribute("aria-label", "Tocar");
    if (!semAudio) audio.pause();
  }

  function comecar() {
    pararFogoAmbiente();
    iniciado = true;
    limparBrasas();
    tUlt = 0;
    contagemExibida = 0;
    ui.abertura.classList.add("oculta");
    ui.topo.classList.add("visivel");
    ui.hud.classList.add("visivel");
    irPara(0);
    tocar();
  }

  function terminar() {
    pausar();
    const dias = dados.days;
    let total = 0, pico = 0;
    dias.forEach((d, i) => { total += d.n; if (d.n > dias[pico].n) pico = i; });
    $("finalTotal").textContent = fmtNum.format(total);
    $("finalDias").textContent = nDias;
    $("finalPico").textContent = fmtData.format(new Date(inicioAno + pico * 86400000));
    $("finalPicoN").textContent = fmtNum.format(dias[pico].n);
    ui.final.classList.remove("oculta");
    ui.final.setAttribute("aria-hidden", "false");
  }

  function esconderFinal() {
    ui.final.classList.add("oculta");
    ui.final.setAttribute("aria-hidden", "true");
  }

  ui.btnComecar.addEventListener("click", comecar);
  ui.btnPlay.addEventListener("click", () => (tocando ? pausar() : tocar()));
  ui.btnDeNovo.addEventListener("click", () => { esconderFinal(); irPara(0); tocar(); });
  audio.addEventListener("ended", terminar);
  audio.addEventListener("pause", () => { if (tocando && !semAudio && !audio.ended) pausar(); });

  // arrastar/tocar na linha do tempo para pular
  function posicaoNaLinha(ev) {
    const r = ui.linha.getBoundingClientRect();
    return Math.max(0, Math.min(1, (ev.clientX - r.left) / r.width));
  }
  ui.linha.addEventListener("pointerdown", (ev) => {
    if (!iniciado) return;
    ui.linha.setPointerCapture(ev.pointerId);
    irPara(posicaoNaLinha(ev) * duracaoDias);
  });
  ui.linha.addEventListener("pointermove", (ev) => {
    if (ui.linha.hasPointerCapture(ev.pointerId)) irPara(posicaoNaLinha(ev) * duracaoDias);
  });

  // teclado: espaço = tocar/pausar, setas = pular 10 dias
  window.addEventListener("keydown", (ev) => {
    if (!iniciado) return;
    if (ev.code === "Space") { ev.preventDefault(); tocando ? pausar() : tocar(); }
    if (ev.code === "ArrowRight") irPara(tempoAtual() + 10 * DAY);
    if (ev.code === "ArrowLeft") irPara(tempoAtual() - 10 * DAY);
  });

  let timerResize = 0;
  window.addEventListener("resize", () => {
    clearTimeout(timerResize);
    timerResize = setTimeout(() => { if (dados) ajustarTela(); }, 150);
  });
})();
