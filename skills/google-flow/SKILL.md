---
name: google-flow
description: >
  Gera e edita imagens e vídeos no Google Flow e no Gemini com o login Google do próprio
  usuário, usando as duas cotas da mesma assinatura. Use quando pedirem imagem, foto de
  produto, edição de imagem ou de vídeo, vídeo curto, vídeo com locução ou vídeo mais longo,
  inclusive a partir de uma foto do usuário. Use as ferramentas do MCP google-flow quando
  existirem; sem elas, dirija o site.
---

# Google Flow

Ferramenta **não oficial**: dirige a interface web do Flow com a sessão do usuário.
Não há API nem chave. Gasta a cota do plano do usuário. Pode quebrar quando o Google
mudar o site. Use só na conta do próprio usuário.

## Com o MCP `google-flow` (preferido)

Se as ferramentas `flow_*`, `google_*` e `gemini_*` existirem, use-as em vez de dirigir o navegador:

1. **Entenda o pedido** e pergunte o que faltar: formato (16:9 ou 9:16), estilo, o que não
   pode mudar. Não invente detalhes importantes.
2. **Foto do usuário = referência.** Se ele anexar ou citar uma foto (produto, marca, lugar,
   pessoa), passe o caminho em `references` e diga em `spec.keep` o que deve ficar idêntico
   (logo, bandeira, embalagem, formato, cores). Nunca gere "parecido" sem a foto.
   Imagem anexada no chat: use o caminho de origem do anexo ("Image: source: ...").
3. **Comando refinado é obrigatório.** Prefira `spec` (o MCP monta o comando final em
   inglês); um `prompt` vago é recusado com a lista do que falta. `refine_prompt` mostra o
   comando final antes de gerar.
4. **Gere, mostre e revise.** O resultado volta com prévia. Ofereça `review_open` para o
   usuário circular e comentar; aplique com `flow_edit_image` (grátis).
5. **Uma assinatura, duas cotas.** `google_quota` mostra o Flow (créditos) e o Gemini (janelas de
   uso). Para vídeo, gaste primeiro a cota do Gemini (`google_generate_video` com `auto`); o Flow
   fica para quando precisa do quadro final exato (Frames) ou o Gemini encheu.
6. **Vídeo gasta créditos.** Passe sempre o `item_id` exato da imagem (o que a geração ou a
   edição devolveu). Faça `dry_run` e confirme o custo com o usuário antes.
7. **Mudar um vídeo pronto:** a cena toda (noite, luz, fundo, clima) com `flow_edit_video`
   (24 créditos; mantém movimento, voz e música); um momento específico com as notas de
   `review_open` + `flow_apply_video_notes` (ensaio por padrão).
8. **Com imagem de referência, a imagem manda.** O comando de vídeo descreve só o que muda
   (movimento, física, câmera, som), nunca a aparência do produto: descrever convida o modelo a
   redesenhar (o hambúrguer ganhou gergelim e cheddar assim). O movimento tem que bater com a
   imagem inicial. **Câmera parada com foto:** estática, zoom in ou zoom out só de volta ao
   enquadramento original; nada de órbita, arco, pan ou ângulo novo, porque o modelo inventa o
   ambiente que a foto não mostra (um ar-condicionado que não existia). Quem se mexe é o produto:
   flutua, gira, monta, o queijo escorre. O MCP recusa câmera que revela fundo. Produto real: `flow_frames_video`; o quadro final é a **versão melhorada** da foto do
   usuário (se ele pediu para melhorar), senão a foto original. O inicial sai dessa mesma versão. Sem
   referência, aí sim um comando completo do que a pessoa quer.
9. **Vídeo com vida.** O modelo de vídeo só anima o que o comando descreve. Diga como CADA material se
   comporta (`spec.physics`): queijo estica, cede e escorre; carne desfiada se solta em fiapos e
   assenta; folhas tremulam e dobram; fatias balançam e soltam gotas; pão amassa e quica;
   migalhas e respingos voam; vapor sobe. Sem isso tudo cai como bloco rígido ("JPEG caindo").
