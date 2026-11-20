import { useEffect, useState } from "react";
import Central from "./cenas/Central.jsx";
import Diagnostico from "./cenas/Diagnostico.jsx";
import Remedio from "./cenas/Remedio.jsx";
import Prova from "./cenas/Prova.jsx";
import Velocidade from "./cenas/Velocidade.jsx";
import Remate from "./cenas/Remate.jsx";
import Painel from "./Painel.jsx";
import { obter } from "./util.js";

// O painel central abre a demonstração; as cinco cenas seguintes seguem o guião.
const CENAS = [
  { chave: "central", passo: "Painel", titulo: "Propostas de trânsito",
    sub: "O estado do corredor instrumentado de Aveiro a cada hora, e o que propomos mudar." },
  { chave: "diagnostico", passo: "Onde dói", titulo: "Todos os locais medidos, por ordem de gravidade" },
  { chave: "remedio", passo: "O remédio", titulo: "E se o semáforo respondesse mais depressa ao botão de peões?" },
  { chave: "prova", passo: "A prova", titulo: "Como sabemos que o número mexeu a sério?" },
  { chave: "velocidade", passo: "Velocidade", titulo: "Av. 25 de Abril, limite 30: quem passa acima?" },
  { chave: "remate", passo: "E se…?", titulo: "E se a Av. 25 de Abril fosse de sentido único, com ciclovia?" },
];

export default function App() {
  const [dados, setDados] = useState(null);
  const [erro, setErro] = useState(null);
  // O endereço guarda a cena (#cena=2), para se poder recarregar ou abrir diretamente numa cena.
  // "&auto" mostra a cena já com a ação feita (provas corridas, sentido único ligado).
  const inicio = new URLSearchParams(window.location.hash.slice(1));
  const [cena, setCena] = useState(Math.min(CENAS.length - 1, Math.max(0, Number(inicio.get("cena")) || 0)));
  const auto = inicio.has("auto");
  const [tema, setTema] = useState("escuro");
  const [ficha, setFicha] = useState(null);       // {titulo, url} da ficha aberta no painel lateral

  useEffect(() => {
    Promise.all([obter("/diagnosis"), obter("/network"), obter("/cases/P/grid"), obter("/pilot/provas"),
      obter("/cases/V"), obter("/traffic/hours"), obter("/cases/C").catch(() => null)])   // o caso C pode não estar calculado
      .then(([diagnostico, rede, grelha, provas, casoV, trafego, casoC]) =>
        setDados({ diagnostico, rede, grelha, provas, casoV, trafego, casoC }))
      .catch((e) => setErro(String(e)));
  }, []);

  useEffect(() => { document.body.dataset.tema = tema; }, [tema]);
  useEffect(() => { window.history.replaceState(null, "", `#cena=${cena}${auto ? "&auto" : ""}`); }, [cena]);

  // Setas do teclado mudam de cena (menos dentro de um cursor, que usa as setas).
  useEffect(() => {
    const tecla = (e) => {
      if (e.target.tagName === "INPUT" || ficha) { if (e.key === "Escape") setFicha(null); return; }
      if (e.key === "ArrowRight" || e.key === "PageDown") setCena((c) => Math.min(CENAS.length - 1, c + 1));
      if (e.key === "ArrowLeft" || e.key === "PageUp") setCena((c) => Math.max(0, c - 1));
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, [ficha]);

  if (erro) return <div className="viz-root" data-tema={tema}><p className="aguarda">Não foi possível ler a API: {erro}</p></div>;
  if (!dados) return <div className="viz-root" data-tema={tema}><p className="aguarda"><span className="roda" aria-hidden="true" /> A ler os sensores…</p></div>;

  const atual = CENAS[cena];
  const comum = { irPara: setCena, abrirFicha: setFicha, tema };
  return (
    <div className="viz-root" data-tema={tema}>
      <header className="barra">
        <div className="marca-projeto">
          <span className="logo" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              <path d="M9 3L5 21M15 3l4 18M12 5v3M12 11v3M12 17v3" />
            </svg>
          </span>
          <div><b>AKATON FC</b><span>Do diagnóstico ao piloto</span></div>
        </div>
        <nav className="passos" aria-label="Cenas da demonstração">
          {CENAS.map((c, i) => (
            <button key={c.chave} className={i === cena ? "ativo" : i < cena ? "feito" : ""}
              aria-current={i === cena ? "step" : undefined} onClick={() => setCena(i)}>
              <i>{i === 0 ? "⌂" : i}</i>{c.passo}
            </button>
          ))}
        </nav>
        <span className="selo"><i /> Dados medidos · 3–10 nov 2026</span>
        <button className="icone" onClick={() => setTema(tema === "escuro" ? "claro" : "escuro")}
          aria-label={tema === "escuro" ? "Mudar para tema claro" : "Mudar para tema escuro"} title="Mudar de tema">
          {tema === "escuro" ? "☀" : "☾"}
        </button>
      </header>

      <main className="cena" key={atual.chave}>
        <div className="titulo-cena">
          <h1>{atual.titulo}</h1>
          {atual.sub && <p>{atual.sub}</p>}
        </div>
        {atual.chave === "central" && <Central trafego={dados.trafego} rede={dados.rede} diagnostico={dados.diagnostico}
          grelha={dados.grelha} casoV={dados.casoV} casoC={dados.casoC} {...comum} />}
        {atual.chave === "diagnostico" && <Diagnostico diagnostico={dados.diagnostico} rede={dados.rede} {...comum} />}
        {atual.chave === "remedio" && <Remedio grelha={dados.grelha} {...comum} />}
        {atual.chave === "prova" && <Prova provas={dados.provas} auto={auto} {...comum} />}
        {atual.chave === "velocidade" && <Velocidade caso={dados.casoV} {...comum} />}
        {atual.chave === "remate" && (dados.casoC
          ? <Remate caso={dados.casoC} rede={dados.rede} auto={auto} {...comum} />
          : <p className="aguarda">Caso C por calcular: <code>python -m run.sumo_c</code>.</p>)}
      </main>

      <footer className="rodape">
        <button className="seguinte secundario" disabled={cena === 0} onClick={() => setCena(cena - 1)}>← Anterior</button>
        <p>Dados do ATCLL, 3 a 10 de novembro de 2026 · modelo de um corredor, não um gémeo digital da cidade</p>
        <button className="seguinte" disabled={cena === CENAS.length - 1} onClick={() => setCena(cena + 1)}>
          {cena < CENAS.length - 1 ? `${CENAS[cena + 1].passo} →` : "Fim"}
        </button>
      </footer>

      {ficha && <Painel {...ficha} fechar={() => setFicha(null)} />}
    </div>
  );
}
