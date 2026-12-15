import os
from datetime import datetime, time
from pathlib import Path
from types import SimpleNamespace

import pytest

from fakes import FakeAlerts, FakeChannel, FakeClock
from pombo import analise
from pombo.engine import Engine
from pombo.history import History
from pombo.models import Analysis, Contact, Dispatch, Registry, Schedule, Settings, WhatsAppGroup
from pombo.store import Store

EXEMPLO = Path(__file__).resolve().parent.parent / "exemplos" / "(DADOS) - 8081 - Exemplo.csv"


class FakeClient:
    """Faz o papel da API: guarda o que recebeu e responde um texto fixo."""

    def __init__(self, fail: Exception | None = None):
        self.fail = fail
        self.prompts = []
        self.messages = self

    def create(self, **kw):
        self.prompts.append(kw["messages"][0]["content"])
        if self.fail:
            raise self.fail
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="• Texto da IA")])


@pytest.fixture(autouse=True)
def dados(tmp_path, monkeypatch):
    monkeypatch.setenv("POMBO_DADOS", str(tmp_path / "dados"))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


def test_summary_by_team():
    cfg = Analysis(source=EXEMPLO, title="Pasta B")
    s = analise.summary(cfg, analise.read_sales(EXEMPLO))
    assert {e["equipe"] for e in s["equipes"]} == {"S-NORTE", "S-SUL", "S-CENTRO"}
    assert sum(e["participacao_pct"] for e in s["equipes"]) in (99, 100, 101)
    assert s["ultimo_dia"] == "28/10" and s["mes"] == "outubro de 2026"


def test_summary_never_carries_names_or_money():
    s = analise.summary(Analysis(source=EXEMPLO), analise.read_sales(EXEMPLO))
    flat = repr(s)
    for name in ("MERCADINHO", "ANDRE FALCAO", "MARINA COUTO", "RAFAEL DUARTE", "LUANA PRADO"):
        assert name not in flat
    numbers = [v for e in s["equipes"] for v in e.values() if isinstance(v, (int, float))]
    assert all(isinstance(v, int) for v in numbers)


def test_filters_by_supervisor_and_supplier():
    sales = analise.read_sales(EXEMPLO)
    s = analise.summary(Analysis(source=EXEMPLO, supervisors=["s-norte"], suppliers=["DOCES"]), sales)
    assert [e["equipe"] for e in s["equipes"]] == ["S-NORTE"]
    assert [f["fornecedor"] for f in s["fornecedores"]] == ["DOCES AURORA"]
    assert s["equipes"][0]["participacao_pct"] == 100


def test_reads_xlsx(tmp_path):
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["NOME SUPERVISOR", "NUMERO PEDIDO", "POSICAO PED", "DATA PEDIDO", "ID CLIENTE", "NOME FORNECEDOR", "VALOR"])
    ws.append(["S-A (FULANO)", 1, "B", datetime(2026, 12, 4), 10, "X", 100.0])
    ws.append(["S-A (FULANO)", 2, "F", datetime(2026, 12, 5), 11, "X", 300.0])
    path = tmp_path / "8081.xlsx"
    wb.save(path)
    s = analise.summary(Analysis(source=path), analise.read_sales(path))
    assert s["bloqueado_pct"] == 25 and s["positivacao_mes"] == 2 and s["positivacao_ultimo_dia"] == 1
    assert s["ritmo_ultimo_dia_pct"] == 150  # 300 contra a média de 200


def test_wrong_file_explains(tmp_path):
    bad = tmp_path / "outra.csv"
    bad.write_text("A;B\n1;2\n", encoding="utf-8")
    r = analise.Analyst().write(Analysis(source=bad), use_ai=True)
    assert r.fonte == "erro" and r.text == "" and "não parece a 8081" in r.aviso


def test_without_key_uses_local_text():
    r = analise.Analyst(lambda key: pytest.fail("não devia chamar a IA")).write(Analysis(source=EXEMPLO), use_ai=True)
    assert r.fonte == "local" and "clientes positivados" in r.text and "Sem Chave API IA" in r.aviso


def test_with_key_calls_ai_once_and_caches():
    analise.save_key("sk-ant-teste-1234567890")
    client = FakeClient()
    a = analise.Analyst(lambda key: client)
    cfg = Analysis(source=EXEMPLO, title="Pasta B")
    assert a.write(cfg, use_ai=True).text == "• Texto da IA"
    assert a.write(cfg, use_ai=True).fonte == "ia"
    assert len(client.prompts) == 1
    assert "Pasta B" in client.prompts[0] and "MARINA" not in client.prompts[0]


def test_ai_failure_falls_back():
    analise.save_key("sk-ant-teste-1234567890")
    r = analise.Analyst(lambda key: FakeClient(fail=RuntimeError("x"))).write(Analysis(source=EXEMPLO), use_ai=True)
    assert r.fonte == "local" and "clientes positivados" in r.text and "Erro inesperado" in r.aviso


