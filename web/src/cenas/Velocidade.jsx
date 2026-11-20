import { useState } from "react";
import { Bar, BarChart, CartesianGrid, LabelList, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Numero, n } from "../util.js";

const NOITES = ["3–4 nov", "4–5 nov", "5–6 nov", "6–7 nov", "7–8 nov", "8–9 nov", "9–10 nov"];
const eixo = { stroke: "var(--axis)", tick: { fill: "var(--text-muted)", fontSize: 12 }, tickLine: false };

function Carro({ classe, ordem }) {
  return (
    <svg viewBox="0 0 48 26" className={"carro " + classe} style={{ transitionDelay: `${ordem * 40}ms` }} aria-hidden="true">
      <path d="M3 19v-5.5a3 3 0 0 1 3-3h4.5l4.2-6.3a2 2 0 0 1 1.7-.9h11.800a2 2 0 0 1 1.600.8l4.800 6.400H42a3 3 0 0 1 3 3V19z" />
      <circle cx="13" cy="19" r="4.200" className="roda-carro" /><circle cx="35" cy="19" r="4.200" className="roda-carro" />
    </svg>
  );
}

function DicaNoite({ active, payload }) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return <div className="dica"><b>Noite {d.noite}</b><div>{n(d.pct)}% acima de 39 km/h</div></div>;
}

/** Caso V: só dados. O júri escolhe a hora do dia e vê quantos carros em dez passam acima do limite. */
export default function Velocidade({ caso, abrirFicha }) {
  const { periodos, noites_pct_acima_39: noites, noites_media: media, noites_desvio: desvio } = caso.detalhe;
  const [i, setI] = useState(0);                  // começa na madrugada, onde está o problema
  const p = periodos[i];
  const k = Object.fromEntries(caso.kpis.map((x) => [x.nome, x]));
  const piloto = caso.piloto;
  const acima30 = Math.round(p.pct_acima_30 / 10);
  const acima39 = Math.round(p.pct_acima_39 / 10);
  const porNoite = noites.map((pct, j) => ({ noite: NOITES[j] ?? String(j + 1), pct }));

  return (
    <div className="palco velocidade">
      <section className="pictograma">
        <div className="segmentos largos" role="tablist" aria-label="Período do dia">
          {periodos.map((x, j) => (
            <button key={x.periodo} role="tab" aria-selected={j === i} className={j === i ? "ativo" : ""} onClick={() => setI(j)}>
              {x.periodo}
            </button>
          ))}
        </div>
        <p className="manchete">
          <b className="grande espera"><Numero valor={acima30} /></b>
          <span>em cada 10 passagens são <b>acima do limite</b> de 30 km/h.<br />
            <b className="critico"><Numero valor={acima39} /></b> delas acima de 39 km/h.</span>
        </p>
        <div className="carros" role="img" aria-label={`${acima30} em cada 10 passagens acima de 30 km/h, ${acima39} acima de 39 km/h`}>
          {Array.from({ length: 10 }, (_, j) => (
            <Carro key={j} ordem={j} classe={j < acima39 ? "critico" : j < acima30 ? "espera" : "calmo"} />
          ))}
        </div>
        <p className="legenda">
          <span><i className="ponto" style={{ background: "var(--sobe)" }} /> Acima de 39 km/h: {n(p.pct_acima_39)}%</span>
          <span><i className="ponto" style={{ background: "var(--series-2)" }} /> Entre 30 e 39 km/h: {n(Math.round((p.pct_acima_30 - p.pct_acima_39) * 10) / 10)}%</span>
          <span><i className="ponto" style={{ background: "var(--axis)" }} /> Dentro do limite</span>
          <span>{n(p.n)} passagens medidas · 85% passam abaixo de {n(p.v85_kmh)} km/h</span>
        </p>
      </section>

      <aside className="lado">
        <div className="medidor">
          <p>Passagens por noite acima de 39 km/h <span className="tag">medido</span></p>
          <strong><Numero valor={k.passagens_noite_acima_39kmh.base} /></strong>
          <small>entre as 0h e as 6h, em {n(k.pct_acima_39kmh_madrugada.n)} passagens</small>
        </div>

        <figure className="grafico">
          <figcaption><b>O mesmo indicador, noite a noite (%)</b>
            <span className="legenda"><span><i className="linha tracejada" /> média {n(media)}%</span></span></figcaption>
          <ResponsiveContainer width="100%" height={190}>
            <BarChart data={porNoite} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} barCategoryGap="26%">
              <CartesianGrid vertical={false} stroke="var(--grid)" />
              <XAxis dataKey="noite" {...eixo} tick={{ fill: "var(--text-muted)", fontSize: 10.500 }} interval={0} />
              <YAxis {...eixo} axisLine={false} width={30} domain={[0, 50]} />
              <Tooltip content={<DicaNoite />} cursor={{ fill: "var(--grid)", opacity: 0.500 }} />
              <Bar dataKey="pct" fill="var(--series-1)" radius={[4, 4, 0, 0]} isAnimationActive={false}>
                <LabelList dataKey="pct" position="insideTop" formatter={(v) => n(v)} fill="#ffffff" fontSize={11} />
              </Bar>
              <ReferenceLine y={media} stroke="var(--text-primary)" strokeDasharray="4 3" />
            </BarChart>
          </ResponsiveContainer>
        </figure>

        <p className="nota">De noite para noite o indicador varia {n(desvio)} pontos. Por isso o piloto pede {n(piloto.duracao_semanas)} semanas
          de linha de base e uma rua de controlo, e fixa um alvo de {n(piloto.alvo)}% (hoje {n(piloto.valor_hoje)}%). O efeito da
          acalmia não é estimado: mede-se.</p>
        <button className="acao" onClick={() => abrirFicha({ titulo: "Ficha — velocidade na Av. 25 de Abril", url: "/sheet/V" })}>
          Abrir a ficha
        </button>
      </aside>
    </div>
  );
}
