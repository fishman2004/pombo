<p align="center">
  <img src="pombo/web/static/pombo.svg" width="72" alt="">
</p>

<h1 align="center">Pombo</h1>

<p align="center"><strong>Seus relatórios chegam sozinhos.</strong><br>
Envia planilhas por e-mail e WhatsApp no horário certo, só quando o arquivo foi atualizado, e registra tudo.</p>

<p align="center">
  <img src="https://img.shields.io/badge/vers%C3%A3o-1.1.0-2f6f9f" alt="Versão 1.1.0">
  <img src="https://img.shields.io/badge/python-3.12%20%7C%203.13-3776AB?logo=python&logoColor=white" alt="Python 3.12 %7C 3.13">
  <img src="https://img.shields.io/badge/Windows-sem%20administrador-0078D4" alt="Windows, sem administrador">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licen%C3%A7a-MIT-2e8b57" alt="Licença MIT"></a>
</p>

<p align="center">
  <strong><a href="https://pombo-two.vercel.app/">▶ Testar no navegador</a></strong> · <a href="https://pombo-two.vercel.app/?lang=en">Live demo in English</a><br>
  <sub>Demonstração com dados fictícios: não precisa instalar nada.</sub>
</p>

<p align="center">
  <img src="docs/imagens/tela-hoje.jpg" width="760" alt="Tela Hoje do Pombo: linha do tempo com os envios do dia e o status de cada um">
</p>

> **Estado:** finalizado e em uso no dia a dia. Novas versões saem quando houver necessidade.

---

## O problema

Todo dia útil, depois que a empresa fecha, um analista de dados atualiza os relatórios em Excel e distribui à mão:
anexa no e-mail, copia e cola a mesma mensagem, depois manda de novo no WhatsApp, grupo por grupo.

São **~10 minutos por rodada**, todo dia. Às vezes **alguém fica de fora**. E a rodada do meio do dia, que ajudaria o time comercial, **nunca acontece**, porque toma tempo demais.

## A solução

Você cadastra uma vez **o quê** (arquivos), **para quem** (listas de e-mail, contatos e grupos de WhatsApp), **quando** (dias e horários) e **com qual mensagem**. O Pombo cuida do resto:

