/* Demonstração do Pombo no navegador: mesmas telas e textos do programa, com dados fictícios.
   Nada sai daqui: não há servidor, e-mail nem WhatsApp. Recarregar a página recomeça o dia. */
"use strict";
{
const REPO = "https://github.com/fishman2004/pombo";
const $ = (id) => document.getElementById(id);
const guarda = {
  ler(k) { try { return localStorage.getItem(k); } catch { return null; } },
  por(k, v) { try { localStorage.setItem(k, v); } catch { /* navegação privada */ } },
};
const pedido = new URLSearchParams(location.search).get("lang");
let lang = ["pt", "en"].includes(pedido) ? pedido
  : guarda.ler("pombo-lang") || ((navigator.language || "pt").toLowerCase().startsWith("pt") ? "pt" : "en");
let tema = guarda.ler("pombo-tema") || "auto";

const L = (pt, en) => (lang === "en" ? en : pt);
const n = (x) => (x && typeof x === "object" ? x[lang] : x);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const hm = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
const dia = (delta = 0) => { const d = new Date(); d.setHours(12, 0, 0, 0); d.setDate(d.getDate() + delta); return d; };
const semana = (d) => (d.getDay() + 6) % 7; // segunda = 0, como no programa
const SEMANA = () => L(["seg", "ter", "qua", "qui", "sex", "sáb", "dom"], ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]);
const data = (d) => d.toLocaleDateString(L("pt-BR", "en-US"), L({ day: "2-digit", month: "2-digit" }, { day: "numeric", month: "short" }));
const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

/* ---------- dados fictícios ---------- */
const TODOS = [0, 1, 2, 3, 4, 5, 6];
const INICIO = 13 * 60 + 50;
let S;
function comecar() {
  S = {
    agora: INICIO, seq: 1, runs: {}, pulados: new Set(), enviando: new Set(), historico: [],
    contatos: [
      { id: "c1", nome: { pt: "Gestor Comercial", en: "Sales Manager" }, email: "gestor@exemplo.com", whats: "(83) 90000-0001" },
      { id: "c2", nome: { pt: "Supervisora Norte", en: "North Supervisor" }, email: "norte@exemplo.com", whats: "" },
      { id: "c3", nome: { pt: "Supervisor Sul", en: "South Supervisor" }, email: "sul@exemplo.com", whats: "" },
    ],
    listas: [{ id: "l1", nome: { pt: "Gestão", en: "Management" }, pessoas: ["c1", "c2", "c3"] }],
    grupos: [{ id: "g1", nome: { pt: "Comercial: Vendas", en: "Sales Team" } }, { id: "g2", nome: { pt: "Supervisores", en: "Supervisors" } }],
    envios: [
      { id: "vendas", nome: { pt: "Vendas Diárias", en: "Daily Sales" }, arquivos: "S:\\Relatórios\\Vendas.xlsx", para: ["l1", "g1"], dias: TODOS, horas: [480, 1080],
        assunto: { pt: "Vendas atualizadas: {data}", en: "Updated sales: {data}" },
        texto: { pt: "{saudacao}! Segue o relatório de vendas atualizado em {data}.", en: "{saudacao}! Here is the sales report, updated on {data}." }, confere: true, ativo: true },
      { id: "phd", nome: { pt: "Resultado por vendedor", en: "Results by sales rep" }, arquivos: "S:\\Relatórios\\Resultado.xlsx", para: ["g2"], dias: TODOS, horas: [570], print: true,
        assunto: { pt: "Resultado: {ontem}", en: "Results: {ontem}" },
        texto: { pt: "Resultado do dia: {ontem}\n\n1 vendedor fez 5 ou mais positivações\n5 vendedores ficaram com menos de 5\n\nAtenção a:\n🔻 BEATRIZ LOBO\n🔻 HELENA CASTRO", en: "Results for {ontem}\n\n1 rep closed 5 or more accounts\n5 reps closed fewer than 5\n\nNeed attention:\n🔻 BEATRIZ LOBO\n🔻 HELENA CASTRO" }, confere: true, ativo: true },
      { id: "plano", nome: { pt: "Plano de Excelência", en: "Excellence Plan" }, arquivos: "S:\\Relatórios\\Plano_Excelencia.xlsx", para: ["c1", "g2"], dias: TODOS, horas: [720],
        assunto: { pt: "Plano de Excelência {data}", en: "Excellence Plan {data}" },
        texto: { pt: "{saudacao}! Plano de Excelência de hoje.", en: "{saudacao}! Today's Excellence Plan." }, confere: true, ativo: true },
      { id: "base", nome: { pt: "Base de vendas (CSV)", en: "Sales database (CSV)" }, arquivos: "S:\\Dados\\Base_Vendas.csv", para: ["l1"], dias: TODOS, horas: [840], velho: true,
        assunto: { pt: "Base de vendas {data}", en: "Sales database {data}" },
        texto: { pt: "{saudacao}! Base completa em anexo.", en: "{saudacao}! Full database attached." }, confere: true, ativo: true },
      { id: "acomp", nome: { pt: "Acompanhamento da Pasta", en: "Portfolio review" }, arquivos: "", para: ["l1"], dias: TODOS, horas: [1110], analise: true,
        assunto: { pt: "Acompanhamento da Pasta B: {data}", en: "Portfolio B review: {data}" },
        texto: { pt: "{saudacao}!\n\nSegue o acompanhamento da pasta atualizado em {data}.\n\n{analise}", en: "{saudacao}!\n\nHere is the portfolio review, updated on {data}.\n\n{analise}" }, confere: false, ativo: true },
    ],
    filtro: { envio: "", canal: "", status: "" },
  };
  // os últimos seis dias e a manhã de hoje já aconteceram
  for (let d = -6; d < 0; d++) for (const e of S.envios) for (const h of e.horas) {
    if (d === -3 && e.id === "base") registra(d, h, e, null, "esperando", naoAtualizado(e, h));
    for (const p of destinos(e)) {
      const falhou = d === -5 && e.id === "vendas" && h === 1080 && p.canal === "whatsapp";
      registra(d, h + (d === -3 && e.id === "base" ? 22 : 0), e, p, falhou ? "falhou" : "enviado", falhou ? TEMPO_ESGOTADO : "");
    }
  }
  for (const e of S.envios) for (const h of e.horas) if (h <= S.agora) concluir(e, h, h, e.id === "plano");
}
const TEMPO_ESGOTADO = { pt: "WhatsApp: tempo esgotado", en: "WhatsApp: timed out" };
const arquivo = (e) => e.arquivos.split("\n").map((a) => a.trim().split("\\").pop()).filter(Boolean);
const naoAtualizado = (e, h) => ({ pt: `${arquivo(e)[0]}: não atualizado hoje (esperando até ${hm(h + 60)})`, en: `${arquivo(e)[0]}: not updated today (waiting until ${hm(h + 60)})` });

