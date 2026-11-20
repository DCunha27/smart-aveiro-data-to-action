import { Bar, BarChart, CartesianGrid, LabelList, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { n } from "./util.js";

const DIAS = ["3–4 nov", "4–5 nov", "5–6 nov", "6–7 nov", "7–8 nov", "8–9 nov", "9–10 nov"];

function DicaPeriodo({ active, payload }) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <div className="dica">
      <b>{d.periodo}</b>
      <div>{n(d.pct_acima_39)}% acima de 39 km/h</div>
      <div>{n(d.pct_acima_30)}% acima de 30 km/h</div>
      <div className="nota">{n(d.n)} passagens · v85 {n(d.v85_kmh)} km/h</div>
    </div>
  );
}

function DicaNoite({ active, payload }) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return <div className="dica"><b>Noite {d.noite}</b><div>{n(d.pct)}% acima de 39 km/h</div></div>;
}

const eixo = { stroke: "var(--axis)", tick: { fill: "var(--text-muted)", fontSize: 12 }, tickLine: false };

/** Caso V: só dados. O efeito da acalmia não é estimado; mostra-se o alvo e porque uma semana não chega. */
export default function CasoV({ caso }) {
  const k = Object.fromEntries(caso.kpis.map((x) => [x.nome, x]));
  const { periodos, noites_pct_acima_39: noites, noites_media: media, noites_desvio: desvio } = caso.detalhe;
  const porNoite = noites.map((pct, i) => ({ noite: DIAS[i] ?? String(i + 1), pct }));
  const p = caso.piloto;

  return (
    <div>
      <div className="mosaicos">
        <div className="mosaico"><p>Acima de 30 km/h, 0–6h</p><strong>{n(k.pct_acima_30kmh_madrugada.base)}%</strong>
          <span>todo o dia {n(k.pct_acima_30kmh.base)}%</span><span className="tag">medido</span></div>
        <div className="mosaico"><p>Acima de 39 km/h, 0–6h</p><strong>{n(k.pct_acima_39kmh_madrugada.base)}%</strong>
          <span>todo o dia {n(k.pct_acima_39kmh.base)}%</span><span className="tag">medido</span></div>
        <div className="mosaico"><p>Passagens por noite acima de 39 km/h</p><strong>{n(k.passagens_noite_acima_39kmh.base)}</strong>
          <span>em {n(k.pct_acima_39kmh_madrugada.n)} passagens de madrugada</span></div>
        <div className="mosaico"><p>Alvo do piloto, 0–6h acima de 39 km/h</p><strong>{n(p.alvo)}%</strong>
          <span>hoje {n(p.valor_hoje)}% · deteta {n(p.efeito_minimo_detetavel[0])} a {n(p.efeito_minimo_detetavel[1])} pontos</span></div>
      </div>

      <div className="grelha-graficos">
        <figure className="grafico">
          <figcaption><b>Passagens acima de 39 km/h, por período do dia (%)</b></figcaption>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={periodos} margin={{ top: 20, right: 12, bottom: 4, left: 0 }} barCategoryGap="28%">
              <CartesianGrid vertical={false} stroke="var(--grid)" />
              <XAxis dataKey="periodo" {...eixo} />
              <YAxis {...eixo} axisLine={false} width={36} domain={[0, 50]} />
              <Tooltip content={<DicaPeriodo />} cursor={{ fill: "var(--grid)", opacity: 0.5 }} />
              <Bar dataKey="pct_acima_39" fill="var(--series-1)" radius={[4, 4, 0, 0]} isAnimationActive={false}>
                <LabelList dataKey="pct_acima_39" position="top" formatter={(v) => `${n(v)}%`} fill="var(--text-primary)" fontSize={12} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </figure>

        <figure className="grafico">
          <figcaption>
            <b>O mesmo indicador de madrugada, noite a noite (%)</b>
            <span className="legenda">
              <span><i className="linha tracejada" /> Média das 7 noites: {n(media)}%</span>
            </span>
          </figcaption>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={porNoite} margin={{ top: 20, right: 12, bottom: 4, left: 0 }} barCategoryGap="28%">
              <CartesianGrid vertical={false} stroke="var(--grid)" />
              <XAxis dataKey="noite" {...eixo} />
              <YAxis {...eixo} axisLine={false} width={36} domain={[0, 50]} />
              <Tooltip content={<DicaNoite />} cursor={{ fill: "var(--grid)", opacity: 0.5 }} />
              <Bar dataKey="pct" fill="var(--series-1)" radius={[4, 4, 0, 0]} isAnimationActive={false}>
                {/* dentro da barra, para não chocar com a linha da média */}
                <LabelList dataKey="pct" position="insideTop" formatter={(v) => n(v)} fill="#ffffff" fontSize={12} />
              </Bar>
              <ReferenceLine y={media} stroke="var(--text-primary)" strokeDasharray="4 3" />
            </BarChart>
          </ResponsiveContainer>
        </figure>
      </div>

      <p className="nota">
        Troços de limite 30 da Av. 25 de Abril, uma fonte por troço (radar em 6, câmara em 2). De noite para noite o indicador
        varia {n(desvio)} pontos: é por isso que o monitor dispara sem intervenção e que o piloto pede {n(p.duracao_semanas)} semanas
        de linha de base e uma rua de controlo ({p.controlo[0]}). O efeito da acalmia na velocidade não é estimado: fixa-se o
        alvo e mede-se. <a href="/sheet/V" target="_blank">Abrir a ficha</a>
      </p>
    </div>
  );
}
