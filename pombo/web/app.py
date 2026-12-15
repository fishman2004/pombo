"""As telas do Pombo: um site local, aberto só neste PC (127.0.0.1)."""

import logging
import mimetypes
import re
import time as _time
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Callable

from urllib.parse import urlsplit

import keyring
from fastapi import FastAPI, Form, Request
from starlette.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .. import acesso, analise
from ..channels import Target
from ..channels.email import EmailChannel
from ..channels.whatsapp import normalize_phone
from ..files import inspect
from ..models import Analysis, Contact, Dispatch, EmailList, Schedule, Settings, Snapshot, User
from ..snapshot import FIELDS as SNAPSHOT_FIELDS, SnapshotError, col_index, parse_columns
from ..store import Store, new_id
from ..winsys import set_start_with_windows

log = logging.getLogger(__name__)

SIGNATURE_EXTS = {".png", ".jpg", ".jpeg", ".gif"}
SIGNATURE_MAX_BYTES = 1024 * 1024


def _looks_like_image(data: bytes) -> bool:
    return data.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF87a", b"GIF89a"))

HERE = Path(__file__).parent
ALLOWED_HOSTS = ("127.0.0.1", "localhost")
THEMES = {"auto": "Automático (segue o Windows)", "creme": "Creme", "branco": "Branco", "escuro": "Escuro",
          "preto": "Preto", "azul": "Azul-marinho"}
WEEKDAYS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def state_label(i) -> str:
    return {
        "agendado": "○ agendado",
        "esperando": "⏳ esperando atualização",
        "enviado": f"✔ enviado {i.detail}",
        "parcial": f"◐ enviado {i.sent} de {i.total}",
        "falhou": "✖ falhou",
        "desistiu": "⏳ não atualizado",
        "perdido": "⚠ perdido",
        "pulado": "⏸ não sai hoje",
    }[i.state]


