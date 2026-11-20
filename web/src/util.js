import { useEffect, useRef, useState } from "react";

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

const semMovimento = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/**
 * Valor que desliza até ao alvo em `ms` milissegundos. Usa um temporizador e não
 * requestAnimationFrame, para também avançar quando a página está em segundo plano.
 */
export function useContagem(alvo, ms = 700) {
  const [valor, setValor] = useState(alvo);
  const atual = useRef(alvo);
  useEffect(() => {
    if (semMovimento() || atual.current === alvo) { atual.current = alvo; setValor(alvo); return undefined; }
    const de = atual.current, t0 = Date.now();
    const id = setInterval(() => {
      const k = Math.min(1, (Date.now() - t0) / ms);
      const x = de + (alvo - de) * (1 - Math.pow(1 - k, 3));
      atual.current = x;
      setValor(x);
      if (k >= 1) clearInterval(id);
    }, 16);
    return () => clearInterval(id);
  }, [alvo, ms]);
  return valor;
}

/** Número animado: conta até ao valor. `casas` = casas decimais mostradas (0 ou 1). */
export function Numero({ valor, casas = 0, ms }) {
  const v = useContagem(valor, ms);
  return casas ? fmt1.format(v) : fmt0.format(Math.round(v));
}

/**
 * Anima um parâmetro de 0 a 1 (ou de volta) e chama `pintar(t)` a cada passo.
 * Devolve a função que para a animação.
 */
export function animar(de, ate, ms, pintar) {
  if (semMovimento()) { pintar(ate); return () => {}; }
  const t0 = Date.now();
  const id = setInterval(() => {
    const k = Math.min(1, (Date.now() - t0) / ms);
    pintar(de + (ate - de) * (1 - Math.pow(1 - k, 3)));
    if (k >= 1) clearInterval(id);
  }, 16);
  return () => clearInterval(id);
}

/**
 * Mantém o mapa do tamanho da sua caixa e enquadrado. Sem isto, um mapa criado antes de
 * a grelha ter medidas fica com o enquadramento errado. Devolve a função que desliga.
 */
export function manterEnquadrado(mapa, caixa, limites) {
  let mexido = false;
  for (const ev of ["dragstart", "zoomstart"]) mapa.on(ev, (e) => { if (e.originalEvent) mexido = true; });
  const enquadrar = () => {
    mapa.resize();
    if (!mexido && !mapa.emFoco) mapa.fitBounds(limites, { padding: 32, duration: 0 });
  };
  mapa.on("load", enquadrar);
  const obs = new ResizeObserver(enquadrar);
  obs.observe(caixa);
  return () => obs.disconnect();
}
