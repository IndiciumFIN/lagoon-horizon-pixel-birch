#!/usr/bin/env python3
"""Sequenciador fino das verificações ORG existentes.
Não reimplementa lógica; apenas chama verificadores canônicos e registra resultado.
Não declara PASS de homologação.
"""
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "audit" / "org-sequence-observation.json"

LIMITATIONS = {
    "does_not_cover": [
        "P01–P15 (backend, persistência produtiva, IdP real, kernel, orquestração, modelos, conhecimento, UI, infraestrutura, homologação, release)",
        "testes nativos de PostgreSQL, OPA, integração de journal, RLS real, sandbox ou E2E",
        "substituição de revisão independente, decisão de direitos, gates G01–G10 ou homologação",
        "conclusão de ORG-02 a ORG-08 ou reativação da CI automática",
        "alegação de 100 % da plataforma"
    ],
    "scope_note": "Observação estrutural de autoridade de políticas (ORG-01) apenas. Não sustenta conclusão da plataforma."
}
STEPS = [
    ("ORG-01-authority", [sys.executable, "scripts/verify_candidate_policy_register.py"]),
    ("ORG-01-regression", [sys.executable, "-m", "unittest", "tests.test_org01_regression", "-v"]),
    ("collaboration", [sys.executable, "scripts/verify_collaboration_templates.py"]),
    # Adicionar outros verificadores existentes conforme forem validados
]


def run(cmd):
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=180)
    return {
        "cmd": cmd,
        "returncode": proc.returncode,
        "stdout_tail": (proc.stdout or "")[-1500:],
        "stderr_tail": (proc.stderr or "")[-800:],
    }


def main():
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "head": "f83d57cd",
        "scope": "OBSERVATION_ONLY",
        "production_authorized": False,
        "limitations": LIMITATIONS,
        "steps": [],
    }
    for name, cmd in STEPS:
        print(f"=== {name} ===")
        result = run(cmd)
        result["name"] = name
        result["status"] = "PASS" if result["returncode"] == 0 else "FAIL"
        report["steps"].append(result)
        print(f"  {result['status']}")

    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nObservação gravada em {REPORT}")
    # Exit 0 só se todos os passos técnicos passaram; homologação continua HOLD
    sys.exit(0 if all(s["status"] == "PASS" for s in report["steps"]) else 1)


if __name__ == "__main__":
    main()