def create_app(
    engine,
    store: Store,
    whatsapp,
    today: Callable[[], date] = date.today,
    history=None,
    project_dir: Path | None = None,
    require_login: bool = True,
) -> FastAPI:
    app = FastAPI(title="Pombo", docs_url=None, redoc_url=None)
    app.state.history_locked = False

    # outro site aberto no navegador não pode mandar formulários para o Pombo (CSRF),
    # nem ler as telas trocando o DNS (DNS rebinding)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(ALLOWED_HOSTS))

    @app.middleware("http")
    async def same_origin_only(request: Request, call_next):
        if request.method == "POST":
            source = request.headers.get("origin") or request.headers.get("referer")
            if source and urlsplit(source).hostname not in ALLOWED_HOSTS:
                return Response("Origem não permitida.", status_code=403)
        return await call_next(request)
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    templates = Jinja2Templates(directory=HERE / "templates")
    templates.env.globals["state_label"] = state_label
    templates.env.globals["WEEKDAYS"] = WEEKDAYS
    templates.env.globals["THEMES"] = THEMES
    templates.env.globals["SNAPSHOT_FIELDS"] = SNAPSHOT_FIELDS
    app.state.previews = {}  # id do envio -> partes da última pré-visualização
    app.state.ai_client = analise._client  # os testes trocam por um falso

    sessions = acesso.Sessions(store.path.parent)
    OPEN_PATHS = ("/entrar", "/primeiro-acesso")
    ADMIN_PREFIXES = ("/configuracoes", "/usuarios", "/whatsapp/", "/assinatura")

    @app.middleware("http")
    async def login_required(request: Request, call_next):
        # tudo pede login, menos a própria tela de entrar, a do primeiro acesso e os arquivos de estilo
        request.state.user = None
        if not require_login:
            return await call_next(request)
        path = request.url.path
        reg = store.load()
        request.state.user = user = sessions.read(request.cookies.get(acesso.COOKIE, ""), reg)
        if path.startswith("/static/") or path in OPEN_PATHS:
            return await call_next(request)
        if not reg.users:
            return RedirectResponse("/primeiro-acesso", status_code=303)
        if user is None:
            if path == "/whatsapp/status":
                return JSONResponse({"status": "login"}, status_code=401)
            return RedirectResponse("/entrar", status_code=303)
        if path.startswith(ADMIN_PREFIXES) and not user.admin:
            return page(request, "negado.html", 403)
        return await call_next(request)

    def page(request: Request, name: str, status_code: int = 200, **ctx) -> HTMLResponse:
        reg = store.load()
        banners = []
        if reg.settings.demo_mode:
            banners.append(("info", "Modo demonstração: nada é enviado de verdade, só registrado no histórico.", None))
        if whatsapp is not None and whatsapp.status() != "conectado":
            banners.append(("alerta", "WhatsApp desconectado.", ("/configuracoes#whatsapp", "Reconectar")))
        if app.state.history_locked:
            banners.append(("alerta", "Histórico travado (aberto no Excel?). Os envios esperam até ele liberar.", None))
        return templates.TemplateResponse(
            request, name, {"banners": banners, "settings": reg.settings, "user": getattr(request.state, "user", None),
                            "login_on": require_login, **ctx}, status_code=status_code
        )

    def bare(request: Request, template: str, status_code: int = 200, **ctx) -> HTMLResponse:
        """Telas de entrar e de primeiro acesso: sem menu e sem faixas."""
        return templates.TemplateResponse(request, template, {"banners": [], "settings": store.load().settings,
                                                           "user": None, "bare": True, **ctx}, status_code=status_code)

    def logged_in(user: User, to: str = "/") -> RedirectResponse:
        r = RedirectResponse(to, status_code=303)
        r.set_cookie(acesso.COOKIE, sessions.make(user), max_age=acesso.SESSION_DAYS * 86400, httponly=True,
                     samesite="lax", path="/")
        return r

    # ---------- Entrar ----------

    @app.get("/primeiro-acesso", response_class=HTMLResponse)
    def primeiro_acesso(request: Request):
        if store.load().users:
            return RedirectResponse("/entrar", status_code=303)
        return bare(request, "primeiro_acesso.html")

    @app.post("/primeiro-acesso", response_class=HTMLResponse)
    def primeiro_acesso_salvar(request: Request, name: str = Form(""), senha: str = Form(""), confirmar: str = Form("")):
        reg = store.load()
        if reg.users:
            return RedirectResponse("/entrar", status_code=303)
        name = name.strip()
        error = "Informe o nome do administrador." if not name else acesso.password_problem(senha, confirmar)
        if error:
            return bare(request, "primeiro_acesso.html", 422, error=error, name=name)
        user = User(id=new_id(), name=name, password_hash=acesso.hash_password(senha), admin=True)
        reg.users = [user]
        store.save(reg)
        return logged_in(user)

    @app.get("/entrar", response_class=HTMLResponse)
    def entrar(request: Request):
        if not store.load().users:
            return RedirectResponse("/primeiro-acesso", status_code=303)
        return bare(request, "entrar.html")

    @app.post("/entrar", response_class=HTMLResponse)
    def entrar_post(request: Request, name: str = Form(""), senha: str = Form("")):
        user = acesso.find(store.load(), name)
        if user is None or not acesso.check_password(senha, user.password_hash):
            _time.sleep(0.5)  # chutar senhas fica lento
            return bare(request, "entrar.html", 401, error="Nome ou senha incorretos.", name=name.strip())
        return logged_in(user)

    @app.post("/sair")
    def sair():
        r = RedirectResponse("/entrar", status_code=303)
        r.delete_cookie(acesso.COOKIE, path="/")
        return r

    @app.get("/minha-senha", response_class=HTMLResponse)
    def minha_senha(request: Request):
        return page(request, "minha_senha.html")

    @app.post("/minha-senha", response_class=HTMLResponse)
    def minha_senha_salvar(request: Request, atual: str = Form(""), nova: str = Form(""), confirmar: str = Form("")):
        me = request.state.user
        if me is None:
            return RedirectResponse("/", status_code=303)
        if not acesso.check_password(atual, me.password_hash):
            return page(request, "minha_senha.html", 422, error="A senha atual não confere.")
        if error := acesso.password_problem(nova, confirmar):
            return page(request, "minha_senha.html", 422, error=error)
        reg = store.load()
        for u in reg.users:
            if u.id == me.id:
                u.password_hash = acesso.hash_password(nova)
                me = u
        store.save(reg)
        return logged_in(me, "/minha-senha?ok=1")

    @app.get("/", response_class=HTMLResponse)
    def hoje(request: Request):
        d = today()
        return page(
            request, "hoje.html", active="hoje", day=d, all_skipped=store.load().skip_all_on == d,
            items=engine.timeline(d), tomorrow=engine.timeline(d + timedelta(days=1)),
        )

    @app.post("/envios/{dispatch_id}/enviar-agora")
    def enviar_agora(dispatch_id: str, scheduled: str = Form("")):
        engine.send_now(dispatch_id, datetime.fromisoformat(scheduled) if scheduled else None)
        return RedirectResponse("/", status_code=303)

    # ---------- Não enviar hoje ----------

    def back(request: Request, default: str) -> RedirectResponse:
        # volta para a tela de onde veio o clique (Hoje ou Envios)
        ref = urlsplit(request.headers.get("referer") or "").path
        return RedirectResponse(ref if ref in ("/", "/envios") else default, status_code=303)

    @app.post("/envios/{dispatch_id}/pular-hoje")
    def pular_hoje(request: Request, dispatch_id: str):
        reg = store.load()
        for d in reg.dispatches:
            if d.id == dispatch_id:
                d.skip_on = today()
        store.save(reg)
        return back(request, "/")

    @app.post("/envios/{dispatch_id}/reativar-hoje")
    def reativar_hoje(request: Request, dispatch_id: str):
        reg = store.load()
        for d in reg.dispatches:
            if d.id == dispatch_id:
                d.skip_on = None
        if reg.skip_all_on == today():
            # reativar um só quando todos estão desativados: os outros ficam desativados
            for d in reg.dispatches:
                if d.id != dispatch_id:
                    d.skip_on = today()
            reg.skip_all_on = None
        store.save(reg)
        return back(request, "/")

    @app.post("/hoje/pular")
    def pular_tudo(request: Request):
        reg = store.load()
        reg.skip_all_on = today()
        store.save(reg)
        return back(request, "/")

    @app.post("/hoje/reativar")
    def reativar_tudo(request: Request):
        reg = store.load()
        reg.skip_all_on = None
        for d in reg.dispatches:
            d.skip_on = None
        store.save(reg)
        return back(request, "/")

    # ---------- Envios ----------

    def dispatch_values(d: Dispatch | None) -> dict:
        if d is None:
            return {"id": "", "name": "", "files": "", "email_list_ids": [], "email_contact_ids": [],
                    "whatsapp_contact_ids": [], "whatsapp_group_ids": [], "weekdays": {0, 1, 2, 3, 4},
                    "times": "18:00", "subject": "{arquivos}: {data}",
                    "message": "{saudacao}! Segue o relatório atualizado em {data}.",
                    "use_bcc": True, "check_freshness": True, "active": True, **snapshot_values(None),
                    **analysis_values(None)}
        return {**d.model_dump(exclude={"snapshot", "analysis"}), "files": "\n".join(str(f) for f in d.files),
                "times": ", ".join(t.strftime("%H:%M") for t in d.schedule.times), "weekdays": d.schedule.weekdays,
                **snapshot_values(d.snapshot), **analysis_values(d.analysis)}

    def envio_form(request: Request, values: dict, status_code: int = 200, **ctx) -> HTMLResponse:
        reg = store.load()
        paths = [p.strip().strip('"') for p in values["files"].splitlines() if p.strip().strip('"')]
        if values.get("sn_on") and values.get("sn_source"):
            paths.append(values["sn_source"])
        if values.get("an_on") and values.get("an_source"):
            paths.append(values["an_source"].strip().strip('"'))
        statuses = [inspect(Path(p)) for p in paths]
        return page(request, "envio_form.html", status_code, active="envios", v=values, reg=reg,
                    file_statuses=statuses, **ctx)

    @app.get("/envios", response_class=HTMLResponse)
    def envios(request: Request):
        reg = store.load()
        return page(request, "envios.html", active="envios", dispatches=reg.dispatches, reg=reg, today=today())

    @app.get("/envios/novo", response_class=HTMLResponse)
    def envio_novo(request: Request):
        return envio_form(request, dispatch_values(None))

    @app.get("/envios/{dispatch_id}", response_class=HTMLResponse)
    def envio_editar(request: Request, dispatch_id: str):
        d = next((x for x in store.load().dispatches if x.id == dispatch_id), None)
        if d is None:
            return RedirectResponse("/envios", status_code=303)
        return envio_form(request, dispatch_values(d))

    @app.post("/envios")
    async def envio_salvar(request: Request):
        f = await request.form()
        values = {
            "id": f.get("id", ""), "name": f.get("name", "").strip(), "files": f.get("files", ""),
            "email_list_ids": f.getlist("email_list_ids"), "email_contact_ids": f.getlist("email_contact_ids"),
            "whatsapp_contact_ids": f.getlist("whatsapp_contact_ids"),
            "whatsapp_group_ids": f.getlist("whatsapp_group_ids"),
            "weekdays": {int(x) for x in f.getlist("weekdays") if x.isdigit()},
            "times": f.get("times", ""), "subject": f.get("subject", ""), "message": f.get("message", ""),
            "use_bcc": "use_bcc" in f, "check_freshness": "check_freshness" in f, "active": "active" in f,
            **{k: (f.get(k, "") if k not in SNAPSHOT_BOOLS else k in f) for k in snapshot_values(None)},
            **{k: (f.get(k, "") if k != "an_on" else k in f) for k in analysis_values(None)},
        }
        errors = []
        if not values["name"]:
            errors.append("Dê um nome ao envio.")
        # "Copiar como caminho" do Windows vem entre aspas
        files = [Path(p.strip().strip('"')) for p in values["files"].splitlines() if p.strip().strip('"')]
        snapshot, snapshot_errors = parse_snapshot(values)
        errors += snapshot_errors
        analysis, analysis_errors = parse_analysis(values)
        errors += analysis_errors
        if not files and not values["sn_on"] and not values["message"].strip():
            errors.append("Sem arquivo, o envio manda só o texto: escreva a mensagem.")
        if not any(values[k] for k in ("email_list_ids", "email_contact_ids", "whatsapp_contact_ids", "whatsapp_group_ids")):
            errors.append("Escolha pelo menos um destinatário.")
        if not values["weekdays"]:
            errors.append("Escolha pelo menos um dia.")
        times, bad = parse_times(values["times"])
        errors += [f"Horário inválido: {b}" for b in bad]
        if not times and not bad:
            errors.append("Informe pelo menos um horário.")
        if errors:
            return envio_form(request, values, 422, errors=errors)

        reg = store.load()
        old = next((x for x in reg.dispatches if x.id == values["id"]), None)
        d = Dispatch(
            id=values["id"] or new_id(), name=values["name"], files=files,
            email_list_ids=values["email_list_ids"], email_contact_ids=values["email_contact_ids"],
            whatsapp_contact_ids=values["whatsapp_contact_ids"], whatsapp_group_ids=values["whatsapp_group_ids"],
            schedule=Schedule(weekdays=values["weekdays"], times=times), subject=values["subject"],
            message=values["message"], use_bcc=values["use_bcc"], check_freshness=values["check_freshness"],
            active=values["active"], snapshot=snapshot, analysis=analysis,
            skip_on=old.skip_on if old else None,
        )
        reg.dispatches = [x for x in reg.dispatches if x.id != d.id] + [d]
        store.save(reg)
        app.state.previews.pop(d.id, None)
        warnings = [f"{s.path.name}: {s.reason}" for s in map(inspect, d.watched_files) if not s.ready]
        if warnings:
            # caminho de rede fora do ar agora não impede salvar; só avisa
            return envio_form(request, dispatch_values(d), saved=True, warnings=warnings)
        return RedirectResponse("/envios", status_code=303)

    @app.post("/envios/{dispatch_id}/excluir")
    def envio_excluir(dispatch_id: str):
        reg = store.load()
        reg.dispatches = [x for x in reg.dispatches if x.id != dispatch_id]
        store.save(reg)
        return RedirectResponse("/envios", status_code=303)

    @app.post("/envios/{dispatch_id}/testar", response_class=HTMLResponse)
    def envio_testar(request: Request, dispatch_id: str):
        d = next(x for x in store.load().dispatches if x.id == dispatch_id)
        names = {"email": "e-mail", "whatsapp": "WhatsApp"}
        results = [f"{names.get(ch, ch)}: {res}" for ch, res in engine.send_test(dispatch_id)]
        return envio_form(request, dispatch_values(d), test_results=results or ["Configure seu e-mail ou WhatsApp em Configurações."])

    @app.post("/envios/{dispatch_id}/previa", response_class=HTMLResponse)
    def envio_previa(request: Request, dispatch_id: str):
        d = next((x for x in store.load().dispatches if x.id == dispatch_id), None)
        if d is None:
            return RedirectResponse("/envios", status_code=303)
        try:
            parts = engine.preview(dispatch_id)
        except Exception as exc:
            return envio_form(request, dispatch_values(d), errors=[f"Não consegui montar o print: {exc}"])
        app.state.previews[dispatch_id] = parts
        return envio_form(request, dispatch_values(d), preview=parts)

    @app.post("/envios/{dispatch_id}/previa-email", response_class=HTMLResponse)
    def envio_previa_email(request: Request, dispatch_id: str):
        d = next((x for x in store.load().dispatches if x.id == dispatch_id), None)
        if d is None:
            return RedirectResponse("/envios", status_code=303)
        subject, message, result = engine.preview_email(dispatch_id)
        return envio_form(request, dispatch_values(d), email_preview={
            "subject": subject, "message": message, "fonte": result.fonte if result else "",
            "aviso": result.aviso if result else ""})

    @app.get("/envios/{dispatch_id}/previa/{index}.png")
    def envio_previa_imagem(dispatch_id: str, index: int):
        parts = app.state.previews.get(dispatch_id) or []
        if not 0 <= index < len(parts) or not Path(parts[index].image).is_file():
            return Response(status_code=404)
        return Response(Path(parts[index].image).read_bytes(), media_type="image/png", headers={"Cache-Control": "no-store"})

    # ---------- Contatos, listas e grupos ----------

    def used_in(reg, kind: str, item_id: str) -> list[str]:
        fields = {
            "contact": ("email_contact_ids", "whatsapp_contact_ids"),
            "list": ("email_list_ids",),
            "group": ("whatsapp_group_ids",),
        }[kind]
        return [d.name for d in reg.dispatches if any(item_id in getattr(d, f) for f in fields)]

    def contatos_page(request: Request, status_code: int = 200, **ctx) -> HTMLResponse:
        return page(request, "contatos.html", status_code, active="contatos", reg=store.load(), **ctx)

    @app.get("/contatos", response_class=HTMLResponse)
    def contatos(request: Request):
        return contatos_page(request)

    @app.post("/contatos")
    def contato_salvar(request: Request, id: str = Form(""), name: str = Form(""), email: str = Form(""),
                       whatsapp: str = Form("")):
        name, email, whatsapp = name.strip(), email.strip(), whatsapp.strip()
        errors = []
        if not name:
            errors.append("Dê um nome ao contato.")
        if not email and not whatsapp:
            errors.append("Informe e-mail ou WhatsApp.")
        if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            errors.append(f"E-mail inválido: {email}")
        if errors:
            return contatos_page(request, 422, errors=errors)
        reg = store.load()
        c = Contact(id=id or new_id(), name=name, email=email or None,
                    whatsapp=normalize_phone(whatsapp) if whatsapp else None)
        reg.contacts = [x for x in reg.contacts if x.id != c.id] + [c]
        store.save(reg)
        return RedirectResponse("/contatos", status_code=303)

    @app.post("/contatos/{contact_id}/excluir")
    def contato_excluir(request: Request, contact_id: str):
        reg = store.load()
        if users := used_in(reg, "contact", contact_id):
            return contatos_page(request, 422, errors=[f"Usado em: {', '.join(users)}. Tire dos envios antes de excluir."])
        reg.contacts = [x for x in reg.contacts if x.id != contact_id]
        for lst in reg.email_lists:
            lst.contact_ids = [c for c in lst.contact_ids if c != contact_id]
        store.save(reg)
        return RedirectResponse("/contatos", status_code=303)

    @app.post("/listas")
    async def lista_salvar(request: Request):
        f = await request.form()
        name = f.get("name", "").strip()
        if not name:
            return contatos_page(request, 422, errors=["Dê um nome à lista."])
        reg = store.load()
        lst = EmailList(id=f.get("id") or new_id(), name=name, contact_ids=f.getlist("contact_ids"))
        reg.email_lists = [x for x in reg.email_lists if x.id != lst.id] + [lst]
        store.save(reg)
        return RedirectResponse("/contatos", status_code=303)

    @app.post("/listas/{list_id}/excluir")
    def lista_excluir(request: Request, list_id: str):
        reg = store.load()
        if users := used_in(reg, "list", list_id):
            return contatos_page(request, 422, errors=[f"Usado em: {', '.join(users)}. Tire dos envios antes de excluir."])
        reg.email_lists = [x for x in reg.email_lists if x.id != list_id]
        store.save(reg)
        return RedirectResponse("/contatos", status_code=303)

    @app.post("/grupos/atualizar")
    def grupos_atualizar(request: Request):
        try:
            fetched = whatsapp.list_groups()
        except Exception as exc:
            return contatos_page(request, 200, errors=[f"Não consegui buscar os grupos: {exc}"])
        reg = store.load()
        ids = {g.id for g in fetched}
        # grupo que sumiu mas está em uso fica, para não quebrar um envio em silêncio
        kept = [g for g in reg.whatsapp_groups if g.id not in ids and used_in(reg, "group", g.id)]
        reg.whatsapp_groups = sorted(fetched + kept, key=lambda g: g.name.lower())
        store.save(reg)
        return RedirectResponse("/contatos", status_code=303)

    @app.post("/grupos/{group_id}/excluir")
    def grupo_excluir(request: Request, group_id: str):
        reg = store.load()
        if users := used_in(reg, "group", group_id):
            return contatos_page(request, 422, errors=[f"Usado em: {', '.join(users)}. Tire dos envios antes de excluir."])
        reg.whatsapp_groups = [x for x in reg.whatsapp_groups if x.id != group_id]
        store.save(reg)
        return RedirectResponse("/contatos", status_code=303)

    # ---------- Histórico ----------

    @app.get("/historico", response_class=HTMLResponse)
    def historico(request: Request, de: str = "", ate: str = "", envio: str = "", canal: str = "", status: str = ""):
        end = date.fromisoformat(ate) if ate else today()
        start = date.fromisoformat(de) if de else end - timedelta(days=6)
        rows = history.rows_between(start, end) if history is not None else []
        rows = [r for r in rows if (not envio or r.dispatch_id == envio) and (not canal or r.channel == canal)
                and (not status or r.status == status)]
        rows.sort(key=lambda r: r.when, reverse=True)
        return page(request, "historico.html", active="historico", rows=rows, start=start, end=end,
                    f={"envio": envio, "canal": canal, "status": status}, reg=store.load())

    # ---------- Configurações ----------

    def config_page(request: Request, status_code: int = 200, **ctx) -> HTMLResponse:
        wa_status = whatsapp.status() if whatsapp is not None else "desconectado"
        return page(request, "configuracoes.html", status_code, active="configuracoes", wa_status=wa_status,
                    ia_key=analise.masked(analise.read_key()), ia_uso=analise.usage(), users=store.load().users, **ctx)

    @app.get("/configuracoes", response_class=HTMLResponse)
    def configuracoes(request: Request):
        return config_page(request)

    @app.post("/configuracoes", response_class=HTMLResponse)
    async def configuracoes_salvar(request: Request):
        f = await request.form()
        errors = []
        history_dir = f.get("history_dir", "").strip().strip('"')
        if history_dir:
            p = Path(history_dir)
            if not p.is_dir():
                errors.append(f"Pasta do histórico não existe: {history_dir}")
            else:
                try:
                    probe = p / ".pombo-teste"
                    probe.write_text("ok")
                    probe.unlink()
                except OSError:
                    errors.append(f"Sem permissão para gravar na pasta do histórico: {history_dir}")
        try:
            port = int(f.get("smtp_port") or 465)
            max_mb = int(f.get("max_email_mb") or 20)
        except ValueError:
            errors.append("Porta e limite de anexos precisam ser números.")
            port, max_mb = 465, 20
        upload = f.get("signature")
        new_signature = None
        if upload is not None and getattr(upload, "filename", ""):
            data = await upload.read()
            ext = Path(upload.filename).suffix.lower()
            if ext not in SIGNATURE_EXTS or not _looks_like_image(data):
                errors.append("A assinatura precisa ser uma imagem PNG, JPG ou GIF.")
            elif len(data) > SIGNATURE_MAX_BYTES:
                errors.append("A imagem da assinatura passa de 1 MB. Diminua o tamanho dela e tente de novo.")
            else:
                new_signature = (data, ext)
        if errors:
            return config_page(request, 422, errors=errors)

        reg = store.load()
        signature_path = reg.settings.signature_path
        if "remove_signature" in f and signature_path is not None:
            Path(signature_path).unlink(missing_ok=True)
            signature_path = None
        if new_signature is not None:
            data, ext = new_signature
            for old in store.path.parent.glob("assinatura.*"):
                old.unlink(missing_ok=True)
            signature_path = store.path.parent / f"assinatura{ext}"
            signature_path.write_bytes(data)
        old_history = reg.settings.history_dir
        reg.settings = Settings(
            analyst_name=f.get("analyst_name", "").strip(),
            smtp_host=f.get("smtp_host", "").strip(),
            smtp_port=port,
            smtp_security="starttls" if f.get("smtp_security") == "starttls" else "ssl",
            smtp_user=f.get("smtp_user", "").strip(),
            self_email=f.get("self_email", "").strip(),
            self_whatsapp=normalize_phone(f.get("self_whatsapp", "")) if f.get("self_whatsapp", "").strip() else "",
            history_dir=Path(history_dir) if history_dir else None,
            max_email_mb=max_mb,
            signature_path=signature_path,
            demo_mode="demo_mode" in f,
            ai_on_schedule="ai_on_schedule" in f,
            theme=f.get("theme") if f.get("theme") in THEMES else "auto",
            start_with_windows="start_with_windows" in f,
        )
        store.save(reg)
        password = f.get("smtp_password", "")
        if password and reg.settings.smtp_user:
            keyring.set_password("pombo", reg.settings.smtp_user, password)
        if project_dir is not None:
            set_start_with_windows(reg.settings.start_with_windows, project_dir)
        notes = ["Configurações salvas."]
        if old_history != reg.settings.history_dir:
            notes.append("A nova pasta do histórico vale depois de fechar e abrir o Pombo.")
        return config_page(request, notes=notes)

    @app.post("/usuarios", response_class=HTMLResponse)
    def usuario_novo(request: Request, name: str = Form(""), senha: str = Form(""), admin: str = Form("")):
        reg = store.load()
        name = name.strip()
        if not name:
            error = "Dê um nome ao usuário."
        elif acesso.find(reg, name):
            error = f"Já existe um usuário chamado {name}."
        else:
            error = acesso.password_problem(senha)
        if error:
            return config_page(request, 422, errors=[error])
        reg.users.append(User(id=new_id(), name=name, password_hash=acesso.hash_password(senha), admin=bool(admin)))
        store.save(reg)
        return config_page(request, notes=[f"Usuário {name} criado."])

    @app.post("/usuarios/{user_id}/senha", response_class=HTMLResponse)
    def usuario_senha(request: Request, user_id: str, senha: str = Form("")):
        if error := acesso.password_problem(senha):
            return config_page(request, 422, errors=[error])
        reg = store.load()
        for u in reg.users:
            if u.id == user_id:
                u.password_hash = acesso.hash_password(senha)
                store.save(reg)
                if request.state.user is not None and u.id == request.state.user.id:
                    return logged_in(u, "/configuracoes#usuarios")
                return config_page(request, notes=[f"Senha de {u.name} trocada."])
        return RedirectResponse("/configuracoes#usuarios", status_code=303)

    @app.post("/usuarios/{user_id}/excluir", response_class=HTMLResponse)
    def usuario_excluir(request: Request, user_id: str):
        reg = store.load()
        me = request.state.user
        if me is not None and me.id == user_id:
            return config_page(request, 422, errors=["Você não pode excluir o próprio usuário."])
        rest = [u for u in reg.users if u.id != user_id]
        if not any(u.admin for u in rest):
            return config_page(request, 422, errors=["O Pombo precisa de pelo menos um administrador."])
        reg.users = rest
        store.save(reg)
        return RedirectResponse("/configuracoes#usuarios", status_code=303)

    @app.post("/configuracoes/ia", response_class=HTMLResponse)
    def configuracoes_ia(request: Request, chave: str = Form("")):
        # a chave fica só neste PC (chave-ia.txt na pasta de dados); nunca aparece inteira na tela
        analise.save_key(chave)
        if not chave.strip():
            return config_page(request, notes=["Chave API IA apagada. A análise usa o texto pronto do Pombo."])
        ok, text = analise.test_key(analise.read_key(), app.state.ai_client)
        return config_page(request, **({"notes": [text]} if ok else {"errors": [f"Chave salva, mas o teste falhou: {text}"]}))

    @app.post("/configuracoes/testar-email", response_class=HTMLResponse)
    def configuracoes_testar_email(request: Request):
        s = store.load().settings
        if not s.self_email:
            return config_page(request, errors=["Preencha \"Seu e-mail\" para receber o teste."])
        channel = EmailChannel(lambda: store.load().settings, lambda user: keyring.get_password("pombo", user))
        try:
            channel.send(Target("email", "Eu", (s.self_email,)), "Pombo: teste de e-mail",
                         "Se você recebeu isto, o Pombo consegue enviar e-mails.", [], use_bcc=False)
        except Exception as exc:
            return config_page(request, errors=[f"O teste falhou: {exc}"])
        return config_page(request, notes=[f"E-mail de teste enviado para {s.self_email}."])

    @app.get("/whatsapp/status")
    def whatsapp_status():
        status = whatsapp.status() if whatsapp is not None else "desconectado"
        return JSONResponse({"status": status}, headers={"Cache-Control": "no-store"})

    @app.get("/assinatura")
    def assinatura():
        path = store.load().settings.signature_path
        if path is None or not Path(path).is_file():
            return Response(status_code=404)
        ctype = mimetypes.guess_type(Path(path).name)[0] or "application/octet-stream"
        return Response(Path(path).read_bytes(), media_type=ctype, headers={"Cache-Control": "no-store"})

    @app.post("/whatsapp/reconectar")
    def whatsapp_reconnect():
        if whatsapp is not None:
            try:
                whatsapp.restart()
            except Exception:
                log.exception("não foi possível reconectar o WhatsApp")
        return RedirectResponse("/configuracoes#whatsapp", status_code=303)

    @app.get("/whatsapp/qr.png")
    def whatsapp_qr():
        png = whatsapp.qr_png() if whatsapp is not None else None
        if not png:
            return Response(status_code=404)
        return Response(png, media_type="image/png", headers={"Cache-Control": "no-store"})

    app.state.page = page
    app.state.templates = templates
    return app


