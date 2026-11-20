import { useEffect, useMemo, useRef, useState } from "react";
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import * as maplibregl from "maplibre-gl";
import { CAIXA, criarDica, criarMapa } from "../Mapa.jsx";
import { Numero, cor, manterEnquadrado, n } from "../util.js";

const hh = (h) => `${String(h).padStart(2, "0")}:00`;
const CORES = { fluido: "--bom", moderado: "--medio", congestionado: "--mau", sem_dados: "--mapa-contexto" };

/** Ícones de traço simples, desenhados à mão para não depender de bibliotecas. */
const ICONES = {
  carro: <path d="M3 13l1.800-5a2 2 0 0 1 1.900-1.300h10.600a2 2 0 0 1 1.900 1.300L21 13v5h-2.500v-1.500h-13V18H3zM6.500 13h11M7 15.500h.010M17 15.500h.010" />,
  velocidade: <path d="M12 21a9 9 0 1 1 9-9M12 12l4.500-3M12 7v1M7 12h1M16 16l3 3m0-3l-3 3" />,
  lento: <path d="M12 3l9.500 17h-19zM12 10v4.500M12 17.500h.010" />,
  peao: <path d="M12 6.500a1.700 1.700 0 1 0 0-3.400 1.700 1.700 0 0 0 0 3.400zM9 21l1.500-6-2-2 1-5 3.500 1 2 3 2.500 1M10 13l-2.500 1M13.500 15l1.500 6" />,
  lampada: <path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.500 10.900c.600.500 1 1.200 1 2.100h5c0-.900.400-1.600 1-2.100A6 6 0 0 0 12 3z" />,
  relogio: <path d="M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3.500 2" />,
  alerta: <path d="M12 3l9.500 17h-19zM12 10v4.500M12 17.500h.010" />,
  grafico: <path d="M4 20V10M10 20V4M16 20v-7M21 20H3" />,
};
function Icone({ nome }) {
  return <svg viewBox="0 0 24 24" className="icone-svg" fill="none" stroke="currentColor" strokeWidth="1.700"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{ICONES[nome]}</svg>;
}

/** Mosaico de indicador com a curva das 24 horas e o ponto da hora escolhida. */
function Indicador({ icone, tom, rotulo, valor, casas, unidade, serie, hora, nota }) {
  const vals = serie.map((v) => v ?? 0);
  const max = Math.max(...vals, 1), min = Math.min(...vals);
  const x = (i) => 3 + (i / 23) * 234, y = (v) => 26 - ((v - min) / (max - min || 1)) * 22;
  return (
    <div className={"indicador " + tom}>
      <span className="simbolo"><Icone nome={icone} /></span>
      <div>
        <p>{rotulo}</p>
        <strong><Numero valor={valor ?? 0} casas={casas} />{unidade}</strong>
        <small>{nota}</small>
      </div>
      <svg viewBox="0 0 240 30" className="faisca" aria-hidden="true">
        <polyline points={vals.map((v, i) => `${x(i)},${y(v)}`).join(" ")} fill="none" stroke="currentColor" strokeWidth="1.500" />
        <circle cx={x(hora)} cy={y(vals[hora])} r="3.200" fill="currentColor" stroke="var(--surface-1)" strokeWidth="1.500" />
      </svg>
    </div>
  );
}