def test_ai_off_never_calls_api():
    analise.save_key("sk-ant-teste-1234567890")
    r = analise.Analyst(lambda key: pytest.fail("não devia chamar")).write(Analysis(source=EXEMPLO), use_ai=False)
    assert r.fonte == "local"


def test_key_file_and_mask():
    analise.save_key("  sk-ant-api03-abcdefghijklmnop  ")
    assert analise.read_key() == "sk-ant-api03-abcdefghijklmnop"
    assert analise.masked(analise.read_key()) == "sk-ant-api…mnop"
    analise.save_key("")
    assert analise.read_key() == "" and not analise.key_path().exists()


def test_apply_places_analysis():
    assert analise.apply("Oi\n\n{analise}\nAté", "A", "email") == "Oi\n\nA\nAté"
    assert analise.apply("Oi", "A", "email") == "Oi\n\nA"
    assert analise.apply("Oi\n\n{analise}", "A", "whatsapp") == "Oi"
    assert analise.apply("Oi\n\n{analise}", "", "email") == "Oi"


def make_engine(tmp_path, client, ai_on_schedule=False):
    store = Store(tmp_path / "cadastro.json")
    store.save(Registry(
        settings=Settings(analyst_name="Kayo", self_email="eu@exemplo.com", ai_on_schedule=ai_on_schedule),
        contacts=[Contact(id="c1", name="Ana", email="ana@exemplo.com")],
        whatsapp_groups=[WhatsAppGroup(id="123@g.us", name="Comercial")],
        dispatches=[Dispatch(id="d1", name="Acompanhamento", email_contact_ids=["c1"], whatsapp_group_ids=["123@g.us"],
                             schedule=Schedule(weekdays={0}, times=[time(18, 0)]), subject="Pasta {data}",
                             message="{saudacao}!\n\n{analise}", check_freshness=False,
                             analysis=Analysis(source=EXEMPLO, title="Pasta B"))],
    ))
    history = History(tmp_path / "historico", "Kayo", tmp_path / "pendentes.csv")
    history.load(datetime(2026, 10, 19).date())
    email, wa = FakeChannel("email"), FakeChannel("whatsapp")
    engine = Engine(store, history, {"email": email, "whatsapp": wa}, FakeAlerts(),
                    clock=FakeClock(datetime(2026, 10, 19, 18, 0)), analyst=analise.Analyst(lambda key: client))
    return engine, email, wa


def test_scheduled_send_uses_local_text_unless_enabled(tmp_path):
    analise.save_key("sk-ant-teste-1234567890")
    client = FakeClient()
    engine, email, wa = make_engine(tmp_path, client)
    engine.tick()
    assert "clientes positivados" in email.calls[0][2] and not client.prompts
    assert wa.calls[0][2] == "Boa noite!"  # WhatsApp não leva a análise


def test_scheduled_send_with_ai_enabled(tmp_path):
    analise.save_key("sk-ant-teste-1234567890")
    client = FakeClient()
    engine, email, _ = make_engine(tmp_path / "a", client, ai_on_schedule=True)
    engine.tick()
    assert email.calls[0][2] == "Boa noite!\n\n• Texto da IA"


def test_test_send_and_preview_use_ai(tmp_path):
    analise.save_key("sk-ant-teste-1234567890")
    client = FakeClient()
    engine, email, _ = make_engine(tmp_path, client)
    assert engine.send_test("d1") == [("email", "ok")]
    assert email.calls[0][2].endswith("• Texto da IA")
    subject, message, result = engine.preview_email("d1")
    assert result.fonte == "ia" and message.endswith("• Texto da IA") and len(client.prompts) == 1


def test_usage_counts_calls_and_last_analysis():
    assert analise.usage()["hoje"] == 0 and analise.usage()["ultima"] is None
    a = analise.Analyst(lambda key: FakeClient())
    a.write(Analysis(source=EXEMPLO), use_ai=True, envio="Pasta B")  # sem chave: não chama a API
    u = analise.usage()
    assert u["hoje"] == 0 and u["ultima"]["fonte"] == "local" and u["ultima"]["envio"] == "Pasta B"
    analise.save_key("sk-ant-teste-1234567890")
    a.write(Analysis(source=EXEMPLO, title="X"), use_ai=True, envio="Pasta B")
    a.write(Analysis(source=EXEMPLO, title="X"), use_ai=True, envio="Pasta B")  # mesma base: não conta de novo
    u = analise.usage()
    assert (u["hoje"], u["hoje_ok"], u["mes"]) == (1, 1, 1) and u["ultima"]["fonte"] == "ia"
    analise.Analyst(lambda key: FakeClient(fail=RuntimeError("x"))).write(Analysis(source=EXEMPLO, title="Y"), use_ai=True)
    u = analise.usage()
    assert (u["hoje"], u["hoje_ok"]) == (2, 1) and "Erro inesperado" in u["ultimo_erro"]["aviso"]
    assert "sk-ant" not in analise._usage_path().read_text(encoding="utf-8")


def test_key_test_is_recorded():
    ok, _ = analise.test_key("sk-ant-teste-1234567890", lambda key: FakeClient())
    assert ok and analise.usage()["recentes"][0]["tipo"] == "teste"
