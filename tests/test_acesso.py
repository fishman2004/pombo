from datetime import date

import pytest
from fastapi.testclient import TestClient

from pombo import acesso
from pombo.models import Registry, Settings, User
from pombo.store import Store
from pombo.web.app import create_app
from webfakes import FakeEngine, FakeWhatsApp

ORIGIN = {"origin": "http://127.0.0.1:8765"}


def make(tmp_path, users=()):
    store = Store(tmp_path / "cadastro.json")
    store.save(Registry(settings=Settings(), users=list(users)))
    app = create_app(FakeEngine(), store, FakeWhatsApp(), today=lambda: date(2026, 10, 19))
    return TestClient(app, base_url="http://127.0.0.1:8765"), store


def user(name, password, admin=False, uid=None):
    return User(id=uid or name.lower(), name=name, password_hash=acesso.hash_password(password, 1000), admin=admin)


def test_password_hash_roundtrip():
    h = acesso.hash_password("1234", 1000)
    assert "1234" not in h and acesso.check_password("1234", h) and not acesso.check_password("12345", h)
    assert not acesso.check_password("x", "lixo")


def test_first_access_creates_admin_and_logs_in(tmp_path):
    c, store = make(tmp_path)
    r = c.get("/", follow_redirects=False)
    assert r.headers["location"] == "/primeiro-acesso"
    assert "Menu principal" not in c.get("/primeiro-acesso").text
    r = c.post("/primeiro-acesso", data={"name": "Kayo", "senha": "12", "confirmar": "12"})
    assert r.status_code == 422 and "pelo menos 4" in r.text
    r = c.post("/primeiro-acesso", data={"name": "Kayo", "senha": "1234", "confirmar": "1234"}, follow_redirects=False)
    assert r.status_code == 303 and acesso.COOKIE in r.cookies
    [u] = store.load().users
    assert u.admin and u.name == "Kayo" and "1234" not in store.path.read_text(encoding="utf-8")
    assert "Kayo" in c.get("/").text
    # depois do primeiro, a tela de primeiro acesso não cria outro administrador
    c.post("/primeiro-acesso", data={"name": "Outro", "senha": "9999", "confirmar": "9999"})
    assert len(store.load().users) == 1


def test_login_wrong_and_right(tmp_path, monkeypatch):
    monkeypatch.setattr("pombo.web.app._time.sleep", lambda s: None)
    c, _ = make(tmp_path, [user("Kayo", "1234", admin=True)])
    assert c.get("/envios", follow_redirects=False).headers["location"] == "/entrar"
    r = c.post("/entrar", data={"name": "kayo", "senha": "errada"})
    assert r.status_code == 401 and "incorretos" in r.text
    r = c.post("/entrar", data={"name": " kayo ", "senha": "1234"}, follow_redirects=False)
    assert r.status_code == 303
    assert c.get("/envios").status_code == 200
    c.post("/sair", headers=ORIGIN)
    assert c.get("/envios", follow_redirects=False).status_code == 303


def test_forged_or_old_cookie_is_refused(tmp_path):
    c, store = make(tmp_path, [user("Kayo", "1234", admin=True)])
    c.cookies.set(acesso.COOKIE, "kayo.9999999999.assinaturafalsa")
    assert c.get("/", follow_redirects=False).status_code == 303
    s = acesso.Sessions(tmp_path)
    reg = store.load()
    cookie = s.make(reg.users[0])
    assert s.read(cookie, reg).name == "Kayo"
    assert s.read(cookie, reg, now=10**12) is None  # venceu
    reg.users[0].password_hash = acesso.hash_password("nova", 1000)
    assert s.read(cookie, reg) is None  # trocou a senha: sessão antiga cai


def test_regular_user_cannot_open_settings(tmp_path):
    c, _ = make(tmp_path, [user("Kayo", "1234", admin=True), user("Ana", "abcd")])
    c.post("/entrar", data={"name": "Ana", "senha": "abcd"})
    html = c.get("/").text
    assert "/configuracoes" not in html and "Ana" in html
    r = c.get("/configuracoes")
    assert r.status_code == 403 and "Só o administrador" in r.text
    assert c.post("/usuarios", data={"name": "X", "senha": "1234"}, headers=ORIGIN).status_code == 403


def test_admin_manages_users(tmp_path):
    c, store = make(tmp_path, [user("Kayo", "1234", admin=True)])
    c.post("/entrar", data={"name": "Kayo", "senha": "1234"})
    assert "Usuários" in c.get("/configuracoes").text
    c.post("/usuarios", data={"name": "Ana", "senha": "abcd"}, headers=ORIGIN)
    r = c.post("/usuarios", data={"name": "ana", "senha": "abcd"}, headers=ORIGIN)
    assert r.status_code == 422 and "Já existe" in r.text
    ana = acesso.find(store.load(), "Ana")
    assert ana and not ana.admin
    c.post(f"/usuarios/{ana.id}/senha", data={"senha": "nova1"}, headers=ORIGIN)
    assert acesso.check_password("nova1", acesso.find(store.load(), "Ana").password_hash)
    r = c.post("/usuarios/kayo/excluir", headers=ORIGIN)
    assert r.status_code == 422 and "próprio" in r.text
    c.post(f"/usuarios/{ana.id}/excluir", headers=ORIGIN)
    assert [u.name for u in store.load().users] == ["Kayo"]


def test_change_own_password_keeps_session(tmp_path):
    c, store = make(tmp_path, [user("Ana", "abcd", admin=True)])
    c.post("/entrar", data={"name": "Ana", "senha": "abcd"})
    r = c.post("/minha-senha", data={"atual": "errada", "nova": "1234", "confirmar": "1234"}, headers=ORIGIN)
    assert r.status_code == 422
    r = c.post("/minha-senha", data={"atual": "abcd", "nova": "1234", "confirmar": "1234"}, headers=ORIGIN)
    assert "Senha trocada" in r.text
    assert c.get("/envios").status_code == 200


def test_forget_users(tmp_path):
    _, store = make(tmp_path, [user("Kayo", "1234", admin=True)])
    assert acesso.forget_users(store) == 1 and store.load().users == []


def test_theme_is_saved_and_applied(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    c, store = make(tmp_path, [user("Kayo", "1234", admin=True)])
    c.post("/entrar", data={"name": "Kayo", "senha": "1234"})
    c.post("/configuracoes", data={"theme": "preto"}, headers=ORIGIN)
    assert store.load().settings.theme == "preto"
    assert 'data-tema="preto"' in c.get("/").text
    c.post("/configuracoes", data={"theme": "inventado"}, headers=ORIGIN)
    assert store.load().settings.theme == "auto"
