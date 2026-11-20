// useGrouping "always": o pt-PT só agrupa a partir de 5 algarismos e queremos "8 109".
const fmt0 = new Intl.NumberFormat("pt-PT", { maximumFractionDigits: 0, useGrouping: "always" });
const fmt1 = new Intl.NumberFormat("pt-PT", { minimumFractionDigits: 1, maximumFractionDigits: 1, useGrouping: "always" });

/** Número à portuguesa; inteiros sem casas, o resto com uma. */
export function n(x) {
  if (x === null || x === undefined) return "—";
  return Number.isInteger(x) ? fmt0.format(x) : fmt1.format(x);
}

export async function obter(caminho) {
  const r = await fetch(caminho);
  if (!r.ok) throw new Error(`${caminho}: ${r.status}`);
  return r.json();
}

/**
 * Mantém o mapa do tamanho da sua caixa e enquadrado. Sem isto, um mapa criado com a página
 * em segundo plano (ou antes de a grelha ter medidas) fica com o enquadramento errado.
 * Devolve a função que desliga o observador.
 */
export function manterEnquadrado(mapa, caixa, limites) {
  let mexido = false;
  for (const ev of ["dragstart", "zoomstart"]) mapa.on(ev, (e) => { if (e.originalEvent) mexido = true; });
  const enquadrar = () => {
    mapa.resize();
    if (!mexido && !mapa.emFoco) mapa.fitBounds(limites, { padding: 24, duration: 0 });
  };
  mapa.on("load", enquadrar);
  const obs = new ResizeObserver(enquadrar);
  obs.observe(caixa);
  document.addEventListener("visibilitychange", enquadrar);
  return () => { obs.disconnect(); document.removeEventListener("visibilitychange", enquadrar); };
}

/** Lê uma variável CSS do tema (para o mapa, que precisa das cores em JS). */
export function cor(nome) {
  return getComputedStyle(document.querySelector(".viz-root")).getPropertyValue(nome).trim();
}
