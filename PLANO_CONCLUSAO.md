# Plano de conclusão — Agents-CKO

Estado deste pacote: backup local de trabalho. Não é release, não é homologação e não autoriza promoção.

- `formal_approval`, `promotion_authorized` e `production_authorized` permanecem `false`.
- Versão zero imutável: `0e1740017bb2634ca1842a8eec35d220211dd056`.
- Commit de referência do desenho: `6364d626d1254d80b4ce93e287b39b6099fbfcfc`.
- HEAD remoto observado nesta sessão: `3b53e0ffa8fe47e4d0a057caf78e4a791f24db69`.
- Fontes do plano: `docs/architecture/PRODUCT_ARCHITECTURE.md` e `docs/architecture/RUNTIME_CONTRACTS.md` no repositório. Este arquivo não os substitui e não altera os artefatos canônicos.
- CI automática continua suspensa. Não há push neste pacote.

## O que o backup contém

Código da malha local, migrations `runtime/database/p02`, testes executados nesta sessão, console e este plano. Exclui `node_modules`, diretórios de dados PGLite, binários de PostgreSQL, cache e segredos. O segredo local `local-candidate` não é credencial e não pode sair do ambiente local.

## Norma que cada módulo tem de cumprir

Nenhuma função nova entra se não citar o identificador abaixo e o teste que a nega. Identificadores ausentes da arquitetura não são inventados aqui.

| Módulo | Norma | Aceite do desenho | Estado local |
|---|---|---|---|
| P01 | AGCKO-ARC-001, KRN-001, TOL-001 | API versionada, readiness, `/v1/observations` em HOLD | Contrato local fechado. Envelope HMAC candidato do repositório ainda não é o adaptador. |
| P02 | AGCKO-DAT-004, DAT-005, DAT-012, DAT-018 | Migration, FK, RLS, dois tenants, restauração | Parcial. PGLite, não PostgreSQL de sistema. Login nasce superusuário. |
| P03 | AGCKO-IAM-001, IAM-002, IAM-003, DAT-012 | IdP real em staging; negar iss, aud, assinatura, exp e tenant; revogação | Parcial. HMAC local. Sem OIDC nem JWKS. |
| P04 | AGCKO-KRN-001, SEC-001, HUM-001 | Gate fail-closed, quota, rede, filesystem, kill switch, bypass | Parcial. user/pid/net/ipc/uts/mount, chroot, caps e seccomp denylist. Sem Landlock. |
| P05 | AGCKO-OPA-001, OPA-003, OPA-004, AGT-003 | Digest de política na ação e na evidência; falha de avaliação nega | Parcial. Avaliador local de uma regra. 56 regras sem mapeamento. OPA ausente. |
| P06 | AGCKO-AGT-001, AGT-002, AGT-003, KRN-001 | Versão imutável; leitura autorizada em sandbox com resultado | Parcial. Uma leitura local. Sem ciclo no kernel de sistema. |
| P07 | AGCKO-MAS-001, MAS-002, KRN-001 | Fila durável, idempotência, delegação, timeout, cancelamento, falha de worker | Parcial. Fila em memória. Sem lease nem retry. |
| P08 | AGCKO-MDL-001, MDL-002, PMT-001, SUP-001 | Fornecedor aprovado, modelo e prompt versionados, custo | Ausente. Chamada externa bloqueada. |
| P09 | AGCKO-MEM-001, SRC-001, LIC-001, DAT-013, DAT-015 | Ingestão autorizada, busca por tenant e ACL, citação, revogação, TTL | Parcial. Uma fonte sintética. Sem índice. |
| P10 | AGCKO-TOL-001, TOL-002, MAS-002, IAM-002 | Contrato, escopo, timeout, idempotência, evidência, aprovação de efeito | Parcial. MCP local. Sem A2A nem conector externo. |
| P11 | AGCKO-ARC-001, GOV-005, HUM-001 | Portal de projetos, agentes, execuções, fila humana e auditoria | Parcial. Console da malha. Não é o portal. |
| P12 | AGCKO-OBS-001, OBS-002, EVD-002, AUD-003 | Trilha correlacionada, evidência de decisão, filtro de privacidade | Parcial. Trilha em memória. Sem exportação. |
| P13 | AGCKO-BCP-001, PRC-001, INC-002, SEC-002 | Staging, CI, cofre, backup, restore, rollback | Ausente. |
| P14 | AGCKO-EVL-001, RED-001, TST-001, REL-002 | E2E, red team, desempenho, revisão independente | Parcial. Testes de unidade locais. |
| P15 | AGCKO-REL-002, CHG-002, RET-004, GOV-001 | Manifesto por digest, aprovação segregada, rollback, promoção explícita | Ausente. |

