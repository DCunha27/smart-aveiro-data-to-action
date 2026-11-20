import { useEffect, useRef } from "react";
import * as maplibregl from "maplibre-gl";   // a versão 6 só tem exportações com nome
import urlDoWorker from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { cor, manterEnquadrado, n } from "./util.js";

maplibregl.setWorkerUrl(urlDoWorker);   // o Vite não copia o worker sozinho para dist/

const CAIXA = [[-8.661, 40.626], [-8.639, 40.646]];   // o corredor denso

/** Mapa de confiança: sem mosaicos externos, só a rede de referência do ATCLL. */
export default function Mapa({ rede, pontos, foco }) {
  const caixa = useRef(null);
  const mapa = useRef(null);

  useEffect(() => {
    const m = new maplibregl.Map({
      container: caixa.current,
      style: { version: 8, sources: {}, layers: [{ id: "fundo", type: "background", paint: { "background-color": cor("--surface-1") } }] },
      bounds: CAIXA, fitBoundsOptions: { padding: 24 }, attributionControl: false, dragRotate: false,
    });
    mapa.current = m;
    caixa.current.__mapa = m;              // para inspeção na consola
    const desligar = manterEnquadrado(m, caixa.current, CAIXA);
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    const dica = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 10 });

    m.on("load", () => {
      m.addSource("rede", { type: "geojson", data: rede });
      m.addSource("pontos", {
        type: "geojson",
        data: { type: "FeatureCollection", features: pontos.map((p) => ({
          type: "Feature", geometry: { type: "Point", coordinates: p.coordenadas }, properties: p })) },
      });
      const medido = ["==", ["get", "cobertura"], "medido"];
      m.addLayer({ id: "sem-dados", type: "line", source: "rede", filter: ["!", medido],
        paint: { "line-color": cor("--mapa-contexto"), "line-width": 1.2 } });
      m.addLayer({ id: "medido", type: "line", source: "rede", filter: ["all", medido, ["!=", ["get", "limite_kmh"], 30]],
        layout: { "line-cap": "round" }, paint: { "line-color": cor("--text-secondary"), "line-width": 2.5 } });
      m.addLayer({ id: "limite-30", type: "line", source: "rede", filter: ["all", medido, ["==", ["get", "limite_kmh"], 30]],
        layout: { "line-cap": "round" }, paint: { "line-color": cor("--series-2"), "line-width": 4 } });
      m.addLayer({ id: "pontos", type: "circle", source: "pontos",
        paint: {
          "circle-radius": 6,
          "circle-color": ["match", ["get", "tipo"], "parque", cor("--series-3"), cor("--series-1")],
          "circle-stroke-color": cor("--surface-1"), "circle-stroke-width": 2,
        } });

      const mostrar = (e, html) => {
        m.getCanvas().style.cursor = "pointer";
        dica.setLngLat(e.lngLat).setHTML(html).addTo(m);
      };
      const esconder = () => { m.getCanvas().style.cursor = ""; dica.remove(); };
      m.on("mousemove", "pontos", (e) => {
        const p = e.features[0].properties;
        mostrar(e, `<b>${p.local.replace(" — None", "")}</b><br>${n(p.valor)} ${p.unidade}`);
      });
      m.on("mouseleave", "pontos", esconder);
      for (const camada of ["medido", "limite-30"]) {
        m.on("mousemove", camada, (e) => {
          const p = e.features[0].properties;
          mostrar(e, `<b>${p.nome}</b><br>troço ${p.segmento.slice(-5)} · limite ${p.limite_kmh} km/h<br>` +
            `${n(p.observacoes)} travessias · ${p.fonte === "camara" ? "câmara" : p.fonte}`);
        });
        m.on("mouseleave", camada, esconder);
      }
    });
    return () => { desligar(); m.remove(); };
  }, [rede, pontos]);

  useEffect(() => {
    const m = mapa.current;
    if (!m || !foco) return;
    m.emFoco = true;                       // a partir daqui o enquadramento automático não se sobrepõe
    if (foco.centro) m.flyTo({ center: foco.centro, zoom: 17, duration: 800 });
    else {
      const b = foco.pontos.reduce((acc, p) => acc.extend(p), new maplibregl.LngLatBounds(foco.pontos[0], foco.pontos[0]));
      m.fitBounds(b, { padding: 80, maxZoom: 17, duration: 800 });
    }
  }, [foco]);

  return (
    <figure className="mapa">
      <div ref={caixa} className="tela" aria-label="Mapa da rede de segmentos com cobertura dos sensores" />
      <figcaption className="legenda">
        <span><i className="linha" style={{ background: "var(--text-secondary)" }} /> Troço medido (≥ 1 000 travessias)</span>
        <span><i className="linha grossa" style={{ background: "var(--series-2)" }} /> Troço medido com limite 30</span>
        <span><i className="linha fina" style={{ background: "var(--mapa-contexto)" }} /> Sem dados suficientes</span>
        <span><i className="ponto" style={{ background: "var(--series-1)" }} /> Passadeira</span>
        <span><i className="ponto" style={{ background: "var(--series-3)" }} /> Parque</span>
      </figcaption>
    </figure>
  );
}
