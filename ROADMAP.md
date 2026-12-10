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

- [x] Trava entre processos: várias sessões do Claude esperam a vez para usar o perfil do Edge
      (antes, duas sessões ao mesmo tempo derrubavam o navegador uma da outra)

- [x] Fotos do usuário como referência: `references` envia a foto para o projeto
      (Ingredientes) e anexa ao comando. Testado com um hambúrguer real: manteve bandeira,
      papel da marca, pão e recheio
- [x] Refinador obrigatório: `spec` estruturado (o MCP escreve o comando final) ou prompt
      detalhado; comando vago é recusado com o que falta; `refine_prompt` mostra a prévia
- [x] Vídeo exige o `item_id` exato da imagem (antes podia animar uma imagem antiga)
- [x] Regra da referência: com imagem, o comando de vídeo só descreve o que muda; o MCP
      recusa descrever a aparência e trava objetos, cores e logos. (O hambúrguer no Omni ganhou
      gergelim, cheddar e outra bandeira porque o comando contradizia a imagem inicial.)
- [x] Modo Frames: `flow_frames_video` (imagem inicial e final; Omni aceita; 24 cr; força x1).
      A barra de vídeo do Flow tem 1x–4x; o Animar não. Testado com o hambúrguer: bandeira,
      pão e queijo certos do início ao fim. O Frames às vezes não responde pelo `eb1hJf`; o
      MCP então acha o vídeo pelo próprio comando e baixa sem gastar de novo
- [x] Vídeo padrão: **Omni 1.2 Flash, 720p, 1 vídeo** (24 cr). Veo 3.1 Lite (10 cr) só quando
      pedido; o modelo nunca troca sozinho. Confirmado: o Animar não tem 1x–4x
- [x] Pós-produção local com ffmpeg: `video_compose` (grátis) monta cenas de vídeo e imagem
      com 20 transições, movimento de câmera (zoom e pan), **profundidade 2.5D (parallax)**,
      8 tratamentos de cor, legendas (pop, karaokê, caixa, título), música com ducking,
      whoosh nas transições, logo, vinheta, granulado, faixas de cinema e fade. Sai em 1080p
      e −14 LUFS. Testado: reel 9:16 de 4 cenas em 25 s
- [~] Profundidade (parallax) por diferença com a "placa limpa": **ficou ruim** (bordas duras,
      pedaços do fundo no recorte, cara de papelão). Experimental; não usar em entregas
- [x] Lição dos testes: zoom/recorte em foto parada parece barato. A montagem só lapida
      movimento real do Veo; movimentos em foto ficaram sutis (6–8%)
- [x] Refinador de vídeo exige `physics` (como cada material se comporta). O vídeo do
      hambúrguer caía em blocos rígidos porque o comando só dizia "as camadas caem"

### Revisão: próximos
- [ ] Notas de vídeo — `flow_apply_video_notes` implementado: salva o quadro do segundo marcado
      ("Guardar frame"), edita o quadro com as marcações (grátis), reanima (Omni, 24 cr)
      e emenda original + clipe novo com ffmpeg. Ensaio sem gastar é o padrão.
      **Falta validar ao vivo** (o perfil estava em uso por outra sessão durante o teste).
- [x] Opção 2 para vídeo: `flow_edit_video` (edição nativa "Descreva como editar este vídeo",
      Omni, 24 cr; o custo aparece ao passar o mouse no enviar). Testado: dia → noite
- [ ] Gemini: editar imagem enviada com as marcações desenhadas nela
- [ ] Confirmar ao vivo o `item_id` da edição só com instrução (correção feita; o perfil estava
      em uso por outra sessão no teste)
- [ ] Editar no Flow uma imagem que não veio dele (enviar para o projeto primeiro)

## Próximos passos (em ordem)

