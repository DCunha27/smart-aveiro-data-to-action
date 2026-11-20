import { useEffect, useRef } from "react";
import * as maplibregl from "maplibre-gl";   // a versão 6 só tem exportações com nome
import urlDoWorker from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { cor, manterEnquadrado, n } from "./util.js";

maplibregl.setWorkerUrl(urlDoWorker);   // o Vite não copia o worker sozinho para dist/

export const CAIXA = [[-8.661, 40.626], [-8.639, 40.646]];   // o corredor denso

/** Mapa vazio no tema atual, sem mosaicos externos: só a rede de referência do ATCLL. */
export function criarMapa(caixa) {
  const m = new maplibregl.Map({
    container: caixa,
    style: { version: 8, sources: {}, layers: [{ id: "fundo", type: "background", paint: { "background-color": cor("--surface-1") } }] },
    bounds: CAIXA, fitBoundsOptions: { padding: 32 }, attributionControl: false, dragRotate: false,
  });
  m.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
  caixa.__mapa = m;                      // para inspeção na consola
  return m;
}

export function criarDica() {
  return new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 12 });
}

/**
 * Mapa do diagnóstico: a rede com cobertura dos sensores e uma marca por local medido.
 * As marcas são botões HTML: crescem com o valor, as piores pulsam, e escolhem o local ao clicar.
 */
export default function Mapa({ rede, marcas, selecionado, grupo, foco, aoEscolher }) {
  const caixa = useRef(null);
  const mapa = useRef(null);
  const botoes = useRef(new Map());
  const escolher = useRef(aoEscolher);
  escolher.current = aoEscolher;

  useEffect(() => {
    const m = criarMapa(caixa.current);
    mapa.current = m;
    const desligar = manterEnquadrado(m, caixa.current, CAIXA);
    const dica = criarDica();

    botoes.current = new Map();
    for (const mk of marcas) {
      const el = document.createElement("button");       // o MapLibre posiciona este elemento
      el.className = "marca";
      el.setAttribute("aria-label", `${mk.linha.local}: ${n(mk.linha.valor)} ${mk.linha.unidade}`);
      const bolha = document.createElement("span");      // e este é o que se vê e se anima
      bolha.className = `bolha ${mk.tipo}${mk.pulsa ? " pulsa" : ""}`;
      bolha.style.setProperty("--d", `${mk.tamanho}px`);
      el.appendChild(bolha);
      el.addEventListener("click", (e) => { e.stopPropagation(); escolher.current(mk.linha); });
      el.addEventListener("mouseenter", () => dica.setLngLat(mk.coordenadas)
        .setHTML(`<b>${mk.linha.local.replace(" — None", "")}</b><br>${n(mk.linha.valor)} ${mk.linha.unidade}`).addTo(m));
      el.addEventListener("mouseleave", () => dica.remove());
      new maplibregl.Marker({ element: el }).setLngLat(mk.coordenadas).addTo(m);
      botoes.current.set(mk.id, { el, grupo: mk.grupo });
    }

    m.on("load", () => {
      m.addSource("rede", { type: "geojson", data: rede });
      const medido = ["==", ["get", "cobertura"], "medido"];
      m.addLayer({ id: "sem-dados", type: "line", source: "rede", filter: ["!", medido],
        paint: { "line-color": cor("--mapa-contexto"), "line-width": 1.2 } });
      m.addLayer({ id: "medido", type: "line", source: "rede", filter: ["all", medido, ["!=", ["get", "limite_kmh"], 30]],
        layout: { "line-cap": "round" }, paint: { "line-color": cor("--text-secondary"), "line-width": 2.5 } });
      m.addLayer({ id: "limite-30", type: "line", source: "rede", filter: ["all", medido, ["==", ["get", "limite_kmh"], 30]],
        layout: { "line-cap": "round" }, paint: { "line-color": cor("--series-2"), "line-width": 4.5 } });
      for (const camada of ["medido", "limite-30"]) {
        m.on("mousemove", camada, (e) => {
          const p = e.features[0].properties;
          m.getCanvas().style.cursor = "pointer";
          dica.setLngLat(e.lngLat).setHTML(`<b>${p.nome}</b><br>troço ${p.segmento.slice(-5)} · limite ${p.limite_kmh} km/h<br>` +
            `${n(p.observacoes)} travessias · ${p.fonte === "camara" ? "câmara" : p.fonte}`).addTo(m);
        });
        m.on("mouseleave", camada, () => { m.getCanvas().style.cursor = ""; dica.remove(); });
      }
      m.pronto = true;
      if (m.aoFicarPronto) m.aoFicarPronto();
    });
    return () => { desligar(); m.remove(); };
  }, [rede, marcas]);

  // Marca escolhida e grupo ativo: as marcas do outro grupo ficam discretas.
  useEffect(() => {
    botoes.current.forEach(({ el, grupo: g }, id) => {
      el.classList.toggle("escolhida", id === selecionado);
      el.classList.toggle("discreta", g !== grupo);
    });
    const m = mapa.current;
    const realcar = () => m.setPaintProperty("limite-30", "line-width", grupo === "velocidade" ? 7 : 4.5);
    if (m.pronto) realcar(); else m.aoFicarPronto = realcar;
  }, [selecionado, grupo, marcas]);

  useEffect(() => {
    const m = mapa.current;
    if (!m || !foco) return;
    m.emFoco = true;                       // a partir daqui o enquadramento automático não se sobrepõe
    if (foco.centro) m.flyTo({ center: foco.centro, zoom: 16.5, duration: 900 });
    else {
      const b = foco.pontos.reduce((acc, p) => acc.extend(p), new maplibregl.LngLatBounds(foco.pontos[0], foco.pontos[0]));
      m.fitBounds(b, { padding: 90, maxZoom: 17, duration: 900 });
    }
  }, [foco]);

  return (
    <figure className="mapa">
      <div ref={caixa} className="tela" aria-label="Mapa da rede com os locais medidos" />
      <figcaption className="legenda">
        <span><i className="ponto" style={{ background: "var(--series-1)" }} /> Passadeira (tamanho = peões por dia à espera)</span>
        <span><i className="ponto" style={{ background: "var(--series-3)" }} /> Parque (tamanho = ocupação no pico)</span>
        <span><i className="linha grossa" style={{ background: "var(--series-2)" }} /> Troço com limite 30</span>
        <span><i className="linha" style={{ background: "var(--text-secondary)" }} /> Troço medido</span>
        <span><i className="linha fina" style={{ background: "var(--mapa-contexto)" }} /> Sem dados suficientes</span>
      </figcaption>
    </figure>
  );
}