Gates G01–G10, revisão independente e decisão de direitos continuam fora deste plano. Fechar um módulo aqui não os substitui.

## Fronteiras que nenhuma função pode cruzar

- TB01: o tenant sai do token verificado, nunca da URL.
- TB02: a sessão de aplicação não usa papel com BYPASSRLS. A migration roda em conexão separada e não permanece aberta.
- TB03: o kernel recusa efeito sem política, evidência, orçamento ou aprovação quando o desenho exige. Kill switch nega.
- TB04: saída de ferramenta e de modelo é dado não confiável. Nenhum endpoint indicado pelo conteúdo é chamado.
- TB05: quem pede não aprova a si mesmo. Evidência é append-only e não guarda segredo.
- TB06: promoção só com autorização explícita do proprietário. Este plano não a dá.
- POST `/v1/observations` permanece `RECORDED_HOLD` e `dispatch: false`.

## Funções que já existem e devem permanecer

Não reimplementar. Estender só onde a coluna “falta” estiver vazia no módulo correspondente.

| Função | Onde | Contrato que já cobre |
|---|---|---|
| `require_principal`, `hop`, `issue_token`, `revoke_token` | `runtime/app/main.py` | Tenant e papéis só depois da introspecção |
| `IdentityAdapter.authenticate`, `issue_token` | `runtime/app/auth/identity.py` | HMAC, aud, exp, jti |
| `RevocationLog.revoke`, `contains` | `runtime/services/identity_app.py` | Revogação que sobrevive ao processo |
| `PostgresStore` | `runtime/app/persistence/postgres_store.py` | RLS por `app.tenant_id`, outbox da execução |
| `Kernel.authorize_effect` | `runtime/app/kernel/gate.py` | Allowlist `local.read` e `local.list` |
| `run_isolated`, `sandbox_child.main` | `runtime/app/kernel/` | user, pid, net, chroot, caps, seccomp |
| `PolicyEvaluator.evaluate` | `runtime/app/policy/evaluator.py` | Uma regra local, falha fechada |
| `DurableQueue` | `runtime/app/orchestration/queue.py` | Transição em memória |
| `MCPGateway` | `runtime/app/tools/mcp_gateway.py` | Leitura local; efeito externo recusado |
| Catálogo, execução, aprovação, evidência | `runtime/services/*_app.py` | CRUD versionado, segregação, evidência interna |

## Funções que ainda faltam, por módulo

Cada linha é uma função a criar no serviço dono. Não criar um segundo gateway.

### P02 — fechar o que o motor permitir

- `PostgresStore.connect_as_role`: a conexão de trabalho nasce `agcko_app` com `NOBYPASSRLS`. Enquanto o protocolo nascer superusuário, a função deve falhar fechada se `SET ROLE` não ocorrer antes de qualquer leitura.
- `restore_database(service)`: restaura catálogo, execução, evidência e aprovação e prova que o outro tenant continua invisível. O `dumpDataDir` atual não substitui backup físico de PostgreSQL.
- `verify_restore`: conta linhas por tenant depois da carga e aborta se o papel efetivo for superusuário.

Bloqueio: PostgreSQL de sistema não sobe neste ambiente. Sem isso, P02 não fecha.

### P03 — identidade

- `OidcVerifier.verify(token)`: valida assinatura contra JWKS, `iss`, `aud`, `exp`, `nbf` e `tenant` de vínculo. Recusa o HMAC local fora de `AGCKO_ENV=local`.
- `WorkloadToken.issue` e `revoke`: token de serviço distinto do token humano, como o contrato pede.
- `SessionStore.bind_tenant`: o tenant não é um campo livre do cliente.

Bloqueio: não há IdP de staging. Sem ele, P03 não fecha.

### P04 — kernel

- `Kernel.authorize_effect`: passar a receber orçamento, digest de política e kill switch vindos do pedido, não constantes `True`.
- `SandboxProfile`: denylist atual mais allowlist mínima do interpretador quando o conjunto de syscalls estiver medido. Landlock entra só se o kernel passar a responder.
- `quota_account(tenant, run)`: 429 quando o orçamento acaba, antes do efeito.

### P05 — política

- `PolicyStore.resolve(policy_id) -> (version, digest)`: a política física existe e o digest entra na evidência.
- `OpaEvaluator.evaluate`: nega se o servidor não responde. O avaliador local não decide efeito externo.
- Mapeamento das 56 regras candidatas para arquivos Rego, uma regra por decisão, sem duplicar autoridade. As 6 políticas e 14 templates POL já reconciliados no repositório são a fonte. Não criar um oitavo registro.

