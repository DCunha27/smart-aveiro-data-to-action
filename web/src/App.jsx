import { useEffect, useMemo, useState } from "react";
import Ranking from "./Ranking.jsx";
import Mapa from "./Mapa.jsx";
import CasoP from "./CasoP.jsx";
import Monitor from "./Monitor.jsx";
import { obter } from "./util.js";

const LISTAS = [
  { chave: "passadeiras", titulo: "Passadeiras", coluna: "Peões/dia com espera > 30 s", banda: "Banda: só medidos → se os não medidos esperam igual" },
  { chave: "velocidade", titulo: "Limite 30", coluna: "Passagens/dia acima de 30 km/h", banda: "Banda: % acima de 30 km/h, mínimo e máximo entre dias" },
  { chave: "parques", titulo: "Parques", coluna: "Pico de ocupação (%)", banda: "Banda: pico nas 9 afinações do sensor" },
];

export default function App() {
  const [dados, setDados] = useState(null);
  const [erro, setErro] = useState(null);
  const [lista, setLista] = useState("passadeiras");
  const [foco, setFoco] = useState(null);

  useEffect(() => {
    Promise.all([obter("/diagnosis"), obter("/network"), obter("/cases/P/grid"), obter("/pilot/provas")])
      .then(([diagnostico, rede, grelha, provas]) => setDados({ diagnostico, rede, grelha, provas }))
      .catch((e) => setErro(String(e)));
  }, []);

  // Pontos do mapa: passadeiras (sem o agregado do cruzamento) e parques.
  const pontos = useMemo(() => {
    if (!dados) return [];
    const { passadeiras, parques } = dados.diagnostico;
    return [...passadeiras.filter((x) => x.tipo === "passadeira"), ...parques]
      .filter((x) => x.detalhe.coordenadas)
      .map((x) => ({ tipo: x.tipo, local: x.local, valor: x.valor, unidade: x.unidade, coordenadas: x.detalhe.coordenadas }));
  }, [dados]);

  function focar(linha) {
    if (linha.detalhe?.coordenadas) return setFoco({ centro: linha.detalhe.coordenadas, local: linha.local });
    const troços = dados.rede.features.filter((f) =>
      linha.segmento ? f.properties.segmento === linha.segmento
        : f.properties.nome === linha.local && f.properties.limite_kmh === 30);
    const pts = troços.flatMap((f) => f.geometry.coordinates);
    if (pts.length) setFoco({ pontos: pts, local: linha.local });
  }

  if (erro) return <main className="viz-root"><p className="erro">Não foi possível ler a API: {erro}</p></main>;
  if (!dados) return <main className="viz-root"><p className="nota">A carregar…</p></main>;

  const atual = LISTAS.find((l) => l.chave === lista);
  return (
    <main className="viz-root">
      <header className="topo">
        <p className="sobre">AKATON FC · Smart Aveiro: From Data to Action</p>
        <h1>Do diagnóstico ao piloto</h1>
        <p className="pitch">O vosso dashboard já mostra onde dói. Falta o remédio, o custo e a prova de que resultou.</p>
      </header>

      <section>
        <h2>1. Diagnóstico — todos os locais medidos, por ordem</h2>
        <div className="grelha-2">
          <div>
            <div className="separadores" role="tablist">
              {LISTAS.map((l) => (
                <button key={l.chave} role="tab" aria-selected={l.chave === lista}
                  className={l.chave === lista ? "ativo" : ""} onClick={() => setLista(l.chave)}>
                  {l.titulo} <span>{dados.diagnostico[l.chave].length}</span>
                </button>
              ))}
            </div>
            <Ranking linhas={dados.diagnostico[lista]} coluna={atual.coluna} notaBanda={atual.banda}
              selecionado={foco?.local} aoEscolher={focar} />
          </div>
          <Mapa rede={dados.rede} pontos={pontos} foco={foco} />
        </div>
      </section>

      <section>
        <h2>2. Remédio — responder mais depressa ao botão de peões no cruzamento Av. de Araújo e Silva × Av. Artur Ravara</h2>
        <CasoP grelha={dados.grelha} />
      </section>

      <section>
        <h2>3. Prova — o monitor de piloto diz se o número mexeu</h2>
        <Monitor provas={dados.provas} />
      </section>

      <footer>
        <p><b>Fichas de decisão:</b> <a href="/sheet/P" target="_blank">espera pedonal</a> ·{" "}
          <a href="/sheet/V" target="_blank">velocidade na Av. 25 de Abril</a> ·{" "}
          <a href="/sheet/E" target="_blank">estacionamento</a></p>
        <p className="nota"><b>Etiquetas:</b>{" "}
          {Object.entries(dados.diagnostico.glossario).map(([k, v]) => `${k} = ${v}`).join("; ")}.
          Dados do ATCLL de 3 a 10 de novembro de 2026. É um modelo de um corredor, não um gémeo digital da cidade.</p>
      </footer>
    </main>
  );
}
