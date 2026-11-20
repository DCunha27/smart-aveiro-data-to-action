import { useEffect, useRef, useState } from "react";
import { CAIXA, criarDica, criarMapa } from "../Mapa.jsx";
import { Numero, animar, cor, manterEnquadrado, n } from "../util.js";

/** Uma classe por aresta: fechada, sobe, desce ou dentro do ruído. A cor só aparece acima do ruído. */
function classe(a) {
  if (a.fechada) return "fechada";
  if (!a.acima_do_ruido) return "ruido";
  return a.fluxo_cenario > a.fluxo_base ? "sobe" : "desce";
}

/** Mapa de fluxos: a largura de cada rua é o tráfego. O parâmetro t vai de 0 (hoje) a 1 (sentido único). */
function MapaFluxos({ rede, arestas, modo }) {
  const caixa = useRef(null);
  const mapa = useRef(null);
  const t = useRef(modo === "cenario" ? 1 : 0);

  function pintar(m, v) {
    t.current = v;
    const largura = ["+", ["*", ["get", "wb"], 1 - v], ["*", ["get", "wc"], v]];
    m.setPaintProperty("fluxo", "line-width", largura);
    m.setPaintProperty("mudanca", "line-width", largura);
    m.setPaintProperty("mudanca", "line-opacity", v);
    m.setPaintProperty("fechada", "line-opacity", v);
  }

  useEffect(() => {
    const m = criarMapa(caixa.current);
    mapa.current = m;
    const desligar = manterEnquadrado(m, caixa.current, CAIXA);
    const dica = criarDica();
    const maximo = Math.max(...arestas.flatMap((a) => [a.fluxo_base, a.fluxo_cenario]), 1);
    const largura = (v) => 1 + 11 * Math.sqrt(v / maximo);
    m.on("load", () => {
      m.addSource("rede", { type: "geojson", data: rede });
      m.addSource("arestas", {
        type: "geojson",
        data: { type: "FeatureCollection", features: arestas.map((a) => ({
          type: "Feature", geometry: { type: "LineString", coordinates: a.geometria },
          properties: { rua: a.rua, base: a.fluxo_base, cenario: a.fluxo_cenario, banda: a.banda.join(" a "), ruido: a.ruido,
            cobertura: a.cobertura, fechada: a.fechada, classe: classe(a), wb: largura(a.fluxo_base), wc: largura(a.fluxo_cenario) } })) },
      });
      m.addLayer({ id: "contexto", type: "line", source: "rede", paint: { "line-color": cor("--mapa-contexto"), "line-width": 1.2 } });
      m.addLayer({ id: "fluxo", type: "line", source: "arestas", layout: { "line-cap": "round" },
        paint: { "line-color": cor("--text-secondary"), "line-width": 2 } });
      m.addLayer({ id: "mudanca", type: "line", source: "arestas", filter: ["in", ["get", "classe"], ["literal", ["sobe", "desce"]]],
        layout: { "line-cap": "round" },
        paint: { "line-color": ["match", ["get", "classe"], "sobe", cor("--sobe"), cor("--series-1")], "line-width": 2, "line-opacity": 0 } });
      m.addLayer({ id: "fechada", type: "line", source: "arestas", filter: ["==", ["get", "classe"], "fechada"],
        paint: { "line-color": cor("--text-primary"), "line-width": 3, "line-dasharray": [1.500, 1.500], "line-opacity": 0 } });
      m.on("mousemove", "fluxo", (e) => {
        const a = e.features[0].properties;
        m.getCanvas().style.cursor = "pointer";
        dica.setLngLat(e.lngLat).setHTML(`<b>${a.rua}</b>${a.fechada ? " · sentido que fecha" : ""}<br>` +
          `hoje ${n(a.base)} → sentido único ${n(a.cenario)} veíc/h<br>banda ${a.banda} · ruído ±${n(a.ruido)} · ` +
          `${a.cobertura === "calibrado" ? "com sensor" : "sem sensor"}`).addTo(m);
      });
      m.on("mouseleave", "fluxo", () => { m.getCanvas().style.cursor = ""; dica.remove(); });
      m.pronto = true;
      pintar(m, t.current);
    });
    return () => { desligar(); m.remove(); };
  }, [rede, arestas]);

  // O interruptor anima a passagem de um estado ao outro.
  useEffect(() => {
    const m = mapa.current;
    const alvo = modo === "cenario" ? 1 : 0;
    if (!m.pronto) { t.current = alvo; return undefined; }
    return animar(t.current, alvo, 900, (v) => pintar(m, v));
  }, [modo]);

  return (
    <figure className="mapa">
      <div ref={caixa} className="tela" aria-label="Mapa de fluxos: a largura de cada rua é o tráfego das 17 às 18 horas" />
      <figcaption className="legenda">
        <span>Largura = veículos por hora</span>
        <span><i className="linha grossa" style={{ background: "var(--sobe)" }} /> Mais tráfego</span>
        <span><i className="linha grossa" style={{ background: "var(--series-1)" }} /> Menos tráfego</span>
        <span><i className="linha tracejada" /> Sentido que fecha</span>
        <span><i className="linha" style={{ background: "var(--text-secondary)" }} /> Sem mudança acima do ruído</span>
      </figcaption>
    </figure>
  );
}

