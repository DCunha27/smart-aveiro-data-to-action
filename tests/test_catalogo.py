"""M4: o catálogo cobre os tipos de alteração do esquema e não inventa códigos do RST."""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from scenarios import catalogo  # noqa: E402


def test_catalogo_cobre_os_tipos_do_esquema():
    esquema = json.loads((RAIZ / "contracts" / "cenario.schema.json").read_text(encoding="utf-8"))
    tipos = {x["properties"]["tipo"]["const"] for x in esquema["properties"]["alteracoes"]["items"]["oneOf"]}
    assert set(catalogo.carregar()) == tipos
    assert {v["caso"] for v in catalogo.carregar().values()} == {"P", "V", "C"}
    assert all(v["via_de_aprovacao"] in ("gestao", "deliberacao") for v in catalogo.carregar().values())


def test_rst_por_conferir_nao_aparece_como_codigo():
    for entrada in catalogo.carregar().values():
        texto = catalogo.texto_rst(entrada)
        if entrada["rst"] is None:
            assert "a conferir" in texto
        else:                                   # um código só entra com a data em que foi conferido
            assert entrada["rst_conferido_em"] and entrada["rst"] in texto
    assert catalogo.do_caso("E") is None
    assert "conferido em 2026-12-01" in catalogo.texto_rst({"sinais": "x", "rst": "Z9", "rst_conferido_em": "2026-12-01"})
