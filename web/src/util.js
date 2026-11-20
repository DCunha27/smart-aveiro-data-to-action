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

/** Lê uma variável CSS do tema (para o mapa, que precisa das cores em JS). */
export function cor(nome) {
  return getComputedStyle(document.querySelector(".viz-root")).getPropertyValue(nome).trim();
}