- **Envia no horário**, por e-mail e WhatsApp, com `{saudacao}`, `{data}` e `{arquivos}` preenchidos sozinhos.
- **Print da planilha com texto calculado**: lê o Excel, separa por supervisor (ou qualquer coluna), desenha a tabela da semana e escreve o texto ("5 vendedores fizeram 5 ou mais", "🔻 os que mais afetam a média"). Um print com legenda por supervisor, sem filtrar e ocultar à mão. [Como usar](docs/mensagens-com-print.md).
- **Análise personalizada no e-mail** (demonstração com Chave API IA): o Pombo lê a 8081, resume o acompanhamento da pasta em porcentagens e a IA escreve a análise no corpo do e-mail. Sem a chave, sai um texto pronto com os mesmos números. [Como usar](docs/analise-no-email.md).
- **Login**: na primeira vez que abre, o Pombo pede para criar o administrador (nome e senha). Ele cadastra os outros usuários; só ele entra em Configurações.
- **Temas**: Creme, Branco, Escuro, Preto, Azul-marinho ou Automático (segue o Windows), em Configurações › Aparência.
- **Não enviar hoje**: um botão por envio, ou um para todos, pula só os envios do dia. No dia seguinte volta tudo ao normal.
- **Mensagens só de texto** no horário: lembretes e avisos para grupos, sem arquivo.
- **Nunca manda número velho sem avisar.** Se o arquivo não foi atualizado hoje, ele espera (confere a cada 15 min por até 1 h), depois desiste e **avisa você**, com um botão "Enviar mesmo assim".
- **Nunca reenvia.** O estado vem do histórico; reiniciar o PC no meio de uma rodada não duplica nada.
- **Tenta de novo** quando a rede falha (3 vezes, a cada 5 min) e avisa se não conseguir.
- **Histórico em CSV** por analista e por mês: abre no Excel, entra no Power BI e aparece na TV da sala pelo [Hub dos Analistas](https://github.com/fishman2004/hub-analistas).
- **Modo demonstração**: faz tudo, menos enviar de verdade.
- **Roda sem administrador** no PC do trabalho: dois cliques para instalar, dois para abrir.

<p align="center">
  <img src="docs/imagens/tela-historico.jpg" width="760" alt="Tela Histórico do Pombo: tabela com cada envio, canal, destinatário e situação">
</p>

## Como funciona

```mermaid
flowchart LR
    A[Pasta de relatórios<br>Vendas.xlsx] --> B{Agendador<br>a cada 30 s}
    B --> C{Arquivo<br>atualizado?}
    C -- não --> D[Espera até 1 h<br>e avisa você]
    C -- sim --> E[Canal de e-mail<br>SMTP]
    C -- sim --> F[Canal de WhatsApp<br>peça trocável]
    E --> G[(Histórico CSV)]
    F --> G
    G -. pasta de rede .-> H[Hub dos Analistas<br>na TV da sala]
```

Detalhes em [docs/arquitetura.md](docs/arquitetura.md).

## Instalação (Windows, sem administrador)

1. Instale o **Python 3.12 ou 3.13** marcando **"Install for me only"** (não precisa de admin). Versões mais novas podem ainda não ter todas as bibliotecas prontas. [Passo a passo](docs/instalacao.md).
2. Baixe este projeto: botão verde **Code › Download ZIP** e extraia.
3. Dois cliques em **`Instalar.exe`** ([e se o Windows avisar ou a empresa bloquear?](docs/instalacao.md#os-arquivos-da-pasta)). Ele também cria o atalho **Pombo**, com ícone, na Área de Trabalho.
4. Dois cliques no atalho (ou em **`Pombo.exe`**). O Pombo abre no navegador e pede para **criar o administrador** (nome e senha).
5. Em **Configurações**: seu e-mail de envio, QR code do WhatsApp e "Abrir com o Windows".

Primeira vez num PC novo? Siga [docs/primeiro-uso.md](docs/primeiro-uso.md).

### Quer só ver funcionando?

O jeito mais rápido é a [demonstração no navegador](https://pombo-two.vercel.app/): as telas do Pombo com um relógio que você avança para ver os envios saírem. O código dela está em [`site/`](site/).

Para ver o programa completo no seu PC, dois cliques em **`Demo.exe`**. O Pombo de demonstração abre em `http://127.0.0.1:8766`, com envios, contatos e histórico **fictícios**, em modo demonstração (nada é enviado de verdade). Ele usa outra pasta (`%LOCALAPPDATA%\Pombo-demo`) e outra porta, então abre junto com o Pombo de verdade sem mexer nele. O envio "Acompanhamento da Pasta (demonstração)" mostra a análise feita com a Chave API IA: abra em **Envios** e clique em **Pré-visualizar o e-mail**. Para começar do zero, feche o Pombo da demonstração e apague a pasta `Pombo-demo`.

### Esqueci a senha

Se o administrador esquecer a senha: feche o Pombo e, no Prompt de Comando, na pasta do Pombo, rode

```bat
.venv\Scripts\python -m pombo.acesso esqueci
```

Isso apaga só os usuários (envios, contatos e histórico ficam), e o Pombo volta a pedir o administrador.

## Chave API IA (opcional)

O Pombo funciona completo sem nenhuma chave. Com uma Chave API IA, ele escreve uma análise personalizada no e-mail dos acompanhamentos; sem a chave, a análise sai com um texto pronto, com os mesmos números. Para a API de IA vão só porcentagens e contagens, nunca nomes ou valores em reais. O que usa a Chave API IA, como conseguir uma chave, quanto custa e como ver se está sendo usada: [docs/ia.md](docs/ia.md).

### Desinstalar

Dois cliques em **`Desinstalar.exe`**. Ele fecha o Pombo, tira do "abrir com o Windows", remove o atalho, pergunta o que fazer com os dados (manter, guardar uma cópia na Área de Trabalho e apagar, ou apagar sem cópia) e apaga os arquivos do programa. A pasta do histórico na rede, se houver, nunca é apagada.

## Documentação

| Documento | Para quem |
|---|---|
| [Mensagens com print](docs/mensagens-com-print.md) | Analistas: o PHD e parecidos no automático |
| [Chave API IA no Pombo](docs/ia.md) | Todos: o que usa a Chave API IA, como conseguir uma chave, custo e privacidade |
| [Análise no e-mail e "Não enviar hoje"](docs/analise-no-email.md) | Analistas: a análise escrita pela IA e como pular um dia |
| [Ganho de tempo](docs/ganho-de-tempo.md) | Gestão: quanto o Pombo economiza, com a conta |
| [WhatsApp hoje e com investimento](docs/whatsapp-hoje-e-com-investimento.md) | Gestão e TI: automação atual × API oficial da Meta |
| [Arquitetura](docs/arquitetura.md) | Quem vai manter o código |
| [Segurança e dados](docs/seguranca-e-dados.md) | TI: onde fica cada coisa, o que nunca sai do PC |
| [Limitações](docs/limitacoes.md) | Todos: o que o Pombo não faz (ainda) |
| [Roadmap](docs/roadmap.md) | O que está pronto e as ideias para depois |
| [Decisões técnicas](docs/decisoes.md) | Por que cada escolha foi feita |

## Para desenvolvedores

```bat
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```

Python 3.12 ou 3.13 · FastAPI · Jinja2 · neonize (WhatsApp) · smtplib · keyring · openpyxl · Pillow · pytest.
Mais de 200 testes automáticos cobrem as regras que mais podem errar: horários, arquivo atualizado, novas tentativas, envio perdido e "nunca reenviar".
O desenho completo está em [docs/projeto/design.md](docs/projeto/design.md) e o plano de construção em [docs/projeto/plano.md](docs/projeto/plano.md).

## Projetos irmãos

- [Hub dos Analistas](https://github.com/fishman2004/hub-analistas): mostra na TV da sala os envios que o Pombo fez no dia.
- [AtualizaPF](https://github.com/fishman2004/Atualiza_PF): atualiza as planilhas do Excel no horário, antes de o Pombo enviar.

## Aviso sobre o WhatsApp

O Pombo automatiza um número de WhatsApp comum conectado como "aparelho conectado". Isso **não é a API oficial** e vai contra os termos de uso do WhatsApp. Use um número corporativo dedicado, apenas com pessoas que conhecem o número, e nunca para disparo em massa. O caminho oficial está documentado em [docs/whatsapp-hoje-e-com-investimento.md](docs/whatsapp-hoje-e-com-investimento.md).

## Licença

[MIT](LICENSE) © 2026 Kayo Ibiapino. Você pode usar, adaptar e distribuir, inclusive na empresa, desde que mantenha o aviso de direitos autorais e a licença.

## Autor

Criado por **Kayo Ibiapino**, analista de dados e desenvolvedor.

[GitHub](https://github.com/fishman2004) · [LinkedIn](https://www.linkedin.com/in/kayo-ibiapino-584756275/) · [krli_1@proton.me](mailto:krli_1@proton.me)
