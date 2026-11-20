import { useMemo, useState } from "react";
import Mapa from "../Mapa.jsx";
import { Numero, n } from "../util.js";

const LISTAS = [
  { chave: "passadeiras", titulo: "Passadeiras" },
  { chave: "velocidade", titulo: "Limite 30" },
  { chave: "parques", titulo: "Parques" },
];
const nome = (x) => x.local.replace(" — None", "");

/** O que o cartão de destaque diz de cada tipo de local. */
function leitura(x) {
  const d = x.detalhe;
  if (x.tipo === "parque") return {
    valor: x.valor, sufixo: "%", frase: "de ocupação no pico",
    notas: [`${n(x.banda[0])}% a ${n(x.banda[1])}% conforme a afinação do sensor`, `${n(d.lugares)} lugares`,
      d.lugares_acima_da_necessidade ? `${n(d.lugares_acima_da_necessidade)} acima da necessidade` : "sem folga"],
  };
  if (x.tipo === "troco_30" || x.tipo === "rua_30") return {
    valor: x.valor, sufixo: "", frase: "passagens por dia acima de 30 km/h",
    notas: [`${n(d.pct_acima_30)}% das passagens`, `de madrugada ${n(d.pct_acima_39_madrugada)}% acima de 39 km/h`,
      `${n(x.n)} travessias medidas`],
  };
  return {
    valor: x.valor, sufixo: "", frase: "peões por dia esperam mais de 30 s",
    notas: [`até ${n(Math.round(x.banda?.[1] ?? x.valor))} se os não medidos esperam igual`, `${n(x.n)} esperas medidas`,
      `${n(x.nulos)}% das travessias sem medição`],
  };
}

export default function Diagnostico({ diagnostico, rede, irPara, abrirFicha }) {
  const [lista, setLista] = useState("passadeiras");
  const [escolhido, setEscolhido] = useState(diagnostico.passadeiras[0]);
  const [foco, setFoco] = useState(null);

  // Uma marca por passadeira (as de um cruzamento ficam juntas na marca do cruzamento) e por parque.
  const marcas = useMemo(() => {
    const pass = diagnostico.passadeiras;
    const emCruzamento = new Set(pass.filter((x) => x.tipo === "cruzamento").flatMap((x) => x.passadeiras));
    const visiveis = pass.filter((x) => x.detalhe.coordenadas && !(x.tipo === "passadeira" && emCruzamento.has(x.passadeiras[0])));
    const maximo = Math.max(...visiveis.map((x) => x.valor), 1);
    return [
      ...visiveis.map((x) => ({ id: x.local, grupo: "passadeiras", tipo: "peao", coordenadas: x.detalhe.coordenadas,
        tamanho: 12 + 40 * Math.sqrt(x.valor / maximo), pulsa: x.valor >= 20, linha: x })),
      ...diagnostico.parques.filter((x) => x.detalhe.coordenadas).map((x) => ({ id: x.local, grupo: "parques", tipo: "parque",
        coordenadas: x.detalhe.coordenadas, tamanho: 12 + 0.26 * x.valor, pulsa: false, linha: x })),
    ];
  }, [diagnostico]);

  function escolher(x) {
    setEscolhido(x);
    setLista(x.tipo === "parque" ? "parques" : x.tipo.endsWith("_30") ? "velocidade" : "passadeiras");
    if (x.detalhe?.coordenadas) return setFoco({ centro: x.detalhe.coordenadas });
    const trocos = rede.features.filter((f) => (x.segmento ? f.properties.segmento === x.segmento
      : f.properties.nome === x.local && f.properties.limite_kmh === 30));
    const pts = trocos.flatMap((f) => f.geometry.coordinates);
    if (pts.length) setFoco({ pontos: pts });
  }

  function mudarLista(chave) {
    setLista(chave);
    escolher(diagnostico[chave][0]);
  }

  const linhas = diagnostico[lista];
  const maximo = Math.max(...linhas.filter((x) => x.posicao).map((x) => x.valor), 1);
  const l = leitura(escolhido);
  const eCasoP = escolhido.tipo === "cruzamento" || ["0011", "0012"].includes(escolhido.passadeiras?.[0]);
  const eCasoV = escolhido.tipo.endsWith("_30") && escolhido.local.startsWith("Avenida 25 de Abril");

  return (
    <div className="palco">
      <Mapa rede={rede} marcas={marcas} selecionado={escolhido.local} grupo={lista} foco={foco} aoEscolher={escolher} />

      <aside className="lado">
        <div className="segmentos" role="tablist">
          {LISTAS.map((x) => (
            <button key={x.chave} role="tab" aria-selected={x.chave === lista} className={x.chave === lista ? "ativo" : ""}
              onClick={() => mudarLista(x.chave)}>{x.titulo}</button>
          ))}
        </div>

        <section className="destaque" key={escolhido.local}>
          <p className="onde">{escolhido.posicao ? `N.º ${escolhido.posicao}` : "Fora do ranking"} · {nome(escolhido)}</p>
          <p className="grande"><Numero valor={Math.round(l.valor)} />{l.sufixo}</p>
          <p className="frase">{l.frase} <span className="tag">{escolhido.proveniencia}</span></p>
          <ul className="notas">{l.notas.map((t) => <li key={t}>{t}</li>)}</ul>
          {!escolhido.posicao && <p className="aviso-linha">{escolhido.avisos[0]}</p>}
          {eCasoP && <button className="acao" onClick={() => irPara(1)}>Ver o remédio →</button>}
          {eCasoV && <button className="acao" onClick={() => irPara(3)}>Ver a velocidade →</button>}
          {escolhido.tipo === "parque" && (
            <button className="acao secundario" onClick={() => abrirFicha({ titulo: "Ficha — estacionamento", url: "/sheet/E" })}>
              Abrir a ficha do estacionamento
            </button>)}
        </section>

        <ol className="lista">
          {linhas.map((x) => (
            <li key={x.local}>
              <button className={(x.local === escolhido.local ? "escolhida " : "") + (x.posicao ? "" : "fora")} onClick={() => escolher(x)}>
                <span className="pos">{x.posicao ?? "—"}</span>
                <span className="nome">{nome(x)}{x.tipo === "cruzamento" && <i className="tag">cruzamento</i>}
                  {x.tipo === "rua_30" && <i className="tag">rua inteira</i>}</span>
                <span className="barra-mini"><i style={{ width: `${Math.min(100, (100 * x.valor) / maximo)}%` }} /></span>
                <b>{n(Math.round(x.valor))}</b>
              </button>
            </li>
          ))}
        </ol>
      </aside>
    </div>
  );
}
