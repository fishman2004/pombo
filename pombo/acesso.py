"""Login do Pombo: usuários com senha, o primeiro é o administrador.

- Na primeira vez que o Pombo abre (sem nenhum usuário), a tela pede para criar o administrador.
- O administrador cadastra os outros usuários em Configurações › Usuários. Só ele entra em Configurações.
- A senha nunca é guardada: só o resumo (PBKDF2-SHA256 com sal), dentro do cadastro.json.
- A sessão é um cookie assinado com um segredo que fica só neste PC (segredo-sessao.txt na pasta de dados).
  Trocar a senha encerra as sessões abertas daquele usuário.

Esqueceu a senha do administrador? Com o Pombo fechado, no Prompt de Comando, na pasta do Pombo:

    .venv\\Scripts\\python -m pombo.acesso esqueci

Isso apaga só os usuários (envios, contatos e histórico ficam), e o Pombo volta a pedir o administrador.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import sys
import time
from pathlib import Path

from .models import Registry, User

ITERATIONS = 200_000
COOKIE = "pombo_sessao"
SESSION_DAYS = 30
MIN_PASSWORD = 4
SECRET_FILE = "segredo-sessao.txt"


def hash_password(password: str, iterations: int = ITERATIONS) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt, digest = stored.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), int(iterations))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(calc.hex(), digest)


def find(reg: Registry, name: str) -> User | None:
    key = name.strip().casefold()
    return next((u for u in reg.users if u.name.casefold() == key), None)


def password_problem(password: str, confirm: str | None = None) -> str:
    if len(password) < MIN_PASSWORD:
        return f"A senha precisa de pelo menos {MIN_PASSWORD} caracteres."
    if confirm is not None and password != confirm:
        return "As duas senhas não são iguais."
    return ""


class Sessions:
    """Cookie assinado: id do usuário + validade + assinatura (que inclui o hash da senha)."""

    def __init__(self, data_dir: Path) -> None:
        self.path = Path(data_dir) / SECRET_FILE
        self._secret: bytes | None = None

    def secret(self) -> bytes:
        if self._secret is None:
            try:
                self._secret = bytes.fromhex(self.path.read_text(encoding="utf-8").strip())
            except (OSError, ValueError):
                self._secret = secrets.token_bytes(32)
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self.path.write_text(self._secret.hex(), encoding="utf-8")
        return self._secret

    def _sign(self, user: User, expires: int) -> str:
        msg = f"{user.id}.{expires}.{user.password_hash}".encode()
        return hmac.new(self.secret(), msg, hashlib.sha256).hexdigest()

    def make(self, user: User, now: float | None = None) -> str:
        expires = int((now or time.time()) + SESSION_DAYS * 86400)
        return f"{user.id}.{expires}.{self._sign(user, expires)}"

    def read(self, cookie: str, reg: Registry, now: float | None = None) -> User | None:
        try:
            uid, expires, sig = cookie.split(".")
            expires_at = int(expires)
        except (ValueError, AttributeError):
            return None
        if expires_at < (now or time.time()):
            return None
        user = next((u for u in reg.users if u.id == uid), None)
        if user is None or not hmac.compare_digest(sig, self._sign(user, expires_at)):
            return None
        return user


def forget_users(store) -> int:
    """Apaga só os usuários (para quando o administrador esquece a senha)."""
    reg = store.load()
    n = len(reg.users)
    reg.users = []
    store.save(reg)
    return n


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args[:1] != ["esqueci"]:
        print(__doc__)
        return 2
    from .paths import data_dir
    from .store import Store

    n = forget_users(Store(data_dir() / "cadastro.json"))
    print(f"  {n} usuario(s) apagado(s). Abra o Pombo e crie o administrador de novo.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
