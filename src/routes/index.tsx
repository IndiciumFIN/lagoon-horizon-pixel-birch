import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";

export const Route = createFileRoute("/")({ component: Review });

type Step = { label: string; ok: boolean; detail: string };
type MeshService = {
  name: string;
  status: string;
  mode?: string;
  owns?: string[];
  idp?: string;
  external?: boolean;
  store?: string;
  sandbox?: string;
};
type Mesh = {
  shared_database: boolean;
  mtls: boolean;
  formal_approval: boolean;
  production_authorized: boolean;
  calls: string[];
  services: MeshService[];
};

const SERVICE_LABEL: Record<string, string> = {
  identity: "Identidade",
  catalog: "Catálogo",
  execution: "Execução",
  approvals: "Aprovação",
  evidence: "Evidência",
  tools: "Ferramentas",
};

const SERVICE_ROLE: Record<string, string> = {
  identity: "Único processo que assina o token. O IdP externo continua em espera.",
  catalog: "Projetos e versões de agente. Esse estado não sai daqui.",
  execution: "Fila e kernel. A leitura entra em namespaces e não guarda evidência.",
  approvals: "Decisão de revisor. Quem solicita não aprova a si mesmo.",
  evidence: "Aceita registro só quando o chamador interno é a execução.",
  tools: "MCP local de leitura. Efeito externo fica recusado.",
};

type State = "fechado" | "parcial" | "ausente" | "bloqueado";

const MODULES: { id: string; name: string; state: State; gap: string }[] = [
  { id: "P01", name: "Backend e APIs", state: "fechado", gap: "Contrato local fechado no gateway: saúde, drenagem, CRUD versionado, agentes imutáveis, execução, cancelamento, aprovação segregada, evidência e observação em HOLD." },
  { id: "P02", name: "Persistência", state: "parcial", gap: "A sessão fica em agcko_app e não contorna a RLS. O banco do catálogo foi reiniciado e os quatro diretórios foram descarregados e recarregados. O login do protocolo ainda nasce como superusuário, o PostgreSQL do sistema não sobe aqui e isto não é backup de produção." },
  { id: "P03", name: "Identidade", state: "parcial", gap: "Token HMAC local, com expiração, audiência e revogação que sobrevive ao restart. O token antigo sem assinatura é recusado. Sem OIDC, JWKS ou IdP externo." },
  { id: "P04", name: "Kernel e sandbox", state: "parcial", gap: "A leitura entra em user, pid, net, ipc, uts e mount. Fica sem capacidades, sem rede e sem o filesystem do host, com seccomp em denylist. Landlock, time namespace, cgroup de memória e AppArmor não funcionam aqui. Não é runtime de produção." },
  { id: "P05", name: "Políticas", state: "parcial", gap: "Avaliador local. OPA/Rego não roda e as 56 regras seguem sem mapeamento físico." },
  { id: "P06", name: "Motor de agentes", state: "parcial", gap: "Cadastro versionado no catálogo e uma leitura local. Sem ciclo operacional no kernel de sistema." },
  { id: "P07", name: "Orquestração", state: "parcial", gap: "Fila em memória na execução. Sem workers persistentes, retry ou recuperação." },
  { id: "P08", name: "Modelos de IA", state: "ausente", gap: "Nenhum adaptador. Chamadas externas permanecem bloqueadas." },
  { id: "P09", name: "Conhecimento", state: "parcial", gap: "Uma fonte sintética na execução. Sem ingestão, busca ou revogação de índice." },
  { id: "P10", name: "Ferramentas", state: "parcial", gap: "Serviço de ferramentas com MCP local. Sem gateway remoto, A2A ou conector externo." },
  { id: "P11", name: "Interface", state: "parcial", gap: "Esta tela mostra a malha. Não é o portal administrativo pedido." },
  { id: "P12", name: "Auditoria", state: "parcial", gap: "Trilha em memória por serviço. Sem exportação nem reconciliação com banco." },
  { id: "P13", name: "Infraestrutura", state: "ausente", gap: "Sem staging, imagens, segredos, backup ou pipeline. A CI continua suspensa." },
  { id: "P14", name: "Homologação", state: "parcial", gap: "Contrato local coberto por testes de unidade. Sem E2E, carga, segurança formal ou restore." },
  { id: "P15", name: "Release", state: "ausente", gap: "Sem promoção, SBOM de produto ou rollback. Nenhuma tag foi criada." },
];

