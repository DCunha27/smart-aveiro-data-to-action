import { useEffect, useRef, useState } from "react";
import { Numero, n } from "../util.js";

const PROVAS = [
  { chave: "P_placebo", titulo: "Espera pedonal", subtitulo: "Placebo",
    oque: "Comparamos as duas metades da semana. Ninguém mexeu em nada.",
    leitura: "O indicador é estável: quatro semanas de piloto detetam cerca de 1 ponto." },
  { chave: "P_efeito_injetado", titulo: "Espera pedonal", subtitulo: "Efeito injetado",
    oque: "As mesmas metades, mas à segunda tirámos o efeito mínimo que prometemos detetar.",
    leitura: "Quando o número mexe desse tamanho, o monitor vê." },
  { chave: "V_placebo", titulo: "Velocidade de madrugada", subtitulo: "Placebo",
    oque: "As duas metades da semana, sem intervenção. Passagens acima de 39 km/h, 0–6h.",
    leitura: "Dispara sozinho: o indicador é ruidoso. Por isso o piloto de velocidade pede 4 semanas de base e uma rua de controlo." },
];
const DURACAO_MS = 1400;

function Cartao({ p, info, sinal, ordem }) {
  const [fase, setFase] = useState(0);            // 0 parado · 1 a medir · 2 veredicto
  const relogios = useRef([]);
  const mexeu = p.veredicto === "mexeu";
  const dif = Math.abs(p.diferenca_pontos);
  const escala = Math.max(dif, p.limiar_pontos) * 1.2;

  function correr(atraso = 0) {
    relogios.current.forEach(clearTimeout);
    setFase(0);
    relogios.current = [setTimeout(() => setFase(1), atraso + 30), setTimeout(() => setFase(2), atraso + 30 + DURACAO_MS)];
  }
  useEffect(() => { if (sinal > 0) correr(ordem * 600); }, [sinal]);          // "correr as três"
  useEffect(() => () => relogios.current.forEach(clearTimeout), []);

  return (
    <article className={"prova fase-" + fase}>
      <p className="onde">{info.subtitulo}</p>
      <h2>{info.titulo}</h2>
      <p className="nota">{info.oque}</p>

      <div className="antes-depois">
        <div><span>Antes</span><b>{n(p.antes.valor)}%</b><small>n = {n(p.antes.n)}</small></div>
        <i aria-hidden="true">→</i>
        <div><span>Depois</span>
          {/* o número existe sempre, para contar a partir do valor de antes quando a prova arranca */}
          <b>{fase === 0 && "?"}<span hidden={fase === 0}>
            <Numero valor={fase === 0 ? p.antes.valor : p.depois.valor} casas={1} ms={DURACAO_MS} />%</span></b>
          <small>n = {n(p.depois.n)}</small></div>
      </div>

      <div className="regua">
        <span className="pista"><i style={{ width: fase === 0 ? "0%" : `${(100 * dif) / escala}%` }} />
          <em style={{ left: `${(100 * p.limiar_pontos) / escala}%` }} /></span>
        <small>Diferença {fase === 0 ? "—" : `${n(dif)} pontos`} · a linha marca o limiar de ruído: {n(p.limiar_pontos)} pontos</small>
      </div>

      {fase === 2
        ? <p className={"carimbo " + (mexeu ? "mexeu" : "")}><span aria-hidden="true">{mexeu ? "▲" : "■"}</span> {mexeu ? "Mexeu" : "Não mexeu"}</p>
        : <button className="acao" disabled={fase === 1} onClick={() => correr()}>{fase === 1 ? "A medir…" : "Correr a prova"}</button>}
      {fase === 2 && <p className="leitura">{info.leitura} <button className="ligacao" onClick={() => correr()}>Repetir</button></p>}
    </article>
  );
}

/** Três provas do monitor de piloto. Cada uma só mostra o veredicto depois de se carregar no botão. */
export default function Prova({ provas, auto }) {
  const [sinal, setSinal] = useState(auto ? 1 : 0);
  return (
    <div>
      <div className="linha-acoes">
        <p className="nota">O monitor compara o mesmo indicador em dois períodos, nos mesmos sensores, e diz se a diferença passa o ruído.</p>
        <button className="acao" onClick={() => setSinal(sinal + 1)}>Correr as três provas</button>
      </div>
      <div className="provas">
        {PROVAS.map((info, k) => <Cartao key={info.chave} p={provas[info.chave]} info={info} sinal={sinal} ordem={k} />)}
      </div>
    </div>
  );
}