function destinos(e) {
  const r = [];
  for (const l of S.listas) if (e.para.includes(l.id)) r.push({ canal: "email", nome: l.nome });
  for (const c of S.contatos) if (e.para.includes(c.id)) r.push({ canal: c.email ? "email" : "whatsapp", nome: c.nome });
  for (const g of S.grupos) if (e.para.includes(g.id)) r.push({ canal: "whatsapp", nome: g.nome });
  return r;
}
function registra(d, h, e, p, status, detalhe) {
  S.historico.push({ d, h, envio: e.id, nome: e.nome, canal: p ? p.canal : "", para: p ? p.nome : "", status, detalhe });
}
function concluir(e, h, quando, falhaNoWhats = false) {
  let ok = 0;
  const ps = destinos(e);
  for (const p of ps) {
    const falhou = falhaNoWhats && p.canal === "whatsapp";
    if (!falhou) ok++;
    registra(0, quando, e, p, falhou ? "falhou" : "enviado", falhou ? TEMPO_ESGOTADO : "");
  }
  S.runs[`${e.id}|${h}`] = ok === ps.length ? { estado: "enviado", hora: quando } : { estado: "parcial", ok, total: ps.length, hora: quando, detalhe: TEMPO_ESGOTADO };
}

/* ---------- motor: as mesmas regras do programa ---------- */
function linhaDoTempo(delta = 0) {
  const d = semana(dia(delta)), r = [];
  for (const e of S.envios) {
    if (!e.ativo || !e.dias.includes(d)) continue;
    for (const h of e.horas) {
      const k = `${e.id}|${h}`;
      let run = delta === 0 ? S.runs[k] : null;
      if (delta === 0 && S.enviando.has(k)) run = { estado: "enviando" };
      if (run && S.pulados.has(e.id) && ["esperando", "desistiu"].includes(run.estado)) run = { estado: "pulado" };
      if (!run) run = { estado: delta === 0 && S.pulados.has(e.id) ? "pulado" : delta === 0 && h <= S.agora ? "perdido" : "agendado" };
      r.push({ e, h, k, ...run });
    }
  }
  return r.sort((a, b) => a.h - b.h);
}
const pendentes = () => linhaDoTempo().filter((i) => i.estado === "agendado");
const esperando = () => linhaDoTempo().filter((i) => i.estado === "esperando");
function proximo() {
  const t = [...pendentes().map((i) => i.h), ...esperando().map((i) => i.h + 60)];
  return t.length ? Math.max(S.agora, Math.min(...t)) : null;
}
function enviar(e, h, quando = S.agora) {
  const k = `${e.id}|${h}`, dono = S;
  if (S.enviando.has(k)) return;
  S.enviando.add(k);
  desenhar();
  setTimeout(() => {
    if (dono !== S) return; // recomeçaram o dia no meio do envio
    S.enviando.delete(k);
    concluir(e, h, quando);
    mudou = k;
    diz(L(`${n(e.nome)}: enviado.`, `${n(e.nome)}: sent.`));
    desenhar();
  }, 1100);
}
function avancar() {
  const t = proximo();
  if (t === null) return;
  const antes = linhaDoTempo();
  S.agora = Math.max(S.agora, t);
  for (const i of antes) {
    if (i.estado === "esperando" && i.h + 60 <= S.agora) {
      const detalhe = { pt: `${arquivo(i.e)[0]}: não atualizado hoje. O Pombo não enviou e avisou você.`, en: `${arquivo(i.e)[0]}: not updated today. Pombo did not send it and alerted you.` };
      S.runs[i.k] = { estado: "desistiu", detalhe };
      registra(0, S.agora, i.e, null, "desistiu", detalhe);
    } else if (i.estado === "agendado" && i.h <= S.agora) {
      if (i.e.confere && i.e.velho) {
        S.runs[i.k] = { estado: "esperando", detalhe: naoAtualizado(i.e, i.h) };
        registra(0, S.agora, i.e, null, "esperando", naoAtualizado(i.e, i.h));
      } else enviar(i.e, i.h);
    }
    if (i.h <= S.agora && i.estado === "agendado") mudou = i.k;
  }
  if (rota() !== "hoje") location.hash = "hoje"; else desenhar();
}
function salvaramPlanilha() {
  S.agora += 4;
  for (const i of esperando()) { i.e.velho = false; enviar(i.e, i.h); }
  if (rota() !== "hoje") location.hash = "hoje";
}

