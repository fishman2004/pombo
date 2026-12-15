"""Ajuda do Desinstalar.exe: mostra onde estão os dados, guarda uma cópia e apaga os dados.

Só usa a biblioteca padrão (roda mesmo com o ambiente quebrado, com o Python do Windows).
O Desinstalar.exe fecha o Pombo antes de chamar isto, e cuida sozinho do "abrir com o Windows"
e dos arquivos do programa.

    python -m pombo.desinstalar info          mostra a pasta dos dados e a pasta do histórico, se for outra
    python -m pombo.desinstalar copia         grava "Pombo - copia AAAA-MM-DD HHMM.zip" na Área de Trabalho
    python -m pombo.desinstalar apagar-dados  apaga a pasta dos dados (%LOCALAPPDATA%\\Pombo) e a senha do e-mail
"""

import json
import os
import shutil
import sys
import zipfile
from datetime import datetime
from pathlib import Path

REGISTRY = "cadastro.json"


def data_dir() -> Path:
    """A mesma pasta de pombo.paths.data_dir, mas sem criá-la se não existir."""
    custom = os.environ.get("POMBO_DADOS")
    return Path(custom) if custom else Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Pombo"


def desktop_dir() -> Path:
    """A Área de Trabalho de verdade (no Windows pode estar no OneDrive)."""
    if sys.platform == "win32":
        import ctypes

        buf = ctypes.create_unicode_buffer(260)
        # CSIDL_DESKTOPDIRECTORY = 0x10
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf) == 0 and buf.value:
            return Path(buf.value)
    desk = Path.home() / "Desktop"
    return desk if desk.is_dir() else Path.home()


def _settings(data: Path) -> dict:
    try:
        return json.loads((data / REGISTRY).read_text(encoding="utf-8")).get("settings", {})
    except (OSError, ValueError):
        return {}


def _inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def external_history(data: Path) -> Path | None:
    """A pasta do histórico escolhida em Configurações, se ficar fora da pasta dos dados (não é apagada)."""
    value = (_settings(data).get("history_dir") or "").strip()
    if value and not _inside(Path(value), data):
        return Path(value)
    return None


def make_backup_zip(data: Path, dest_dir: Path, now: datetime) -> Path:
    """Um .zip com tudo da pasta dos dados (cadastro, histórico local, assinatura, Chave API IA)."""
    if not data.is_dir():
        raise FileNotFoundError(f"A pasta dos dados não existe: {data}")
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = dest_dir / f"Pombo - copia {now:%Y-%m-%d %H%M}.zip"
    n = 1
    while target.exists():
        n += 1
        target = dest_dir / f"Pombo - copia {now:%Y-%m-%d %H%M} ({n}).zip"
    partial = target.with_name(target.name + ".gravando")
    try:
        with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
            for f in sorted(data.rglob("*")):
                if f.is_file() and f.suffix != ".log":
                    zf.write(f, f.relative_to(data).as_posix())
        with zipfile.ZipFile(partial) as zf:
            bad = zf.testzip()
        if bad:
            raise OSError(f"A cópia saiu com defeito em {bad}.")
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    partial.replace(target)
    return target


def _forget_password(data: Path) -> None:
    """Tira a senha do e-mail do Gerenciador de Credenciais do Windows (se a biblioteca estiver lá)."""
    user = (_settings(data).get("smtp_user") or "").strip()
    if not user:
        return
    try:
        import keyring

        keyring.delete_password("pombo", user)
    except Exception:
        pass  # sem a biblioteca ou sem senha salva: nada a fazer


def remove_data(data: Path) -> bool:
    """Apaga a pasta dos dados. Recusa qualquer pasta que não pareça a do Pombo. False = não havia pasta."""
    if not data.exists():
        return False
    resolved = data.resolve()
    forbidden = {Path(resolved.anchor), Path.home().resolve()}
    for var in ("LOCALAPPDATA", "APPDATA", "USERPROFILE"):
        if os.environ.get(var):
            forbidden.add(Path(os.environ[var]).resolve())
    if resolved in forbidden or not resolved.is_dir():
        raise ValueError(f"Por segurança, não apago esta pasta: {data}")
    if not resolved.name.lower().startswith("pombo") and not (resolved / REGISTRY).exists():
        raise ValueError(f"Esta pasta não parece ser a dos dados do Pombo, não apaguei: {data}")
    _forget_password(resolved)
    shutil.rmtree(resolved)
    return True


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    cmd = args[0] if args else ""
    data = data_dir()
    try:
        if cmd == "info":
            if (data / REGISTRY).is_file():
                print(f"  Os dados do Pombo estao em: {data}")
            elif data.is_dir():
                print(f"  Pasta dos dados (sem cadastro): {data}")
            else:
                print("  Nao encontrei a pasta dos dados do Pombo neste PC.")
            ext = external_history(data)
            if ext:
                print(f"  A pasta do historico fica fora e NAO sera apagada: {ext}")
            return 0
        if cmd == "copia":
            target = make_backup_zip(data, desktop_dir(), datetime.now())
            print(f"  Copia guardada em: {target}")
            return 0
        if cmd == "apagar-dados":
            if remove_data(data):
                print(f"  Dados apagados: {data}")
            else:
                print("  Nao havia dados para apagar.")
            return 0
    except Exception as exc:  # o .bat só precisa saber se deu certo; a mensagem vai para a tela
        print(f"  ERRO: {exc}")
        return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
