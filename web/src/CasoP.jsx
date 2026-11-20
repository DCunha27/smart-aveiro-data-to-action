import { useMemo, useState } from "react";
import { Area, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { n } from "./util.js";

function Dica({ active, payload }) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <div className="dica">
      <b>Resposta ao botão {d.reducao_pct === 0 ? "como hoje" : `−${d.reducao_pct}%`}</b>
      <div>{n(d.peoes_dia)} peões/dia esperam mais de 30 s</div>
      <div className="nota">até {n(d.peoes_dia_max)} se os não medidos esperam igual</div>
    </div>
  );
}

function Mosaico({ rotulo, hoje, depois, unidade, etiqueta, nota }) {
  return (
    <div className="mosaico">
      <p>{rotulo}</p>
      <strong>{n(depois)}{unidade}</strong>
      <span>hoje {n(hoje)}{unidade}</span>
      <span className={"tag " + etiqueta}>{etiqueta}</span>
      {nota && <small>{nota}</small>}
    </div>
  );
}

/** Momento interativo: o júri escolhe a redução do vermelho e vê peões e custo automóvel a mudar. */
export default function CasoP({ grelha }) {
  const dados = useMemo(() => grelha.map((g) => ({ ...g, banda: [g.peoes_dia, g.peoes_dia_max] })), [grelha]);
  const [i, setI] = useState(dados.findIndex((d) => d.reducao_pct === 50));
  const hoje = dados[0];
  const d = dados[i];

  return (
    <div className="caso-p">
      <div className="controlo">
        <label htmlFor="reducao">Redução do tempo de resposta ao botão de peões: <b>{d.reducao_pct === 0 ? "nenhuma (hoje)" : `−${d.reducao_pct}%`}</b></label>
        <input id="reducao" type="range" min={0} max={dados.length - 1} step={1} value={i}
          onChange={(e) => setI(Number(e.target.value))} />
        <a className="botao" href={`/sheet/P?fator=${d.fator}`} target="_blank">Abrir a ficha deste cenário</a>
      </div>

      <div className="mosaicos">
        <Mosaico rotulo="Peões por dia com espera > 30 s" hoje={hoje.peoes_dia} depois={d.peoes_dia} unidade=""
          etiqueta="medido" nota={`até ${n(d.peoes_dia_max)} se os não medidos esperam igual`} />
        <Mosaico rotulo="Travessias com espera > 45 s" hoje={hoje.pct_45s} depois={d.pct_45s} unidade="%" etiqueta="medido" />
        <Mosaico rotulo="Horas de espera por semana" hoje={hoje.horas_semana} depois={d.horas_semana} unidade=" h" etiqueta="medido" />
        <Mosaico rotulo="Atraso por automóvel, 17–18h" hoje={hoje.atraso_carro_s} depois={d.atraso_carro_s} unidade=" s"
          etiqueta="pressuposto" nota={`${n(d.atraso_carro_banda[0])} a ${n(d.atraso_carro_banda[1])} s conforme a procura`} />
      </div>

      <figure className="grafico">
        <figcaption>
          <b>Peões por dia que esperam mais de 30 s, conforme a redução do tempo de resposta ao botão</b>
          <span className="legenda">
            <span><i className="linha" style={{ background: "var(--series-1)" }} /> Só os peões com espera medida (mínimo)</span>
            <span><i className="faixa" /> Até aqui, se os não medidos esperam igual</span>
          </span>
        </figcaption>
        <ResponsiveContainer width="100%" height={260}>
          <ComposedChart data={dados} margin={{ top: 24, right: 16, bottom: 20, left: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--grid)" />
            <XAxis dataKey="reducao_pct" tickFormatter={(v) => (v === 0 ? "hoje" : `−${v}%`)} stroke="var(--axis)"
              tick={{ fill: "var(--text-muted)", fontSize: 12 }} tickLine={false}
              label={{ value: "Redução do tempo máximo de resposta ao botão", position: "insideBottom", offset: -12, fill: "var(--text-secondary)", fontSize: 12 }} />
            <YAxis stroke="var(--axis)" tick={{ fill: "var(--text-muted)", fontSize: 12 }} tickLine={false} axisLine={false} width={40} />
            <Tooltip content={<Dica />} cursor={{ stroke: "var(--axis)" }} />
            <Area dataKey="banda" stroke="none" fill="var(--series-1)" fillOpacity={0.16} isAnimationActive={false} activeDot={false} />
            <Line dataKey="peoes_dia" stroke="var(--series-1)" strokeWidth={2} dot={false} isAnimationActive={false}
              activeDot={{ r: 4, stroke: "var(--surface-1)", strokeWidth: 2 }} />
            <ReferenceLine x={d.reducao_pct} stroke="var(--text-primary)" strokeDasharray="3 3"
              label={{ value: `${n(d.peoes_dia)} por dia`, position: "top", fill: "var(--text-primary)", fontSize: 12 }} />
          </ComposedChart>
        </ResponsiveContainer>
      </figure>
      <p className="nota">
        O cruzamento tem semáforos com botão de peões em todos os vértices. Cálculo direto sobre {n(hoje.n)} esperas
        medidas: a espera de quem hoje espera mais de 5 s escala com o tempo de resposta ao botão; os outros passam como
        hoje. Os tempos do semáforo não foram cronometrados: o atraso automóvel é a fórmula de Webster com o vermelho
        estimado a partir das esperas, por isso leva a etiqueta <span className="tag pressuposto">pressuposto</span>.
      </p>
    </div>
  );
}
