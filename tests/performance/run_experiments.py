"""
Script automatizado para executar os dois experimentos obrigatórios do Desafio 3
em condições equivalentes e coletar todas as evidências (CSV, HTML, JSON e log).
"""

import csv
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
EVIDENCE_DIR = ROOT_DIR / "evidences" / "performance"
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

HOST = "http://127.0.0.1:8000"
TARGET_DATE = (date.today() + timedelta(days=15)).isoformat()
PERF_DB_PATH = ROOT_DIR / "perf_test.db"


def wait_for_server(url: str, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{url}/health", timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.3)
    raise RuntimeError("Servidor FastAPI não respondeu dentro do tempo limite.")


def seed_realistic_appointments() -> None:
    """Cria agendamentos ativos na data alvo para exercitar verificação real de conflitos."""
    slots = ["09:00", "10:30", "13:00", "15:00", "16:30"]
    for idx, slot in enumerate(slots, start=1):
        payload = json.dumps(
            {
                "service_id": 1 if idx % 2 == 1 else 3,
                "client_name": f"Cliente Seed {idx}",
                "client_contact": f"seed{idx}@agendafacil.com",
                "appointment_date": TARGET_DATE,
                "start_time": slot,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            f"{HOST}/appointments",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5):
                pass
        except Exception:
            pass


def run_locust_experiment(name: str, users: int, duration: str, prefix: str) -> dict:
    csv_prefix = EVIDENCE_DIR / prefix
    html_file = EVIDENCE_DIR / f"{prefix}.html"
    log_file = EVIDENCE_DIR / f"{prefix}_console.txt"

    env = os.environ.copy()
    env["PERF_TARGET_DATE"] = TARGET_DATE
    env["PERF_SERVICE_ID"] = "1"

    cmd = [
        sys.executable,
        "-m",
        "locust",
        "-f",
        str(ROOT_DIR / "tests" / "performance" / "locustfile.py"),
        "--headless",
        "-u",
        str(users),
        "-r",
        str(users),
        "-t",
        duration,
        "--host",
        HOST,
        "--csv",
        str(csv_prefix),
        "--html",
        str(html_file),
    ]

    print(f"\n=== Executando {name}: {users} usuários simultâneos por {duration} ===")
    proc = subprocess.run(
        cmd,
        cwd=str(ROOT_DIR),
        env=env,
        capture_output=True,
        text=True,
    )
    output_text = (proc.stdout or "") + "\n" + (proc.stderr or "")
    log_file.write_text(output_text, encoding="utf-8")
    print(output_text[-1500:])

    stats_csv = Path(f"{csv_prefix}_stats.csv")
    metrics = {}
    with stats_csv.open("r", encoding="utf-8") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            if row["Name"] == "Aggregated":
                total_reqs = int(row["Request Count"])
                fail_count = int(row["Failure Count"])
                error_rate = (fail_count / total_reqs * 100.0) if total_reqs > 0 else 0.0
                metrics = {
                    "experiment": name,
                    "users": users,
                    "duration": duration,
                    "endpoint": f"GET /appointments/availability?service_id=1&date={TARGET_DATE}",
                    "request_count": total_reqs,
                    "failure_count": fail_count,
                    "error_rate_percent": round(error_rate, 4),
                    "avg_response_time_ms": round(float(row["Average Response Time"]), 2),
                    "min_response_time_ms": round(float(row["Min Response Time"]), 2),
                    "max_response_time_ms": round(float(row["Max Response Time"]), 2),
                    "median_response_time_ms": round(float(row["Median Response Time"]), 2),
                    "p95_response_time_ms": round(float(row["95%"]), 2),
                    "p99_response_time_ms": round(float(row["99%"]), 2),
                    "requests_per_second": round(float(row["Requests/s"]), 2),
                }
                break
    return metrics


def main() -> None:
    if PERF_DB_PATH.exists():
        PERF_DB_PATH.unlink()

    server_env = os.environ.copy()
    server_env["DATABASE_URL"] = f"sqlite:///{PERF_DB_PATH.as_posix()}"

    server_proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
            "--log-level",
            "warning",
        ],
        cwd=str(ROOT_DIR),
        env=server_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    try:
        wait_for_server(HOST)
        seed_realistic_appointments()
        # Pequeno aquecimento antes do experimento A
        time.sleep(1.0)

        exp_a = run_locust_experiment("Experimento A", users=10, duration="1m", prefix="exp_a_10u")
        # Pausa curta para estabilização entre os experimentos
        time.sleep(3.0)
        exp_b = run_locust_experiment("Experimento B", users=30, duration="1m", prefix="exp_b_30u")

        summary = {
            "target_date": TARGET_DATE,
            "endpoint": "GET /appointments/availability?service_id=1&date=" + TARGET_DATE,
            "experiments": [exp_a, exp_b],
        }
        summary_file = EVIDENCE_DIR / "summary.json"
        summary_file.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        print("\n=== RESUMO CONSOLIDADO ===")
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    finally:
        server_proc.terminate()
        try:
            server_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server_proc.kill()
        if PERF_DB_PATH.exists():
            for _ in range(5):
                try:
                    PERF_DB_PATH.unlink()
                    break
                except PermissionError:
                    time.sleep(0.5)


if __name__ == "__main__":
    main()