### P06 e P07 — agente e fila

- `Catalog.resolve(agent_version) -> refs`: modelo, prompt, ferramenta e política por digest. Referência ausente bloqueia o run.
- `RunStore.create`: estados do contrato `DRAFT -> VALIDATED -> QUEUED -> RUNNING -> SUCCEEDED | FAILED | CANCELLED`. O estado local `COMPLETED` passa a `SUCCEEDED` sem reescrever histórico já gravado: migration aditiva, não update cego.
- `Queue.lease(worker_id, ttl)` e `heartbeat`: a fila deixa de ser o objeto em memória do processo.
- `Queue.fail(run_id, attempt)`: retry cria tentativa nova. Efeito externo incerto não é repetido.
- `cancel`: `CANCEL_REQUESTED` impede passo novo e reconcilia efeito já iniciado.

### P08 — modelo

- `ModelGateway.complete(model_ref, prompt_ref, budget)`: só modelo aprovado. Retorno é conteúdo não confiável mais uso e custo. Sem ferramenta implícita.
- `UsageLedger.record`: custo na mesma transação da evidência.
- Sem fornecedor aprovado e sem decisão de compra, a função permanece desligada. Não simular resposta de modelo como se fosse o adaptador.

### P09 — conhecimento

- `SourceRegistry.ingest`: exige decisão de direitos, classificação e TTL. Fonte sem direito não entra.
- `Retriever.search`: filtro de tenant e ACL antes da recuperação, rechecagem no uso.
- `IndexRevoker.revoke(source_id)`: suspende derivados. O índice não é fonte de verdade.

### P10 — ferramentas

- `ToolContract`: schema de entrada e saída, efeito, prazo, idempotência e se exige aprovação humana.
- `ToolGateway.invoke`: allowlist, timeout, saída validada. `remote.delete` continua recusado.
- `A2ADispatch`: mensagem com hop budget. Rejeita ciclo e replay. Não implementar até P07 ter lease.

### P11 — interface

- Telas de projetos, agentes, execuções, fila de aprovação e trilha. A UI fala só com o gateway.
- O console atual permanece como vista da malha. Não vira um segundo portal paralelo.

### P12 — auditoria

- `AuditStore.append`: mesmo `correlation_id` da requisição, digest de política e de pedido, sem prompt integral e sem segredo.
- `EvidenceExport`: só para papel auditor, verificável, sem dado desnecessário.

### P13 a P15

- Staging separado, cofre, CI protegida, backup e rollback ensaiados.
- E2E do cenário vertical do contrato, inclusive os negativos: tenant trocado, injeção, ferramenta proibida, política vencida, quota, revogação, timeout e cancelamento.
- Manifesto por digest e promoção explícita. Até lá os três flags permanecem `false`.

## Ordem

Não avançar de fase com o teste da anterior vermelho.

1. Alinhar estados e o envelope de observação ao contrato, sem apagar evidência já registrada.
2. Conexão que não nasce superusuário e restore dos quatro serviços no PostgreSQL de verdade.
3. OIDC de staging e revogação contra o IdP, com o HMAC local confinado a `AGCKO_ENV=local`.
4. Orçamento e kill switch no kernel; seccomp medido.
5. OPA com as 56 regras mapeadas às políticas já reconciliadas.
6. Fila durável, tentativas e cancelamento.
7. Conhecimento e ferramentas só de leitura, ainda sem efeito externo.
8. Portal sobre o mesmo gateway.
9. Trilha exportável.
10. Staging, E2E, revisão independente e, só então, decisão de release pelo proprietário.

## Ferramentas

Usar as que o aceite pede. Não acrescentar fornecedor que a arquitetura não nomeia.

- API: FastAPI, já em uso.
- Dados: PostgreSQL com RLS. PGLite fica só como substituto local e não conta como restauração.
- Identidade: OIDC com JWKS. O HMAC atual é candidato local.
- Política: OPA/Rego. O avaliador Python não autoriza efeito externo.
- Fila: a tabela de outbox já existe na execução; o consumidor com lease ainda não.
- Isolamento: namespaces, chroot, capacidades e seccomp, já provados. Landlock quando o kernel deixar de responder ENOSYS.
- Interface: o console TanStack atual, estendido, não um segundo aplicativo.
- Prova: os testes em `runtime/tests/app` mais o cenário vertical e os negativos do contrato.

## Rollback

O backup é cópia. Não substitui o repositório. Para desfazer a malha local, parar os processos nas portas 8090–8096 e 5541–5545 e voltar à árvore do commit de referência. Não apagar a versão zero. Não reativar a CI a partir deste pacote.
