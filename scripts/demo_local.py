"""Inicia el modelo y UTP+Chat en tu computadora para la demostración."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

from local_model import ROOT, RUNTIME, command, prepare


def healthy(url):
    try:
        with urlopen(url, timeout=2) as response:
            return response.status == 200
    except OSError:
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8087)
    parser.add_argument("--model-port", type=int, default=18087)
    args = parser.parse_args()
    app_url = f"http://127.0.0.1:{args.port}"
    model_url = f"http://127.0.0.1:{args.model_port}"
    if healthy(app_url + "/health"):
        raise SystemExit(f"Ya hay un servicio en {app_url}. Elige otro con --port.")
    model_process = None
    server, model = prepare()
    with (RUNTIME / "demo-modelo.log").open("wb") as log:
        try:
            if not healthy(model_url + "/health"):
                model_process = subprocess.Popen(
                    command(server, model, args.model_port), cwd=server.parent,
                    stdout=log, stderr=subprocess.STDOUT,
                )
                for _ in range(30):
                    if model_process.poll() is not None:
                        raise SystemExit("El modelo no inició. Revisa .runtime/demo-modelo.log.")
                    if healthy(model_url + "/health"):
                        break
                    time.sleep(1)
                else:
                    raise SystemExit("El modelo tardó demasiado en iniciar.")
            env = os.environ | {"UTP_LOCAL_AI_URL": model_url}
            print(f"Abre UTP+Chat con IA local: {app_url}", flush=True)
            subprocess.run(
                [sys.executable, str(ROOT / "server.py"), "--local-only", "--port", str(args.port)],
                cwd=ROOT, env=env, check=True,
            )
        except KeyboardInterrupt:
            pass
        finally:
            if model_process and model_process.poll() is None:
                model_process.terminate()
                model_process.wait()


if __name__ == "__main__":
    main()
