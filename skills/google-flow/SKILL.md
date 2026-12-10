---
name: google-flow
description: >
  Gera e edita imagens e vídeos no Google Flow e no Gemini com o login Google do próprio
  usuário, usando as duas cotas da mesma assinatura. Use quando pedirem imagem, foto de
  produto, edição de imagem ou de vídeo, vídeo curto, comercial, locução ou vídeo mais longo,
  inclusive a partir de uma foto do usuário. Requer o MCP google-flow.
---

# Google Flow

Ferramenta **não oficial**: o MCP `google-flow` dirige o Flow e o Gemini num Edge invisível
com o login do próprio usuário. Gasta a cota do plano dele. Use só na conta dele.

## Regras

1. **Entenda o pedido** e pergunte o que faltar: formato (16:9 ou 9:16), estilo, o que não
   pode mudar. Não invente detalhes importantes (nome do produto, ingredientes, preço).
2. **Foto do usuário = referência.** Passe o caminho em `references` e diga em `spec.keep` o
   que fica idêntico (logo, bandeira, embalagem, cores). Anexo do chat: use o caminho de origem
   ("Image: source: ..."). Nunca gere "parecido" sem a foto.
3. **Comando refinado é obrigatório:** prefira `spec`; `prompt` vago é recusado.
4. **Imagem é grátis** (`flow_generate_image(s)`, `flow_edit_image`). Resolva tudo o que der
   na imagem antes do vídeo: ingredientes certos, layout, quadro inicial e final.
5. **Vídeo gasta.** Padrão Omni 1.2 Flash 720p, 1 vídeo, 24 créditos; Veo Lite só se pedirem.
   Passe o `item_id` exato, faça `dry_run` e confirme o custo com o usuário antes.
   `google_quota` mostra as duas cotas; `google_generate_video` com `auto` gasta o Gemini
   primeiro.
6. **Produto real = `flow_frames_video`.** Quadro final = a foto do usuário (a versão
   melhorada, se houver); quadro inicial = imagem grátis feita a partir dela (ex.: camadas
   separadas). O modelo só inventa o movimento entre as duas.
7. **Com foto, o comando descreve só movimento, física, câmera e som**, nunca a aparência
   (descrever faz o modelo redesenhar). **Câmera parada**: estática, zoom in ou zoom out até o
   enquadramento original; pan, órbita e ângulo novo fazem o modelo inventar o ambiente. Quem se
   mexe é o produto. Diga como cada material se comporta (`spec.physics`): queijo estica,
   frango se solta em fiapos, folhas dobram, pão quica, migalhas voam. Sem isso tudo cai como
   bloco rígido.
8. **Confira quadro a quadro** (`video_beats`) antes de entregar. Defeitos comuns: camada que
   sobe de novo, ingrediente que surge do nada, segundo pão caindo. Corte o trecho ruim no
   `video_compose` e feche na foto final. Nunca emende duas gerações da mesma ação.
9. **Mais longo:** câmera lenta grátis (`speed` 0.5–0.6 + `interpolate`) ou `flow_extend_video`
   (Prolongar, 3 créditos/s). **Nunca divida no editor do Flow um vídeo com Prolongar**: o Flow
   refaz o prolongamento e cobra. `flow_fix_segment` (trecho, 3 créditos/s) é experimental.
10. **Texto no vídeo = legenda + música.** Voz só se o usuário pedir: `gemini_tts` (etiquetas de
    emoção como `[excited]`, `[whispers]`, `[sighs]`, `[laughs]`; estilo em `style`), depois
    `video_compose` com `voice` (a música abaixa sozinha sob a voz).
11. **Legenda entra no momento que ela nomeia** (tempos do `video_beats` divididos pela
    `speed`). Uma fonte de impacto + uma de marca. Animação pelo sentido: `drop` quando algo
    pousa, `stamp` para preço, `words` para frase, `blur`/`spread` para a marca. Efeitos:
    sombra, sombra3d, relevo, neon, contorno, degrade. `*palavra*` ganha a cor de destaque.
12. **Marca no fechamento:** logo em PNG sem fundo, `logo` com `start` (entra com quique).
13. **Revisão do usuário:** `review_open` abre a imagem ou o vídeo no painel de navegador do
    Claude (abra a `url` devolvida); ele circula, comenta e envia; leia com `review_result`.
    Aplique com `flow_edit_image` (grátis) ou `flow_edit_video` (24 créditos).

## Receita: produto montando em camadas (comercial curto)

1. Imagem grátis das **camadas separadas** a partir da foto final (mesmo fundo e câmera,
   camadas com espaço entre si, ingredientes reais do produto).
2. `flow_frames_video`: início = camadas, fim = foto final; camadas caem de baixo para cima,
   câmera travada. Confira e anote onde cortar.
3. `video_compose`:
   - cena 1, a imagem das camadas com `motion: "path"` (câmera para em cada camada e sobe:
     pontos `{t, y, zoom}`) e legendas com seta (`arrow: left|right`, `y` da camada na tela)
     nomeando cada ingrediente;
   - cena 2, a queda em câmera lenta, com o nome do produto embaixo;
   - cena 3, a foto final com zoom in e a logo entrando.
4. Com voz: escreva a fala para os tempos das cenas (`gemini_tts`), transcreva com
   `video_beats`/whisper se precisar dos tempos exatos, e passe em `voice`.

## Segurança

- Nunca imprima nem salve cookies, tokens ou a chave da API.
- Não publique nada nem gaste créditos sem o usuário confirmar.
- Links do Flow (`flow-content.google/...`) são assinados e expiram; não os exponha.

Detalhes internos (RPCs, custos medidos, reCAPTCHA): [`FINDINGS.md`](../../FINDINGS.md).
