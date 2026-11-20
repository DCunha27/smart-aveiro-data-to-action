"""Os números do CLAUDE.md e os testes de dados do M1, como pytest.

Precisa do Parquet: correr antes `python -m ingest.build`.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ingest.common import PARQUET  # noqa: E402

if not (PARQUET / "crossings.parquet").exists():
    pytest.skip("sem Parquet: correr `python -m ingest.build`", allow_module_level=True)

from diagnose.verificar import numeros  # noqa: E402
from ingest.checks import verificar  # noqa: E402

NUMEROS = numeros()
# Conservação e disponibilidade são avisos conhecidos nesta semana de dados (ver ingest/checks.py).
BLOQUEANTES = ("unidades emparelhadas", "reconciliação de linhas", "fonte única, V2X fora")


@pytest.mark.parametrize("nome,esperado,obtido", NUMEROS, ids=[n[0] for n in NUMEROS])
def test_numero_do_claude_md(nome, esperado, obtido):
    assert obtido == esperado


@pytest.mark.parametrize("teste", [t for t in verificar() if t[0] in BLOQUEANTES], ids=lambda t: t[0])
def test_dados_m1(teste):
    nome, ok, detalhe = teste
    assert ok, detalhe
