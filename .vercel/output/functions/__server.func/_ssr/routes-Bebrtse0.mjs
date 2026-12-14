import { i as __toESM } from "../_runtime.mjs";
import { K as require_react, b as require_jsx_runtime } from "../_libs/@tanstack/react-router+[...].mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/routes-Bebrtse0.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
var SERVICE_LABEL = {
	identity: "Identidade",
	catalog: "Catálogo",
	execution: "Execução",
	approvals: "Aprovação",
	evidence: "Evidência",
	tools: "Ferramentas"
};
var SERVICE_ROLE = {
	identity: "Único processo que assina o token. O IdP externo continua em espera.",
	catalog: "Projetos e versões de agente. Esse estado não sai daqui.",
	execution: "Fila, kernel e leitura isolada. Não guarda evidência.",
	approvals: "Decisão de revisor. Quem solicita não aprova a si mesmo.",
	evidence: "Aceita registro só quando o chamador interno é a execução.",
	tools: "MCP local de leitura. Efeito externo fica recusado."
};
var MODULES = [
	{
		id: "P01",
		name: "Backend e APIs",
		state: "fechado",
		gap: "Contrato local fechado no gateway: saúde, drenagem, CRUD versionado, agentes imutáveis, execução, cancelamento, aprovação segregada, evidência e observação em HOLD."
	},
	{
		id: "P02",
		name: "Persistência",
		state: "parcial",
		gap: "A sessão fica em agcko_app e não contorna a RLS. O banco do catálogo foi reiniciado e os quatro diretórios foram descarregados e recarregados. O login do protocolo ainda nasce como superusuário, o PostgreSQL do sistema não sobe aqui e isto não é backup de produção."
	},
	{
		id: "P03",
		name: "Identidade",
		state: "parcial",
		gap: "Token HMAC local, com expiração, audiência e revogação que sobrevive ao restart. O token antigo sem assinatura é recusado. Sem OIDC, JWKS ou IdP externo."
	},
	{
		id: "P04",
		name: "Kernel e sandbox",
		state: "parcial",
		gap: "A leitura roda em outro processo, sem rede, e o chroot impede abrir arquivo do host. Sem Landlock, seccomp ou runtime de produção."
	},
	{
		id: "P05",
		name: "Políticas",
		state: "parcial",
		gap: "Avaliador local. OPA/Rego não roda e as 56 regras seguem sem mapeamento físico."
	},
	{
		id: "P06",
		name: "Motor de agentes",
		state: "parcial",
		gap: "Cadastro versionado no catálogo e uma leitura local. Sem ciclo operacional no kernel de sistema."
	},
	{
		id: "P07",
		name: "Orquestração",
		state: "parcial",
		gap: "Fila em memória na execução. Sem workers persistentes, retry ou recuperação."
	},
	{
		id: "P08",
		name: "Modelos de IA",
		state: "ausente",
		gap: "Nenhum adaptador. Chamadas externas permanecem bloqueadas."
	},
	{
		id: "P09",
		name: "Conhecimento",
		state: "parcial",
		gap: "Uma fonte sintética na execução. Sem ingestão, busca ou revogação de índice."
	},
	{
		id: "P10",
		name: "Ferramentas",
		state: "parcial",
		gap: "Serviço de ferramentas com MCP local. Sem gateway remoto, A2A ou conector externo."
	},
	{
		id: "P11",
		name: "Interface",
		state: "parcial",
		gap: "Esta tela mostra a malha. Não é o portal administrativo pedido."
	},
	{
		id: "P12",
		name: "Auditoria",
		state: "parcial",
		gap: "Trilha em memória por serviço. Sem exportação nem reconciliação com banco."
	},
	{
		id: "P13",
		name: "Infraestrutura",
		state: "ausente",
		gap: "Sem staging, imagens, segredos, backup ou pipeline. A CI continua suspensa."
	},
	{
		id: "P14",
		name: "Homologação",
		state: "parcial",
		gap: "Contrato local coberto por testes de unidade. Sem E2E, carga, segurança formal ou restore."
	},
	{
		id: "P15",
		name: "Release",
		state: "ausente",
		gap: "Sem promoção, SBOM de produto ou rollback. Nenhuma tag foi criada."
	}
];
var STATE_LABEL = {
	fechado: "Contrato fechado",
	parcial: "Parcial",
	ausente: "Não entregue",
	bloqueado: "Bloqueado"
};
var ORDER = [
	"identity",
	"catalog",
	"execution",
	"approvals",
	"evidence",
	"tools"
];
function hopLabel(hop) {
	const names = {
		gateway: "Gateway",
		...SERVICE_LABEL
	};
	return hop.split(" -> ").map((part) => names[part] ?? part).join(" → ");
}
async function call(path, init) {
	const res = await fetch(path, init);
	const text = await res.text();
	let body = text;
	try {
		body = text ? JSON.parse(text) : null;
	} catch {
		body = text;
	}
	return {
		status: res.status,
		body
	};
}
async function localToken(subject, tenant, roles) {
	const issued = await call("/engine/v1/tokens", {
		method: "POST",
		headers: { "Content-Type": "application/json" },
		body: JSON.stringify({
			subject,
			tenant_id: tenant,
			roles
		})
	});
	const token = issued.body?.token;
	if (issued.status !== 200 || !token) throw new Error("sem token");
	return `Bearer ${token}`;
}
function Review() {
	const [steps, setSteps] = (0, import_react.useState)([]);
	const [busy, setBusy] = (0, import_react.useState)(false);
	const [mesh, setMesh] = (0, import_react.useState)(null);
	(0, import_react.useEffect)(() => {
		call("/engine/v1/architecture").then((result) => {
			if (result.status === 200 && result.body && typeof result.body === "object") setMesh(result.body);
		});
	}, []);
	const services = ORDER.map((name) => mesh?.services.find((item) => item.name === name) ?? {
		name,
		status: "…"
	});
	const lateral = (mesh?.calls ?? []).filter((hop) => !hop.startsWith("gateway "));
	const http = mesh ? mesh.services.every((item) => item.mode === "http") : false;
	const postgresCount = mesh ? mesh.services.filter((item) => item.store === "postgres").length : 0;
	const counts = {
		fechado: MODULES.filter((m) => m.state === "fechado").length,
		parcial: MODULES.filter((m) => m.state === "parcial").length,
		ausente: MODULES.filter((m) => m.state === "ausente").length
	};
	async function runFlow() {
		setBusy(true);
		const log = [];
		const push = (label, ok, detail) => {
			log.push({
				label,
				ok,
				detail
			});
			setSteps([...log]);
		};
		try {
			const token = await localToken("user-a", "tenant-a", [
				"admin",
				"author",
				"auditor"
			]);
			const other = await localToken("user-b", "tenant-b", ["admin"]);
			const live = await call("/engine/health/live");
			push("Motor local", live.status === 200, live.status === 200 ? "Gateway responde e recusa promoção." : "Indisponível.");
			if (live.status !== 200) return;
			const project = await call("/engine/v1/projects", {
				method: "POST",
				headers: {
					Authorization: token,
					"Content-Type": "application/json"
				},
				body: JSON.stringify({
					name: "Leitura local",
					purpose: "tarefa autorizada de leitura"
				})
			});
			const projectId = project.body?.id;
			push("Catálogo", project.status === 200 && !!projectId, projectId ? "Projeto ficou no serviço de catálogo." : "Falhou.");
			const agent = await call(`/engine/v1/projects/${projectId}/agents`, {
				method: "POST",
				headers: {
					Authorization: token,
					"Content-Type": "application/json"
				},
				body: JSON.stringify({ spec: "agente-leitura-v1" })
			});
			push("Agente", agent.status === 200, agent.status === 200 ? "Versão 1 no catálogo." : "Falhou.");
			const run = await call("/engine/v1/runs", {
				method: "POST",
				headers: {
					Authorization: token,
					"Content-Type": "application/json"
				},
				body: JSON.stringify({
					agent_version: "1",
					task: "ler fonte local autorizada",
					idempotency_key: `k-${Date.now()}`
				})
			});
			const runId = run.body?.run_id;
			push("Execução", run.status === 202 && !!runId, run.status === 202 ? "Fila aceita no serviço de execução." : "Falhou.");
			const state = (await call(`/engine/v1/runs/${runId}/execute`, {
				method: "POST",
				headers: {
					Authorization: token,
					"Content-Type": "application/json"
				}
			})).body?.state;
			push("Evidência", state === "COMPLETED", state === "COMPLETED" ? "Execução gravou no serviço de evidência." : "Negada ou incompleta.");
			const holdBody = (await call("/engine/v1/observations", { method: "POST" })).body;
			push("Observação", holdBody.status === "RECORDED_HOLD" && holdBody.dispatch === false, "HOLD no gateway. Sem despacho.");
			const cross = await call(`/engine/v1/projects/${projectId}`, { headers: { Authorization: other } });
			push("Outro tenant", cross.status === 404, cross.status === 404 ? "O catálogo não revela o projeto." : "Vazou.");
			push("Ferramentas", (await call("/engine/v1/tools/remote.delete/invoke", {
				method: "POST",
				headers: {
					Authorization: token,
					"Content-Type": "application/json"
				},
				body: "{}"
			})).body.ok === false, "O serviço recusou a ferramenta.");
		} catch {
			push("Motor local", false, "Não foi possível falar com o gateway.");
		} finally {
			setBusy(false);
		}
	}
	const passed = steps.filter((s) => s.ok).length;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("main", {
		className: "mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-8 sm:px-6 sm:py-10",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("header", {
				className: "flex max-w-3xl flex-col gap-3",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "font-mono text-xs tracking-wide text-faint",
						children: "malha HTTP · estado em PostgreSQL · produção recusada"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", {
						className: "font-display text-4xl leading-tight font-medium tracking-tight sm:text-5xl",
						children: "Arquitetura de microserviços"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "max-w-2xl text-base text-muted",
						children: "O navegador só fala com o gateway. Identidade, catálogo, execução, aprovação, evidência e ferramentas não dividem estado. Produção, promoção e aprovação formal continuam recusadas."
					})
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
				className: "rounded-[20px] border border-line bg-elevated p-5",
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "max-w-xl",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "font-mono text-xs text-faint",
								children: "borda única"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
								className: "mt-1 font-display text-3xl font-medium",
								children: "Gateway"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "mt-2 text-sm text-muted",
								children: "Autentica, aplica drenagem e segura a observação em HOLD. Não armazena projeto, execução nem evidência."
							})
						]
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("dl", {
						className: "grid grid-cols-2 gap-x-8 gap-y-3 sm:grid-cols-4 lg:grid-cols-2",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Fact, {
								k: "Banco",
								v: mesh ? postgresCount ? `${postgresCount} em PostgreSQL` : mesh.shared_database ? "compartilhado" : "separado" : "…"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Fact, {
								k: "Transporte",
								v: mesh ? http ? "HTTP" : "em processo" : "…"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Fact, {
								k: "mTLS",
								v: mesh ? mesh.mtls ? "sim" : "não" : "…"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Fact, {
								k: "Produção",
								v: mesh ? mesh.production_authorized ? "autorizada" : "recusada" : "…"
							})
						]
					})]
				})
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "flex justify-center",
				"aria-hidden": "true",
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "h-6 w-px bg-line-strong" })
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
				className: "grid gap-3 sm:grid-cols-2 lg:grid-cols-3",
				children: services.map((service) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("article", {
					className: "rounded-[20px] border border-line bg-elevated px-4 py-4",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "flex items-center justify-between gap-3",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
								className: "text-lg font-medium",
								children: SERVICE_LABEL[service.name] ?? service.name
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
								className: service.status === "live" ? "font-mono text-xs text-ok" : "font-mono text-xs text-faint",
								children: service.status
							})]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
							className: "mt-1 font-mono text-xs text-faint",
							children: [
								service.owns?.join(" · ") || "aguardando malha",
								service.mode ? ` · ${service.mode}` : "",
								service.store ? ` · ${service.store}` : ""
							]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "mt-2 text-sm text-muted",
							children: SERVICE_ROLE[service.name]
						}),
						service.idp ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "mt-2 font-mono text-xs text-faint",
							children: service.idp === "local-hmac" ? "HMAC local" : service.idp
						}) : null,
						service.sandbox ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "mt-2 font-mono text-xs text-faint",
							children: "processo · sem rede · chroot"
						}) : null,
						service.external === false ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "mt-2 font-mono text-xs text-faint",
							children: "externo recusado"
						}) : null
					]
				}, service.name))
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
				className: "rounded-[20px] border border-line px-4 py-3",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "font-mono text-xs text-faint",
						children: "salto entre serviços"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "mt-1 text-sm",
						children: lateral.length ? lateral.map(hopLabel).join(" · ") : "Execução → Evidência"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "mt-1 text-sm text-muted",
						children: "Os outros caminhos saem do gateway. A evidência não é um campo na memória da execução."
					})
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(18rem,0.8fr)]",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("aside", {
					className: "order-1 flex flex-col gap-4 rounded-[20px] border border-line bg-elevated p-5 lg:order-2",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
							className: "text-lg font-medium",
							children: "Atravessar a malha"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "mt-2 text-sm text-muted",
							children: "Catálogo cria o projeto, execução lê a fonte local e grava evidência no outro serviço."
						})] }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
							type: "button",
							disabled: busy,
							onClick: runFlow,
							className: "h-11 rounded-[12px] bg-accent px-4 text-sm font-medium text-accent-fg transition-opacity duration-150 disabled:opacity-60",
							children: busy ? "Executando" : "Rodar o escopo local"
						}),
						steps.length === 0 ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "text-sm text-faint",
							children: "Nenhuma passagem nesta sessão."
						}) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("ol", {
							className: "flex flex-col gap-2",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
								className: "font-mono text-xs text-faint tabular-nums",
								children: [
									passed,
									"/",
									steps.length,
									" neste ambiente"
								]
							}), steps.map((step) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
								className: "rounded-[12px] bg-subtle px-3 py-2",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
									className: "flex items-center justify-between gap-3",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
										className: "text-sm",
										children: step.label
									}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
										className: step.ok ? "font-mono text-xs text-ok" : "font-mono text-xs text-bad",
										children: step.ok ? "ok" : "falha"
									})]
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "mt-1 text-sm text-muted",
									children: step.detail
								})]
							}, step.label))]
						})
					]
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
					className: "order-2 overflow-hidden rounded-[20px] border border-line bg-elevated lg:order-1",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "flex items-baseline justify-between gap-4 border-b border-line px-5 py-4",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
							className: "text-lg font-medium",
							children: "O que isto não é"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
							className: "font-mono text-xs text-faint tabular-nums",
							children: [
								counts.fechado,
								" fechado · ",
								counts.parcial,
								" parciais · ",
								counts.ausente,
								" ausentes"
							]
						})]
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", { children: MODULES.map((mod) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
						className: "grid gap-2 border-b border-line px-5 py-4 last:border-b-0 sm:grid-cols-[4.5rem_1fr_auto] sm:items-start sm:gap-4",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
								className: "font-mono text-xs text-faint",
								children: mod.id
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "font-medium",
								children: mod.name
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "mt-1 text-sm text-muted",
								children: mod.gap
							})] }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
								className: "w-fit rounded-full border border-line px-2.5 py-1 font-mono text-xs text-muted",
								children: STATE_LABEL[mod.state]
							})
						]
					}, mod.id)) })]
				})]
			})
		]
	});
}
function Fact({ k, v }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
		className: "font-mono text-xs text-faint",
		children: k
	}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
		className: "text-sm",
		children: v
	})] });
}
//#endregion
export { Review as component };
