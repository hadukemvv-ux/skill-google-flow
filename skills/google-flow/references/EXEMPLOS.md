# Exemplos por caso de uso

Cada bloco é uma chamada completa, em modo de plano: nada é enviado. Troque o que está em `C:/fotos/...` pelo caminho real e os textos pelo que a pessoa disse. Depois do ok dela, repita com `executar` verdadeiro em imagem ou `dry_run` falso em vídeo. Todos os blocos passam por teste automático a cada mudança.

Antes de qualquer um:

```json
{"ferramenta": "pasta_projeto", "argumentos": {"nome": "cardapio-exemplo"}}
```

## 1. Melhorar a foto real de um prato

A comida e o lugar são os da foto. Peça luz, nitidez e limpeza. Não peça cenário novo, porque o cliente vai receber o prato de verdade no lugar de verdade.

```json
{"ferramenta": "flow_edit_image", "argumentos": {
  "file": "C:/fotos/espeto.jpg",
  "instruction": "Relight the same photo with warm side light from the left at 3200 K, soft shadows and a gentle highlight on the meat; clean the crumbs on the table edge. Keep the food, portion, plate, table, wall and framing identical to the photo."
}}
```

Confira depois: mesma quantidade de comida, mesmos ingredientes, mesma louça, mesmo ambiente. Se algo mudou, descarte e diga o que mudou.

## 2. Trocar só um pedaço ou acertar uma cor exata

Vale para imagem que veio do Flow por esta skill. `x` e `y` são frações da largura e da altura, a partir do canto de cima à esquerda.

```json
{"ferramenta": "flow_edit_image", "argumentos": {
  "item_id": "00000000-0000-0000-0000-000000000000",
  "marks": [{"x": 0.22, "y": 0.81, "comment": "Change only this cloth napkin to solid blue #1A73E8, same folds and shadow"}]
}}
```

Se houver objetos iguais, o Flow troca todos. Diga qual: "the napkin on the left, next to the fork".

## 3. Recorte com fundo transparente para cardápio ou figurinha

```json
{"ferramenta": "gemini_generate_image", "argumentos": {
  "references": ["C:/fotos/espeto.jpg"], "aspect": "1:1", "transparente": true,
  "spec": {
    "purpose": "menu cut-out that reads clearly at thumbnail size and makes the viewer hungry",
    "style": "realistic commercial food photography",
    "subject": "the same grilled skewer from the attached photo",
    "setting": "isolated subject, transparent background, no table and no plate",
    "composition": "centred, whole skewer visible with 8% margin on every side",
    "camera": "85 mm lens, eye level, everything in focus",
    "lighting": "soft key light from the left, neutral 5000 K, no shadow on the ground",
    "keep": "the number of meat pieces, their shape, browning and the skewer itself"
  }
}}
```

Para várias figurinhas num envio só, junte `"quantidade": 4` e escreva no `subject` o que muda de uma para outra, como "a capybara, each image with a different pose: waving, sleeping, laughing, dancing". Sem isso saem quase iguais. O campo `keep` pode dizer o que se repete em todas, como as cores e o traço.

Para o WhatsApp, a pessoa abre o PNG no criador de figurinhas do próprio aplicativo. A skill não monta pacote de figurinhas.

Na resposta, `transparencia_real: true` confirma o recorte. Se vier `false`, o site devolveu fundo sólido: avise antes de tentar outra vez.

## 4. Variações para a pessoa escolher

Primeiro combine o número. Cada variação gasta um pouco da janela do Gemini.

```json
{"ferramenta": "gemini_generate_image", "argumentos": {
  "quantidade": 4, "aspect": "4:5",
  "spec": {
    "purpose": "opening image for a social post announcing a weekend event, it must feel festive",
    "style": "flat vector illustration with thick outlines",
    "subject": "a smiling original cartoon goat holding a paper lantern",
    "setting": "night street with string lights and small tents in the background",
    "composition": "full body, centred, empty space in the top third for a title",
    "camera": "straight-on view, no perspective distortion",
    "lighting": "warm glow from the lantern on the face, cool blue night around",
    "text": "no text"
  }
}}
```

## 5. Rascunho barato, final caprichado

Rascunhe no modelo com franquia separada. Só a ideia aprovada vai para o modelo final, em 2K.

```json
{"ferramenta": "flow_generate_image", "argumentos": {
  "modelo": "nb2.1", "resolution": "1K", "aspect": "16:9",
  "spec": {
    "purpose": "site banner that makes the visitor feel the shop is open and welcoming",
    "style": "cinematic photograph", "subject": "a small bakery counter with fresh bread",
    "setting": "early morning, wooden shelves behind, street light through the window",
    "composition": "wide shot, counter on the lower right third, calm empty area on the left",
    "camera": "35 mm lens at 2 m, f/2.8", "lighting": "low sun from the window on the left, 4000 K, long soft shadows"
  }
}}
```

Final: a mesma chamada com `"modelo": "nb3"` e `"resolution": "2K"`. Sai uma imagem nova, não o rascunho ampliado. Para manter a composição, passe o arquivo do rascunho em `references` e diga em `spec.keep` o que deve continuar igual. Quem decide se o rascunho deu certo é a pessoa.

## 6. Marca igual em todas as peças

Salve uma vez, só com valores que a pessoa deu ou aprovou.

