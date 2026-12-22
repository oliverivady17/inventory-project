"""Együttes indítószkript a backend, frontend és karbantartó ütemezőhöz."""

import subprocess
import sys
import time


def main() -> None:
    python_exec = sys.executable
    processes = []

    try:
        print("1. FastAPI backend indítása (http://127.0.0.1:8000)...")
        backend = subprocess.Popen(
            [python_exec, "-m", "uvicorn", "backend.main:app", "--reload"]
        )
        processes.append(backend)
        time.sleep(2)

        print("2. Streamlit frontend indítása (http://localhost:8501)...")
        frontend = subprocess.Popen(
            [python_exec, "-m", "streamlit", "run", "frontend/app.py"]
        )
        processes.append(frontend)

        print("3. Karbantartó ellenőrző ütemező indítása...")
        maintenance = subprocess.Popen(
            [python_exec, "-m", "maintenance.controller", "--interval", "60"]
        )
        processes.append(maintenance)

        print("\nMinden komponens elindult! Leállításhoz nyomd meg a Ctrl+C-t.")
        for proc in processes:
            proc.wait()
    except KeyboardInterrupt:
        print("\nLeállítás folyamatban...")
        for proc in processes:
            proc.terminate()
        print("Minden folyamat leállítva.")


if __name__ == "__main__":
    main()