/** Caso C: um interruptor entre hoje e o sentido único. A etiqueta de validação fica sempre à vista. */
export default function Remate({ caso, rede, abrirFicha, auto }) {
  const [modo, setModo] = useState(auto ? "cenario" : "base");
  const cen = modo === "cenario";
  const k = Object.fromEntries(caso.kpis.map((x) => [x.nome, x]));
  const ruas = caso.kpis.filter((x) => x.nome.startsWith("fluxo: "));
  const maximo = Math.max(...ruas.flatMap((x) => [x.base, x.cenario]), 1);
  const validado = caso.validacao === "passou";
  const tempo = k.tempo_medio_de_viagem;
  const fechado = k.veic_h_no_sentido_fechado;

  return (
    <div className="palco remate">
      <MapaFluxos rede={rede} arestas={caso.arestas} modo={modo} />

      <aside className="lado">
        <div className="interruptor" role="group" aria-label="Estado da avenida">
          <button className={!cen ? "ativo" : ""} aria-pressed={!cen} onClick={() => setModo("base")}>Dois sentidos (hoje)</button>
          <button className={cen ? "ativo" : ""} aria-pressed={cen} onClick={() => setModo("cenario")}>Sentido único</button>
        </div>

        <p className={"estado " + (validado ? "" : "aviso")}>
          <b><span aria-hidden="true">{validado ? "✓" : "⚠"}</span> {validado ? "Modelo validado" : "Modelo ilustrativo"}</b>{" "}
          {validado ? "A validação rotativa passou." : `A validação não passou: GEH < 5 em ${n(k.pct_arestas_medidas_geh_menor_5.base)}% das arestas ` +
            "com sensor, e pior nas ruas que o modelo não viu. Recomendação: manter os dois sentidos com acalmia."}
        </p>

        <div className="medidores-2">
          <div className="medidor">
            <p>Veículos por hora no sentido que fecha</p>
            <strong><Numero valor={cen ? fechado.cenario : fechado.base} /></strong>
            <small>17–18h · {caso.afetados.autocarros_veic_h} autocarros e {n(caso.afetados.pesados_veic_h)} pesados por hora (medido)</small>
          </div>
          <div className="medidor">
            <p>Tempo médio de viagem <span className="tag">simulado</span></p>
            <strong><Numero valor={cen ? tempo.cenario : tempo.base} casas={1} /> min</strong>
            <small>{tempo.acima_do_ruido ? "muda acima do ruído" : `não muda: dentro do ruído (±${n(tempo.ruido)} min)`}</small>
          </div>
        </div>

        <section className="ruas">
          <p className="onde">Ruas com maior variação · veículos por hora</p>
          {ruas.map((x) => {
            const v = cen ? x.cenario : x.base;
            const sobe = x.cenario > x.base;
            return (
              <div key={x.nome} className="rua">
                <span className="nome">{x.nome.replace("fluxo: ", "")}</span>
                <span className="pista"><i className={cen ? (sobe ? "sobe" : "desce") : ""} style={{ width: `${(100 * v) / maximo}%` }} /></span>
                <b><Numero valor={v} /></b>
                <span className="seta" aria-hidden="true">{cen ? (sobe ? "▲" : "▼") : ""}</span>
              </div>
            );
          })}
        </section>
        <button className="acao secundario" onClick={() => abrirFicha({ titulo: "Ficha — sentido único na Av. 25 de Abril", url: "/sheet/C" })}>
          Abrir a ficha
        </button>
      </aside>
    </div>
  );
}
