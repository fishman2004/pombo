# Segurança e dados

## Onde fica cada coisa

| O quê | Onde | Vai para o GitHub? |
|---|---|---|
| Código, documentação, testes | pasta do projeto | Sim |
| Dados de exemplo (**fictícios**, mesmas colunas da rotina 8081) | `exemplos/` | Sim |
| Cadastro de envios e contatos | `%LOCALAPPDATA%\Pombo\cadastro.json` | **Não** |
| Histórico de envios | pasta configurável (local ou rede) | **Não** |
| Sessão do WhatsApp | `%LOCALAPPDATA%\Pombo\whatsapp-sessao\` | **Não** |
| Chave API IA (opcional) | `%LOCALAPPDATA%\Pombo\chave-ia.txt` ou a variável `ANTHROPIC_API_KEY` | **Não** |
| Senha do e-mail | **Gerenciador de Credenciais do Windows** | **Não** (nunca fica em arquivo) |
| Relatórios reais | onde já estão hoje; o Pombo só lê | **Não** |
| Telefones e e-mails reais | só no cadastro local | **Não** (nem na documentação) |

O `.gitignore` bloqueia `*.csv`, `*.xlsx`, `*.db` e pastas de sessão fora de `exemplos/`, para nenhum dado real ser publicado por engano.

## Rede

- As telas abrem **só em `127.0.0.1`**. Nenhum outro computador da rede consegue acessá-las.
- O Pombo se conecta ao **servidor de e-mail** da empresa (SMTP com SSL/STARTTLS) e aos **servidores do WhatsApp**.
- Só se você cadastrar uma Chave API IA, ele também se conecta à **API da Anthropic**, e só com o resumo descrito em [Chave API IA na análise do e-mail](#chave-api-ia-na-análise-do-e-mail).
- Sem telemetria e sem servidor próprio na nuvem.

## Senha

A senha do e-mail é digitada uma vez em Configurações e vai direto para o Gerenciador de Credenciais do Windows (`keyring`). Ela não aparece de volta na tela, não fica no `cadastro.json` e não vai para o log.

## Para conferir antes de publicar

Rode localmente, digitando os padrões na hora (nunca salve essa lista no repositório):

```bat
git grep -n -i -E "dominio-da-empresa|numero-corporativo|nome-de-colega"
git ls-files | findstr /i ".csv .xlsx"
```

O primeiro comando não deve encontrar nada. O segundo só pode listar arquivos de `exemplos/`.

## Antes de ligar os envios reais

Apresente o Pombo ao gestor e, se a empresa exigir, à TI. Esta documentação foi escrita para essa conversa.

## Chave API IA na análise do e-mail

A análise personalizada (ver [Análise no e-mail](analise-no-email.md)) manda para a API do Claude só um resumo com porcentagens e contagens, sem nome de cliente, de vendedor ou valor em reais. A chave fica em `chave-ia.txt` na pasta de dados do Pombo, nunca no repositório. Nos envios agendados a Chave API IA fica desligada até eu ligar em Configurações.

## Login

O Pombo pede nome e senha. O primeiro usuário, criado na primeira vez que o Pombo abre, é o administrador; só administradores entram em Configurações e cadastram usuários. A senha não é guardada: o `cadastro.json` guarda só um resumo dela (PBKDF2-SHA256 com sal). A sessão é um cookie assinado com um segredo que fica só neste PC (`segredo-sessao.txt` na pasta de dados), vale 30 dias e cai quando a senha é trocada. O login protege as telas de quem senta no PC; quem tem acesso à conta do Windows consegue apagar os usuários com `python -m pombo.acesso esqueci` (é o caminho para quando a senha é esquecida).