10. **Vídeo mais longo:** use `flow_extend_video` (Prolongar, 3-10 s, 3 créditos/s) em vez de
   emendar clipes soltos: a continuação parte do último quadro, sem corte.
11. **Texto no vídeo = legenda.** Padrão: música e legendas (`video_compose`), sem voz; o
   comando já pede "sem fala". Locução falada (`flow_ingredients_video` com `voice` e
   `spec.voiceover`) só quando o usuário pedir.
12. **Montagem (`video_compose`) só lapida movimento real.** Zoom ou recorte em foto parada
   parece barato: use foto só como batida curta ou cartela final. Um assunto por vídeo, cortes
   ou fades curtos, transição chamativa no máximo uma vez, legendas de 1 a 3 palavras.
13. **Confira quadro a quadro antes de entregar** (`video_beats` mostra a folha de quadros).
   Nunca emende duas gerações da mesma ação: a segunda recomeça (o hambúrguer fica pronto e
   cai frango de novo). Para alongar, câmera lenta (`speed` 0.5 + `interpolate`, grátis) ou
   termine com o produto parado ou girando.
14. **Legenda entra no momento que ela nomeia.** Pegue os impactos com `video_beats`
   (divida pela `speed`) e escolha fonte e animação pelo sentido: `drop` quando algo pousa,
   `stamp` para preço e oferta, `words` para frase curta, `spread`/`blur` para a marca no
   final. `*palavra*` ganha a cor de destaque. Fontes do Google Fonts (`python fonts.py` baixa
   16, licença livre) e efeitos (`effect`: sombra, sombra3d, relevo, neon, contorno, degrade).
   Frase longa quebra em duas linhas sozinha.
