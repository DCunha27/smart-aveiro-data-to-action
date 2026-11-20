"""Captura as cenas da interface em PNG, para os diapositivos.

Abre um Chrome sem janela e controla-o pelo protocolo de depuração, porque os mapas (WebGL)
precisam de tempo real para carregar e a opção --screenshot do Chrome não espera por eles.

Uso (com a API a correr em :8001 ou :8000):
    python apresentacao/capturar.py [http://localhost:8001]
Precisa de `pip install websocket-client`.
"""
import base64
import json
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import websocket

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PORTA = 9333
DESTINO = Path(__file__).parent / "img"
CENAS = {"painel": "cena=0", "onde_doi": "cena=1", "remedio": "cena=2", "prova": "cena=3&auto",
         "velocidade": "cena=4", "remate": "cena=5&auto"}
LARGURA, ALTURA, ESCALA, ESPERA_S = 1440, 900, 1.5, 9


def main() -> None:
    base = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8001"
    DESTINO.mkdir(exist_ok=True)
    perfil = tempfile.mkdtemp(prefix="chrome-capturas-")
    chrome = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={PORTA}", f"--user-data-dir={perfil}",
                               "--enable-webgl", "--ignore-gpu-blocklist", "--use-angle=swiftshader",
                               "--enable-unsafe-swiftshader", "--hide-scrollbars", "--remote-allow-origins=*", "about:blank"])
    try:
        for _ in range(40):                      # espera que o Chrome aceite ligações
            try:
                separadores = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORTA}/json"))
                break
            except OSError:
                time.sleep(0.25)
        ws = websocket.create_connection(next(s for s in separadores if s["type"] == "page")["webSocketDebuggerUrl"])
        n = 0

        def pedir(metodo: str, **params) -> dict:
            nonlocal n
            n += 1
            ws.send(json.dumps({"id": n, "method": metodo, "params": params}))
            while True:
                r = json.loads(ws.recv())
                if r.get("id") == n:
                    return r.get("result", {})

        pedir("Emulation.setDeviceMetricsOverride", width=LARGURA, height=ALTURA, deviceScaleFactor=ESCALA, mobile=False)
        for nome, cena in CENAS.items():
            pedir("Page.navigate", url="about:blank")
            pedir("Page.navigate", url=f"{base}/app/#{cena}")
            time.sleep(ESPERA_S)
            png = pedir("Page.captureScreenshot", format="png")["data"]
            (DESTINO / f"{nome}.png").write_bytes(base64.b64decode(png))
            print(nome, len(png) * 3 // 4, "bytes")
        ws.close()
    finally:
        chrome.terminate()


if __name__ == "__main__":
    main()
