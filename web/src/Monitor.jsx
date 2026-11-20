import { n } from "./util.js";

const PROVAS = [
  { chave: "P_placebo", titulo: "Espera pedonal — placebo",
    oque: "As duas metades da semana, sem qualquer intervenção. Indicador: travessias com espera acima de 45 s.",
    leitura: "Não dispara: o indicador é estável e quatro semanas detetam cerca de 1 ponto." },
  { chave: "P_efeito_injetado", titulo: "Espera pedonal — efeito injetado",
    oque: "As mesmas metades, mas à segunda retirámos o efeito mínimo detetável desta comparação.",
    leitura: "Dispara: quando o número mexe do tamanho que prometemos detetar, o monitor vê." },
  { chave: "V_placebo", titulo: "Velocidade de madrugada — placebo",
    oque: "As duas metades da semana, sem intervenção. Indicador: passagens acima de 39 km/h entre as 0h e as 6h (radar).",
    leitura: "Dispara sem ninguém ter mexido: o indicador é ruidoso. Por isso o piloto de velocidade exige quatro semanas de linha de base e uma rua de controlo." },
];

/** As três provas do monitor de piloto. O veredicto vem com palavra e símbolo, nunca só com cor. */
export default function Monitor({ provas }) {
  return (
    <div className="provas">
      {PROVAS.map(({ chave, titulo, oque, leitura }) => {
        const p = provas[chave];
        const mexeu = p.veredicto === "mexeu";
        const largura = Math.max(Math.abs(p.diferenca_pontos), p.limiar_pontos) * 1.15;
        return (
          <article key={chave} className="prova">
            <h3>{titulo}</h3>
            <p className="nota">{oque}</p>
            <div className="antes-depois">
              <div><span>Antes</span><b>{n(p.antes.valor)}%</b><small>n = {n(p.antes.n)}</small></div>
              <div className="seta" aria-hidden="true">→</div>
              <div><span>Depois</span><b>{n(p.depois.valor)}%</b><small>n = {n(p.depois.n)}</small></div>
            </div>
            <div className="regua" title={`Diferença ${n(Math.abs(p.diferenca_pontos))} pontos; limiar ${n(p.limiar_pontos)} pontos`}>
              <span className="rotulo">Diferença: <b>{n(Math.abs(p.diferenca_pontos))} pontos</b> · limiar de ruído: {n(p.limiar_pontos)} pontos</span>
              <span className="pista">
                <i className="dif" style={{ width: `${(100 * Math.abs(p.diferenca_pontos)) / largura}%` }} />
                <i className="limiar" style={{ left: `${(100 * p.limiar_pontos) / largura}%` }} />
              </span>
            </div>
            <p className={"veredicto " + (mexeu ? "mexeu" : "")}>
              <span aria-hidden="true">{mexeu ? "▲" : "■"}</span> {mexeu ? "Mexeu" : "Não mexeu"}
            </p>
            <p>{leitura}</p>
          </article>
        );
      })}
    </div>
  );
}