### 1. Base: Edge único e paralelo
- [x] Imagem pelo Gemini no mesmo perfil do Edge: `gemini_generate_image` (substitui o Firefox)
- [x] Cota do Gemini: página `/usage` (janela atual de ~5 h e semanal, em % usado; "utilização
      adicional" paga aparece e fica desativada). Só o painel de limites é lido, nunca a lista de chats
- [x] Vídeo pelo Gemini: "Criar vídeo" (Gemini Omni), 16:9 ou 9:16, Vídeo ou GIF, com imagens de
      referência. Testado: hambúrguer girando, 10 s, 92 s para sair, sem gastar crédito do Flow
- [x] `google_quota` (as duas cotas lado a lado) e `google_generate_video` (auto: Gemini enquanto
      houver folga, abaixo de 85%; Flow Frames quando precisa de quadro final ou o Gemini encheu)
- [x] Imagem pelo Gemini aceita referências
- [x] Medido: um vídeo do Gemini gasta ~16% da janela de 5 h e ~1% da semanal (19→35%, 3→4%;
      a página leva alguns minutos para atualizar). Dá ~4 vídeos por janela até a margem de 85%,
      e a janela repõe a cada ~5 h. `google_quota` mostra quantos ainda cabem
- [ ] Vídeos em lote divididos entre Gemini e Flow ao mesmo tempo (duas abas no mesmo Edge)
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
      paralelo. Confirmado: Frames aceita Omni e Veo Lite; Omni 720p = 24 cr por clipe.
- [x] Montagem com ffmpeg: corte, transições, mistura de áudio (`video_compose`).
- [x] Legenda a partir do roteiro, queimada no vídeo (`video_compose`, estilos pop/karaokê).
- [ ] Ferramenta de nível A/B/C que planeja as cenas, mostra o custo e chama `video_compose`.
- [ ] Levar esses aprendizados para a skill `fluxion-cinematic-motion`.

### 3. Música: Google Flow Music (Lyria)
Achado (09/12): o botão **Flow Music** do Flow abre outro site, `flowmusic.app`, com o modelo
**Lyria 3.5**: "Criar músicas para vídeos", efeitos sonoros (FX), separação de stems, remix,
downloads ilimitados e **créditos diários** (cota própria). Pede para entrar ou cadastrar:
o usuário faz o login uma vez no perfil do MCP; depois mapeamos a geração.
- [ ] Mapear o Google Flow Music (modelo Lyria) no mesmo perfil do Edge, com o mesmo login:
      chamadas internas, duração das faixas, custo e cota.
- [ ] MCP: gerar trilha a partir do clima do roteiro e baixar o arquivo.
- [x] Mixagem pronta: `video_compose` põe qualquer trilha por baixo do som do Veo, com ducking.
      Falta só a fonte (Flow Music / Lyria).

### 4. Usar como base de outros projetos
- [x] Projetos privados podem incluir este repositório como submódulo e usar o MCP por baixo
      das próprias skills (as regras e fluxos deles ficam no projeto deles).

### Depois
- [x] Referências no vídeo: `flow_ingredients_video` (modo Ingredientes)
- [ ] Referências na geração em lote (`flow_generate_images`)
- [x] Mapeado (ver FINDINGS, "Mapa de funções extras"): Prolongar, Adicionar clipe, Vozes,
      Personagens, Avatares, vídeo como entrada e GIF no Gemini
- [x] `flow_extend_video`: Prolongar 3-10 s (3 créditos/s). Testado: hambúrguer 8 s + 4 s = 12 s
      contínuo, 12 créditos. O resultado é uma versão nova do mesmo item (histórico do vídeo)
- [x] `flow_edit_video`: editar o vídeo inteiro por texto (24 cr). Mantém movimento, voz e música
- [ ] Adicionar clipe: juntar outro vídeo na linha do tempo do Flow (hoje: `video_compose`)
- [x] Voz no vídeo (`flow_ingredients_video`): uma das 15 vozes do Flow como ingrediente e o
      texto exato em `spec.voiceover`. Testado: "Lá de Casa Burger. Feito na hora, do jeito que
      você gosta. Peça já o seu!" saiu idêntico, em português, com a voz Achird (24 créditos)
- [x] Ingredientes com referências + voz na mesma chamada
- [ ] Personagens (criar um personagem fixo e reutilizar) e Avatares
- [ ] Gemini: vídeo a partir de um vídeo seu, e GIF
- [ ] Gemini: avatar e refinar o vídeo conversando
- [ ] Texto → vídeo direto
- [ ] Rótulos da interface em inglês

### Decisões de estilo (feedback do autor, 09/12)
- [x] Com foto, câmera parada: estática, zoom in, zoom out só até o enquadramento original. Órbita,
      arco, pan e ângulo novo inventam o ambiente (apareceu um ar-condicionado que não existia).
      O refinador recusa. O movimento fica no produto (flutuar, girar, montar)
- [x] Texto no vídeo por legenda (`video_compose`) e música; voz só quando pedida. O comando de
      vídeo sem `voiceover` pede "sem fala"
- [x] Não emendar duas gerações da mesma ação (o Prolongar recomeçou a montagem: caiu frango
      com o hambúrguer pronto). Alongar com câmera lenta interpolada (`interpolate`, grátis)
- [x] Legendas com sentido: 8 fontes, 9 animações escolhidas pelo significado, destaque em
      cor, entrada no momento da ação (`video_beats` acha os impactos)
- [x] Conferir quadro a quadro antes de entregar (`video_beats` devolve a folha de quadros)
- [ ] Final com o produto girando, como opção de alongar sem câmera lenta
- [x] Fontes do Google Fonts (16, licença livre, `fonts.py`) e efeitos de texto (sombra, 3D,
      relevo, neon, contorno, degradê); frase longa quebra em duas linhas
- [x] Logo como cartela final animada (`logo.start`)
- [x] Consertar só um trecho no Flow (`flow_fix_segment`): dividir é grátis, editar custa
      3 créditos/s. Experimental: falta um teste real até o fim (download e emenda)
- [x] Descoberta cara: dividir vídeo com Prolongar faz o Flow refazer o prolongamento e cobrar
      (48 créditos nos testes). A ferramenta recusa esses vídeos
- [ ] `gemini_tts`: voz com entonação (Gemini 3.x Flash TTS, etiquetas de emoção). Código pronto;
      falta o teste real com a chave do usuário
- [ ] Ler um perfil do Instagram para estudo: o caminho automático foi bloqueado; alternativas
      são a exportação oficial de dados do Instagram ou a Graph API com a conta da loja
- [x] ~~Revisão do vídeo pelo Gemini~~: descartada, o Gemini pede aceite manual a cada envio de vídeo

## Limitações conhecidas

- Não oficial: usa o site como o usuário. Mudanças na tela quebram até ajustarmos.
- Precisa de navegador real (reCAPTCHA); funciona com o Edge invisível.
- Windows + Edge; interface testada em português.
- Login expira às vezes: rodar o login de novo.