15. **Marca no fechamento.** Se o usuário mandou a logo, recorte o fundo (PNG transparente) e
   use `logo` com `start` (entra com quique no fim, não fica de marca d'água o vídeo todo).
   Feche na foto melhorada do produto se o fim do clipe tiver defeito.
16. **Consertar só um trecho** (`flow_fix_segment`, experimental): dividir é grátis e editar
   custa 3 créditos/s. NUNCA em vídeo com Prolongar: dividir refaz o prolongamento e cobra
   (perdemos 48 créditos descobrindo isso). Sem Flow, corte o trecho ruim no `video_compose`.

## Sem o MCP: dirigindo o site

### Pré-requisitos

- O agente precisa de um **navegador que ele controle** (ex.: o painel de navegador do
  Claude) e o usuário precisa estar **logado em `gemini.google.com` / `flow.google.com`**
  nesse navegador. Se não estiver, peça para o usuário logar; não digite senha nem código.
- Toda **geração** passa por um reCAPTCHA que a própria página resolve. Por isso não dá
  para gerar com chamadas HTTP soltas: tem que ser a página real, num navegador logado (o
  MCP faz isso com um Edge invisível).

### Fluxo geral

1. Abra `https://flow.google.com`. Se cair em `/about`, clique em **"Criar com o Google Flow"**.
2. Abra um projeto: clique em **"Novo projeto"** (ou um projeto existente). A URL vira
   `/project/<id>`.
3. Na barra de baixo há a caixa **"O que quer criar?"**, um botão de **definições**
   (engrenagem) e o botão **"Iniciar geração"**.
4. Escreva o prompt, ajuste as definições, dispare, **espere**, e **olhe a imagem/vídeo**
   gerado antes de dizer que terminou. Itere se não ficou bom.

> **Sempre confira o custo antes de disparar.** O modo (Imagem/Vídeo) e o modelo
> **persistem entre projetos**: se a última geração foi vídeo, um projeto novo abre em
> vídeo. Abra as definições e leia a linha **"A geração vai usar N créditos"**. Para
> imagem tem que estar **0**. Se não estiver, troque para **Imagem** antes de clicar.

### Gerar imagem

- Nas definições, deixe o modo em **Imagem**. Modelo padrão: **Nano Banana 3**.
- Opções: resolução **1K/2K**, nível de raciocínio **Baixo/Médio/Alto**, quantidade
  **x1–x4**, proporção **16:9 / 9:16**.
- **Custo: 0 créditos** no plano PRO (imagem é ilimitada; pode haver limite diário,
  não confirmado).
- Escreva o prompt, clique em **Iniciar geração**. A imagem aparece em ~20–30 s
  (antes disso fica um placeholder borrado; não confunda com o resultado).
- Baixe pelo botão **Transferir** (ícone de download) do item: baixa direto, sem menu,
  para a pasta **Downloads** do usuário, com nome tipo `Ceramic_owl_reading_newspaper_<id>.jpg`
  (JPG, 2720×1530 em 2K 16:9). O arquivo mantém a data de criação da imagem, então
  procure pelo nome, não pela data de modificação.

### Editar imagem (por texto)

1. Abra a imagem (clique nela). A URL vira `/edit/<mediaId>`.
2. Clique em **Editar**. Na caixa **"O que quer alterar?"** descreva a mudança
   (ex.: "make the frog wear a tiny red beanie").
3. **Iniciar geração**. Gera uma nova versão a partir da original. **Custo: 0 créditos.**
4. Saia com **"Edição concluída"**.

### Gerar vídeo (imagem → vídeo / Animar)

1. Abra a imagem e clique em **Animar** (ou mude o modo para **Vídeo** nas definições).
2. Escolha o **modelo** no seletor:
   - **Padrão: Omni 1.2 Flash, 720p, 8 s → 24 créditos.** O Animar gera sempre **1 vídeo**.
   - **Veo 3.1 - Lite → 10 créditos**, só quando o usuário pedir economia ou para testes.
3. Na caixa **"Como é que esta imagem se deve mover?"** descreva o movimento e o som (o
   modelo gera o áudio junto, ex.: "a soft ukulele melody plays").
4. **Iniciar geração.** O vídeo é **assíncrono**: fica pronto em ~1–2 min. Confira na
   biblioteca do projeto.

Outros modos: **Frames** (imagem inicial e final), **Ingredientes** (referências e vozes),
e, dentro de um vídeo aberto, **Prolongar** (3–10 s, 3 créditos/s) e a caixa
**"Descreva como editar este vídeo"** (24 créditos). O resultado dos dois vira uma versão nova
no histórico do próprio vídeo.

### Cota de créditos

- No painel da conta (avatar, canto superior): mostra **"N créditos do Google Flow"** e a
  data de reposição (**não é diária**).
- Imagem e edição de imagem não consomem créditos; vídeo sim.
- **Gemini:** cota separada, em janelas de uso (atual de ~5 h e semanal) em
  `gemini.google.com/usage`. Um vídeo no Gemini gasta ~16% da janela de 5 h. Como a janela
  repõe a cada ~5 h, gaste o Gemini primeiro e guarde os créditos do Flow para Frames,
  Prolongar, voz e edição.

### Dicas de prompt

- **Números batem adjetivos:** "lente a 15 cm do rosto", "fisheye 12 mm", em vez de "close".
- **Uma referência por função:** diga para que serve cada imagem.
- **Pose como imagem**, não só em palavras.
- Peça também **o que NÃO quer** (sardas, texto legível, dedos a mais).
- Prompts muito longos às vezes voltam como texto; mantenha focado.

## Segurança

- Nunca imprima, leia em voz alta nem salve os cookies/credenciais da sessão.
- Não torne nada público nem baixe arquivos sem o usuário pedir.
- Links de imagem do Flow (`flow-content.google/...`) são assinados e expiram; não os exponha.

## Referência técnica

As chamadas internas (RPCs `ogiZ0b`, `eb1hJf`, `jwpduf`, `nzlxg`), os custos e o bloqueio
de reCAPTCHA estão documentados em [`../../FINDINGS.md`](../../FINDINGS.md).
