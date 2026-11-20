import { useEffect, useRef } from "react";
import * as maplibregl from "maplibre-gl";
import { cor, manterEnquadrado, n } from "./util.js";

const CAIXA = [[-8.661, 40.626], [-8.639, 40.646]];

/** Uma classe por aresta: fechada, sobe, desce ou dentro do ruído. A cor só aparece acima do ruído. */
function classe(a) {
  if (a.fechada) return "fechada";
  if (!a.acima_do_ruido) return "ruido";
  return a.fluxo_cenario > a.fluxo_base ? "sobe" : "desce";
}

function MapaDesvios({ rede, arestas }) {
  const caixa = useRef(null);
  useEffect(() => {
    const m = new maplibregl.Map({
      container: caixa.current,
      style: { version: 8, sources: {}, layers: [{ id: "fundo", type: "background", paint: { "background-color": cor("--surface-1") } }] },
      bounds: CAIXA, fitBoundsOptions: { padding: 24 }, attributionControl: false, dragRotate: false,
    });
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    const desligar = manterEnquadrado(m, caixa.current, CAIXA);
    const dica = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 10 });
    m.on("load", () => {
      m.addSource("rede", { type: "geojson", data: rede });
      m.addSource("arestas", {
        type: "geojson",
        data: { type: "FeatureCollection", features: arestas.map((a) => ({
          type: "Feature", geometry: { type: "LineString", coordinates: a.geometria },
          properties: { ...a, geometria: undefined, banda: a.banda.join(" a "), classe: classe(a),
                        variacao: Math.abs(a.fluxo_cenario - a.fluxo_base) } })) },
      });
      // Tudo o que não tem resultado fica a cinzento claro: é o que o modelo não vê.
      m.addLayer({ id: "contexto", type: "line", source: "rede", paint: { "line-color": cor("--mapa-contexto"), "line-width": 1.2 } });
      m.addLayer({ id: "ruido", type: "line", source: "arestas", filter: ["==", ["get", "classe"], "ruido"],
        layout: { "line-cap": "round" }, paint: { "line-color": cor("--axis"), "line-width": 2.5 } });
      // A largura cresce com a variação em veíc/h; a cor diz o sentido da variação.
      const largura = ["interpolate", ["linear"], ["get", "variacao"], 50, 2.5, 400, 8];
      for (const [id, c] of [["desce", "--series-1"], ["sobe", "--sobe"]]) {
        m.addLayer({ id, type: "line", source: "arestas", filter: ["==", ["get", "classe"], id],
          layout: { "line-cap": "round" }, paint: { "line-color": cor(c), "line-width": largura } });
      }
      m.addLayer({ id: "fechada", type: "line", source: "arestas", filter: ["==", ["get", "classe"], "fechada"],
        paint: { "line-color": cor("--text-primary"), "line-width": 3, "line-dasharray": [1.5, 1.5] } });
      for (const camada of ["ruido", "desce", "sobe", "fechada"]) {
        m.on("mousemove", camada, (e) => {
          const a = e.features[0].properties;
          m.getCanvas().style.cursor = "pointer";
          dica.setLngLat(e.lngLat).setHTML(
            `<b>${a.rua}</b>${a.fechada ? " · sentido fechado" : ""}<br>` +
            `${n(a.fluxo_base)} → ${n(a.fluxo_cenario)} veíc/h (banda ${a.banda})<br>` +
            `ruído ±${n(a.ruido)} · ${a.cobertura === "calibrado" ? "aresta com sensor" : "aresta sem sensor"}`).addTo(m);
        });
        m.on("mouseleave", camada, () => { m.getCanvas().style.cursor = ""; dica.remove(); });
      }
    });
    return () => { desligar(); m.remove(); };
  }, [rede, arestas]);

  return (
    <figure className="mapa fixo">
      <div ref={caixa} className="tela" aria-label="Mapa das variações de fluxo com o sentido único" />
      <figcaption className="legenda">
        <span><i className="linha grossa" style={{ background: "var(--sobe)" }} /> Mais tráfego</span>
        <span><i className="linha grossa" style={{ background: "var(--series-1)" }} /> Menos tráfego</span>
        <span><i className="linha tracejada" /> Sentido fechado</span>
        <span><i className="linha" style={{ background: "var(--axis)" }} /> Dentro do ruído</span>
        <span><i className="linha fina" style={{ background: "var(--mapa-contexto)" }} /> Sem resultado</span>
        <span>Largura = variação em veíc/h</span>
      </figcaption>
    </figure>
  );
}