SNAPSHOT_BOOLS = {"sn_on", "sn_hide_sundays"}


def analysis_values(a: Analysis | None) -> dict:
    """Os campos da análise na tela (prefixo an_), sempre como texto."""
    if a is None:
        return {"an_on": False, "an_source": "", "an_title": "", "an_supervisors": "", "an_suppliers": ""}
    return {"an_on": True, "an_source": str(a.source), "an_title": a.title,
            "an_supervisors": "\n".join(a.supervisors), "an_suppliers": "\n".join(a.suppliers)}


def parse_analysis(v: dict) -> tuple[Analysis | None, list[str]]:
    if not v["an_on"]:
        return None, []
    source = str(v["an_source"]).strip().strip('"')
    if not source:
        return None, ["Análise no e-mail: informe o caminho da base de vendas (8081)."]
    lines = lambda key: [x.strip() for x in str(v[key]).splitlines() if x.strip()]  # noqa: E731
    return Analysis(source=Path(source), title=str(v["an_title"]).strip(), supervisors=lines("an_supervisors"),
                    suppliers=lines("an_suppliers")), []


def snapshot_values(sn: Snapshot | None) -> dict:
    """Os campos do print na tela (prefixo sn_), sempre como texto."""
    if sn is None:
        return {"sn_on": False, "sn_source": "", "sn_sheet": "", "sn_header_row": "", "sn_columns": "",
                "sn_day_columns": "", "sn_day_row": "", "sn_reference": "ontem", "sn_hide_sundays": True,
                "sn_extra_columns": "", "sn_split_column": "", "sn_split_values": "", "sn_name_column": "",
                "sn_metric_column": "", "sn_threshold": "5", "sn_worst_count": "5", "sn_title": ""}
    return {"sn_on": True, "sn_source": str(sn.source), "sn_sheet": sn.sheet, "sn_header_row": str(sn.header_row),
            "sn_columns": ", ".join(sn.columns), "sn_day_columns": sn.day_columns,
            "sn_day_row": str(sn.day_row or ""), "sn_reference": sn.reference, "sn_hide_sundays": sn.hide_sundays,
            "sn_extra_columns": ", ".join(sn.extra_columns), "sn_split_column": sn.split_column,
            "sn_split_values": "\n".join(sn.split_values), "sn_name_column": sn.name_column,
            "sn_metric_column": sn.metric_column, "sn_threshold": _num(sn.threshold),
            "sn_worst_count": str(sn.worst_count), "sn_title": sn.title}


