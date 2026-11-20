"""A mesma API, forçada ao modo replay: só lê os JSON de results/, nunca o Parquet nem o SUMO.

É o plano B da demo ao vivo e a forma de ensaiar numa máquina sem os dados.

Arrancar:  python -m uvicorn api.replay:app --port 8001
"""
import os

os.environ["AKATON_REPLAY"] = "1"

from .main import app  # noqa: E402,F401
