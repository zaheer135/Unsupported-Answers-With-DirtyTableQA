"""Run the frozen development experiment on a verified local model. Python 3.9+."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import build_opener, ProxyHandler

HERE = Path(__file__).resolve().parent
MODELS = {
    "qwen": ("Qwen2.5-3B-Instruct-Q4_K_M", "626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d", 18420),
    "smol": ("SmolLM2-1.7B-Instruct-Q4_K_M", "decd2598bc2c8ed08c19adc3c8fdd461ee19ed5708679d1c54ef54a5a30d4f33", 18421),
}


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(4*1024*1024), b""):
            result.update(block)
    return result.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", choices=MODELS)
    p.add_argument("--gguf", type=Path, required=True)
    p.add_argument("--server", type=Path, required=True)
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--lookup-followup", action="store_true", help="Run the exploratory paired lookup cases with Qwen")
    args = p.parse_args()
    if args.lookup_followup and args.model != "qwen":
        p.error("The exploratory lookup follow-up was defined for Qwen only.")
    cases_file = HERE/("lookup_followup_cases.jsonl" if args.lookup_followup else "cases.jsonl")
    run_name = args.model + ("_lookup" if args.lookup_followup else "")
    alias, checksum, port = MODELS[args.model]
    if digest(args.gguf) != checksum:
        sys.exit("Model file digest differs from the frozen snapshot.")
    endpoint = f"http://127.0.0.1:{port}"
    server = args.server.resolve()
    env = dict(os.environ, LD_LIBRARY_PATH=str(server.parent)+os.pathsep+os.environ.get("LD_LIBRARY_PATH",""),
               NO_PROXY="localhost,127.0.0.1", no_proxy="localhost,127.0.0.1")
    env.pop("MODEL_API_KEY", None)
    out = HERE/"results"
    out.mkdir(exist_ok=True)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", port))
    argv = [str(server), "-m", str(args.gguf.resolve()), "-a", alias, "--host", "127.0.0.1", "--port", str(port),
            "-c", "1536", "-t", str(args.threads), "-tb", str(args.threads), "-np", "1", "--seed", "7", "-ngl", "0"]
    opener = build_opener(ProxyHandler({}))
    with (out/f"{run_name}_server.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(argv, stdout=log, stderr=log, env=env)
        try:
            deadline = time.monotonic()+180
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError(f"llama-server exited with {process.returncode}. See the server log.")
                try:
                    with opener.open(endpoint+"/health",timeout=4) as response:
                        if json.load(response).get("status")=="ok":
                            break
                except OSError:
                    pass
                time.sleep(1)
            else:
                raise TimeoutError("Server did not become ready within 180 seconds.")
            with (out/f"{run_name}_runner_summary.csv").open("w",encoding="utf-8",newline="") as output:
                subprocess.run([sys.executable,str(HERE/"experiment.py"),str(cases_file),"--endpoint",endpoint+"/v1",
                                "--model",alias,"--format","csv","--prompt","direct","--out",str(out/f"{run_name}_raw.jsonl")],
                               stdout=output,env=env,check=True)
        finally:
            process.terminate()
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__=="__main__":
    main()