/** Mapa do trânsito: cada troço com sensor pintado pelo estado na hora escolhida. */
function MapaTransito({ rede, trafego, hora, cruzamento }) {
  const caixa = useRef(null);
  const mapa = useRef(null);
  const horaAtual = useRef(hora);
  const porSegmento = useMemo(() => new Map(trafego.segmentos.map((s) => [s.segmento, s])), [trafego]);

  function pintar(m, h) {
    const cores = ["match", ["get", "segmento"]], larguras = ["match", ["get", "segmento"]];
    const maximo = Math.max(...trafego.segmentos.flatMap((s) => s.veic_h), 1);
    for (const s of trafego.segmentos) {
      cores.push(s.segmento, cor(CORES[s.estado[h]]));
      larguras.push(s.segmento, 2 + 7 * Math.sqrt(s.veic_h[h] / maximo));
    }
    m.setPaintProperty("transito", "line-color", [...cores, cor("--mapa-contexto")]);
    m.setPaintProperty("transito", "line-width", [...larguras, 2]);
  }

  useEffect(() => {
    const m = criarMapa(caixa.current);
    mapa.current = m;
    const desligar = manterEnquadrado(m, caixa.current, CAIXA);
    const dica = criarDica();
    const medidos = { type: "FeatureCollection", features: rede.features.filter((f) => porSegmento.has(f.properties.segmento)) };
    const avenida = { type: "FeatureCollection", features: rede.features.filter((f) =>
      f.properties.nome === "Avenida 25 de Abril" && f.properties.limite_kmh === 30 && f.properties.cobertura === "medido") };
    if (cruzamento) {
      const el = document.createElement("span");
      el.className = "alvo";
      new maplibregl.Marker({ element: el }).setLngLat(cruzamento).addTo(m);
    }
    m.on("load", () => {
      m.addSource("rede", { type: "geojson", data: rede });
      m.addSource("medidos", { type: "geojson", data: medidos });
      m.addSource("avenida", { type: "geojson", data: avenida });
      m.addLayer({ id: "contexto", type: "line", source: "rede", paint: { "line-color": cor("--mapa-contexto"), "line-width": 1 } });
      m.addLayer({ id: "halo", type: "line", source: "medidos", layout: { "line-cap": "round" },
        paint: { "line-color": cor("--surface-1"), "line-width": 9, "line-opacity": 0.600 } });
      m.addLayer({ id: "transito", type: "line", source: "medidos", layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": cor("--mapa-contexto"), "line-width": 3 } });
      m.addLayer({ id: "proposta", type: "line", source: "avenida",
        paint: { "line-color": cor("--proposta"), "line-width": 2.500, "line-dasharray": [1.500, 1.500], "line-offset": 7 } });
      m.on("mousemove", "transito", (e) => {
        const s = porSegmento.get(e.features[0].properties.segmento), h = horaAtual.current;
        m.getCanvas().style.cursor = "pointer";
        dica.setLngLat(e.lngLat).setHTML(`<b>${s.nome}</b><br>${hh(h)}: ${n(s.veic_h[h])} veíc/h` +
          (s.kmh[h] === null ? "<br>poucos dados nesta hora" : ` · ${n(s.kmh[h])} km/h<br>melhor hora do troço: ${n(s.livre_kmh)} km/h`)).addTo(m);
      });
      m.on("mouseleave", "transito", () => { m.getCanvas().style.cursor = ""; dica.remove(); });
      m.pronto = true;
      pintar(m, horaAtual.current);
    });
    return () => { desligar(); m.remove(); };
  }, [rede, trafego]);

  useEffect(() => {
    horaAtual.current = hora;
    if (mapa.current?.pronto) pintar(mapa.current, hora);
  }, [hora]);

  return (
    <figure className="mapa cartao">
      <span className="etiqueta-mapa"><Icone nome="carro" /> Trânsito às {hh(hora)}</span>
      <div ref={caixa} className="tela" aria-label={`Mapa do trânsito às ${hh(hora)}`} />
      <figcaption className="legenda sobre">
        <span><i className="ponto" style={{ background: "var(--bom)" }} /> Fluido</span>
        <span><i className="ponto" style={{ background: "var(--medio)" }} /> Moderado</span>
        <span><i className="ponto" style={{ background: "var(--mau)" }} /> Congestionado</span>
        <span><i className="ponto" style={{ background: "var(--proposta)" }} /> Alteração proposta</span>
      </figcaption>
    </figure>
  );
}

function DicaHora({ active, payload }) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <div className="dica">
      <b>{hh(d.hora)}</b>
      <div>Hoje: {n(d.peoes_espera)} peões à espera mais de 30 s</div>
      <div>Com a proposta: {n(d.peoes_espera_proposta)}</div>
    </div>
  );
}

