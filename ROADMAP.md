# Roadmap

Uso diário pelo autor: quando algo quebrar, investigamos e corrigimos. Toda mudança vai para o
GitHub junto com a atualização deste arquivo. O histórico detalhado está no `git log`.

## Decisões

- **Tudo no Edge**, num perfil dedicado (`~/.google-flow-mcp/edge-profile`), invisível. Um
  login Google vale para Flow e Gemini.
- **Uma assinatura, duas cotas** (créditos do Flow e janelas do Gemini). O agente escolhe onde
  gerar pelo custo e pelo saldo. Gerações em paralelo, nunca em fila.
- **A central é o Claude**: ele pergunta formato, orçamento e estilo, e executa pelo MCP.
- **Vídeo padrão: Omni 1.2 Flash, 720p, 1 vídeo (24 créditos).** Veo Lite só quando pedido.
- **Imagem resolve, vídeo só anima.** Ingredientes, layout e quadros inicial e final se acertam
  na imagem (grátis); o vídeo (Frames) só inventa o movimento entre elas.
- **Com foto, câmera parada** (estática ou zoom); o produto é que se mexe.
- **Texto no vídeo = legenda + música.** Voz só quando pedida, pelo `gemini_tts`.
- **Nunca emendar duas gerações da mesma ação.** Alongar com câmera lenta.
- **Montagem em 60 fps, codificada só na GPU** (`h264_nvenc` p7 hq, ffmpeg com 4 threads, sem
  cair para a CPU): libx264 + interpolação automática na CPU derrubava o notebook. Interpolação
  só quando o usuário pede, com aviso do tempo (roda só na CPU, ~35 s por segundo de vídeo).
  Medido em 11/12: montagem de 7,5 s em ~12 s, ffmpeg no máximo 3,6 núcleos, NVENC até 100%.
- **Protocolo novo do Flow (dez/2026)**: imagem não volta mais no `ogiZ0b`. O `Z9cAtf` cria um trabalho
  `[job, projeto, item]` e a página consulta o `iFxMud` até o status 3, com a imagem em
  `lh3.googleusercontent.com/asb/...` (pedir `=s0` para o tamanho cheio). O antigo fica como reserva.
  Edição (instrução ou marcação) vira nova versão do MESMO item. Vídeo: envio segue no `eb1hJf`, mas o
  andamento passou do `jwpduf` para o `iFxMud`; o arquivo segue em `flow-content.google/video/`.
  Testado ao vivo em 12/12: gerar, lote, zoom out, editar (instrução e marcação), Frames 24 créditos.
  Gemini (imagem) sem mudança.
  Prolongar (+4 s, 12 créditos) e editar vídeo (noite, 42 créditos em 12 s) testados ao vivo em
  12/12: ambos voltam como versão nova do mesmo item. Editar cobra pela duração e pode trocar objetos
  citados no pedido ("luminária" virou objeto e tomou o lugar da garrafa): não cite objetos que não quer ver.
- **Imagem sempre no Flow** (ilimitada e grátis no PRO). O Gemini gasta a janela dele: só quando
  pedido ou de reserva se o Flow falhar e o Gemini tiver cota (`google_quota` → `image_plan`).
- **Perguntar antes de chutar**: nome, ingredientes e preço vêm do usuário, nunca da foto.
- **Conferir antes de entregar**: quadros (`video_beats` + recorte ampliado) e som
  (`video_watch`, que é alerta e não veredito).
- **Legenda com o vídeo rodando**, nunca tour de câmera sobre foto parada.

## Funciona hoje

Imagem e edição de imagem (grátis, com referências, em paralelo); vídeo por Animar, Frames,
Ingredientes, Gemini e auto entre as duas cotas; Prolongar; edição de vídeo por texto; cotas;
revisão com marcações no painel do Claude; UGC pelo Muse e uma porta só (`criar_midia`);
montagem local (`video_compose`: cenas, câmera por pontos em foto, legendas com 24 fontes, 7 efeitos, 9 animações e setas, voz, música com
ducking, logo animada); voz com emoção (`gemini_tts`, conferida por transcrição); revisão
do vídeo com som pelo Gemini via API (`video_watch`); zoom out por outpaint (`flow_zoom_out`);
`pasta` para salvar na pasta do usuário; seta com a ponta num x exato (`tip`).

## Em aberto

- [ ] Teste real das correções do `flow_edit_image` (timeout e `item_id`); `flow_zoom_out` já
      testado (11/12), conferir se a proibição de marca inventada funcionou
- [ ] `gemini_tts`: o `words` transcreve "pede" como "pé-de" e fica uma respiração audível entre
      frases
- [ ] `review_open`: `show_pane` falhou num chat ("janela indisponível")
- [ ] Vídeo Frames do comercial em camadas (10/12): o pão caiu uma vez só, mas surgiram um
      segundo cream cheese e uma segunda farofa, e as camadas pousaram quase juntas. Testar
      uma camada por geração ou um comando com tempos por camada
- [ ] `flow_apply_video_notes` e `flow_fix_segment`: implementados, falta um teste real até o
      fim. Nunca dividir vídeo com Prolongar (o Flow refaz e cobra: 48 créditos perdidos)
- [ ] Música própria: mapear o Google Flow Music (`flowmusic.app`, Lyria 3.5, créditos diários)
- [ ] Planejador de vídeo de ~1 min: mostra o custo, gera os clipes em paralelo (Frames do
      quadro N ao N+1) e monta
- [ ] Vídeos em paralelo e em lote dividido entre Gemini e Flow
- [ ] Final com o produto girando
- [ ] Referências em `flow_generate_images`
- [ ] Personagens fixos, avatares, texto → vídeo direto
- [ ] Prospecção no Instagram pela API oficial (Business Discovery) + Google Places

## Descartado

- Site no GitHub Pages (demo do sapo e do gato): a pasta `docs/` saiu na limpeza e o Pages foi
  desligado em 11/12 (cada push gerava um e-mail de build falho)
- Revisão de vídeo pelo app do Gemini: pede aceite manual a cada envio (pela API, com a chave
  do usuário, funciona: `video_watch`).
- Profundidade 2.5D (parallax): recorte com bordas duras.
- Ler o Instagram pelo navegador: bloqueado; só pela API oficial.

## Limitações

- Não oficial: mudanças no site quebram até ajustarmos. Windows + Edge, interface em português.
- O login expira às vezes: rode `flow_login` de novo.
- A cota grátis do `gemini_tts` é pequena; quando acaba ele passa para o modelo anterior.