/* ---------- mensagens ---------- */
function analise() {
  const ontem = dia(-1), mes = ontem.toLocaleDateString(L("pt-BR", "en-US"), { month: "long", year: "numeric" });
  return L(`Análise do acompanhamento (Pasta B, ${mes}, até ${data(ontem)}):
• 12 clientes positivados no mês, 4 no último dia.
• O último dia rendeu 74% da média diária do mês (abaixo da média).
• S-NORTE puxa a equipe: maior fatia do faturamento (35%).
• Atenção a S-SUL: o último dia ficou em 62% da média diária.
• Fornecedor com maior participação: CHOCOLATES SERRA FRIA (32%).`,
  `Review (Portfolio B, ${mes}, up to ${data(ontem)}):
• 12 active customers this month, 4 on the last day.
• The last day brought in 74% of the month's daily average (below average).
• S-NORTE leads the team, with the largest share of revenue (35%).
• Watch S-SUL: its last day was at 62% of the daily average.
• Top supplier: CHOCOLATES SERRA FRIA (32%).`);
}
function preencher(t, e, h, canal = "email") {
  const s = h < 720 ? L("Bom dia", "Good morning") : h < 1080 ? L("Boa tarde", "Good afternoon") : L("Boa noite", "Good evening");
  const c = { saudacao: s, data: data(dia()), hora: hm(h), ontem: data(dia(-1)), arquivos: arquivo(e).map((a) => a.replace(/\.\w+$/, "")).join(", "),
    analise: e.analise && canal === "email" ? analise() : "" };
  return n(t).replace(/\{(\w+)\}/g, (tudo, k) => (k in c ? c[k] : tudo)).trim();
}
function planilha() {
  const dias = [];
  for (let d = -1; dias.length < 4; d--) if (semana(dia(d)) !== 6) dias.unshift(dia(d));
  const linhas = [["ANDRE FALCAO", 6, 6, 3, 6], ["BEATRIZ LOBO", 0, 0, 1, 0], ["CAIO MENDONCA", 4, 3, 1, 3], ["DENISE AMARAL", 1, 5, 6, 4], ["EDUARDO PIRES", 3, 6, 0, 4], ["HELENA CASTRO", 1, 2, 0, 1]];
  const cor = (v) => (v >= 5 ? "bom" : v ? "medio" : "zero");
  return `<div class="planilha"><table><thead><tr><th>${L("VENDEDOR", "SALES REP")}</th>${dias.map((d) => `<th>${SEMANA()[semana(d)].toUpperCase()}<br>${d.getDate()}</th>`).join("")}</tr></thead>
    <tbody>${linhas.map(([v, ...x]) => `<tr><td>${v}</td>${x.map((q) => `<td class="d ${cor(q)}">${q}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}
function previas(e, h, canais = ["email", "whatsapp"]) {
  const ps = destinos(e).filter((p) => canais.includes(p.canal)), anexos = arquivo(e).map((a) => `<span>📎 ${esc(a)}</span>`).join("");
  const nomes = (c) => esc(ps.filter((p) => p.canal === c).map((p) => n(p.nome)).join(", "));
  let r = "";
  if (nomes("email")) r += `<h3>${L("E-mail para", "Email to")} ${nomes("email")}</h3><div class="cartao email-previa"><p><strong>${L("Assunto:", "Subject:")}</strong> ${esc(preencher(e.assunto, e, h))}</p>
    <div class="mensagem">${esc(preencher(e.texto, e, h))}</div>${e.print ? `<div style="margin-top:12px">${planilha()}</div>` : anexos && `<div class="anexos">${anexos}</div>`}</div>`;
  if (nomes("whatsapp")) r += `<h3>${L("WhatsApp para", "WhatsApp to")} ${nomes("whatsapp")}</h3><div class="conversa"><figure class="balao">${e.print ? planilha() : anexos && `<div class="anexos">${anexos}</div>`}
    <figcaption>${esc(preencher(e.texto, e, h, "whatsapp"))}</figcaption></figure></div>`;
  return r || `<p class="vazio">${L("Escolha pelo menos um destinatário.", "Choose at least one recipient.")}</p>`;
}

/* ---------- telas ---------- */
let mudou = "";
const rota = () => (location.hash.slice(1) || "hoje");
const estadoTexto = (i) => ({
  agendado: L("○ agendado", "○ scheduled"), enviando: L("➤ enviando…", "➤ sending…"), esperando: L("⏳ esperando atualização", "⏳ waiting for update"),
  enviado: L("✔ enviado ", "✔ sent ") + hm(i.hora || 0), parcial: L(`◐ enviado ${i.ok} de ${i.total}`, `◐ sent ${i.ok} of ${i.total}`), desistiu: L("⏳ não atualizado", "⏳ not updated"),
  perdido: L("⚠ perdido", "⚠ missed"), pulado: L("⏸ não sai hoje", "⏸ skipped today"),
}[i.estado]);

function itens(lista, hoje) {
  const acao = { esperando: L("Enviar mesmo assim", "Send anyway"), desistiu: L("Enviar mesmo assim", "Send anyway"), parcial: L("Tentar de novo", "Try again"), perdido: L("Enviar agora", "Send now"), agendado: L("Enviar agora", "Send now") };
  return `<ol class="linha">${lista.map((i) => `<li class="item estado-${i.estado}${i.k === mudou && hoje ? " mudou" : ""}"><time datetime="${hm(i.h)}">${hm(i.h)}</time><div class="corpo">
    <div class="titulo"><strong>${esc(n(i.e.nome))}</strong> <span class="estado">${estadoTexto(i)}</span></div>
    ${i.detalhe ? `<p class="detalhe">${esc(n(i.detalhe))}</p>` : ""}
    ${hoje ? `<div class="acoes-item">${acao[i.estado] ? `<button data-a="enviar" data-k="${i.k}" class="${i.estado === "agendado" ? "discreto" : ""}">${acao[i.estado]}</button>` : ""}${
      ["agendado", "esperando", "desistiu"].includes(i.estado) ? `<button data-a="pular" data-k="${i.k}" class="discreto">${L("Não enviar hoje", "Skip today")}</button>` : ""}${
      i.estado === "pulado" ? `<button data-a="reativar" data-k="${i.k}" class="discreto">${L("Reativar hoje", "Resume today")}</button>` : ""}${
      ["enviado", "parcial"].includes(i.estado) ? `<button data-a="ver" data-k="${i.k}" class="discreto">${L("Ver o que chegou", "See what was delivered")}</button>` : ""}</div>` : ""}</div></li>`).join("")}</ol>`;
}
function telaHoje() {
  const hoje = linhaDoTempo(), d = dia();
  const ativos = hoje.some((i) => ["agendado", "esperando", "desistiu"].includes(i.estado)), todos = !ativos && hoje.some((i) => i.estado === "pulado");
  return `<section><div class="acoes titulo-acao"><h1>${L("Hoje", "Today")} <span class="data">${SEMANA()[semana(d)]}, ${data(d)}</span></h1>
    ${todos ? `<button data-a="reativar-tudo">${L("Reativar os envios de hoje", "Resume today's deliveries")}</button>` : ativos ? `<button class="discreto" data-a="pular-tudo">${L("Desativar envios de hoje", "Pause today's deliveries")}</button>` : ""}</div>
    ${hoje.length ? itens(hoje, true) : `<p class="vazio">${L("Nenhum envio programado para hoje.", "Nothing scheduled for today.")} <a href="#novo">${L("Cadastrar um envio", "Create a delivery")}</a></p>`}</section>
    <section class="amanha"><h2>${L("Amanhã", "Tomorrow")}</h2>${itens(linhaDoTempo(1), false)}</section>`;
}
function telaEnvios() {
  const hoje = semana(dia());
  return `<div class="acoes titulo-acao"><h1>${L("Envios", "Deliveries")}</h1><a class="botao" href="#novo">${L("+ Novo envio", "+ New delivery")}</a></div>
  <div class="cartoes">${[...S.envios].sort((a, b) => n(a.nome).localeCompare(n(b.nome))).map((e) => `<article class="cartao ${e.ativo ? "" : "pausado"}">
    <h3><a href="#envio-${e.id}">${esc(n(e.nome))}</a>${!e.ativo ? ` <span class="etiqueta">${L("pausado", "paused")}</span>` : S.pulados.has(e.id) ? ` <span class="etiqueta">${L("não sai hoje", "skipped today")}</span>` : ""}</h3>
    <p>${e.dias.length === 7 ? L("todos os dias", "every day") : e.dias.map((w) => SEMANA()[w]).join(" ")} · ${e.horas.map(hm).join(", ")}</p>
    <p>${e.print ? L("print de ", "image of ") : ""}${esc(arquivo(e).join(", ")) || (e.analise ? L("análise da base de vendas no e-mail", "sales analysis in the email") : L("só mensagem", "message only"))} → ${esc(destinos(e).map((p) => n(p.nome)).join(", ")) || "—"}</p>
    ${e.ativo && e.dias.includes(hoje) ? `<form><button type="button" class="discreto" data-a="${S.pulados.has(e.id) ? "reativar" : "pular"}" data-k="${e.id}|">${S.pulados.has(e.id) ? L("Reativar hoje", "Resume today") : L("Não enviar hoje", "Skip today")}</button></form>` : ""}
  </article>`).join("") || `<p class="vazio">${L("Nenhum envio cadastrado.", "No deliveries yet.")}</p>`}</div>`;
}
let rascunho = null, erros = [], salvo = false;
const VAZIO = () => ({ id: "", nome: "", arquivos: "", para: [], dias: [0, 1, 2, 3, 4], horas: [1080], assunto: "{arquivos}: {data}", texto: L("{saudacao}! Segue o relatório atualizado em {data}.", "{saudacao}! Here is the report, updated on {data}."), confere: true, ativo: true });
function telaEnvio(id) {
  const e = rascunho || (id ? S.envios.find((x) => x.id === id) : VAZIO());
  if (!e) return `<h1>${L("Envio não encontrado", "Delivery not found")}</h1><p><a href="#envios">${L("Voltar para Envios", "Back to Deliveries")}</a></p>`;
  const caixa = (nome, v, rotulo, on) => `<label><input type="checkbox" name="${nome}" value="${esc(v)}" ${on ? "checked" : ""}> ${esc(rotulo)}</label>`;
  const bloco = (t, xs) => (xs.length ? `<p><strong>${t}</strong></p><div class="opcoes">${xs.map((x) => caixa("para", x.id, n(x.nome), e.para.includes(x.id))).join("")}</div>` : "");
  return `<h1>${e.id ? esc(n(e.nome)) : L("Novo envio", "New delivery")}</h1>
  ${erros.length ? `<div class="erros" role="alert" style="margin-bottom:18px"><ul>${erros.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}${salvo ? `<div class="sucesso" role="status" style="margin-bottom:18px">${L("Envio salvo (só nesta demonstração).", "Delivery saved (in this demo only).")}</div>` : ""}
  <form class="ficha" data-f="envio" data-id="${e.id}" novalidate>
    <div><label for="f-nome">${L("Nome", "Name")}</label><input type="text" id="f-nome" name="nome" value="${esc(n(e.nome))}" placeholder="${L("Vendas Diárias", "Daily Sales")}"></div>
    <div><label for="f-arq">${L("Arquivos", "Files")}</label><textarea id="f-arq" name="arquivos" placeholder="S:\\Relatórios\\Vendas.xlsx">${esc(e.arquivos)}</textarea>
      <p class="ajuda">${L("Um caminho por linha. Sem arquivo, o Pombo manda só a mensagem.", "One path per line. With no file, Pombo sends just the message.")}</p></div>
    <fieldset><legend>${L("Destinatários", "Recipients")}</legend>${bloco(L("Listas de e-mail", "Email lists"), S.listas)}${bloco(L("Contatos", "Contacts"), S.contatos)}${bloco(L("Grupos de WhatsApp", "WhatsApp groups"), S.grupos)}</fieldset>
    <fieldset><legend>${L("Quando", "When")}</legend><div class="opcoes">${TODOS.map((w) => caixa("dias", w, SEMANA()[w], e.dias.includes(w))).join("")}</div>
      <label for="f-horas" style="margin-top:12px">${L("Horários", "Times")}</label><input type="text" id="f-horas" name="horas" value="${esc(e.horasTexto ?? e.horas.map(hm).join(", "))}" placeholder="18:00, 14:00">
      <p class="ajuda">${L("Separe vários horários por vírgula.", "Separate multiple times with commas.")}</p></fieldset>
    <fieldset><legend>${L("Mensagem", "Message")}</legend><label for="f-assunto">${L("Assunto do e-mail", "Email subject")}</label><input type="text" id="f-assunto" name="assunto" value="${esc(n(e.assunto))}">
      <label for="f-texto" style="margin-top:12px">${L("Texto (e-mail e legenda do WhatsApp)", "Text (email and WhatsApp caption)")}</label><textarea id="f-texto" name="texto" style="min-height:140px">${esc(n(e.texto))}</textarea>
      <p class="ajuda">${L("Campos automáticos:", "Automatic fields:")} <code>{saudacao}</code> (${L("Bom dia/Boa tarde/Boa noite", "greeting by time of day")}), <code>{data}</code> (${L("hoje", "today")}), <code>{hora}</code> (${L("horário", "time")}), <code>{ontem}</code> (${L("ontem", "yesterday")}), <code>{arquivos}</code> (${L("nomes sem a extensão", "file names")})${e.analise ? `, <code>{analise}</code> (${L("análise da base de vendas", "sales analysis")})` : ""}.</p></fieldset>
    ${e.analise ? `<div class="cartao"><h3>${L("Análise personalizada no e-mail", "Custom analysis in the email")}</h3><p>${L("O Pombo lê a base de vendas e escreve a análise. Com uma Chave API IA, a IA escreve o texto e recebe só porcentagens e contagens. Sem a chave, sai um texto pronto com os mesmos números, como nesta demonstração.", "Pombo reads the sales database and writes the analysis. With an AI API key, the AI writes the text and receives only percentages and counts. Without a key, you get a ready-made text with the same numbers, as in this demo.")}</p></div>` : ""}
    <fieldset><legend>${L("Segurança", "Safety")}</legend><label style="font-weight:400"><input type="checkbox" name="confere" ${e.confere ? "checked" : ""}> ${L("Só enviar se o arquivo foi atualizado (espera até 1 hora e me avisa se não for)", "Only send if the file was updated (waits up to 1 hour and alerts me if not)")}</label>
      <label style="font-weight:400"><input type="checkbox" name="ativo" ${e.ativo ? "checked" : ""}> ${L("Envio ativo", "Delivery active")}</label></fieldset>
    <div class="acoes"><button>${L("Salvar", "Save")}</button><button type="button" class="discreto" data-a="previa">${L("Pré-visualizar a mensagem", "Preview the message")}</button><a class="botao discreto" href="#envios">${L("Voltar", "Back")}</a>
      ${e.id ? `<button type="button" class="perigo" data-a="excluir-envio" data-k="${e.id}">${L("Excluir", "Delete")}</button>` : ""}</div>
  </form>`;
}
function telaContatos() {
  const nomeDe = (id) => { const c = S.contatos.find((x) => x.id === id); return c ? n(c.nome) : null; };
  return `<h1>${L("Contatos", "Contacts")}</h1>${erros.length ? `<div class="erros" role="alert"><ul>${erros.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}
  <h2>${L("Pessoas", "People")}</h2><div class="tabela-rolagem"><table><thead><tr><th>${L("Nome", "Name")}</th><th>${L("E-mail", "Email")}</th><th>WhatsApp</th><th></th></tr></thead><tbody>
  ${S.contatos.map((c) => `<tr><td>${esc(n(c.nome))}</td><td>${esc(c.email) || "—"}</td><td class="num">${esc(c.whats) || "—"}</td><td><button class="perigo" data-a="excluir-contato" data-k="${c.id}" aria-label="${L("Excluir", "Delete")} ${esc(n(c.nome))}">${L("Excluir", "Delete")}</button></td></tr>`).join("")}</tbody></table></div>
  <form class="ficha cartao" data-f="contato" style="margin-top:14px" novalidate><strong>${L("Adicionar pessoa", "Add a person")}</strong>
    <div><label for="c-nome">${L("Nome", "Name")}</label><input type="text" id="c-nome" name="nome" autocomplete="off"></div><div><label for="c-email">${L("E-mail", "Email")}</label><input type="email" id="c-email" name="email" autocomplete="off" placeholder="${L("nome@exemplo.com", "name@example.com")}"></div>
    <div><label for="c-whats">WhatsApp</label><input type="text" id="c-whats" name="whats" autocomplete="off"><p class="ajuda">${L("Precisa de pelo menos um dos dois. Use dados inventados: some tudo ao recarregar.", "At least one of the two is required. Use made-up data: everything is cleared on reload.")}</p></div><div><button>${L("Adicionar", "Add")}</button></div></form>
  <h2>${L("Listas de e-mail", "Email lists")}</h2><div class="cartoes">${S.listas.map((l) => `<article class="cartao"><h3>${esc(n(l.nome))}</h3><p>${esc(l.pessoas.map(nomeDe).filter(Boolean).join(", ")) || L("vazia", "empty")}</p></article>`).join("")}</div>
  <h2>${L("Grupos de WhatsApp", "WhatsApp groups")}</h2><p class="ajuda" style="margin-bottom:10px">${L("Os grupos vêm direto do WhatsApp conectado, para não errar o destino.", "Groups come straight from the connected WhatsApp, so messages never go to the wrong place.")}</p>
  <div class="tabela-rolagem"><table><tbody>${S.grupos.map((g) => `<tr><td>${esc(n(g.nome))}</td></tr>`).join("")}</tbody></table></div>`;
}
const STATUS = () => ({ enviado: L("enviado", "sent"), falhou: L("falhou", "failed"), esperando: L("esperando", "waiting"), desistiu: L("desistiu", "gave up") });
function telaHistorico() {
  const f = S.filtro, nomes = new Map(S.historico.map((r) => [r.envio, r.nome]));
  const linhas = S.historico.map((r, i) => ({ ...r, i })).filter((r) => (!f.envio || r.envio === f.envio) && (!f.canal || r.canal === f.canal) && (!f.status || r.status === f.status)).sort((a, b) => b.d - a.d || b.h - a.h || b.i - a.i);
  const sel = (id, rotulo, ops) => `<div><label for="h-${id}">${rotulo}</label><select id="h-${id}" data-filtro="${id}"><option value="">${L("Todos", "All")}</option>${ops.map(([v, t]) => `<option value="${esc(v)}" ${f[id] === v ? "selected" : ""}>${esc(t)}</option>`).join("")}</select></div>`;
  return `<h1>${L("Histórico", "History")}</h1><div class="filtros">${sel("envio", L("Envio", "Delivery"), [...nomes].map(([k, v]) => [k, n(v)]))}${sel("canal", L("Canal", "Channel"), [["email", L("E-mail", "Email")], ["whatsapp", "WhatsApp"]])}${sel("status", L("Situação", "Status"), Object.entries(STATUS()))}</div>
  ${linhas.length ? `<div class="tabela-rolagem"><table><thead><tr><th>${L("Quando", "When")}</th><th>${L("Envio", "Delivery")}</th><th>${L("Canal", "Channel")}</th><th>${L("Para", "To")}</th><th>${L("Situação", "Status")}</th><th>${L("Detalhe", "Detail")}</th></tr></thead><tbody>
  ${linhas.map((r) => `<tr><td class="num">${data(dia(r.d))} ${hm(r.h)}</td><td>${esc(n(r.nome))}</td><td>${{ email: L("E-mail", "Email"), whatsapp: "WhatsApp" }[r.canal] || "—"}</td><td>${esc(n(r.para)) || "—"}</td><td class="s-${r.status}">${STATUS()[r.status]}</td><td>${esc(n(r.detalhe))}</td></tr>`).join("")}</tbody></table></div>
  <p class="ajuda">${L("No programa, o histórico completo fica em CSV, que abre no Excel e no Power BI.", "In the real app, the full history is saved as CSV, which opens in Excel and Power BI.")}</p>` : `<p class="vazio">${L("Nada com esses filtros.", "Nothing matches these filters.")}</p>`}`;
}
function telaConfig() {
  const temas = [["auto", L("Automático (segue o sistema)", "Automatic (follows your system)")], ["creme", L("Creme", "Cream")], ["branco", L("Branco", "White")], ["escuro", L("Escuro", "Dark")], ["preto", L("Preto", "Black")], ["azul", L("Azul", "Blue")]];
  return `<h1>${L("Configurações", "Settings")}</h1><fieldset><legend>${L("Aparência", "Appearance")}</legend><label for="tema">${L("Tema", "Theme")}</label><select id="tema">${temas.map(([v, t]) => `<option value="${v}" ${tema === v ? "selected" : ""}>${t}</option>`).join("")}</select></fieldset>
  <div class="cartao" style="margin-top:18px"><h3>${L("No programa de verdade, aqui você também configura", "In the real app, this is also where you set up")}</h3><ul class="lista-ajustes">
    <li>${L("<strong>WhatsApp:</strong> conecta lendo um QR code, como no WhatsApp Web", "<strong>WhatsApp:</strong> connect by scanning a QR code, as in WhatsApp Web")}</li><li>${L("<strong>E-mail:</strong> o servidor da empresa e a sua assinatura", "<strong>Email:</strong> your company's mail server and your signature")}</li>
    <li>${L("<strong>Chave API IA:</strong> opcional, para a análise no e-mail", "<strong>AI API key:</strong> optional, for the analysis in the email")}</li><li>${L("<strong>Usuários:</strong> cada pessoa entra com a própria senha", "<strong>Users:</strong> each person signs in with their own password")}</li></ul></div>`;
}

/* ---------- moldura ---------- */
function moldura() {
  const r = rota(), aba = r === "novo" || r.startsWith("envio-") ? "envios" : r;
  const menu = [["hoje", L("Hoje", "Today")], ["envios", L("Envios", "Deliveries")], ["contatos", L("Contatos", "Contacts")], ["historico", L("Histórico", "History")], ["configuracoes", L("Configurações", "Settings")]];
  document.documentElement.lang = L("pt-BR", "en");
  document.documentElement.dataset.tema = tema;
  document.title = L("Pombo · demonstração", "Pombo · live demo");
  $("topo").innerHTML = `<a class="marca" href="#hoje"><img src="pombo.svg" alt="" width="28" height="28"> Pombo</a><nav aria-label="${L("Menu principal", "Main menu")}">${menu.map(([k, t]) => `<a href="#${k}" ${k === aba ? 'aria-current="page"' : ""}>${t}</a>`).join("")}</nav>
    <div class="idiomas" role="group" aria-label="${L("Idioma", "Language")}"><button class="discreto" data-a="lang" data-k="pt" aria-pressed="${lang === "pt"}" lang="pt-BR">Português</button><button class="discreto" data-a="lang" data-k="en" aria-pressed="${lang === "en"}" lang="en">English</button></div>`;
  $("faixa").innerHTML = `<span>${L("Demonstração com dados fictícios: nada é enviado de verdade.", "Live demo with fictional data: nothing is actually sent.")}</span> <a href="${REPO}">${L("Baixar o Pombo no GitHub", "Get Pombo on GitHub")}</a>`;
  const t = proximo(), esp = esperando();
  const texto = S.enviando.size ? L("Enviando…", "Sending…")
    : esp.length ? L(`${arquivo(esp[0].e)[0]} ainda é o de ontem, então o Pombo espera em vez de mandar dado velho.`, `${arquivo(esp[0].e)[0]} is still yesterday's, so Pombo waits instead of sending old data.`)
    : t === null ? L("O dia terminou. Veja tudo o que saiu no Histórico.", "The day is over. See everything that went out in History.")
    : L("Relógio da demonstração. Avance e veja os envios saírem sozinhos.", "Demo clock. Move it forward and watch the deliveries go out.");
  $("relogio").setAttribute("aria-label", L("Relógio da demonstração", "Demo clock"));
  $("relogio").innerHTML = `<span class="hora">${hm(S.agora)}</span><p>${texto}</p><div>
    ${esp.length ? `<button data-a="salvaram">${L("Atualizar a planilha", "Update the file")}</button>` : ""}
    ${t !== null ? `<button data-a="avancar" ${esp.length ? 'class="leve"' : ""} ${S.enviando.size ? "disabled" : ""}>${L("Avançar para", "Skip to")} ${hm(t)}</button>` : ""}
    ${S.agora !== INICIO ? `<button data-a="recomecar" ${t !== null ? 'class="leve"' : ""}>${L("Recomeçar", "Restart")}</button>` : ""}</div>`;
}
function desenhar() {
  // guarda o foco: o botão clicado é redesenhado
  const f = document.activeElement, chave = f && f.dataset && f.dataset.a ? `[data-a="${f.dataset.a}"]${f.dataset.k ? `[data-k="${CSS.escape(f.dataset.k)}"]` : ""}` : "";
  moldura();
  const r = rota();
  $("tela").innerHTML = r === "envios" ? telaEnvios() : r === "novo" ? telaEnvio("") : r.startsWith("envio-") ? telaEnvio(r.slice(6)) : r === "contatos" ? telaContatos() : r === "historico" ? telaHistorico() : r === "configuracoes" ? telaConfig() : telaHoje();
  const novo = mudou && document.querySelector(".item.mudou");
  if (novo) novo.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  mudou = "";
  if (chave) document.querySelector(chave)?.focus({ preventScroll: true });
}
const diz = (t) => { $("aviso").textContent = t; };
function janela(html) { $("janela").innerHTML = `<div class="janela">${html}</div>`; $("janela").showModal(); $("janela").scrollTop = 0; }
let aoConfirmar = null;
function confirmar(pergunta, sim, f) {
  aoConfirmar = f;
  janela(`<h2>${esc(pergunta)}</h2><div class="acoes"><button data-a="confirmar">${esc(sim)}</button><button class="discreto" data-a="fechar">${L("Cancelar", "Cancel")}</button></div>`);
}

function lerEnvio(form) {
  const fd = new FormData(form), id = form.dataset.id, antigo = S.envios.find((e) => e.id === id) || VAZIO();
  // só troca o texto traduzido se a pessoa mexeu nele: assim o outro idioma continua funcionando
  const t = (campo) => { const v = String(fd.get(campo)).trim().replace(/\r\n/g, "\n"); return v === n(antigo[campo]) ? antigo[campo] : v; };
  const horasTexto = String(fd.get("horas")), partes = horasTexto.split(/[,;]/).map((x) => x.trim()).filter(Boolean);
  const horas = partes.map((x) => { const m = /^(\d{1,2})(?:[:h](\d{2})?)?$/.exec(x); const v = m ? +m[1] * 60 + +(m[2] || 0) : NaN; return m && +m[1] < 24 && +(m[2] || 0) < 60 ? v : NaN; });
  const e = { ...antigo, nome: t("nome"), arquivos: String(fd.get("arquivos")).trim(), para: fd.getAll("para"), dias: fd.getAll("dias").map(Number), horas: [...new Set(horas)].sort((a, b) => a - b), horasTexto, assunto: t("assunto"), texto: t("texto"), confere: fd.has("confere"), ativo: fd.has("ativo") };
  const er = [];
  if (!n(e.nome)) er.push(L("Dê um nome ao envio.", "Give the delivery a name."));
  if (!e.para.length) er.push(L("Escolha pelo menos um destinatário.", "Choose at least one recipient."));
  if (!e.dias.length) er.push(L("Escolha pelo menos um dia da semana.", "Choose at least one weekday."));
  if (!horas.length || horas.some(Number.isNaN)) er.push(L("Escreva os horários assim: 18:00, 14:00.", "Write the times like this: 18:00, 14:00."));
  if (!e.arquivos && !n(e.texto)) er.push(L("Coloque um arquivo ou uma mensagem.", "Add a file or a message."));
  return [e, er];
}

/* ---------- ações ---------- */
const acoes = {
  avancar, salvaram: salvaramPlanilha,
  recomecar() { comecar(); rascunho = null; if (rota() !== "hoje") location.hash = "hoje"; else desenhar(); scrollTo(0, 0); },
  lang(k) { lang = k; guarda.por("pombo-lang", k); const f = document.querySelector('form[data-f="envio"]'); if (f) rascunho = null; erros = []; salvo = false; desenhar(); },
  enviar(k) {
    const [id, h] = k.split("|"), e = S.envios.find((x) => x.id === id);
    confirmar(L(`Enviar "${n(e.nome)}" agora para todos os destinatários?`, `Send "${n(e.nome)}" to all recipients now?`), L("Enviar agora", "Send now"), () => enviar(e, +h));
  },
  pular(k) { const id = k.split("|")[0]; S.pulados.add(id); desenhar(); },
  reativar(k) { S.pulados.delete(k.split("|")[0]); desenhar(); },
  "pular-tudo"() { confirmar(L("Desativar todos os envios de hoje? Amanhã eles voltam sozinhos.", "Pause all of today's deliveries? They resume on their own tomorrow."), L("Desativar", "Pause"), () => { for (const i of linhaDoTempo()) S.pulados.add(i.e.id); desenhar(); }); },
  "reativar-tudo"() { S.pulados.clear(); desenhar(); },
  ver(k) {
    const i = linhaDoTempo().find((x) => x.k === k);
    janela(`<h2>${esc(n(i.e.nome))}</h2><p class="ajuda">${L("No programa de verdade, os destinatários receberiam isto.", "In the real app, recipients would receive this.")}${i.estado === "parcial" ? ` ${L("O WhatsApp falhou: use Tentar de novo.", "WhatsApp failed: use Try again.")}` : ""}</p>${previas(i.e, i.hora, i.estado === "parcial" ? ["email"] : undefined)}<div class="acoes"><button data-a="fechar">${L("Fechar", "Close")}</button></div>`);
  },
  previa() { const [e] = lerEnvio(document.querySelector('form[data-f="envio"]')); janela(`<h2>${L("Pré-visualização", "Preview")}</h2>${previas(e, e.horas.find((h) => !Number.isNaN(h)) ?? S.agora)}<div class="acoes"><button data-a="fechar">${L("Fechar", "Close")}</button></div>`); },
  "excluir-envio"(id) { confirmar(L("Excluir este envio?", "Delete this delivery?"), L("Excluir", "Delete"), () => { S.envios = S.envios.filter((e) => e.id !== id); location.hash = "envios"; }); },
  "excluir-contato"(id) {
    const usos = S.envios.filter((e) => e.para.includes(id)).map((e) => n(e.nome));
    erros = usos.length ? [L(`Este contato está em uso em: ${usos.join(", ")}.`, `This contact is used by: ${usos.join(", ")}.`)] : [];
    if (!usos.length) { S.contatos = S.contatos.filter((c) => c.id !== id); for (const l of S.listas) l.pessoas = l.pessoas.filter((p) => p !== id); }
    desenhar(); if (erros.length) scrollTo(0, 0);
  },
  fechar() { $("janela").close(); },
  confirmar() { $("janela").close(); const f = aoConfirmar; aoConfirmar = null; f?.(); },
};
document.addEventListener("click", (ev) => {
  if (ev.target === $("janela")) return $("janela").close(); // clique fora
  const b = ev.target.closest("[data-a]");
  if (b) acoes[b.dataset.a](b.dataset.k);
});
document.addEventListener("change", (ev) => {
  if (ev.target.dataset.filtro) { const id = ev.target.id; S.filtro[ev.target.dataset.filtro] = ev.target.value; desenhar(); $(id).focus(); }
  if (ev.target.id === "tema") { tema = ev.target.value; guarda.por("pombo-tema", tema); desenhar(); $("tema").focus(); }
});
document.addEventListener("submit", (ev) => {
  ev.preventDefault();
  const form = ev.target;
  if (form.dataset.f === "contato") {
    const fd = new FormData(form), nome = String(fd.get("nome")).trim(), email = String(fd.get("email")).trim(), whats = String(fd.get("whats")).trim();
    erros = [];
    if (!nome) erros.push(L("Escreva o nome.", "Enter a name."));
    if (!email && !whats) erros.push(L("Coloque um e-mail ou um WhatsApp.", "Enter an email or a WhatsApp number."));
    if (!erros.length) { S.contatos.push({ id: `n${S.seq++}`, nome, email, whats }); diz(L("Contato adicionado.", "Contact added.")); }
    desenhar(); if (erros.length) scrollTo(0, 0);
  }
  if (form.dataset.f === "envio") {
    const [e, er] = lerEnvio(form);
    erros = er; salvo = !er.length;
    if (er.length) rascunho = e;
    else {
      rascunho = null; delete e.horasTexto;
      if (e.id) S.envios = S.envios.map((x) => (x.id === e.id ? e : x));
      else { e.id = `n${S.seq++}`; S.envios.push(e); history.replaceState(null, "", `#envio-${e.id}`); }
    }
    desenhar(); scrollTo(0, 0);
  }
});
addEventListener("hashchange", () => { rascunho = null; erros = []; salvo = false; if ($("janela").open) $("janela").close(); desenhar(); scrollTo(0, 0); $("tela").focus({ preventScroll: true }); });

comecar();
desenhar();
}
