"""Análise personalizada no corpo do e-mail, a partir da base de vendas (rotina 8081 do Winthor).

Como funciona:
- O Pombo lê a 8081 (CSV ou Excel), filtra pela equipe do acompanhamento (supervisores e/ou
  fornecedores) e monta um RESUMO só com porcentagens e contagens: participação no faturamento,
  clientes positivados, ritmo do último dia contra a média do mês. Nunca nome de cliente, de vendedor,
  de supervisor (fica só a sigla da equipe, como "S-NORTE") ou valor em reais.
- Com a Chave API IA, a IA escreve a análise a partir desse resumo. Sem chave, ou se a chamada
  falhar, o Pombo escreve um texto pronto com os mesmos números. O envio nunca trava por causa da API de IA.
- A análise entra onde estiver {analise} na mensagem; sem o campo, vai no fim do e-mail.
  No WhatsApp não vai (fica longa demais para legenda).
- Nos envios agendados a IA só é usada se eu ligar "Usar a Chave API IA também nos envios agendados" em
  Configurações. Sem isso, o agendado leva o texto pronto e a IA fica para o teste e a pré-visualização.

A chave fica num arquivo do PC (chave-ia.txt na pasta de dados do Pombo) ou na variável
ANTHROPIC_API_KEY. Nunca no código nem no repositório.
"""

from __future__ import annotations

import csv
import json
import logging
import os
import re
import threading
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from .models import Analysis
from .paths import data_dir

log = logging.getLogger(__name__)

MODEL = "claude-opus-5-5"
KEY_FILE = "chave-ia.txt"
USAGE_FILE = "uso-ia.json"  # registro de cada análise: quando, se a IA respondeu e por quê não
USAGE_KEEP = 1000
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro",
         "outubro", "novembro", "dezembro"]

SYSTEM = (
    "Você é o analista comercial que escreve o acompanhamento diário de uma equipe de vendas de uma "
    "distribuidora. Escreva em português do Brasil, em tom profissional e direto, para o gerente e os "
    "supervisores da equipe. Use só os números do resumo; nunca invente valores em reais nem nomes. "
    "Positivação é a quantidade de clientes diferentes que compraram (cada cliente conta uma vez). "
    "'ritmo_ultimo_dia_pct' compara o faturamento do último dia com a média diária do mês (100 = na média). "
    "'participacao_pct' é a fatia do faturamento do mês. 'bloqueado_pct' é a parte do mês em pedidos "
    "bloqueados por limite de crédito, que o financeiro ainda pode liberar."
)


class AnaliseError(Exception):
    pass


# ---------- chave ----------

def key_path() -> Path:
    return data_dir() / KEY_FILE


def read_key() -> str:
    env = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if env:
        return env
    try:
        return key_path().read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def save_key(key: str) -> None:
    key = key.strip()
    if key:
        key_path().write_text(key, encoding="utf-8")
    else:
        key_path().unlink(missing_ok=True)


def masked(key: str) -> str:
    return f"{key[:10]}…{key[-4:]}" if len(key) > 16 else ("definida" if key else "")


# ---------- registro de uso (para ver se a chave está sendo usada) ----------

_usage_lock = threading.Lock()


def _usage_path() -> Path:
    return data_dir() / USAGE_FILE