/** Caso C: para onde vai o tráfego se a avenida passar a sentido único. Sai sempre com a etiqueta de validação. */
export default function CasoC({ caso, rede }) {
  const k = Object.fromEntries(caso.kpis.map((x) => [x.nome, x]));
  const ruas = caso.kpis.filter((x) => x.nome.startsWith("fluxo: "));
  const validado = caso.validacao === "passou";
  const tempo = k.tempo_medio_de_viagem;

  return (
    <div>
      <p className={"estado " + (validado ? "" : "aviso")}>
        <b><span aria-hidden="true">{validado ? "✓" : "⚠"}</span> {validado ? "Modelo validado" : "Modelo ilustrativo"}</b>{" "}
        {caso.avisos[0].replace(/^(ILUSTRATIVO|VALIDADO): /, "")}.
        {!validado && " Enquanto não passar, a recomendação é manter os dois sentidos com a acalmia do caso V."}
      </p>
      <div className="grelha-2">
        <div>
          <div className="mosaicos dois">
            <div className="mosaico"><p>Veículos por hora no sentido que fecha</p><strong>{n(k.veic_h_no_sentido_fechado.base)}</strong>
              <span>17–18h, dia útil</span><span className="tag">{k.veic_h_no_sentido_fechado.proveniencia}</span></div>
            <div className="mosaico"><p>Tempo médio de viagem</p><strong>{n(tempo.cenario)} min</strong>
              <span>hoje {n(tempo.base)} min</span><span className="tag">simulado</span>
              <small>{tempo.acima_do_ruido ? "acima do ruído" : `dentro do ruído (±${n(tempo.ruido)} min)`}</small></div>
            <div className="mosaico"><p>Autocarros por hora no sentido fechado</p><strong>{n(caso.afetados.autocarros_veic_h)}</strong>
              <span>{n(caso.afetados.pesados_veic_h)} pesados por hora</span><span className="tag">medido</span></div>
            <div className="mosaico"><p>Arestas com sensor bem reproduzidas</p><strong>{n(k.pct_arestas_medidas_geh_menor_5.base)}%</strong>
              <span>GEH &lt; 5, de {n(k.pct_arestas_medidas_geh_menor_5.n)} arestas</span></div>
          </div>
          <div className="ranking">
            <table>
              <thead><tr><th>Ruas com maior variação</th><th className="num">Hoje</th><th className="num">Sentido único</th>
                <th className="num">Banda</th><th className="num">Ruído</th></tr></thead>
              <tbody>
                {ruas.map((x) => (
                  <tr key={x.nome} className="sem-clique">
                    <td>{x.nome.replace("fluxo: ", "")}<span className="tag">{x.proveniencia}</span></td>
                    <td className="num">{n(x.base)}</td>
                    <td className="num"><b>{n(x.cenario)}</b> <span aria-hidden="true">{x.cenario > x.base ? "▲" : "▼"}</span></td>
                    <td className="num">{n(x.banda[0])} – {n(x.banda[1])}</td>
                    <td className="num">±{n(x.ruido)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="nota">Veículos por hora na aresta mais afetada de cada rua, 17–18h. Banda = 3 níveis de procura × 3 sementes.{" "}
              <a href="/sheet/C" target="_blank">Abrir a ficha</a></p>
          </div>
        </div>
        <MapaDesvios rede={rede} arestas={caso.arestas} />
      </div>
    </div>
  );
}
