import { useMemo, useState } from "react";
import { Numero, n } from "../util.js";

const ATALHOS = [0, 25, 50, 70];      // reduções com botão próprio

/** Uma pessoa do pictograma. A cor muda com um pequeno atraso por posição, para se ver a onda. */
function Pessoa({ espera, ordem }) {
  return (
    <svg viewBox="0 0 12 18" className={espera ? "pessoa espera" : "pessoa livre"} style={{ transitionDelay: `${ordem * 5}ms` }} aria-hidden="true">
      <circle cx="6" cy="3.2" r="2.7" />
      <path d="M1.6 18v-7a4.4 4.4 0 0 1 8.8 0v7z" />
    </svg>
  );
}

function Medidor({ rotulo, hoje, agora, unidade, casas = 1, etiqueta, nota }) {
  const maximo = Math.max(hoje, agora) || 1;
  return (
    <div className="medidor">
      <p>{rotulo} <span className={"tag " + etiqueta}>{etiqueta}</span></p>
      <strong><Numero valor={agora} casas={casas} />{unidade}</strong>
      <span className="pista"><i style={{ width: `${(100 * agora) / maximo}%` }} /><em style={{ left: `${(100 * hoje) / maximo}%` }} /></span>
      <small>hoje {n(hoje)}{unidade}{nota ? ` · ${nota}` : ""}</small>
    </div>
  );
}

/** Momento interativo: o júri escolhe a redução e vê quantas pessoas deixam de esperar e quanto custa aos carros. */
export default function Remedio({ grelha, abrirFicha }) {
  const [i, setI] = useState(grelha.findIndex((g) => g.reducao_pct === 50));
  const hoje = grelha[0];
  const d = grelha[i];
  const pessoas = useMemo(() => Array.from({ length: hoje.peoes_dia }, (_, k) => k), [hoje]);
  const libertos = hoje.peoes_dia - d.peoes_dia;
  const escolher = (pct) => setI(grelha.findIndex((g) => g.reducao_pct === pct));

  return (
    <div className="palco remedio">
      <section className="pictograma">
        <p className="manchete">
          <b className="grande livre"><Numero valor={libertos} /></b>
          <span>pessoas por dia <b>deixam de esperar</b> mais de 30 s.<br />
            Ficam <b className="espera"><Numero valor={d.peoes_dia} /></b> das {n(hoje.peoes_dia)} de hoje.</span>
        </p>
        <div className="pessoas" role="img"
          aria-label={`${n(d.peoes_dia)} de ${n(hoje.peoes_dia)} pessoas por dia continuam a esperar mais de 30 segundos`}>
          {pessoas.map((k) => <Pessoa key={k} ordem={k} espera={k < d.peoes_dia} />)}
        </div>
        <p className="legenda">
          <span><i className="ponto" style={{ background: "var(--series-2)" }} /> Espera mais de 30 s</span>
          <span><i className="ponto" style={{ background: "var(--series-3)" }} /> Deixa de esperar</span>
          <span>Cada figura é uma pessoa por dia, das {n(hoje.n)} esperas medidas numa semana</span>
        </p>
      </section>

      <aside className="lado">
        <section className="comando">
          <label htmlFor="reducao">Tempo de resposta ao botão de peões</label>
          <p className="grande pequeno">{d.reducao_pct === 0 ? "como hoje" : `−${d.reducao_pct}%`}</p>
          <input id="reducao" type="range" min={0} max={grelha.length - 1} step={1} value={i}
            onChange={(e) => setI(Number(e.target.value))} />
          <div className="segmentos">
            {ATALHOS.map((pct) => (
              <button key={pct} className={d.reducao_pct === pct ? "ativo" : ""} onClick={() => escolher(pct)}>
                {pct === 0 ? "Hoje" : `−${pct}%`}
              </button>
            ))}
          </div>
        </section>

        <Medidor rotulo="Travessias com espera > 45 s" hoje={hoje.pct_45s} agora={d.pct_45s} unidade="%" etiqueta="medido" />
        <Medidor rotulo="Horas de espera por semana" hoje={hoje.horas_semana} agora={d.horas_semana} unidade=" h" etiqueta="medido" />
        <Medidor rotulo="Custo: atraso por automóvel, 17–18h" hoje={hoje.atraso_carro_s} agora={d.atraso_carro_s} unidade=" s"
          etiqueta="pressuposto" nota={`${n(d.atraso_carro_banda[0])} a ${n(d.atraso_carro_banda[1])} s conforme a procura`} />

        <button className="acao" onClick={() => abrirFicha({
          titulo: `Ficha — resposta ao botão ${d.reducao_pct === 0 ? "como hoje" : `−${d.reducao_pct}%`}`, url: `/sheet/P?fator=${d.fator}` })}>
          Gerar a ficha deste cenário
        </button>
        <p className="nota">Semáforos com botão em todos os vértices do cruzamento. A espera de quem hoje espera mais de 5 s
          escala com o tempo de resposta; os tempos do semáforo são estimados, não cronometrados.</p>
      </aside>
    </div>
  );
}
