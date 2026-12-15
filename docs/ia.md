# Chave API IA no Pombo

O Pombo funciona completo sem nenhuma chave. Com uma Chave API IA, ele também escreve a análise no corpo do e-mail dos acompanhamentos. Sem a chave, tudo continua funcionando, e a análise sai com um texto pronto do Pombo, feito com os mesmos números.

## O que usa a Chave API IA

| Onde | O que faz | Sem chave |
|---|---|---|
| **Análise personalizada no e-mail** (no envio, seção "Análise personalizada no e-mail") | Lê a base de vendas (8081), resume o acompanhamento da pasta e escreve de 4 a 6 tópicos: último dia contra a média, tendência, equipe que puxou, equipe que precisa de atenção, fornecedor que mais pesou e um ponto de ação | Texto pronto com os mesmos números |
| **Pré-visualizar o e-mail** e **Enviar teste só para mim** | Mostram a análise antes de ir para alguém | Texto pronto |
| **Teste da chave** (Configurações › Chave API IA › Salvar e testar) | Uma chamada mínima para ver se a chave funciona | — |

O que **não** usa a Chave API IA: os envios, os horários, o print da planilha (PHD), o texto calculado do print, o histórico e o "Não enviar hoje". Tudo isso é feito pelo próprio Pombo, sem internet além do e-mail e do WhatsApp.

Nos **envios agendados**, a Chave API IA só entra se eu marcar **Usar a Chave API IA também nos envios agendados** em Configurações. Deixei desligado por padrão: usar com dados reais depende de aprovação do gestor.

Passo a passo da análise: [analise-no-email.md](analise-no-email.md).

## O que vai para a API de IA (e o que nunca vai)

Vai só um resumo com **porcentagens e contagens**: fatia de cada equipe e de cada fornecedor no faturamento do mês, clientes positivados no mês e no último dia, ritmo do último dia contra a média diária, os últimos 5 dias e a parte bloqueada por limite.

Nunca vai: nome de cliente, nome de vendedor, nome de supervisor (fica só a sigla da equipe, como "S-NORTE"), valor em reais, senha, contatos ou a planilha em si.

## Como conseguir uma chave

A chave é da API do Claude, da Anthropic. A assinatura do Claude (Pro, Max, Team) **não inclui** a API: a API é cobrada à parte, pelo uso.

1. Crie uma conta no **Claude Console**: [platform.claude.com](https://platform.claude.com).
2. Em **Billing**, coloque créditos (é pré-pago; dá para começar com pouco).
3. Em **API Keys**, clique em **Create Key**, dê um nome (por exemplo "Pombo") e **copie a chave na hora**: ela só aparece uma vez. Ela começa com `sk-ant-api`.
4. No Pombo, em **Configurações › Chave API IA**, cole a chave e clique em **Salvar e testar**.

Guia oficial: [Get an API key](https://platform.claude.com/docs/en/get-api-key).

Dicas:
- Em **Limits** dá para pôr um limite de gasto por mês, para nunca passar do combinado.
- Uma chave para cada programa (uma para o Pombo, outra para o Hub) ajuda a ver o gasto de cada um.
- Se a chave vazar, apague no Console e crie outra. Nunca mande a chave por e-mail ou WhatsApp.

## Quanto custa

O Pombo usa o **Claude Opus 5.5** com esforço baixo. Cada análise manda um resumo pequeno e recebe poucas linhas, e custa alguns centavos de dólar. A mesma base não gera duas chamadas: vários destinatários, novas tentativas e o teste usam o mesmo texto. Preços atualizados: [claude.com/pricing](https://claude.com/pricing).

## Como saber se a Chave API IA está sendo usada

- **Pré-visualização do e-mail:** o título diz "escrito pela IA" ou "texto pronto do Pombo", com o motivo.
- **Configurações › Chave API IA › Uso da Chave API IA:** chamadas de hoje e do mês (e quantas a IA respondeu), a última análise, o último erro e os últimos registros.
- **Claude Console** ([platform.claude.com](https://platform.claude.com)), em **Usage**: a conta oficial de chamadas e custo, na conta dona da chave.

## Onde fica a chave

Só no PC: no arquivo `chave-ia.txt`, dentro da pasta de dados do Pombo (`%LOCALAPPDATA%\Pombo`). Também vale a variável de ambiente `ANTHROPIC_API_KEY`. Na tela aparecem só o começo e o fim dela. Ela nunca vai para o GitHub, para o histórico ou para o registro de uso. Salvar a chave em branco apaga o arquivo. O `Desinstalar.exe` apaga a chave junto com os dados, se eu escolher apagar.
