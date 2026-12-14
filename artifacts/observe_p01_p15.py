#!/usr/bin/env python3
"""Observação canônica do estado documentado de P01–P15.
Não implementa, não testa funcionalmente e não declara cobertura ou homologação.
Fonte: docs/architecture/PRODUCT_ARCHITECTURE.md
"""
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCH = ROOT / "docs/architecture/PRODUCT_ARCHITECTURE.md"
REPORT = ROOT / "audit" / "p01-p15-observation.json"

# Estado extraído do documento canônico de arquitetura (não alterado)
MODULES = [
    {"id": "P01", "name": "Backend e APIs", "macrolote": "M01", "priority": "P0", "implementation": "CANDIDATE",
     "acceptance": "Servidor de aplicação com configuração validada, API versionada e readiness; /v1/observations preserva HOLD"},
    {"id": "P02", "name": "Persistência e dados", "macrolote": "M01", "priority": "P0", "implementation": "CANDIDATE",
     "acceptance": "Migrations versionadas; testes de FK, RLS e segregação entre dois tenants; restauração verificada"},
    {"id": "P03", "name": "Identidade e acesso", "macrolote": "M01", "priority": "P0", "implementation": "CANDIDATE",
     "acceptance": "IdP real validado em staging; negar emissor, audiência, assinatura, expiração e tenant incorretos; revogação comprovada"},
    {"id": "P04", "name": "Kernel e sandbox", "macrolote": "M02", "priority": "P0", "implementation": "CANDIDATE",
     "acceptance": "Tool gate fail-closed, quota, isolamento de rede e filesystem, kill switch e testes de bypass"},
    {"id": "P05", "name": "Políticas executáveis", "macrolote": "M02", "priority": "P0", "implementation": "CANDIDATE",
     "acceptance": "Versão e digest de política ligados a ação e evidência; negar falha de avaliação; autorização segregada de observação"},
    {"id": "P06", "name": "Motor de agentes", "macrolote": "M03", "priority": "P0", "implementation": "CANDIDATE",
     "acceptance": "Cadastro e versão imutável de agente; executar tarefa de leitura autorizada em sandbox e registrar resultado"},
    {"id": "P07", "name": "Orquestração", "macrolote": "M03", "priority": "P0", "implementation": "CANDIDATE",
     "acceptance": "Fila durável, idempotência, delegação de escopo limitado, timeout, cancelamento e falha de worker"},
    {"id": "P08", "name": "Modelos de IA", "macrolote": "M03", "priority": "P0", "implementation": "PLANNED",
     "acceptance": "Adaptador de fornecedor aprovado, modelo/prompt versionados, contabilização de uso e limite de custo"},
    {"id": "P09", "name": "Conhecimento e memória", "macrolote": "M04", "priority": "P1", "implementation": "PLANNED",
     "acceptance": "Ingestão de fonte autorizada; busca filtrada por tenant e ACL; citação, revogação e expiração de índice"},
    {"id": "P10", "name": "Ferramentas e conectores", "macrolote": "M04", "priority": "P1", "implementation": "CANDIDATE",
     "acceptance": "Conector aprovado com contrato de entrada/saída, escopo, timeout, idempotência, evidência e aprovação de efeitos"},
    {"id": "P11", "name": "Interface administrativa", "macrolote": "M05", "priority": "P1", "implementation": "PLANNED",
     "acceptance": "Portal com projetos, agentes, execuções, fila humana e auditoria; acesso e teclado validados"},
    {"id": "P12", "name": "Auditoria e telemetria", "macrolote": "M05", "priority": "P0", "implementation": "CANDIDATE",
     "acceptance": "Trilha correlacionada e protegida; evidência de decisão, modelo, ferramenta e custo; filtros de privacidade testados"},
    {"id": "P13", "name": "Infraestrutura e continuidade", "macrolote": "M05", "priority": "P0", "implementation": "PLANNED",
     "acceptance": "Staging isolado, CI/CD protegido, segredos externos, backup e restore, rollback ensaiado"},
    {"id": "P14", "name": "Homologação", "macrolote": "M06", "priority": "P0", "implementation": "PLANNED",
     "acceptance": "E2E representativo, red team, desempenho, revisão independente e riscos residuais decididos"},
    {"id": "P15", "name": "Release e ciclo de vida", "macrolote": "M06", "priority": "P0", "implementation": "PLANNED",
     "acceptance": "Manifesto por digest, aprovação segregada, rollback, monitoramento e autorização explícita de promoção"},
]


def main():
    if not ARCH.is_file():
        raise SystemExit("documento de arquitetura ausente")
    candidate = sum(1 for m in MODULES if m["implementation"] == "CANDIDATE")
    planned = sum(1 for m in MODULES if m["implementation"] == "PLANNED")
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "head": "f83d57cd",
        "source": "docs/architecture/PRODUCT_ARCHITECTURE.md",
        "scope": "DOCUMENTAL_OBSERVATION_ONLY",
        "production_authorized": False,
        "independent_review": "PENDING",
        "modules_total": len(MODULES),
        "candidate": candidate,
        "planned": planned,
        "functional_coverage_claimed": False,
        "modules": MODULES,
        "limitations": {
            "does_not_implement": True,
            "does_not_run_native_tests": True,
            "does_not_cover_p01_p15_functionally": True,
            "does_not_authorize_homologation_or_release": True,
            "note": "Registro do estado documentado. Não substitui implementação, testes nativos, revisão independente ou gates."
        }
    }
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "modules": len(MODULES),
        "candidate": candidate,
        "planned": planned,
        "functional_coverage_claimed": False,
        "report": str(REPORT)
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
