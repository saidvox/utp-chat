"""Descarga y ejecuta la versión fijada del modelo local de la demo."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".runtime"
RELEASE = "b12936"
RUNNERS = {
    "Windows": ("win-cpu-x64.zip", "de55a24450b4d3aa2fde0a179016e22c0c5ca8d3e7bd265920f8e34119a1bf56"),
    "Linux": ("ubuntu-x64.tar.gz", "b5dab421285f0c10ef58a51b22454bc367026c64085bb16ffb1274f44fd7f673"),
}
FILENAME = "qwen2.5-0.5b-instruct-q4_k_m.gguf"
MODEL_SHA = "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"
MODEL_BYTES = 491400032
MODEL_URL = (
    "https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/"
    "9217f5db79a29953eb74d5343926648285ec7e67/" + FILENAME + "?download=true"
)


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as reader:
        for chunk in iter(lambda: reader.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def copy_model_ranges(url, target):
    chunk_size = 32 * 1024 * 1024
    offsets = range(0, MODEL_BYTES, chunk_size)
    with TemporaryDirectory(prefix="carga-", dir=RUNTIME) as chunks:
        def fetch(start):
            end = min(start + chunk_size, MODEL_BYTES) - 1
            part = Path(chunks) / f"{start}.part"
            for attempt in range(3):
                partial_url = f"{url}&utp-part={start}&retry={attempt}"
                result = subprocess.run(
                    ["curl", "-fsSL", "--max-time", "100", "--range", f"{start}-{end}", "-o",
                     str(part), partial_url], capture_output=True,
                )
                if result.returncode == 0 and part.stat().st_size == end - start + 1:
                    return part
            raise RuntimeError(f"No se pudo descargar el segmento del modelo en {start}.")

        with ThreadPoolExecutor(max_workers=6) as pool, target.open("wb") as output:
            for part in pool.map(fetch, offsets):
                with part.open("rb") as input_file:
                    shutil.copyfileobj(input_file, output, length=1024 * 1024)


def download(url, target, expected, model=False):
    if target.is_file() and digest(target) == expected:
        return
    pending = target.with_suffix(target.suffix + ".part")
    print(f"Descargando {target.name}…", flush=True)
    request = Request(url, headers={"User-Agent": "utp-chat-demo/1.0"})
    try:
        if model:
            copy_model_ranges(url, pending)
        else:
            with urlopen(request, timeout=90) as response, pending.open("wb") as writer:
                shutil.copyfileobj(response, writer, length=1024 * 1024)
        if digest(pending) != expected:
            raise RuntimeError(f"La suma SHA-256 de {target.name} no coincide.")
        pending.replace(target)
    finally:
        pending.unlink(missing_ok=True)


def prepare():
    machine = platform.machine().lower()
    system = platform.system()
    if machine not in {"amd64", "x86_64"} or system not in RUNNERS:
        raise SystemExit("La descarga automática admite Windows y Linux x64.")
    RUNTIME.mkdir(exist_ok=True)
    platform_file, runner_sha = RUNNERS[system]
    archive = RUNTIME / f"llama-{RELEASE}-bin-{platform_file}"
    download(
        f"https://github.com/ggml-org/llama.cpp/releases/download/{RELEASE}/{archive.name}",
        archive, runner_sha,
    )
    model = RUNTIME / FILENAME
    download(MODEL_URL, model, MODEL_SHA, model=True)
    destination = RUNTIME / f"llama-{RELEASE}-{system}"
    name = "llama-server.exe" if system == "Windows" else "llama-server"
    server = next(destination.rglob(name), None)
    if server is None:
        destination.mkdir(exist_ok=True)
        if system == "Windows":
            with zipfile.ZipFile(archive) as files:
                files.extractall(destination)
        else:
            with tarfile.open(archive) as files:
                files.extractall(destination, filter="data")
        server = next(destination.rglob(name), None)
    if server is None:
        raise RuntimeError("La distribución no contiene llama-server.")
    return server, model


def command(server, model, port):
    return [
        str(server), "-m", str(model), "--alias", "qwen2.5-0.5b-instruct",
        "--host", "127.0.0.1", "--port", str(port), "-c", "1536",
        "-t", str(min(6, os.cpu_count() or 1)), "-ngl", "0",
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true", help="Descarga y verifica los archivos.")
    parser.add_argument("--port", type=int, default=18087)
    args = parser.parse_args()
    server, model = prepare()
    if args.prepare:
        print(f"Modelo preparado en {model.parent}")
        return
    raise SystemExit(subprocess.call(command(server, model, args.port), cwd=server.parent))


if __name__ == "__main__":
    main()
