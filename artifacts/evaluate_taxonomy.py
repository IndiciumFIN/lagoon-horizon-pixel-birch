#!/usr/bin/env python3
"""Avaliação de aderência à taxonomia e políticas + padronização de nomes.
Não altera versão zero. Modo dry-run por padrão.
Taxonomia: CONTRIBUTING.md + policies/README.md
"""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "audit" / "taxonomy-evaluation.json"

# Destinos canônicos segundo CONTRIBUTING.md e policies/README.md
TAXONOMY = {
    "policies": {
        "purpose": "Políticas internas, regras e padrões de autoridade (Markdown)",
        "pattern": r"^AGCKO-[A-Z]+-\d{3}_.+\.md$",
        "extensions": {".md"},
    },
    "templates": {
        "purpose": "Artefatos derivados de políticas (contratos, schemas, matrizes, modelos)",
        "pattern": r"^AGCKO-[A-Z]+-\d{3}_.+\.(json|md|yml|yaml)$",
        "extensions": {".json", ".md", ".yml", ".yaml"},
    },
    "tests": {
        "purpose": "Código piloto, experimental, protótipo ou teste",
        "pattern": r"^(test_|check_|candidate_).+\.py$|^AGCKO-.+\.py$",
        "extensions": {".py", ".sql", ".rego"},
    },
    "scripts": {
        "purpose": "Código operacional aprovado ou verificadores",
        "pattern": r"^[a-z0-9_]+\.py$|^[a-z0-9_]+\.sh$",
        "extensions": {".py", ".sh"},
    },
    "docs": {
        "purpose": "Guias, runbooks, arquitetura e registros de engenharia",
        "pattern": r"^[A-Z0-9_]+\.md$|^[a-z0-9_-]+\.md$",
        "extensions": {".md"},
    },
    "management": {
        "purpose": "Planejamento, backlog e registros de gestão",
        "pattern": r"^AGCKO-PMO-\d{3}_.+\.(md|json)$|^[a-z0-9_-]+\.(json|md)$",
        "extensions": {".md", ".json", ".csv"},
    },
    "normative": {
        "purpose": "Referenciais normativos externos e reconciliações",
        "pattern": r"^AGCKO-NOR-\d{3}_.+\.(md|json)$|^AGCKO-SRC-.+\.csv$",
        "extensions": {".md", ".json", ".csv"},
    },
}

# Mapa de autoridade (policies/README.md)
AUTHORITY_MAP = {
    "AGCKO-AUD-003": "AGCKO-GOV-001",
    "AGCKO-CHG-002": "AGCKO-GOV-001",
    "AGCKO-EVL-002": "AGCKO-GOV-001",
    "AGCKO-HUM-002": "AGCKO-AGT-003",
    "AGCKO-IAM-003": "AGCKO-AGT-003",
    "AGCKO-INC-001": "AGCKO-GOV-002",
    "AGCKO-MDL-002": "AGCKO-GOV-002",
    "AGCKO-OBS-004": "AGCKO-GOV-002",
    "AGCKO-PMT-002": "AGCKO-GOV-002",
    "AGCKO-MEM-001": "AGCKO-DAT-021",
    "AGCKO-PRI-004": "AGCKO-DAT-021",
    "AGCKO-RET-004": "AGCKO-DAT-015",
    "AGCKO-SEC-003": "AGCKO-RSK-002",
    "AGCKO-SUP-001": "AGCKO-RSK-002",
}


def evaluate_directory(folder: str, rules: dict) -> dict:
    base = ROOT / folder
    if not base.is_dir():
        return {"folder": folder, "status": "ABSENT", "files": 0, "issues": []}
    issues = []
    files = [p for p in base.rglob("*") if p.is_file() and p.name != "README.md"]
    for p in files:
        rel = p.relative_to(base)
        name = p.name
        if p.suffix not in rules["extensions"] and folder not in ("scripts", "tests"):
            issues.append({"file": str(rel), "issue": "extension_not_expected", "ext": p.suffix})
        if folder in ("policies", "templates", "management", "normative"):
            if not re.match(rules["pattern"], name) and not name.startswith("."):
                issues.append({"file": str(rel), "issue": "name_pattern_mismatch"})
    return {
        "folder": folder,
        "purpose": rules["purpose"],
        "files": len(files),
        "issues": issues[:50],  # limite para relatório
        "issue_count": len(issues),
    }


def check_authority_files() -> list:
    missing = []
    policies_dir = ROOT / "policies"
    for tmpl, auth in AUTHORITY_MAP.items():
        matches = list(policies_dir.glob(f"{auth}_*.md"))
        if len(matches) != 1:
            missing.append({"template": tmpl, "authority": auth, "found": len(matches)})
    return missing


def main():
    dry_run = "--apply" not in sys.argv
    evaluations = [evaluate_directory(k, v) for k, v in TAXONOMY.items()]
    authority_issues = check_authority_files()
    total_issues = sum(e["issue_count"] for e in evaluations) + len(authority_issues)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "DRY_RUN" if dry_run else "APPLY",
        "head": "bde3170",
        "taxonomy_source": "CONTRIBUTING.md + policies/README.md",
        "production_authorized": False,
        "version_zero_preserved": True,
        "evaluations": evaluations,
        "authority_issues": authority_issues,
        "total_issues": total_issues,
        "recommendations": [
            "Manter políticas de autoridade exclusivamente em policies/*.md",
            "Manter contratos e schemas derivados em templates/",
            "Manter código piloto e testes em tests/",
            "Manter verificadores e scripts operacionais em scripts/",
            "Não mover artefatos canônicos da versão zero sem reconciliação de consumidores",
            "Qualquer movimentação exige atualização de referências, hashes e testes antes do commit",
        ],
    }
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "mode": report["mode"],
        "total_issues": total_issues,
        "authority_issues": len(authority_issues),
        "report": str(REPORT),
    }, ensure_ascii=False, indent=2))
    if not dry_run:
        print("APPLY não implementado nesta versão: apenas avaliação. Movimentação exige revisão de consumidores.")


if __name__ == "__main__":
    main()
