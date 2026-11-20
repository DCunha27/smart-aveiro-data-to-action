import { useEffect, useState } from "react";
import Diagnostico from "./cenas/Diagnostico.jsx";
import Remedio from "./cenas/Remedio.jsx";
import Prova from "./cenas/Prova.jsx";
import Velocidade from "./cenas/Velocidade.jsx";
import Remate from "./cenas/Remate.jsx";
import Painel from "./Painel.jsx";
import { obter } from "./util.js";

// As cinco cenas seguem o guião da demonstração.
const CENAS = [
  { chave: "diagnostico", passo: "Onde dói", titulo: "Todos os locais medidos, por ordem de gravidade" },
  { chave: "remedio", passo: "O remédio", titulo: "E se o semáforo respondesse mais depressa ao botão de peões?" },
  { chave: "prova", passo: "A prova", titulo: "Como sabemos que o número mexeu a sério?" },
  { chave: "velocidade", passo: "Velocidade", titulo: "Av. 25 de Abril, limite 30: quem passa acima?" },
  { chave: "remate", passo: "E se…?", titulo: "E se a Av. 25 de Abril fosse de sentido único, com ciclovia?" },
];

export default function App() {
  const [dados, setDados] = useState(null);
  const [erro, setErro] = useState(null);
  const [cena, setCena] = useState(0);
  const [tema, setTema] = useState("escuro");
  const [ficha, setFicha] = useState(null);       // {titulo, url} da ficha aberta no painel

  useEffect(() => {
    Promise.all([obter("/diagnosis"), obter("/network"), obter("/cases/P/grid"), obter("/pilot/provas"),
      obter("/cases/V"), obter("/cases/C").catch(() => null)])   // o caso C pode ainda não estar calculado
      .then(([diagnostico, rede, grelha, provas, casoV, casoC]) => setDados({ diagnostico, rede, grelha, provas, casoV, casoC }))
      .catch((e) => setErro(String(e)));
  }, []);

  useEffect(() => { document.body.dataset.tema = tema; }, [tema]);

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
          <b>AKATON FC</b>
          <span>Do diagnóstico ao piloto</span>
        </div>
        <nav className="passos" aria-label="Cenas da demonstração">
          {CENAS.map((c, i) => (
            <button key={c.chave} className={i === cena ? "ativo" : i < cena ? "feito" : ""}
              aria-current={i === cena ? "step" : undefined} onClick={() => setCena(i)}>
              <i>{i + 1}</i>{c.passo}
            </button>
          ))}
        </nav>
        <button className="icone" onClick={() => setTema(tema === "escuro" ? "claro" : "escuro")}
          aria-label={tema === "escuro" ? "Mudar para tema claro" : "Mudar para tema escuro"} title="Mudar de tema">
          {tema === "escuro" ? "☀" : "☾"}
        </button>
      </header>

      <main className="cena" key={atual.chave}>
        <h1>{atual.titulo}</h1>
        {atual.chave === "diagnostico" && <Diagnostico diagnostico={dados.diagnostico} rede={dados.rede} {...comum} />}
        {atual.chave === "remedio" && <Remedio grelha={dados.grelha} {...comum} />}
        {atual.chave === "prova" && <Prova provas={dados.provas} {...comum} />}
        {atual.chave === "velocidade" && <Velocidade caso={dados.casoV} {...comum} />}
        {atual.chave === "remate" && (dados.casoC
          ? <Remate caso={dados.casoC} rede={dados.rede} {...comum} />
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
