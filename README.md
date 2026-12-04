# gasto-publico

Robô do @GastoPublicoBR. Uma vez por dia, puxa do PNCP os contratos de show/cachê acima de R$ 200 mil,
escreve o post (API do Grok), checa os números e grava em `saida/AAAAMMDD.md`.

- Publicação no X: desligada (`PUBLICAR: "false"`) até aprovar o formato.
- Parâmetros: `robo/config.py` (valor mínimo, posts por dia, comentário a cada N posts).
- Rodar na hora: aba **Actions** → "Robô diário – shows" → **Run workflow**.
- Segredo necessário: `XAI_KEY` (Settings → Secrets and variables → Actions). Sem ele, o robô usa a manchete padrão.

## Blocos do robô
1. **Shows** (PNCP): contratos de show/cachê acima de R$ 200 mil.
2. **Emendas Pix** (Transferegov): emenda nova, fora do estado, raio-X diário do parlamentar. *Bloqueado a partir do GitHub (403); migrar para a API do Portal da Transparência com `PORTAL_KEY`.*
3. **Cota parlamentar** (Câmara, arquivo anual oficial): maior gasto do dia, refeição acima de R$ 300, uso em fim de semana, fornecedor que atende 30+ gabinetes.

## Arquivo diário do Grok (respostas no X)
Divisão: o código coleta, calcula e verifica; o Grok lê o X, escolhe os posts-alvo e escreve de 3 a 5 respostas
em texto normal. Ninguém publica automaticamente.
- `python -m robo.grok` (workflow "Arquivo diário do Grok", 06:13): gera `saida/grok/hoje.json` (desempenho no Buffer,
  destaques, regras) e `saida/grok/fatos.json` (base de fatos: contratos PNCP = contratado; emendas do Portal = pago
  ou empenhado; cota da Câmara/Senado = pago; indicadores IBGE/PNUD/DataSUS; partido do prefeito pelo TSE 2024).
- `python -m robo.buscar "cidade ou parlamentar"`: acha os fatos (id, números, link) sem abrir a base inteira.
- `python -m robo.verificar posts.json --modo post --historico historico.jsonl --registrar --publicar`: post do
  próprio canal (manchete em CAIXA ALTA + comentário + #GastoPublico); fato já publicado reprova; até 3 por rodada;
  agenda no Buffer com a fonte oficial no 1º comentário (precisa de BUFFER_KEY no ambiente do Grok).
- `python -m robo.verificar respostas.json --historico historico.jsonl --registrar`: resposta a outra conta (não
  publica: resposta automática é proibida pelo X). Reprova resposta com mais de 280
  caracteres, @, link, CAIXA ALTA, palavra de acusação, "pagou" quando o fato não está pago, publicidade sem "até",
  número que não está nos fatos citados, ou partido acima de 40% das respostas da semana.
