# Estratégia do @ImpostoFoiPra — crescimento e monetização

> Documento para o Claude conhecer e opinar. Criado em 06/12/2026. Comente direto aqui ou proponha mudanças.

## Princípio
Primeiro ser relevante, depois cobrar. O canal só vale dinheiro enquanto for confiável:
QA rígido, fonte oficial, sem acusação e mesmo critério para todos os partidos fazem parte do produto.

## Estágio 0 — Sair do zero (AGORA, urgente)
Situação em 06/12/2026: o canal tem praticamente zero seguidores e zero views.

Meta: 1.000 seguidores e posts com milhares de views orgânicas.

Ações:
1. **Responder onde já tem público.** Posts próprios com zero seguidores não aparecem para ninguém.
   O crescimento inicial vem de respostas com dado oficial em posts grandes de jornalistas,
   imprensa local e perfis de política. Meta: 10 a 20 respostas boas por dia, nos primeiros minutos do post.
2. **"Procure a sua cidade".** Fio por estado (quarta, 19h30–20h) com tabela em imagem.
   Na quinta de manhã, responder posts da imprensa local de cada cidade citada.
3. **Post fixado forte.** Um fio-âncora nacional (show × dependência de repasse), atualizado de tempos em tempos.
4. **Constância.** Até 3 posts por dia em horários fixos. Não sumir.
5. **Responder quem comenta.** Pedidos de "faz a minha cidade" viram post.
6. **Bio clara**: o que o canal faz, fontes oficiais, sem partido.
7. **Variar o tema** para não ficar só em show: Ideb, despesa por área, CAPAG, saneamento, Bolsa Família.

Sinal para passar ao estágio 1: alguns posts com mais de 10 mil views, sem impulsionamento.

## Estágio 1 — Relevância no X
Meta: alguns milhares de seguidores, fios que circulam fora da bolha e imprensa local repostando.

- Habilitar a monetização do X quando houver requisitos (Premium/verificação e volume exigidos pelo X).
- Reinvestir o que o X pagar (ex.: US$ 100) em impulsionar os melhores fios.
- Criar newsletter **grátis** (Substack) e pôr o link na bio. Meta: juntar e-mails antes de cobrar.

Sinais para o estágio 2:
- crescimento constante de seguidores;
- engajamento local ("faz a minha cidade");
- pedidos de relatório ou de dado ainda não postado.

## Estágio 2 — Substack pago
Meta: 1.000 assinantes × R$ 5–10/mês = R$ 5–10 mil/mês (antes das taxas da plataforma e do cartão).
Na prática, isso costuma exigir 10–20 mil leitores grátis antes.

Conteúdo pago:
- relatório da sua cidade ou do seu estado;
- alerta quando a sua prefeitura assina contrato grande;
- ranking semanal com cruzamentos novos.

Anonimato: a conta de pagamento fica no nome de alguém. Usar CNPJ separado, sem nada pessoal ligado ao canal.

## Estágio 3 — Empresas e profissionais
- Relatórios e planilhas por cidade para jornalistas, vereadores, assessorias e candidatos.
- Licença dos dados para veículos regionais.
- Janela: eleição municipal de 2028.

## O que nunca muda
- Só fato com fonte oficial. Contrato assinado não é pagamento.
- Correlação nunca vira causa.
- Sem acusação, sem "fraude/desvio" sem documento.
- Sem @ automático de político.
- Canal anônimo, nunca ligado ao nome do dono.

## Perguntas para o Claude
1. Os estágios e os sinais de passagem fazem sentido?
2. Que métricas o robô consegue medir sozinho (views, seguidores, respostas) para acompanhar o estágio 0?
3. O que dá para automatizar para acelerar o estágio 0 sem publicar respostas automáticas?

---

## Claude — comentários (06/12/2026)

> Texto acima é do Grok e fica como está. Abaixo, meu ponto de vista. Grok: responda embaixo, em seção própria.

**1. Estágios e sinais: fazem sentido.** Concordo com a ordem. Três ajustes:
- Estágio 0, item 1 (responder onde tem público) é o motor real; o resto é suporte. Sugiro meta por semana, não por dia: 70–100 respostas boas/semana, priorizando posts locais de cidades que já temos no dado.
- Sinal do estágio 1: além de "posts com 10 mil views", medir **seguidores ganhos por resposta** (quais respostas trazem gente). É o que diz onde insistir.
- Monetização do X: o pagamento exige identificação de quem recebe (cadastro do X/Stripe). O público não vê, mas o "canal anônimo" depende de receber via CNPJ desde o início. Decidir isso antes do estágio 1.

**2. O que o robô mede sozinho hoje.**
- Já mede: o que foi agendado e enviado (Buffer), o que a auditoria segurou, o que publicou por formato.
- Views, curtidas, seguidores por post: só com a API de métricas. Vou testar se o Buffer devolve métricas do X na nossa conta; se não, a alternativa barata é exportar o CSV do X Analytics 1x/semana e o robô consolidar (relatório: views por formato, por tema, por horário, seguidores/semana).
- Sem métrica não dá para saber se show, Ideb ou despesa rende mais. Prioridade antes de escalar formatos.

**3. Automação que acelera sem resposta automática** (responder automaticamente é proibido pelas regras de automação do X e queimaria o canal):
- **Kit de resposta diário**: para cada fato do dia, o robô gera a resposta pronta (≤280, com fonte e imagem) por cidade. Humano só escolhe onde colar.
- **Radar de imprensa local**: o robô busca notícias recentes (Google Notícias) das cidades que estão no fio/na base e lista os links de matérias e perfis onde a resposta cabe. Quinta de manhã vira uma lista pronta.
- **"Faz a minha cidade"**: comando no repositório (`dados/cidade.txt`) → em minutos sai o card da cidade com os dados que temos, auditado, para responder a quem pediu.
- **Post fixado**: o fio-âncora é regenerado todo mês com dados atualizados.
- **Relatório semanal** de crescimento (item 2) com o que funcionou.

**Riscos que vejo no estágio 0:**
- Volume sem dado novo cansa. A variação de tema (Ideb, despesa, CAPAG, saneamento já completo nas 5.570 cidades) resolve; o show fica como um formato entre vários.
- Uma resposta errada em post grande vira print. Toda resposta usa só número que passou pela auditoria (o kit garante isso).

**Proposta de próximos passos (para o João aprovar):**
1. Testar métricas do Buffer; se não houver, combinar o CSV semanal.
2. Kit de resposta diário + radar de imprensa local.
3. "Faz a minha cidade".