def _num(n: float) -> str:
    return str(int(n)) if n == int(n) else str(n).replace(".", ",")


def parse_snapshot(v: dict) -> tuple[Snapshot | None, list[str]]:
    if not v["sn_on"]:
        return None, []
    errors = []

    def row(key: str, label: str, required: bool) -> int:
        text = str(v[key]).strip()
        if not text and not required:
            return 0
        if not text.isdigit() or int(text) < 1:
            errors.append(f"{label}: informe o número da linha (ex.: 15).")
            return 0
        return int(text)

    def letters(key: str, label: str) -> list[str]:
        try:
            return parse_columns(v[key])
        except SnapshotError:
            errors.append(f"{label}: use letras de coluna do Excel, como B, D:E, AK.")
            return []

    def letter(key: str, label: str) -> str:
        text = str(v[key]).strip().upper()
        if text:
            try:
                col_index(text)
            except SnapshotError:
                errors.append(f"{label}: use uma letra de coluna do Excel, como E.")
        return text

    source = str(v["sn_source"]).strip().strip('"')
    if not source:
        errors.append("Print da planilha: informe o caminho da planilha.")
    header_row = row("sn_header_row", "Linha do cabeçalho", True)
    columns = letters("sn_columns", "Colunas fixas")
    day_columns = str(v["sn_day_columns"]).strip().upper()
    if day_columns:
        try:
            parse_columns(day_columns)
        except SnapshotError:
            errors.append("Colunas dos dias: use um intervalo, como F:AJ.")
    day_row = row("sn_day_row", "Linha com o dia do mês", bool(day_columns))
    if not columns and not day_columns:
        errors.append("Print da planilha: escolha pelo menos uma coluna.")
    try:
        threshold = float(str(v["sn_threshold"]).strip().replace(",", ".") or 0)
    except ValueError:
        errors.append("Meta por dia: informe um número.")
        threshold = 0
    worst = str(v["sn_worst_count"]).strip() or "0"
    if not worst.isdigit() or int(worst) > 50:
        errors.append("Quantos aparecem em {piores}: de 0 a 50.")
        worst = "0"
    snapshot = dict(
        source=Path(source), sheet=str(v["sn_sheet"]).strip(), header_row=header_row or 1, columns=columns,
        day_columns=day_columns, day_row=day_row, reference="hoje" if v["sn_reference"] == "hoje" else "ontem",
        hide_sundays=bool(v["sn_hide_sundays"]), extra_columns=letters("sn_extra_columns", "Colunas no fim"),
        split_column=letter("sn_split_column", "Um print por"),
        split_values=[x.strip() for x in str(v["sn_split_values"]).splitlines() if x.strip()],
        name_column=letter("sn_name_column", "Coluna do nome"), metric_column=letter("sn_metric_column", "Coluna da média"),
        threshold=threshold, worst_count=int(worst), title=str(v["sn_title"]).strip(),
    )
    return (None, errors) if errors else (Snapshot(**snapshot), [])


def parse_times(text: str) -> tuple[list[time], list[str]]:
    good, bad = [], []
    for part in re.split(r"[,\s;]+", text.strip()):
        if not part:
            continue
        m = re.fullmatch(r"(\d{1,2})[:h](\d{2})", part)
        if m and int(m[1]) < 24 and int(m[2]) < 60:
            good.append(time(int(m[1]), int(m[2])))
        else:
            bad.append(part)
    return sorted(set(good)), bad