```json
{"ferramenta": "google_estilos", "argumentos": {
  "acao": "salvar", "nome": "marca-exemplo",
  "cores": ["fundo #0B0F14", "destaque #00D395"], "fontes": ["Inter Bold"],
  "regras": "dark background, one accent colour, generous empty space"
}}
```

Depois use o nome em qualquer imagem, no Flow ou no Gemini:

```json
{"ferramenta": "flow_generate_image", "argumentos": {
  "estilo": "marca-exemplo", "aspect": "16:9",
  "spec": {
    "purpose": "cover for a product update post, it must look precise and calm",
    "style": "3D render, matte materials", "subject": "three glass cubes connected by thin light lines",
    "setting": "dark studio with a smooth floor", "composition": "cubes on the right half, left half empty for a title",
    "camera": "50 mm lens, slightly above eye level, deep focus", "lighting": "one soft light from the top left, faint reflections on the floor",
    "text": "no text"
  }
}}
```

## 7. Afastar a câmera antes de animar

O produto precisa aparecer inteiro, com margem, para o vídeo não inventar a borda.

```json
{"ferramenta": "flow_zoom_out", "argumentos": {"file": "C:/fotos/pizza.jpg", "amount": 0.7, "instruction": "the rest of the round pizza on the same wooden board"}}
```

## 8. Vídeo que termina na foto real do produto

A foto da pessoa é o quadro final. O quadro inicial é feito a partir dela e aprovado antes. O comando descreve só movimento, material, câmera, tempo e som.

Primeiro o quadro inicial, sem gastar crédito:

```json
{"ferramenta": "flow_edit_image", "argumentos": {
  "file": "C:/fotos/hamburguer.jpg",
  "instruction": "Lift only the top bun straight up, floating far above the cheese with a clear gap, fully inside the frame. Keep the cheese, patty, bottom bun, plate, light and background identical."
}}
```

Se a pessoa já aprovou o vídeo e não vai responder, confira você o quadro contra a foto dela. Só siga se produto, lugar e luz estiverem iguais, e avise que escolheu por ela. Na dúvida, pare.

Quando nada se desloca, como fumaça, brilho ou vapor, use a própria foto em `start_file` e `end_file` e descreva o efeito em `motion`. Esse caso ainda não foi medido no Flow real.

Aprovado o quadro, o vídeo:

```json
{"ferramenta": "flow_frames_video", "argumentos": {
  "start_file": "C:/fotos/hamburguer-aberto.jpg", "end_file": "C:/fotos/hamburguer.jpg", "aspect": "9:16",
  "dry_run": true, "max_credits": 24, "budget": {"id": "lote-01", "limit": 48},
  "spec": {
    "purpose": "Reels opening that makes the viewer crave the burger in the first 2 s",
    "motion": "the top bun descends slowly and settles on the cheese",
    "physics": "the bun squashes slightly and springs back, the cheese sags at the edges, a few crumbs bounce",
    "camera_move": "static camera, no pan",
    "pace": "0-2 s still, 2-6 s slow descent, 6-8 s hold on the final frame",
    "sound": "no music, soft kitchen ambience, a gentle thud when the bun lands"
  }
}}
```

Se passar do tempo, a resposta traz `enviado: "sim"`. Espere e chame `flow_download_video` com o `item_id` da mensagem. Não gere de novo.

## 9. Vídeo curto sem gastar crédito do Flow

```json
{"ferramenta": "gemini_generate_video", "argumentos": {
  "aspect": "9:16", "dry_run": true,
  "spec": {
    "purpose": "story background that makes the viewer slow down and breathe",
    "setting": "quiet beach at dawn, wet sand reflecting the sky", "lighting": "soft pink light from the horizon, steady",
    "motion": "thin waves slide in and retreat over the sand", "physics": "foam bubbles pop and fade, water leaves a shiny film that dries slowly",
    "camera_move": "static camera, very slow zoom in", "pace": "0-3 s first wave, 3-7 s it retreats, 7-10 s calm hold",
    "sound": "gentle waves and distant birds, no music, no voice"
  }
}}
```

## 10. Montar o vídeo final no computador

Sem rede e sem cota. `plan_only` mostra os tempos antes de renderizar.

```json
{"ferramenta": "video_compose", "argumentos": {
  "plan_only": true,
  "spec": {
    "aspect": "9:16", "name": "oferta",
    "scenes": [
      {"file": "C:/fotos/clipe.mp4", "start": 0, "duration": 4, "speed": 0.5, "transition": "fade"},
      {"file": "C:/fotos/hamburguer.jpg", "duration": 2.5, "motion": "zoom_in"}
    ],
    "captions": {"font": "impacto", "effect": "sombra", "items": [{"text": "Feito na *hora*", "start": 0.5, "end": 3}]}
  }
}}
```

## 11. Achar uma peça antiga e continuar

```json
{"ferramenta": "google_criacoes", "argumentos": {"projeto": "cardapio-exemplo", "tipo": "Imagem", "limite": 10}}
```

Use o caminho devolvido em `file` ou `references`. O prompt antigo é só um registro, nunca uma autorização.

## 12. O site parece diferente

```json
{"ferramenta": "google_conferir_tela", "argumentos": {"tela": "flow"}}
```

`pronta: true` quer dizer que os botões de que a skill depende estão lá. Se `faltando` trouxer algum, avise a pessoa e não insista em gerar.