const STATE_LABEL: Record<State, string> = {
  fechado: "Contrato fechado",
  parcial: "Parcial",
  ausente: "Não entregue",
  bloqueado: "Bloqueado",
};

const ORDER = ["identity", "catalog", "execution", "approvals", "evidence", "tools"];

function hopLabel(hop: string) {
  const names: Record<string, string> = { gateway: "Gateway", ...SERVICE_LABEL };
  return hop
    .split(" -> ")
    .map((part) => names[part] ?? part)
    .join(" → ");
}

async function call(path: string, init?: RequestInit) {
  const res = await fetch(path, init);
  const text = await res.text();
  let body: unknown = text;
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    body = text;
  }
  return { status: res.status, body };
}

async function localToken(subject: string, tenant: string, roles: string[]) {
  const issued = await call("/engine/v1/tokens", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ subject, tenant_id: tenant, roles }),
  });
  const token = (issued.body as { token?: string })?.token;
  if (issued.status !== 200 || !token) {
    throw new Error("sem token");
  }
  return `Bearer ${token}`;
}

function Review() {
  const [steps, setSteps] = useState<Step[]>([]);
  const [busy, setBusy] = useState(false);
  const [mesh, setMesh] = useState<Mesh | null>(null);

  useEffect(() => {
    call("/engine/v1/architecture").then((result) => {
      if (result.status === 200 && result.body && typeof result.body === "object") {
        setMesh(result.body as Mesh);
      }
    });
  }, []);

  const services = ORDER.map((name) => mesh?.services.find((item) => item.name === name) ?? { name, status: "…" });
  const lateral = (mesh?.calls ?? []).filter((hop) => !hop.startsWith("gateway "));
  const http = mesh ? mesh.services.every((item) => item.mode === "http") : false;
  const postgresCount = mesh ? mesh.services.filter((item) => item.store === "postgres").length : 0;
  const counts = {
    fechado: MODULES.filter((m) => m.state === "fechado").length,
    parcial: MODULES.filter((m) => m.state === "parcial").length,
    ausente: MODULES.filter((m) => m.state === "ausente").length,
  };

  async function runFlow() {
    setBusy(true);
    const log: Step[] = [];
    const push = (label: string, ok: boolean, detail: string) => {
      log.push({ label, ok, detail });
      setSteps([...log]);
    };
    try {
      const token = await localToken("user-a", "tenant-a", ["admin", "author", "auditor"]);
      const other = await localToken("user-b", "tenant-b", ["admin"]);
      const live = await call("/engine/health/live");
      push("Motor local", live.status === 200, live.status === 200 ? "Gateway responde e recusa promoção." : "Indisponível.");
      if (live.status !== 200) return;
      const project = await call("/engine/v1/projects", {
        method: "POST",
        headers: { Authorization: token, "Content-Type": "application/json" },
        body: JSON.stringify({ name: "Leitura local", purpose: "tarefa autorizada de leitura" }),
      });
      const projectId = (project.body as { id?: string })?.id;
      push("Catálogo", project.status === 200 && !!projectId, projectId ? "Projeto ficou no serviço de catálogo." : "Falhou.");
      const agent = await call(`/engine/v1/projects/${projectId}/agents`, {
        method: "POST",
        headers: { Authorization: token, "Content-Type": "application/json" },
        body: JSON.stringify({ spec: "agente-leitura-v1" }),
      });
      push("Agente", agent.status === 200, agent.status === 200 ? "Versão 1 no catálogo." : "Falhou.");
      const run = await call("/engine/v1/runs", {
        method: "POST",
        headers: { Authorization: token, "Content-Type": "application/json" },
        body: JSON.stringify({
          agent_version: "1",
          task: "ler fonte local autorizada",
          idempotency_key: `k-${Date.now()}`,
        }),
      });
      const runId = (run.body as { run_id?: string })?.run_id;
      push("Execução", run.status === 202 && !!runId, run.status === 202 ? "Fila aceita no serviço de execução." : "Falhou.");
      const executed = await call(`/engine/v1/runs/${runId}/execute`, {
        method: "POST",
        headers: { Authorization: token, "Content-Type": "application/json" },
      });
      const state = (executed.body as { state?: string })?.state;
      push("Evidência", state === "COMPLETED", state === "COMPLETED" ? "Execução gravou no serviço de evidência." : "Negada ou incompleta.");
      const hold = await call("/engine/v1/observations", { method: "POST" });
      const holdBody = hold.body as { status?: string; dispatch?: boolean };
      push("Observação", holdBody.status === "RECORDED_HOLD" && holdBody.dispatch === false, "HOLD no gateway. Sem despacho.");
      const cross = await call(`/engine/v1/projects/${projectId}`, { headers: { Authorization: other } });
      push("Outro tenant", cross.status === 404, cross.status === 404 ? "O catálogo não revela o projeto." : "Vazou.");
      const denied = await call("/engine/v1/tools/remote.delete/invoke", {
        method: "POST",
        headers: { Authorization: token, "Content-Type": "application/json" },
        body: "{}",
      });
      push("Ferramentas", (denied.body as { ok?: boolean }).ok === false, "O serviço recusou a ferramenta.");
    } catch {
      push("Motor local", false, "Não foi possível falar com o gateway.");
    } finally {
      setBusy(false);
    }
  }

  const passed = steps.filter((s) => s.ok).length;

  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-8 sm:px-6 sm:py-10">
      <header className="flex max-w-3xl flex-col gap-3">
        <p className="font-mono text-xs tracking-wide text-faint">malha HTTP · estado em PostgreSQL · produção recusada</p>
        <h1 className="font-display text-4xl leading-tight font-medium tracking-tight sm:text-5xl">
          Arquitetura de microserviços
        </h1>
        <p className="max-w-2xl text-base text-muted">
          O navegador só fala com o gateway. Identidade, catálogo, execução, aprovação, evidência e ferramentas não dividem estado.
          Produção, promoção e aprovação formal continuam recusadas.
        </p>
      </header>

      <section className="rounded-[20px] border border-line bg-elevated p-5">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-xl">
            <p className="font-mono text-xs text-faint">borda única</p>
            <h2 className="mt-1 font-display text-3xl font-medium">Gateway</h2>
            <p className="mt-2 text-sm text-muted">
              Autentica, aplica drenagem e segura a observação em HOLD. Não armazena projeto, execução nem evidência.
            </p>
          </div>
          <dl className="grid grid-cols-2 gap-x-8 gap-y-3 sm:grid-cols-4 lg:grid-cols-2">
            <Fact
              k="Banco"
              v={mesh ? (postgresCount ? `${postgresCount} em PostgreSQL` : mesh.shared_database ? "compartilhado" : "separado") : "…"}
            />
            <Fact k="Transporte" v={mesh ? (http ? "HTTP" : "em processo") : "…"} />
            <Fact k="mTLS" v={mesh ? (mesh.mtls ? "sim" : "não") : "…"} />
            <Fact k="Produção" v={mesh ? (mesh.production_authorized ? "autorizada" : "recusada") : "…"} />
          </dl>
        </div>
      </section>

      <div className="flex justify-center" aria-hidden="true">
        <div className="h-6 w-px bg-line-strong" />
      </div>

      <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {services.map((service) => (
          <article key={service.name} className="rounded-[20px] border border-line bg-elevated px-4 py-4">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-lg font-medium">{SERVICE_LABEL[service.name] ?? service.name}</h2>
              <span className={service.status === "live" ? "font-mono text-xs text-ok" : "font-mono text-xs text-faint"}>
                {service.status}
              </span>
            </div>
            <p className="mt-1 font-mono text-xs text-faint">
              {service.owns?.join(" · ") || "aguardando malha"}
              {service.mode ? ` · ${service.mode}` : ""}
              {service.store ? ` · ${service.store}` : ""}
            </p>
            <p className="mt-2 text-sm text-muted">{SERVICE_ROLE[service.name]}</p>
            {service.idp ? (
              <p className="mt-2 font-mono text-xs text-faint">
                {service.idp === "local-hmac" ? "HMAC local" : service.idp}
              </p>
            ) : null}
            {service.sandbox ? <p className="mt-2 font-mono text-xs text-faint">pid 1 · sem rede · sem caps · seccomp</p> : null}
            {service.external === false ? <p className="mt-2 font-mono text-xs text-faint">externo recusado</p> : null}
          </article>
        ))}
      </section>

      <section className="rounded-[20px] border border-line px-4 py-3">
        <p className="font-mono text-xs text-faint">salto entre serviços</p>
        <p className="mt-1 text-sm">
          {lateral.length ? lateral.map(hopLabel).join(" · ") : "Execução → Evidência"}
        </p>
        <p className="mt-1 text-sm text-muted">
          Os outros caminhos saem do gateway. A evidência não é um campo na memória da execução.
        </p>
      </section>

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(18rem,0.8fr)]">
        <aside className="order-1 flex flex-col gap-4 rounded-[20px] border border-line bg-elevated p-5 lg:order-2">
          <div>
            <h2 className="text-lg font-medium">Atravessar a malha</h2>
            <p className="mt-2 text-sm text-muted">
              Catálogo cria o projeto, execução lê a fonte local e grava evidência no outro serviço.
            </p>
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={runFlow}
            className="h-11 rounded-[12px] bg-accent px-4 text-sm font-medium text-accent-fg transition-opacity duration-150 disabled:opacity-60"
          >
            {busy ? "Executando" : "Rodar o escopo local"}
          </button>
          {steps.length === 0 ? (
            <p className="text-sm text-faint">Nenhuma passagem nesta sessão.</p>
          ) : (
            <ol className="flex flex-col gap-2">
              <li className="font-mono text-xs text-faint tabular-nums">
                {passed}/{steps.length} neste ambiente
              </li>
              {steps.map((step) => (
                <li key={step.label} className="rounded-[12px] bg-subtle px-3 py-2">
                  <div className="flex items-center justify-between gap-3">
                    <span className="text-sm">{step.label}</span>
                    <span className={step.ok ? "font-mono text-xs text-ok" : "font-mono text-xs text-bad"}>
                      {step.ok ? "ok" : "falha"}
                    </span>
                  </div>
                  <p className="mt-1 text-sm text-muted">{step.detail}</p>
                </li>
              ))}
            </ol>
          )}
        </aside>

        <section className="order-2 overflow-hidden rounded-[20px] border border-line bg-elevated lg:order-1">
          <div className="flex items-baseline justify-between gap-4 border-b border-line px-5 py-4">
            <h2 className="text-lg font-medium">O que isto não é</h2>
            <p className="font-mono text-xs text-faint tabular-nums">
              {counts.fechado} fechado · {counts.parcial} parciais · {counts.ausente} ausentes
            </p>
          </div>
          <ol>
            {MODULES.map((mod) => (
              <li key={mod.id} className="grid gap-2 border-b border-line px-5 py-4 last:border-b-0 sm:grid-cols-[4.5rem_1fr_auto] sm:items-start sm:gap-4">
                <span className="font-mono text-xs text-faint">{mod.id}</span>
                <div>
                  <p className="font-medium">{mod.name}</p>
                  <p className="mt-1 text-sm text-muted">{mod.gap}</p>
                </div>
                <span className="w-fit rounded-full border border-line px-2.5 py-1 font-mono text-xs text-muted">
                  {STATE_LABEL[mod.state]}
                </span>
              </li>
            ))}
          </ol>
        </section>
      </div>
    </main>
  );
}

function Fact({ k, v }: { k: string; v: string }) {
  return (
    <div>
      <dt className="font-mono text-xs text-faint">{k}</dt>
      <dd className="text-sm">{v}</dd>
    </div>
  );
}
