# Servidor MCP do Google Flow

Ferramentas para qualquer agente que fale MCP (Claude, etc.):

| Ferramenta | O que faz |
|---|---|
| `refine_prompt` | Monta ou confere o comando sem gerar. Todas as ferramentas de geração **recusam comando vago** e aceitam um `spec` estruturado (estilo, assunto, cenário, composição, luz, o que manter da referência, o que evitar; no vídeo: movimento, física de cada material, câmera, som, locução). |
| `flow_login` | Abre um Edge normal no perfil do MCP para você logar no Google (uma vez). |
| `flow_quota` | Saldo de créditos do Flow e data de reposição. |
| `flow_generate_image` | Gera 1–4 imagens (Nano Banana 3, grátis no PRO) e salva em `Downloads/google-flow`. Formato à escolha (16:9, 9:16, 1:1, 4:5 e outros). Aceita **fotos suas como referência** (`references`). Recusa se o Flow disser que custaria créditos. Devolve o `item_id`. |
| `flow_generate_images` | Várias imagens **diferentes em paralelo** (até 8 prompts; 3 saem no tempo de 1). |
| `flow_edit_image` | **Edita comentando em cima da imagem**: pontos `{x, y, comment}` (o Flow reconhece o objeto em cada ponto) e/ou uma instrução geral. Tudo numa geração, 0 créditos. |
| `review_open` | Abre a imagem ou o vídeo numa janela do Edge para **você clicar/circular e escrever** o que mudar (no vídeo, cada marcação guarda o segundo). |
| `review_result` | Devolve as suas marcações e uma prévia com os círculos numerados, prontas para `flow_edit_image`. |
| `flow_frames_video` | Vídeo **entre uma imagem inicial e uma final** (modo Frames do Flow). Melhor opção com produto real: a foto real vai no final, e o produto fica igual. Padrão Omni 720p, 1 vídeo (24 créditos); `dry_run` mostra o custo. |
| `flow_apply_video_notes` | Aplica as notas de um vídeo: salva o quadro do segundo marcado, edita esse quadro com as marcações (grátis), reanima (Omni, 24 créditos) e emenda original + clipe novo. **Ensaio sem gastar é o padrão.** |
| `video_compose` | **Pós-produção local (grátis)**: junta clipes e imagens com transições, zoom/pan, profundidade 2.5D, cor, legendas animadas (8 fontes do Windows + 16 do Google Fonts via `python fonts.py`, 7 efeitos: sombra, sombra 3D, relevo, neon, contorno, degradê; 9 animações: rise, pop, drop, stamp, type, words, blur, spread; destaque com `*palavra*`), câmera lenta suave com quadros interpolados (`interpolate`), música com ducking, whoosh, logo (marca d'água ou entrada animada no fim) e fades. 1080p, −14 LUFS. `plan_only` devolve os tempos de cada cena para cronometrar as legendas. |
| `flow_fix_segment` | **Experimental.** Conserta só um trecho de um vídeo do Flow: divide o clipe no editor de cenas (grátis), edita só aquele pedaço (3 créditos/s: 3 s = 9) e emenda de volta. Recusa vídeos com Prolongar (dividir refaz o prolongamento e cobra). |
| `gemini_tts` | **Voz com emoção (Gemini TTS, API gratuita).** Etiquetas no texto mudam a entrega: `[whispers]`, `[shouting]`, `[excited]`, `[scared]`, `[laughs]`... (200+), 30 vozes, diálogo com 2 vozes. Precisa de uma chave criada pelo usuário em aistudio.google.com/apikey, salva em `~/.google-flow-mcp/gemini_api_key`. Devolve WAV. |
| `video_beats` | **Grátis.** Onde as coisas acontecem num clipe: momentos de impacto (algo pousa, um corte) e trechos parados, mais uma folha de quadros com o tempo. Para cronometrar legendas e conferir o vídeo quadro a quadro. |
| `show_media` | Mostra uma imagem ou vídeo (tira de quadros) no chat. |
| `flow_animate_image` | Transforma uma imagem em vídeo de ~8 s **com áudio** (MP4 720p), em 16:9 ou 9:16. **Gasta créditos.** Padrão: **Omni 1.2 Flash, 720p, 1 vídeo** (24 créditos). `model="veo_lite"` (10 créditos) só quando você pedir economia. O modelo nunca troca sozinho; teto `max_credits` padrão 30. `dry_run` mostra o custo sem gastar. |
| `flow_ingredients_video` | Vídeo com **Ingredientes**: suas imagens (produto, pessoa, lugar) e uma das **15 vozes** do Flow falando o texto que você escrever (locução ou fala). Testado em português: sai palavra por palavra. 24 créditos. |
| `flow_edit_video` | **Edita um vídeo pronto por texto** (noite, luz, fundo, clima, tirar ou pôr um elemento). Mantém movimento, voz e música. 24 créditos. Testado: dia → noite com neon, locução idêntica. |
| `flow_extend_video` | **Prolongar**: deixa o vídeo mais longo com continuidade real, 3 a 10 s a mais (3 créditos/s no Omni). Encadeie para 15-20 s. |
| `google_quota` | **As duas cotas da mesma assinatura lado a lado**: créditos do Flow e uso do Gemini (janela atual de ~5 h e semanal), e onde gerar o próximo vídeo. |
| `google_generate_video` | Vídeo a partir da sua imagem **no melhor lugar**: `auto` usa o Gemini enquanto houver folga (não gasta crédito do Flow) e o Flow quando precisa de quadro final exato ou o Gemini está cheio. |
| `gemini_generate_video` | Vídeo pelo "Criar vídeo" do Gemini (Gemini Omni), 16:9 ou 9:16, com som, a partir das suas imagens. Usa a cota do Gemini. |
| `gemini_generate_image` | Gera uma imagem pelo app do Gemini (Nano Banana), no mesmo Edge e com o mesmo login. Usa as janelas de uso do Gemini, separadas dos créditos do Flow. Cada chamada cria um chat no seu histórico do Gemini. |
| `flow_download_video` | Baixa um vídeo já pronto pelo `item_id` (sem custo). |

Roda **sem janela** (Edge headless) com um perfil próprio em `~/.google-flow-mcp/edge-profile`,
separado do seu Edge do dia a dia.

## Instalar (Windows, Edge)

```powershell
pip install "mcp>=1.2" playwright pillow
```

Precisa também do **Microsoft Edge** instalado e do **ffmpeg** no PATH (montagem e prévias de vídeo).

1. Copie esta pasta para um lugar fixo, ex.: `~/.google-flow-mcp/mcp_server`.
2. Registre no Claude Code:
   ```powershell
   claude mcp add --scope user google-flow -- python $HOME\.google-flow-mcp\mcp_server\server.py
   ```
3. Abra uma sessão nova do Claude e peça: *"faça login no Flow"* (abre o Edge; logue no Google,
   abra o Flow e **feche a janela**).
4. Pronto: *"gera uma imagem no Flow de ..."*.

## Como funciona

- O login é feito **por você, num Edge normal** (sem automação). O MCP só reaproveita a sessão.
- Cada geração passa pelo reCAPTCHA da própria página do Flow, num navegador real. Nada aqui
  tenta esconder automação ou contornar essa verificação.
- O resultado é capturado da resposta da própria página e baixado com a sua sessão.

Variáveis: `GOOGLE_FLOW_MCP_HEADLESS=0` (usa janela fora da tela), `GOOGLE_FLOW_MCP_SHOW=1`
(mostra a janela, útil para depurar), `GOOGLE_FLOW_MCP_OUT` (pasta de saída).

O vídeo é baixado do player da página (arquivo original, 720p). O menu de download do Flow
oferece 1080p/4K "aumentados", que não usamos.

Toda ferramenta que gera algo devolve também uma **prévia** (imagem, ou tira de quadros do
vídeo), então o resultado aparece direto na conversa. A janela de revisão roda só em
`127.0.0.1`, com um endereço aleatório por revisão.

Vídeos editados ou prolongados no Flow continuam com o mesmo `item_id`: o resultado é uma versão
nova no histórico do vídeo, e `flow_download_video` baixa sempre a versão mais recente.

Ainda não implementado: texto → vídeo direto, personagens fixos, música (Flow Music). Veja o
[ROADMAP](../ROADMAP.md).