/** Painel central: o estado do corredor a cada hora e as propostas, tudo com dados medidos. */
export default function Central({ trafego, rede, diagnostico, grelha, casoV, casoC, irPara }) {
  const [hora, setHora] = useState(17);
  const [aCorrer, setACorrer] = useState(false);
  const horas = trafego.horas;
  const h = horas[hora];

  useEffect(() => {
    if (!aCorrer) return undefined;
    const id = setInterval(() => setHora((x) => (x + 1) % 24), 900);
    return () => clearInterval(id);
  }, [aCorrer]);

  const media = (chave) => horas.reduce((s, x) => s + (x[chave] ?? 0), 0) / 24;
  const face = (v, m) => `${v >= m ? "▲" : "▼"} ${n(Math.abs(Math.round((100 * (v - m)) / m)))}% face à média do dia`;
  const criticas = [...horas].sort((a, b) => b.veic_h - a.veic_h).slice(0, 2).sort((a, b) => a.hora - b.hora);
  const acima = Math.round((100 * (criticas.reduce((s, x) => s + x.veic_h, 0) / 2 - media("veic_h"))) / media("veic_h"));

  const cruzamento = diagnostico.passadeiras.find((x) => x.tipo === "cruzamento");
  const p50 = grelha.find((g) => g.reducao_pct === 50), p0 = grelha[0];
  const kV = Object.fromEntries(casoV.kpis.map((x) => [x.nome, x]));
  const kC = casoC ? Object.fromEntries(casoC.kpis.map((x) => [x.nome, x])) : null;

  const propostas = [
    { cena: 2, icone: "peao", titulo: "Responder mais depressa ao botão de peões",
      onde: "Cruzamento Av. de Araújo e Silva × Av. Artur Ravara",
      a: [`↓ ${n(Math.round((100 * (p0.peoes_dia - p50.peoes_dia)) / p0.peoes_dia))}%`, "peões à espera > 30 s"],
      b: [`+${n(Math.round((p50.atraso_carro_s - p0.atraso_carro_s) * 10) / 10)} s`, "por automóvel"], tag: "medido" },
    { cena: 4, icone: "velocidade", titulo: "Acalmia na Av. 25 de Abril",
      onde: "Limite 30 km/h; excesso sobretudo de madrugada",
      a: [`${n(kV.pct_acima_39kmh_madrugada.base)}%`, "acima de 39 km/h, 0–6h"],
      b: [`${n(casoV.piloto.alvo)}%`, "alvo do piloto"], tag: "medido" },
    ...(kC ? [{ cena: 5, icone: "carro", titulo: "Sentido único na Av. 25 de Abril",
      onde: "Com a via libertada para ciclovia",
      a: [`${n(kC.veic_h_no_sentido_fechado.base)}`, "veíc/h desviados"],
      b: ["≈ igual", "tempo médio de viagem"], tag: casoC.validacao === "passou" ? "simulado" : "ilustrativo" }] : []),
  ];

  return (
    <div className="central">
      <div className="indicadores">
        <Indicador icone="carro" tom="azul" rotulo="Fluxo nos troços com sensor" valor={h.veic_h} unidade=" veíc/h"
          serie={horas.map((x) => x.veic_h)} hora={hora} nota={face(h.veic_h, media("veic_h"))} />
        <Indicador icone="velocidade" tom="ciano" rotulo="Velocidade média" valor={h.kmh} casas={1} unidade=" km/h"
          serie={horas.map((x) => x.kmh)} hora={hora} nota={face(h.kmh, media("kmh"))} />
        <Indicador icone="lento" tom="vermelho" rotulo="Troços congestionados" valor={h.pct_congestionado} casas={1} unidade="%"
          serie={horas.map((x) => x.pct_congestionado)} hora={hora} nota={`de ${n(h.trocos_com_dados)} troços com dados a esta hora`} />
        <Indicador icone="peao" tom="verde" rotulo="Peões à espera > 30 s, nesta hora" valor={h.peoes_espera} casas={1} unidade=""
          serie={horas.map((x) => x.peoes_espera)} hora={hora} nota={`${n(Math.round(cruzamento.valor))} por dia no cruzamento n.º 1`} />
      </div>

      <div className="central-meio">
        <MapaTransito rede={rede} trafego={trafego} hora={hora} cruzamento={cruzamento.detalhe.coordenadas} />

        <section className="cartao propostas">
          <header><span className="simbolo"><Icone nome="lampada" /></span><h2>Propostas</h2><span className="contador">{propostas.length} propostas</span></header>
          {propostas.map((x, i) => (
            <button key={x.titulo} className="proposta" onClick={() => irPara(x.cena)}>
              <span className="numero">{i + 1}</span>
              <span className="texto"><b>{x.titulo}</b><small>{x.onde}</small></span>
              <span className="efeito"><b className={i === 0 ? "bom" : ""}>{x.a[0]}</b><small>{x.a[1]}</small></span>
              <span className="efeito"><b>{x.b[0]}</b><small>{x.b[1]}</small></span>
              <span className={"tag " + (x.tag === "ilustrativo" ? "pressuposto" : "")}>{x.tag}</span>
              <span className="seta-ir" aria-hidden="true">›</span>
            </button>
          ))}
          <button className="acao secundario" onClick={() => irPara(1)}>Ver todos os locais medidos →</button>
        </section>
      </div>

      <div className="central-baixo">
        <section className="cartao">
          <header><span className="simbolo"><Icone nome="relogio" /></span><h2>Analisar o trânsito por hora</h2></header>
          <div className="leitor">
            <button className="tocar" onClick={() => setACorrer(!aCorrer)} aria-label={aCorrer ? "Parar" : "Percorrer as 24 horas"}>
              {aCorrer ? "❚❚" : "▶"}
            </button>
            <div className="cursor-horas">
              <span className="balao" style={{ left: `${(100 * hora) / 23}%` }}>{hh(hora)}</span>
              <input type="range" min={0} max={23} step={1} value={hora} aria-label="Hora do dia"
                onChange={(e) => { setACorrer(false); setHora(Number(e.target.value)); }} />
              <div className="marcas-horas">{[0, 3, 6, 9, 12, 15, 18, 21].map((x) => <span key={x}>{hh(x)}</span>)}</div>
            </div>
          </div>
          <p className="nota">Média dos dias úteis de 3 a 10 de novembro de 2026.</p>
        </section>

        <section className="cartao">
          <header><span className="simbolo vermelho"><Icone nome="alerta" /></span><h2>Horas críticas</h2></header>
          <div className="criticas">
            <div>{criticas.map((x) => (
              <button key={x.hora} className="hora-critica" onClick={() => { setACorrer(false); setHora(x.hora); }}>
                {hh(x.hora)} – {hh(x.hora + 1)}
              </button>))}
            </div>
            <p><b>+{n(acima)}%</b><br />no fluxo face à média do dia</p>
          </div>
        </section>

        <section className="cartao">
          <header><span className="simbolo"><Icone nome="grafico" /></span><h2>Peões à espera: hoje e com a proposta 1</h2></header>
          <ResponsiveContainer width="100%" height={132}>
            <LineChart data={horas} margin={{ top: 6, right: 8, bottom: 0, left: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--grid)" />
              <XAxis dataKey="hora" tickFormatter={hh} ticks={[0, 4, 8, 12, 16, 20]} stroke="var(--axis)" tickLine={false}
                tick={{ fill: "var(--text-muted)", fontSize: 11 }} />
              <YAxis width={26} stroke="var(--axis)" axisLine={false} tickLine={false} tick={{ fill: "var(--text-muted)", fontSize: 11 }} />
              <Tooltip content={<DicaHora />} cursor={{ stroke: "var(--axis)" }} />
              <ReferenceLine x={hora} stroke="var(--text-secondary)" strokeDasharray="3 3" />
              <Line dataKey="peoes_espera" stroke="var(--text-secondary)" strokeWidth={2} dot={false} isAnimationActive={false} />
              <Line dataKey="peoes_espera_proposta" stroke="var(--proposta)" strokeWidth={2.500} dot={false} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
          <p className="legenda">
            <span><i className="linha" style={{ background: "var(--text-secondary)" }} /> Hoje</span>
            <span><i className="linha" style={{ background: "var(--proposta)" }} /> Com a proposta (−50%)</span>
            <span>peões por hora com espera &gt; 30 s</span>
          </p>
        </section>
      </div>
    </div>
  );
}
