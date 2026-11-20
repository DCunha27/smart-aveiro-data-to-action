/** Painel lateral com a ficha de decisão (a página HTML gerada pela API). */
export default function Painel({ titulo, url, fechar }) {
  return (
    <div className="painel-fundo" onClick={fechar}>
      <aside className="painel" role="dialog" aria-label={titulo} onClick={(e) => e.stopPropagation()}>
        <header>
          <b>{titulo}</b>
          <a href={url} target="_blank" rel="noreferrer">Abrir à parte ↗</a>
          <button className="icone" onClick={fechar} aria-label="Fechar a ficha">✕</button>
        </header>
        <iframe src={url} title={titulo} />
      </aside>
    </div>
  );
}
