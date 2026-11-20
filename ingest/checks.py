"""M1 — Testes de dados sobre o Parquet gerado.

Uso:
    python -m ingest.checks            # avisa (até à hora 10)
    python -m ingest.checks --estrito  # bloqueia: sai com código 1 se algum falhar
"""
from __future__ import annotations

import json
import sys

from .common import DERIVED, PARQUET, ligar, p


def verificar() -> list[tuple[str, bool, str]]:
    c = ligar()
    rel = json.loads((DERIVED / "ingest_report.json").read_text(encoding="utf-8"))
    cr, ef = p(PARQUET / "crossings.parquet"), p(PARQUET / "edge_flows.parquet")
    um = lambda s: c.execute(s).fetchone()
    res = []

    # 1. Unidades emparelhadas: câmara e radar na mesma unidade nos troços partilhados.
    u = rel["unidades"]
    res.append(("unidades emparelhadas",
                0.8 <= u["razao_velocidades_mediana"] <= 1.25 and u["perto_de_3_6"] == 0,
                f"razão mediana câmara/radar {u['razao_velocidades_mediana']} em {u['trocos_partilhados']} troços; "
                f"{u['perto_de_1']} perto de 1; {u['perto_de_3_6']} perto de 3,6"))

    # 2. Reconciliação de linhas: nada se perde entre o CSV e as tabelas.
    linhas, soma = um(f"select count(*), sum(n_linhas) from '{cr}'")
    fonte = um(f"""select count(*) from '{cr}' x join '{p(DERIVED / 'segment_source.parquet')}' s
                   on x.segmento = s.segmento and x.sentido = s.sentido and x.sensor = s.sensor""")[0]
    fluxo = um(f"select sum(n) from '{ef}'")[0]
    res.append(("reconciliação de linhas",
                soma == rel["roadsegments_linhas_brutas"] and fluxo == fonte and rel["count_diferente_de_1"] == 0,
                f"CSV {rel['roadsegments_linhas_brutas']} = crossings {linhas} + {soma - linhas} duplicados; "
                f"edge_flows soma {fluxo} = {fonte} travessias da fonte escolhida; count≠1: {rel['count_diferente_de_1']}"))

    # 3. Fonte única: nenhum segmento e sentido com dois sensores em edge_flows; V2X fora.
    dup = um(f"select count(*) from (select segmento, sentido_corredor, janela from '{ef}' group by all having count(*) > 1)")[0]
    v2x = um(f"select count(*) from '{ef}' where sensor = 'V2X'")[0]
    res.append(("fonte única, V2X fora", dup == 0 and v2x == 0, f"{dup} chaves repetidas; {v2x} linhas V2X"))

    # 4. Disponibilidade: dispositivos com dados em menos de metade das janelas de 15 min.
    disp = c.execute(f"""select coalesce(dispositivo, 'sem observedBy'), sensor, round(100 * avg(disponivel::int)) d
                         from '{ef}' group by 1, 2 order by 3""").fetchall()
    fracos = [f"{d} {s} {int(x)}%" for d, s, x in disp if x < 50]
    res.append(("disponibilidade", not fracos,
                f"{len(disp)} fontes; abaixo de 50% das janelas: {', '.join(fracos) or 'nenhuma'}"))

    # 5. Conservação: troços consecutivos da mesma rua com mais de 30% de diferença.
    n, mau = um(f"select count(*), sum((diferenca > 0.3)::int) from '{p(DERIVED / 'conservation.parquet')}'")
    res.append(("conservação", (mau or 0) == 0, f"{mau or 0} de {n} pares consecutivos diferem mais de 30%"))

    # 6. Fator de deteção: dispositivos fora de 0,3–3 saem.
    f = c.execute(f"select fator_proveniencia, count(*) from '{p(DERIVED / 'device_factors.parquet')}' group by 1").fetchall()
    res.append(("fator de deteção", True, "; ".join(f"{k}: {v}" for k, v in sorted(f))))
    return res


def main() -> None:
    estrito = "--estrito" in sys.argv
    falhas = 0
    for nome, ok, detalhe in verificar():
        falhas += not ok
        print(f"[{'OK' if ok else ('FALHA' if estrito else 'AVISO')}] {nome}: {detalhe}")
    if estrito and falhas:
        sys.exit(1)


if __name__ == "__main__":
    main()
