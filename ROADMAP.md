# Roadmap

Uso diário pelo autor: quando algo quebrar, investigamos e corrigimos. **Toda mudança vai para o
GitHub** junto com a atualização deste arquivo.

## Decisões

- **Tudo no Edge.** Um único perfil dedicado (`~/.google-flow-mcp/edge-profile`) para Gemini e
  Flow. Nada de Firefox.
- **Um login vale para os dois.** O login do Google fica nos cookies de `.google.com` do perfil:
  logou no Gemini ou no Flow, o outro já entra. `flow_login` passa a ser um login Google geral.
- **Duas cotas, uma assinatura.** Gemini e Flow têm cotas separadas da mesma assinatura do
  Google. O agente escolhe onde gerar conforme o custo e o saldo de cada uma.
- **Gerações em paralelo.** O Flow aceita várias gerações ao mesmo tempo. O MCP não deve
  enfileirar uma por vez: dispara várias e acompanha todas.
- **A central é o Claude.** Nada de página própria (o Flow já é uma página). O Claude, via MCP
  e skill, pergunta o que fazer (formato, nível do vídeo, modelo, orçamento) e executa.
- **Formato sempre escolhível.** 16:9 (YouTube) ou 9:16 (Reels/Shorts/TikTok) em tudo que o
  Google permitir.

## Feito

- [x] Investigação do Flow (RPCs, custos, reCAPTCHA) — [`FINDINGS.md`](FINDINGS.md)
- [x] Skill do Flow (instruções para o agente dirigir o navegador)
- [x] Repositório público (MIT) e landing page
- [x] MCP do Flow, Edge invisível: `flow_login`, `flow_quota`, `flow_generate_image`,
      `flow_animate_image` (teto de créditos, ensaio sem gastar), `flow_download_video`
- [x] Formato: imagem em 14 proporções (16:9, 9:16, 1:1, 4:5…); vídeo em 16:9 ou 9:16
- [x] Imagens em paralelo: `flow_generate_images` (3 imagens em ~30 s, o tempo de uma)
- [x] Confirmado: o perfil do Edge logado no Flow já entra no Gemini
- [x] Resultados aparecem no próprio Claude (prévia da imagem; vídeo como tira de quadros)
- [x] Revisão com marcações: `review_open` abre a imagem/vídeo, você clica ou circula e
      comenta; `review_result` devolve as marcações e uma prévia com os círculos numerados
- [x] Edição por comentário em cima do objeto: `flow_edit_image` usa o "Selecionar" do Flow
      (Nano Banana 3 reconhece o objeto no ponto); várias marcações numa geração só, 0 créditos

### Revisão: próximos
- [ ] Vídeo: aplicar notas com tempo (editar o quadro daquele segundo e reanimar, ou
      reescrever o movimento) com orçamento antes de gastar
- [ ] Gemini: editar imagem enviada com as marcações desenhadas nela
- [ ] Editar no Flow uma imagem que não veio dele (enviar para o projeto primeiro)

## Próximos passos (em ordem)

### 1. Base: Edge único e paralelo
- [x] Imagem pelo Gemini no mesmo perfil do Edge: `gemini_generate_image` (substitui o Firefox)
- [ ] Mais Gemini: vídeo, editar imagem enviada e ler a cota do Gemini.
- [ ] `google_login` único e `google_quota` mostrando as duas cotas (Gemini e Flow) lado a lado.
- [ ] Vídeos em paralelo: disparar N animações e acompanhar todas pelo status (`jwpduf`).
      Descobrir o limite de gerações simultâneas.

### 2. Vídeos de ~1 minuto em três níveis
Cada clipe do Flow tem 8 s (o preço é por clipe; cortar para 5 s não muda o custo).

| Nível | Flow gera | Claude faz | Veo Lite | Omni |
|---|---|---|---|---|
| A – Ultra econômico | 1 clipe de gatilho | motion, legenda, música, montagem | 10 cr | 24 cr |
| B – Econômico | 3 clipes (início, meio, fim) | preenche entre eles e monta | 30 cr | 72 cr |
| C – Tudo pelo Flow | 8 clipes encadeados | só monta | 80 cr | ~190 cr |

- [ ] Orçamento antes de gerar ("vai gastar N créditos, confirma?").
- [ ] Omni no gatilho, Veo Lite no resto (opção de mistura).
- [ ] Continuidade sem fila: storyboard primeiro (quadros-chave em paralelo, grátis, com o
      primeiro quadro como referência de personagem e estilo), depois cada clipe no modo
      **Frames** do quadro N ao N+1. O fim de um clipe é o começo do próximo e todos rodam em
      paralelo. A confirmar: custo do modo Frames e quais modelos aceitam quadro inicial e final.
- [ ] Montagem com ffmpeg: corte, transições, mistura de áudio.
- [ ] Legenda a partir do roteiro (SRT queimado no vídeo).
- [ ] Levar esses aprendizados para a skill `fluxion-cinematic-motion`.

### 3. Música: Google Flow Music (Lyria)
- [ ] Mapear o Google Flow Music (modelo Lyria) no mesmo perfil do Edge, com o mesmo login:
      chamadas internas, duração das faixas, custo e cota.
- [ ] MCP: gerar trilha a partir do clima do roteiro e baixar o arquivo.
- [ ] Usar a trilha na montagem dos vídeos (nível A/B/C), por baixo do áudio dos clipes do Veo.

### Depois
- [ ] Texto → vídeo direto
- [ ] Rótulos da interface em inglês

## Limitações conhecidas

- Não oficial: usa o site como o usuário. Mudanças na tela quebram até ajustarmos.
- Precisa de navegador real (reCAPTCHA); funciona com o Edge invisível.
- Windows + Edge; interface testada em português.
- Login expira às vezes: rodar o login de novo.
