#!/usr/bin/env python3
"""Executa o código candidato disponível relacionado a P01–P15.
Não implementa os módulos, não declara cobertura funcional nem autorização.
Registra apenas o resultado da execução dos scripts candidatos existentes.
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "audit" / "p01-p15-execution.json"
ENV = os.environ.copy()
ENV["PYTHONPATH"] = os.pathsep.join([str(ROOT / "tests"), str(ROOT / "scripts"), ENV.get("PYTHONPATH", "")]).rstrip(os.pathsep)
ENV["PYTHONDONTWRITEBYTECODE"] = "1"

# Código candidato que executa neste ambiente (sem Docker, sem jsonschema residual, caminhos resolvidos ou não)
EXECUTIONS = [
    {
        "related_modules": ["P07"],
        "name": "orchestration_transitions",
        "cmd": [sys.executable, "tests/check_candidate_orchestration.py"],
    },
    {
        "related_modules": ["P06"],
        "name": "agent_journal",
        "cmd": [sys.executable, "-m", "unittest", "tests.test_candidate_agent_journal", "-q"],
    },
]


def run(item):
    try:
        proc = subprocess.run(
            item["cmd"],
            cwd=ROOT,
            env=ENV,
            capture_output=True,
            text=True,
            timeout=120,
        )
        return {
            "name": item["name"],
            "related_modules": item["related_modules"],
            "returncode": proc.returncode,
            "status": "PASS" if proc.returncode == 0 else "FAIL",
            "stdout_tail": (proc.stdout or "")[-800:],
            "stderr_tail": (proc.stderr or "")[-600:],
        }
    except Exception as exc:
        return {
            "name": item["name"],
            "related_modules": item["related_modules"],
            "status": "ERROR",
            "error": type(exc).__name__ + ": " + str(exc),
        }


def main():
    results = [run(item) for item in EXECUTIONS]
    passed = sum(1 for r in results if r.get("status") == "PASS")
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "head": "f83d57cd",
        "scope": "CANDIDATE_CODE_EXECUTION_ONLY",
        "production_authorized": False,
        "functional_coverage_of_p01_p15": False,
        "executions_total": len(results),
        "passed": passed,
        "results": results,
        "limitations": {
            "does_not_implement_modules": True,
            "does_not_cover_all_p01_p15": True,
            "native_postgres_opa_sandbox_not_run_here": True,
            "no_idp_ui_models_infra_homologation_release": True,
            "note": "Apenas execução de código candidato sintético já existente. Não constitui implementação nem aceite dos módulos."
        },
    }
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "executions": len(results),
        "passed": passed,
        "functional_coverage_of_p01_p15": False,
        "report": str(REPORT),
    }, ensure_ascii=False, indent=2))
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