def _load_usage() -> list[dict]:
    try:
        data = json.loads(_usage_path().read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def record_use(kind: str, fonte: str, called_api: bool, aviso: str = "", envio: str = "",
               now: datetime | None = None) -> None:
    """Guarda uma linha por análise escrita (ou teste da chave). Nunca guarda a chave nem o texto."""
    entry = {"quando": (now or datetime.now()).isoformat(timespec="seconds"), "tipo": kind, "envio": envio,
             "fonte": fonte, "chamou_api": called_api, "aviso": aviso}
    with _usage_lock:
        rows = (_load_usage() + [entry])[-USAGE_KEEP:]
        try:
            _usage_path().write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            log.warning("não consegui gravar o registro de uso da IA")


def usage(now: datetime | None = None) -> dict:
    """Resumo para a tela de Configurações: chamadas à API de IA hoje e no mês, a última análise e o último erro."""
    now = now or datetime.now()
    rows = _load_usage()
    for r in rows:
        r["when"] = datetime.fromisoformat(r["quando"])
    calls = [r for r in rows if r.get("chamou_api")]
    today = [r for r in calls if r["when"].date() == now.date()]
    month = [r for r in calls if (r["when"].year, r["when"].month) == (now.year, now.month)]
    analyses = [r for r in rows if r.get("tipo") == "analise"]
    errors = [r for r in calls if r.get("fonte") != "ia"]
    return {"hoje": len(today), "hoje_ok": sum(r["fonte"] == "ia" for r in today),
            "mes": len(month), "mes_ok": sum(r["fonte"] == "ia" for r in month),
            "ultima": analyses[-1] if analyses else None, "ultimo_erro": errors[-1] if errors else None,
            "recentes": list(reversed(rows[-10:]))}


# ---------- leitura da 8081 ----------

COLS = {"supervisor": "NOME SUPERVISOR", "pedido": "NUMERO PEDIDO", "posicao": "POSICAO PED",
        "data": "DATA PEDIDO", "cliente": "ID CLIENTE", "fornecedor": "NOME FORNECEDOR", "valor": "VALOR"}


@dataclass(frozen=True)
class Venda:
    supervisor: str
    pedido: str
    posicao: str
    dia: date
    cliente: str
    fornecedor: str
    valor: float


def _number(v) -> float:
    if isinstance(v, (int, float)):
        return float(v)
    text = str(v or "").strip().replace("R$", "").replace(" ", "")
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    try:
        return float(text) if text else 0.0
    except ValueError:
        return 0.0


def _day(v) -> date | None:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    text = str(v or "").strip()[:10]
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    return None


def _rows(path: Path) -> list[list]:
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook

        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            return [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
        finally:
            wb.close()
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")  # CSV salvo pelo Excel no Windows
    delimiter = ";" if text.split("\n", 1)[0].count(";") >= text.split("\n", 1)[0].count(",") else ","
    return list(csv.reader(text.splitlines(), delimiter=delimiter))


def read_sales(path: Path) -> list[Venda]:
    rows = _rows(Path(path))
    if not rows:
        raise AnaliseError(f"{Path(path).name} está vazia.")
    header = [str(h or "").strip().upper() for h in rows[0]]
    missing = [c for c in COLS.values() if c not in header]
    if missing:
        raise AnaliseError(f"{Path(path).name} não parece a 8081: faltam as colunas {', '.join(missing)}.")
    idx = {k: header.index(c) for k, c in COLS.items()}
    out = []
    for r in rows[1:]:
        if len(r) < len(header):
            r = list(r) + [None] * (len(header) - len(r))
        dia = _day(r[idx["data"]])
        if dia is None:
            continue
        out.append(Venda(str(r[idx["supervisor"]] or "").strip(), str(r[idx["pedido"]] or "").strip(),
                         str(r[idx["posicao"]] or "").strip().upper(), dia, str(r[idx["cliente"]] or "").strip(),
                         str(r[idx["fornecedor"]] or "").strip(), _number(r[idx["valor"]])))
    return out


# ---------- resumo (só % e contagens) ----------

def team_label(supervisor: str) -> str:
    """ "S-NORTE (MARINA COUTO)" vira "S-NORTE": o nome da pessoa não sai do PC."""
    label = re.sub(r"\(.*?\)", "", supervisor).strip(" -")
    return label or "Sem supervisor"


def _matches(value: str, wanted: list[str]) -> bool:
    return not wanted or any(w.strip().upper() in value.upper() for w in wanted if w.strip())


def _pct(part: float, whole: float) -> int | None:
    return round(part * 100 / whole) if whole else None


def summary(cfg: Analysis, sales: list[Venda]) -> dict:
    sales = [v for v in sales if _matches(v.supervisor, cfg.supervisors) and _matches(v.fornecedor, cfg.suppliers)]
    if not sales:
        raise AnaliseError("A base não tem vendas para os supervisores e fornecedores escolhidos.")
    last = max(v.dia for v in sales)
    month = [v for v in sales if (v.dia.year, v.dia.month) == (last.year, last.month)]
    days = sorted({v.dia for v in month})
    total = sum(v.valor for v in month)

    def group(key) -> dict:
        g = defaultdict(list)
        for v in month:
            g[key(v)].append(v)
        return g

    def ritmo(vs: list[Venda]) -> int | None:
        by_day = defaultdict(float)
        for v in vs:
            by_day[v.dia] += v.valor
        media = sum(by_day.values()) / len(days) if days else 0
        return _pct(by_day.get(last, 0.0), media)

    def block(vs: list[Venda]) -> dict:
        return {"participacao_pct": _pct(sum(v.valor for v in vs), total),
                "positivacao_mes": len({v.cliente for v in vs}),
                "positivacao_ultimo_dia": len({v.cliente for v in vs if v.dia == last}),
                "ritmo_ultimo_dia_pct": ritmo(vs)}

    equipes = [{"equipe": team_label(sup), **block(vs)} for sup, vs in group(lambda v: v.supervisor).items()]
    fornecedores = [{"fornecedor": f, **block(vs)} for f, vs in group(lambda v: v.fornecedor).items()]
    ultimos = []
    for d in days[-5:]:
        vs = [v for v in month if v.dia == d]
        media = total / len(days)
        ultimos.append({"dia": d.strftime("%d/%m"), "ritmo_pct": _pct(sum(v.valor for v in vs), media),
                        "positivacao": len({v.cliente for v in vs})})
    return {
        "acompanhamento": cfg.title or "Equipe",
        "mes": f"{MESES[last.month - 1]} de {last.year}",
        "ultimo_dia": last.strftime("%d/%m"),
        "dias_com_venda": len(days),
        "positivacao_mes": len({v.cliente for v in month}),
        "positivacao_ultimo_dia": len({v.cliente for v in month if v.dia == last}),
        "pedidos_mes": len({v.pedido for v in month}),
        "ritmo_ultimo_dia_pct": ritmo(month),
        "bloqueado_pct": _pct(sum(v.valor for v in month if v.posicao == "B"), total) or 0,
        "equipes": sorted(equipes, key=lambda e: -(e["participacao_pct"] or 0)),
        "fornecedores": sorted(fornecedores, key=lambda e: -(e["participacao_pct"] or 0)),
        "ultimos_dias": ultimos,
    }


# ---------- texto pronto (sem Chave API IA) ----------

def local_text(s: dict) -> str:
    lines = [f"Análise do acompanhamento ({s['acompanhamento']}, {s['mes']}, até {s['ultimo_dia']}):"]
    lines.append(f"• {s['positivacao_mes']} clientes positivados no mês, {s['positivacao_ultimo_dia']} no último dia, "
                 f"em {s['dias_com_venda']} dias com venda.")
    r = s["ritmo_ultimo_dia_pct"]
    if r is not None:
        quando = "acima" if r > 105 else ("abaixo" if r < 95 else "dentro")
        lines.append(f"• O último dia rendeu {r}% da média diária do mês ({quando} da média).")
    eq = s["equipes"]
    if len(eq) > 1:
        pos = max(eq, key=lambda e: e["positivacao_mes"])
        if pos is eq[0] or pos["positivacao_mes"] == eq[0]["positivacao_mes"]:
            lines.append(f"• {eq[0]['equipe']} puxa a equipe: maior fatia do faturamento ({eq[0]['participacao_pct']}%) "
                         f"e {eq[0]['positivacao_mes']} clientes positivados.")
        else:
            lines.append(f"• {eq[0]['equipe']} tem a maior fatia do faturamento ({eq[0]['participacao_pct']}%); "
                         f"{pos['equipe']} tem a maior positivação ({pos['positivacao_mes']} clientes).")
        low = min(eq, key=lambda e: e["ritmo_ultimo_dia_pct"] if e["ritmo_ultimo_dia_pct"] is not None else 999)
        if low["ritmo_ultimo_dia_pct"] is not None and low["ritmo_ultimo_dia_pct"] < 90:
            lines.append(f"• Atenção a {low['equipe']}: o último dia ficou em {low['ritmo_ultimo_dia_pct']}% da média diária.")
    fo = s["fornecedores"]
    if fo:
        lines.append(f"• Fornecedor com maior participação: {fo[0]['fornecedor']} ({fo[0]['participacao_pct']}%).")
    if s["bloqueado_pct"]:
        lines.append(f"• {s['bloqueado_pct']}% do faturamento do mês está bloqueado por limite e depende do financeiro.")
    return "\n".join(lines)


# ---------- IA ----------

def _client(key: str):
    import anthropic

    return anthropic.Anthropic(api_key=key, max_retries=1, timeout=90)


def explain(exc: Exception) -> str:
    try:
        import anthropic
    except ImportError:
        return "A biblioteca da API de IA não está instalada: rode o Instalar.exe de novo."
    if isinstance(exc, anthropic.AuthenticationError):
        return "A chave foi recusada (vencida ou inválida)."
    if isinstance(exc, anthropic.PermissionDeniedError):
        return "A chave não tem permissão para usar a API."
    if isinstance(exc, anthropic.RateLimitError):
        return "Limite de uso da chave atingido. Tente de novo em alguns minutos."
    if isinstance(exc, anthropic.APIConnectionError):
        return "Sem conexão com a internet (ou o firewall bloqueou)."
    if isinstance(exc, anthropic.APIStatusError):
        return f"A API respondeu com erro {exc.status_code}."
    if isinstance(exc, AnaliseError):
        return str(exc)
    return "Erro inesperado ao falar com a IA (detalhes no pombo.log)."


def _ask(client, prompt: str, max_tokens: int = 3000) -> str:
    response = client.messages.create(model=MODEL, max_tokens=max_tokens, system=SYSTEM,
                                      output_config={"effort": "low"},
                                      messages=[{"role": "user", "content": prompt}])
    if response.stop_reason == "refusal":
        raise AnaliseError("A IA não quis responder.")
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    if not text:
        raise AnaliseError("A IA respondeu vazio.")
    return text


def ai_text(client, s: dict) -> str:
    prompt = (
        "Resumo do acompanhamento (JSON):\n" + json.dumps(s, ensure_ascii=False) + "\n\n"
        "Escreva a análise que vai no corpo do e-mail do acompanhamento diário desta equipe. Formato: "
        "uma linha de título curta, depois de 4 a 6 tópicos começando com '• ', cada um com até 30 palavras e "
        "pelo menos um número do resumo. Cubra: como foi o último dia contra a média, a tendência dos últimos "
        "dias, a equipe (supervisor) que puxou e a que precisa de atenção, o fornecedor que mais pesou e um "
        "ponto de ação para amanhã. Texto puro, sem markdown, sem saudação e sem assinatura."
    )
    return _ask(client, prompt)


def test_key(key: str, client_factory=_client) -> tuple[bool, str]:
    """Uma chamada mínima para ver se a chave funciona (custa uma fração de centavo)."""
    if not key:
        return False, "Nenhuma chave salva."
    try:
        _ask(client_factory(key), "Responda só: ok", max_tokens=200)
        record_use("teste", "ia", True)
        return True, "A chave funcionou. A IA está ligada."
    except Exception as exc:
        log.warning("ia: teste da chave falhou: %s", type(exc).__name__)
        record_use("teste", "erro", True, explain(exc))
        return False, explain(exc)


@dataclass(frozen=True)
class Result:
    text: str
    fonte: str  # "ia", "local" ou "erro"
    aviso: str = ""


class Analyst:
    """Escreve a análise e guarda o resultado: a mesma base não gera duas chamadas à API de IA
    (vários destinatários, novas tentativas e o teste usam o mesmo texto)."""

    def __init__(self, client_factory=_client) -> None:
        self.client_factory = client_factory
        self._lock = threading.Lock()
        self._cache: dict[tuple[str, bool], Result] = {}

    def write(self, cfg: Analysis, use_ai: bool, envio: str = "") -> Result:
        try:
            s = summary(cfg, read_sales(cfg.source))
        except Exception as exc:
            log.warning("análise: não consegui ler a base %s: %s", cfg.source, exc)
            reason = str(exc) if isinstance(exc, AnaliseError) else f"não consegui ler {Path(cfg.source).name}"
            result = Result("", "erro", f"Análise não incluída: {reason}")
            record_use("analise", result.fonte, False, result.aviso, envio)
            return result
        signature = (json.dumps(s, sort_keys=True), use_ai)
        with self._lock:
            if signature in self._cache:
                return self._cache[signature]
        result, called = self._write(s, use_ai)
        record_use("analise", result.fonte, called, result.aviso, envio)
        with self._lock:
            if len(self._cache) > 50:
                self._cache.clear()
            self._cache[signature] = result
        return result

    def _write(self, s: dict, use_ai: bool) -> tuple[Result, bool]:
        """A análise e se houve chamada à API."""
        if not use_ai:
            return Result(local_text(s), "local", "IA desligada nos envios agendados: texto pronto do Pombo."), False
        key = read_key()
        if not key:
            return Result(local_text(s), "local", "Sem Chave API IA: texto pronto do Pombo. Cole a chave em Configurações."), False
        try:
            return Result(ai_text(self.client_factory(key), s), "ia"), True
        except Exception as exc:
            log.warning("ia: análise caiu para o texto pronto: %s", type(exc).__name__)
            return Result(local_text(s), "local", explain(exc)), True


def apply(message: str, analysis_text: str, channel: str) -> str:
    """Põe a análise onde estiver {analise}; sem o campo, no fim do e-mail. WhatsApp não leva."""
    if channel != "email" or not analysis_text:
        return re.sub(r"\n*\{analise\}", "", message) if "{analise}" in message else message
    if "{analise}" in message:
        return message.replace("{analise}", analysis_text)
    return message.rstrip() + "\n\n" + analysis_text
