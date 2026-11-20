import { n } from "./util.js";

/** Tabela ordenada; a barra fina dá a magnitude, o número fica em tinta de texto. */
export default function Ranking({ linhas, coluna, notaBanda, selecionado, aoEscolher }) {
  const maximo = Math.max(...linhas.filter((x) => x.posicao).map((x) => x.valor), 1);
  return (
    <div className="ranking">
      <table>
        <thead>
          <tr>
            <th className="num">#</th><th>Local</th><th>{coluna}</th>
            <th className="num">Banda</th><th className="num">n</th><th className="num">Sem medição</th>
          </tr>
        </thead>
        <tbody>
          {linhas.map((x) => (
            <tr key={x.local} tabIndex={0} title="Ver no mapa"
              className={(x.posicao ? "" : "fora ") + (selecionado === x.local ? "escolhida" : "")}
              onClick={() => aoEscolher(x)} onKeyDown={(e) => e.key === "Enter" && aoEscolher(x)}>
              <td className="num">{x.posicao ?? "—"}</td>
              <td>
                {x.local.replace(" — None", "")}
                {x.tipo === "cruzamento" && <span className="tag">cruzamento</span>}
                {x.tipo === "rua_30" && <span className="tag">rua inteira</span>}
                {!x.posicao && <small>{x.avisos[0]}</small>}
              </td>
              <td>
                <div className="valor">
                  <b>{n(x.valor)}</b>
                  <span className="barra"><i style={{ width: `${Math.min(100, (100 * x.valor) / maximo)}%` }} /></span>
                </div>
              </td>
              <td className="num">{x.banda ? `${n(x.banda[0])} – ${n(x.banda[1])}` : "—"}</td>
              <td className="num">{n(x.n)}</td>
              <td className="num">{x.nulos === null ? "—" : `${n(x.nulos)}%`}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="nota">{notaBanda}. Clicar numa linha mostra o local no mapa. Tudo <span className="tag">medido</span></p>
    </div>
  );
}
