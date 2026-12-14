#!/usr/bin/env python3
"""Plano concreto de git mv para os itens com issue de taxonomia.
Não executa movimentação. Classifica cada item segundo CONTRIBUTING.md.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "audit" / "git-mv-plan.json"

# Classificação manual alinhada às regras do repositório
PLAN = [
    # === MANTER (intencional ou padrão aceito) ===
    {
        "src": "policies/AGCKO-TPL-STD-001_PADRAO_TEMPLATES.md",
        "action": "KEEP",
        "reason": "Padrão de templates é política de autoridade; permanece em policies/ conforme policies/README.md",
        "proposed_mv": None,
    },
    {
        "src": "templates/engineering_template.yml",
        "action": "KEEP",
        "reason": "CONTRIBUTING.md: fonte única de modelo de issue; uso manual; não publicar em .github/",
        "proposed_mv": None,
    },
    {
        "src": "templates/pull_request_template.md",
        "action": "KEEP",
        "reason": "CONTRIBUTING.md: fonte única de modelo de PR; uso manual",
        "proposed_mv": None,
    },
    {
        "src": "templates/architecture-product-v1.json",
        "action": "KEEP",
        "reason": "Matriz rastreável da arquitetura de produto; referenciada por docs/architecture/ e verificadores",
        "proposed_mv": None,
    },
    {
        "src": "templates/AGCKO-TPL-CON-001_CONTRATO_DOCUMENTAL.json",
        "action": "KEEP",
        "reason": "Contrato documental canônico; consumido por testes e macrolotes",
        "proposed_mv": None,
    },
    # CSVs de dados derivados — permanecer em templates/ (ajuste de padrão, não de pasta)
    {
        "src": "templates/AGCKO-DAT-007_DICIONARIO_DADOS.csv",
        "action": "KEEP_EXTEND_PATTERN",
        "reason": "Dicionário de dados derivado; templates/ aceita artefatos de especificação. Atualizar padrão para incluir .csv",
        "proposed_mv": None,
    },
    {
        "src": "templates/AGCKO-DAT-008_DOMINIOS_VALORES.csv",
        "action": "KEEP_EXTEND_PATTERN",
        "reason": "Domínios de valores; derivado de política de dados",
        "proposed_mv": None,
    },
    {
        "src": "templates/AGCKO-DAT-009_MATRIZ_CONSTRAINTS.csv",
        "action": "KEEP_EXTEND_PATTERN",
        "reason": "Matriz de constraints; artefato de especificação",
        "proposed_mv": None,
    },
    {
        "src": "templates/AGCKO-DAT-010_MATRIZ_RELACIONAMENTOS.csv",
        "action": "KEEP_EXTEND_PATTERN",
        "reason": "Matriz de relacionamentos; artefato de especificação",
        "proposed_mv": None,
    },
    {
        "src": "templates/AGCKO-DAT-017_MATRIZ_INCIDENCIA_POLITICAS_CAMPOS.csv",
        "action": "KEEP_EXTEND_PATTERN",
        "reason": "Incidência políticas×campos; derivado",
        "proposed_mv": None,
    },
    {
        "src": "templates/AGCKO-DAT-006_CATALOGO_SCHEMAS_ENTIDADES.csv",
        "action": "KEEP_EXTEND_PATTERN",
        "reason": "Catálogo de schemas; derivado",
        "proposed_mv": None,
    },
    {
        "src": "templates/AGCKO-CMP-001_MATRIZ_RECONCILIACAO_CICLO_VIDA.csv",
        "action": "KEEP_EXTEND_PATTERN",
        "reason": "Matriz de reconciliação; derivado",
        "proposed_mv": None,
    },
    {
        "src": "templates/AGCKO-REQ-002_REGISTRO_REQUISITOS_DOCUMENTAIS.csv",
        "action": "KEEP_EXTEND_PATTERN",
        "reason": "Registro de requisitos; derivado",
        "proposed_mv": None,
    },
    {
        "src": "management/AGCKO-LIC-003_REGISTRO_DIREITOS_USO.csv",
        "action": "KEEP",
        "reason": "Registro de direitos de uso; domínio de gestão/licenciamento. Permanece em management/",
        "proposed_mv": None,
    },
    # Schemas e contratos residuais — manter em templates/ (são especificações)
    {
        "src": "templates/divergence-class.schema.json",
        "action": "KEEP",
        "reason": "JSON Schema de classificação; artefato de especificação em templates/",
        "proposed_mv": None,
    },
    {
        "src": "templates/normative-observations.schema.json",
        "action": "KEEP",
        "reason": "JSON Schema; especificação",
        "proposed_mv": None,
    },
    {
        "src": "templates/cvss-score.schema.json",
        "action": "KEEP",
        "reason": "JSON Schema CVSS; especificação",
        "proposed_mv": None,
    },
    {
        "src": "templates/source-observation.schema.json",
        "action": "KEEP",
        "reason": "JSON Schema; especificação",
        "proposed_mv": None,
    },
    {
        "src": "templates/prospective-acceptance-scope.json",
        "action": "KEEP",
        "reason": "Contrato de escopo de aceite; especificação",
        "proposed_mv": None,
    },
    {
        "src": "templates/residual-contracts-rc95.json",
        "action": "KEEP",
        "reason": "Contratos residuais; especificação candidata",
        "proposed_mv": None,
    },
    {
        "src": "templates/container-pin-policy.json",
        "action": "KEEP",
        "reason": "Política de pin de container; especificação de engenharia",
        "proposed_mv": None,
    },
    {
        "src": "templates/container-remediation.json",
        "action": "KEEP",
        "reason": "Remediação de container; especificação",
        "proposed_mv": None,
    },
    {
        "src": "templates/semantic-reconciliation-rc62.json",
        "action": "KEEP",
        "reason": "Reconciliação semântica; especificação",
        "proposed_mv": None,
    },
    {
        "src": "templates/semantic-contracts-rc63.json",
        "action": "KEEP",
        "reason": "Contratos semânticos; especificação",
        "proposed_mv": None,
    },
    {
        "src": "templates/field-identity-review-rc94.json",
        "action": "KEEP",
        "reason": "Revisão de identidade de campo; especificação",
        "proposed_mv": None,
    },
    {
        "src": "templates/vex-interoperability-contract.json",
        "action": "KEEP",
        "reason": "Contrato VEX; especificação",
        "proposed_mv": None,
    },
]


def main():
    keep = sum(1 for p in PLAN if p["action"].startswith("KEEP"))
    move = sum(1 for p in PLAN if p["action"] == "MOVE")
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "head": "bde3170",
        "source_issues": 34,
        "unique_files": len(PLAN),
        "keep": keep,
        "proposed_moves": move,
        "production_authorized": False,
        "version_zero_preserved": True,
        "note": "Nenhuma movimentação proposta. Itens classificados como KEEP ou KEEP_EXTEND_PATTERN conforme CONTRIBUTING.md e policies/README.md. Movimentação cega quebraria consumidores.",
        "plan": PLAN,
        "git_mv_commands": [],  # vazio de propósito
    }
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "unique_files": len(PLAN),
        "keep": keep,
        "proposed_moves": move,
        "git_mv_commands": 0,
        "report": str(OUT),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
