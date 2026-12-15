# Análise no e-mail e "Não enviar hoje"

## Não enviar hoje

Às vezes um envio não deve sair num dia específico (feriado na filial, base com problema, reunião que mudou). Para isso coloquei dois botões:

- **Não enviar hoje**, em cada cartão da tela **Hoje** e em cada envio da tela **Envios**: só aquele envio deixa de sair pelos horários de hoje.
- **Desativar envios de hoje**, no topo da tela **Hoje**: nenhum envio sai pelos horários de hoje.

O cartão fica com "⏸ não sai hoje" e um botão **Reativar hoje** para desfazer. No dia seguinte tudo volta sozinho, sem precisar lembrar de reativar. Um **Enviar agora** feito à mão continua funcionando mesmo com o dia desativado.

<p align="center"><img src="imagens/nao-enviar-hoje.png" width="700" alt="Tela Hoje com o botão Desativar envios de hoje e um cartão com Não sai hoje"></p>

## Análise personalizada no e-mail (demonstração com Chave API IA)

O que usa a Chave API IA, como conseguir uma chave e quanto custa: [ia.md](ia.md).

No envio do acompanhamento da pasta, o Pombo pode escrever uma análise no corpo do e-mail a partir da base de vendas (rotina 8081 do Winthor).

### Como ligar

1. Rode o `Instalar.exe` de novo (ele instala a biblioteca da API de IA).
2. Em **Configurações › Chave API IA**, cole a chave e clique em **Salvar e testar**. O Pombo faz uma chamada mínima e diz se a chave funcionou ou por que foi recusada.
3. No envio, abra **Análise personalizada no e-mail**, marque a caixa e preencha:
   - **Base de vendas**: o caminho da 8081 (CSV ou Excel).
   - **De quem é o acompanhamento**: por exemplo "Pasta B".
   - **Só estes supervisores / fornecedores**: um por linha; basta um pedaço do nome ("S-NORTE"). Vazio = todos.
4. Na mensagem, coloque `{analise}` onde a análise deve entrar. Sem o campo, ela vai no fim do e-mail. No WhatsApp ela não vai.
5. Clique em **Pré-visualizar o e-mail** para ver o texto, ou em **Enviar teste só para mim** para receber no seu e-mail.

Para ver sem mexer em nada de verdade, dê dois cliques em `Demo.exe`: ele já vem com o envio "Acompanhamento da Pasta (demonstração)", usando uma 8081 fictícia. A demonstração tem a própria pasta de dados, então a chave precisa ser colada também nas Configurações dela.

### Como saber se a Chave API IA está sendo usada

- Na **Pré-visualização do e-mail**, o título diz "escrito pela IA" ou "texto pronto do Pombo" (com o motivo).
- Em **Configurações › Chave API IA › Uso da Chave API IA**: chamadas à API de IA hoje e no mês (e quantas a IA respondeu), a última análise (de qual envio e se foi a IA), o último erro e os últimos registros. O registro fica em `uso-ia.json` na pasta de dados, sem a chave e sem o texto.
- A conta oficial de chamadas e custo fica no painel da Anthropic (platform.claude.com, em Usage), na conta dona da chave.

### O que vai para a API de IA

Só um resumo com porcentagens e contagens: fatia de cada equipe e de cada fornecedor no faturamento do mês, clientes positivados no mês e no último dia, ritmo do último dia contra a média diária, últimos 5 dias e % bloqueado por limite. As equipes aparecem só pela sigla do supervisor ("S-NORTE"), sem o nome da pessoa. **Nome de cliente, de vendedor e valor em reais não saem do PC.** O modelo é o Claude Opus 5.5 com esforço baixo; cada análise custa alguns centavos de dólar e a mesma base não gera duas chamadas.

### Agendado x teste

- **Pré-visualizar** e **Enviar teste só para mim** usam a Chave API IA sempre que houver chave.
- Os **envios agendados** (e o "Enviar agora para todos") só usam a Chave API IA se eu marcar **Usar a Chave API IA também nos envios agendados** em Configurações. Desmarcado, eles levam o texto pronto do Pombo, com os mesmos números. Deixei desligado por padrão: usar com os dados reais depende de aprovação do gestor.

### Sem chave ou sem internet

O envio nunca trava por causa da API de IA. Sem chave, com a chave vencida ou sem internet, a análise sai com o texto pronto do Pombo, e a pré-visualização diz o motivo. Se a base não puder ser lida, o e-mail sai sem a análise.

### A chave

Fica só neste PC, no arquivo `chave-ia.txt` dentro da pasta de dados do Pombo (`%LOCALAPPDATA%\Pombo`). Também vale a variável `ANTHROPIC_API_KEY`. Na tela aparecem só o começo e o fim dela. Salvar em branco apaga o arquivo. Ela nunca vai para o GitHub.
