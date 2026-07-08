#!/usr/bin/env python3
"""Start all local Python services for development."""

import os
import signal
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from obs_platform.config import get_settings

settings = get_settings()

GO_PAYMENT_BIN = ROOT / "services" / "payment-service-go" / "bin" / "payment-service"

# Prefer the Go gRPC payment service when its binary has been built
# (make payment-go-build); otherwise fall back to the Python REST version
# and tell the order service to use the HTTP transport.
if os.environ.get("PAYMENT_TRANSPORT") == "http" or not GO_PAYMENT_BIN.exists():
    PAYMENT_TRANSPORT = "http"
    PAYMENT_SERVICE = ("payment-service", [sys.executable, "-m", "services.payment_service.main"])
else:
    PAYMENT_TRANSPORT = "grpc"
    PAYMENT_SERVICE = ("payment-service-go", [str(GO_PAYMENT_BIN)])

SERVICES = [
    ("order-service", [sys.executable, "-m", "services.order_service.main"]),
    PAYMENT_SERVICE,
    ("notification-service", [sys.executable, "-m", "services.notification_service.main"]),
    ("telemetry-ingestor", [sys.executable, "-m", "workers.telemetry_ingestor.main"]),
    ("anomaly-detector", [sys.executable, "-m", "workers.anomaly_detector.main"]),
    ("incident-assistant", [sys.executable, "-m", "services.incident_assistant.main"]),
    ("streamlit", [sys.executable, "-m", "streamlit", "run", str(ROOT / "streamlit_app" / "app.py"),
                   "--server.port", str(settings.streamlit_port), "--server.headless", "true"]),
]

processes: list[tuple[str, subprocess.Popen]] = []


def stream_output(name: str, proc: subprocess.Popen) -> None:
    assert proc.stdout is not None
    for line in proc.stdout:
        print(f"[{name}] {line}", end="", flush=True)


def shutdown(*_):
    print("\nShutting down services...")
    for name, proc in processes:
        proc.terminate()
    for name, proc in processes:
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
    sys.exit(0)


def main():
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    env["PAYMENT_TRANSPORT"] = PAYMENT_TRANSPORT

    print("Starting local services...")
    print(f"  Order Service:        {settings.order_service_url}")
    print(f"  Payment Service:      {settings.payment_service_url} ({PAYMENT_TRANSPORT})")
    print(f"  Notification Service: {settings.notification_service_url}")
    print(f"  Incident Assistant:   {settings.incident_assistant_url}")
    print(f"  Streamlit Dashboard:  http://localhost:{settings.streamlit_port}")
    print("Press Ctrl+C to stop all services.\n")

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    for name, cmd in SERVICES:
        proc = subprocess.Popen(
            cmd,
            cwd=ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        processes.append((name, proc))
        threading.Thread(target=stream_output, args=(name, proc), daemon=True).start()

    for name, proc in processes:
        proc.wait()


if __name__ == "__main__":
    main()
