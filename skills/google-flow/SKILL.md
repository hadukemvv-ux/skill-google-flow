---
name: google-flow
description: >
  Gera e edita imagens e vídeos no Google Flow, no Gemini e no Muse (agente da Meta) com os
  logins do próprio usuário. Escolhe sozinha: UGC de afiliado vai para o Muse, motion de
  propaganda para o Flow, imagem de marca para o Gemini. Use quando pedirem imagem, foto de
  produto, edição, vídeo curto, UGC, comercial, locução ou vídeo mais longo, inclusive a partir
  de uma foto do usuário. Requer o MCP google-flow.
---

# Google Flow

Ferramenta **não oficial**: o MCP `google-flow` dirige o Flow e o Gemini num Edge invisível
com o login do próprio usuário. Gasta a cota do plano dele. Use só na conta dele.

## Regras

1. **Pergunte antes de chutar.** Comercial, produto e tudo que depende de informação exata:
   antes de gerar qualquer coisa, pergunte numa mensagem só o que você não sabe com certeza:
   nome do produto, ingredientes ou componentes de verdade (o que é cada coisa que aparece na
   foto), preço ou oferta, texto da marca, formato (16:9 ou 9:16) e o que não pode mudar.
   Nunca deduza ingrediente pela foto: no hambúrguer, "queijo" era cream cheese e "batata
   palha" era farofa de bacon. Só use nomes genéricos se o usuário disser que é teste.
2. **Foto do usuário = referência.** Passe o caminho em `references` e diga em `spec.keep` o
   que fica idêntico (logo, bandeira, embalagem, cores). Anexo do chat: use o caminho de origem
   ("Image: source: ..."). Nunca gere "parecido" sem a foto.
3. **Comando refinado é obrigatório:** prefira `spec`; `prompt` vago é recusado.
4. **Imagem é grátis** (`flow_generate_image(s)`, `flow_edit_image`, `flow_zoom_out`). Resolva
   tudo o que der na imagem antes do vídeo: ingredientes certos, layout, quadro inicial e final.
   Salve na pasta do usuário com `pasta`. Para afastar a câmera use `flow_zoom_out` (pedir
   "zoom out" no `flow_generate_image` devolve a mesma foto). Foto local que não veio do Flow:
   `flow_edit_image` com `file` + `instruction` (sem marcações).
5. **Vídeo gasta.** Padrão Omni 1.2 Flash 720p, 1 vídeo, 24 créditos; Veo Lite só se pedirem.
   Passe o `item_id` exato, faça `dry_run` e confirme o custo com o usuário antes.
   `google_quota` mostra as duas cotas; `google_generate_video` com `auto` gasta o Gemini
   primeiro.
6. **Produto real = `flow_frames_video`.** Quadro final = a foto do usuário (a versão
   melhorada, se houver); quadro inicial = imagem grátis feita a partir dela (ex.: camadas
   separadas). O modelo só inventa o movimento entre as duas.
   **Produto que se parte ou se separa** (fatia, camadas): os dois quadros mostram o objeto
   INTEIRO, com todas as bordas e margem em volta (foto cortada → `flow_zoom_out` antes). Sem
   a borda no quadro, o modelo inventa uma do nada. As divisões ficam visíveis já no quadro
   inicial (linhas de corte da pizza): sem elas o modelo não sabe onde a fatia termina. Fatia
   vista de lado funciona melhor que de frente; "fatia levantada" pedida em imagem sai em pé,
   virada, com buraco: peça a fatia só um pouco erguida, ainda presa por fios de queijo.
   Antes de gastar, confira se o contorno completo do que vai se mexer está nos dois quadros.
7. **Com foto, o comando descreve só movimento, física, câmera e som**, nunca a aparência
   (descrever faz o modelo redesenhar). **Câmera parada**: estática, zoom in ou zoom out até o
   enquadramento original; pan, órbita e ângulo novo fazem o modelo inventar o ambiente. Quem se
   mexe é o produto. Diga como cada material se comporta (`spec.physics`): queijo estica,
   frango se solta em fiapos, folhas dobram, pão quica, migalhas voam. Sem isso tudo cai como
   bloco rígido.
8. **Confira quadro a quadro** (`video_beats`) antes de entregar. Defeitos comuns: camada que
   sobe de novo, ingrediente que surge do nada, segundo pão caindo. Corte o trecho ruim no
   `video_compose` e feche na foto final. Nunca emende duas gerações da mesma ação.
   **Assista também com som** (`video_watch`): o Gemini vê o vídeo inteiro em movimento e
   ouve o áudio. Pega o que a folha de quadros não mostra: fantasma em transição, corte seco,
   narração picotada, voz fora de sincronia, música alta. Use em cada vídeo gerado, em cada
   `video_compose` final e em cada voz do `gemini_tts` (palavras a mais, como um suspiro que
   virou "Ai"). Os tempos dele são aproximados (~0,5 s; no áudio puro podem errar mais): para
   posição de seta e tempo exato use `video_beats`, e para o tempo das palavras o `words` do TTS.
   O vídeo sobe para a API do Gemini com a chave do usuário e é apagado depois.
   **`video_watch` é alerta, não veredito.** Acerta áudio e defeitos grandes de movimento, mas
   não viu uma borda que surgiu do nada, muda de opinião sobre setas entre renders iguais e
   transcreve respiração como palavra. Para slop e seta, confirme sempre com recorte ampliado
   da região que se mexe (`ffmpeg -vf crop=...,scale=...` em vários instantes): a folha de
   quadros pequena não basta. Desconfie de toda borda ou objeto que "aparece" entre quadros.
   Transição `slideup` mostra a tela dividida de propósito; avise isso na pergunta à
   `video_watch`.
9. **Mais longo:** câmera lenta grátis (`speed` 0.5–0.6 + `interpolate`) ou `flow_extend_video`
   (Prolongar, 3 créditos/s). **Nunca divida no editor do Flow um vídeo com Prolongar**: o Flow
   refaz o prolongamento e cobra. `flow_fix_segment` (trecho, 3 créditos/s) é experimental.
10. **Texto no vídeo = legenda + música.** Voz só se o usuário pedir: `gemini_tts` (etiquetas de
    emoção como `[excited]`, `[surprised]`, `[softly]`, `[whispers]`, `[laughs]`; `[sighs]` vira
    um "Ai" falado), `style` curto de 3 a 5 palavras (longo é lido em voz alta), depois
    `video_compose` com `voice` (a música abaixa sozinha sob a voz).
11. **Legenda entra no momento que ela nomeia** (tempos do `video_beats` divididos pela
    `speed`). Uma fonte de impacto + uma de marca. Animação pelo sentido: `drop` quando algo
    pousa, `stamp` para preço, `words` para frase, `blur`/`spread` para a marca. Efeitos:
    sombra, sombra3d, relevo, neon, contorno, degrade. `*palavra*` ganha a cor de destaque.
12. **Marca no fechamento:** logo em PNG sem fundo, `logo` com `start` (entra com quique).
    `width` é a largura final na tela (0,45 = 45%); `position` aceita `top`, `bottom`, `center`
    e os quatro cantos.
    **Seta no ingrediente:** meça o alvo na folha de quadros do vídeo final e passe `y` (altura)
    e `tip` (x onde a ponta encosta). O rótulo fica do lado `arrow` e encolhe ou quebra em duas
    linhas sozinho para caber. Confira com recorte ampliado.
13. **Revisão do usuário:** `review_open` abre a imagem ou o vídeo no painel de navegador do
    Claude (abra a `url` devolvida); ele circula, comenta e envia; leia com `review_result`.
    Aplique com `flow_edit_image` (grátis) ou `flow_edit_video` (24 créditos).

## Qual ferramenta (uma porta só: `criar_midia`)

Passe o pedido da pessoa em `pedido`; a skill escolhe e explica por quê (`route.why`).

| Pedido parece com | Vai para |
|---|---|
| UGC de afiliado: pessoa mostrando, usando ou falando do produto, "vídeo de celular", review, Shopee/TikTok | **Muse** (`muse_generate_video`) |
| Motion de propaganda: cinematográfico, logo animada, camadas, lançamento | **Flow** (`flow_frames_video`; precisa de imagem inicial) |
| Imagem de marca, thumbnail, capa, arte, mascote | **Gemini** (`gemini_generate_image`) |
| Narração · montagem com legenda e música | `gemini_tts` · `video_compose` |

Se o pedido nomear a ferramenta ("pelo Flow"), ela vale. Se o Muse recusar ou a cota dele
acabar, o vídeo vai para a cota do Gemini (`fallback`). Primeiro chame `criar_midia` com
`dry_run=True` sem comando: volta a escolha e os campos que aquela ferramenta pede.

## Muse (UGC de afiliado)

1. **Login uma vez:** `muse_login` abre o Edge do mesmo perfil no muse.ai; a pessoa entra
   com a conta Meta e fecha a janela.
2. **Comando em português**, como se falasse com uma pessoa: `spec` com `produto`, `pessoa`,
   `cena`, `acao` (obrigatórios), `fala` (palavras exatas entre aspas, até ~25), `tom`,
   `camera` (padrão: celular na mão, vertical), `som`, `manter`, `evitar`. Pedido curto é
   recusado.
3. **Foto do produto vai em `references`** e o que não pode mudar em `spec.manter`. Sem foto,
   `manter` vai como "Manter do começo ao fim" (não fala de referências que não existem).
4. **Roteiro de venda (vídeo, com spec ou texto livre):** o Muse gera no máximo 10 s.
   `gancho` (0–2 s, a imagem que faz parar de rolar), `problema` (2–5 s, a dor bem visível,
   3 s inteiros), `solucao` (5–8 s, o produto entra no lugar da bagunça com a câmera parada no
   mesmo enquadramento: nada de zoom ou giro fazendo o antes e depois) e `fecho` (8–10 s, o fim
   que dá vontade de comprar). O que faltar vem do roteiro padrão de afiliado Shopee/TikTok,
   contado só por imagem, gesto e som ambiente claro e audível (potes, acrílico, gaveta), sem
   fala, sem música e sem texto na tela. Rótulos dos objetos saem pedidos em português correto.
   Desligar: `roteiro: "livre"` no spec, ou "sem roteiro" no texto livre; texto livre que já
   fala em gancho/roteiro fica com o roteiro dele.
5. **Cota:** `muse_quota`. 1 vídeo de 10 s gasta 2–3% do plano grátis semanal (~35–50 por
   semana). Confirme com o usuário antes de gerar; `dry_run` abre a conversa e anexa sem enviar.
6. **Cada geração abre uma conversa paralela nova** (não mistura com a conversa principal).
7. **Para levar o vídeo ao Drive** use `drive_folder` (precisa do conector Google Drive ligado
   dentro do Muse; na primeira vez o Muse pede aprovação no muse.ai).
8. **Mudar só um pedaço:** o Muse não tem seleção. Edite a imagem com `flow_edit_image`
   (círculos + texto) e passe o resultado ao Muse como referência.
9. O Muse recusa criança gerada e pessoas reais. Nunca peça nada disso.
10. **Entregar o arquivo (obrigatório):** o MCP **não consegue** anexar vídeo na conversa
    sozinho. O cliente só mostra como imagem o que vem do MCP como imagem; um vídeo vira
    caminho em disco. Por isso o resultado traz `anexar.arquivos` (e um `resource_link` por
    arquivo): logo depois de gerar, envie cada um ao usuário com a ferramenta de envio de
    arquivos do cliente (no Claude: `SendUserFile`, `display: "render"`). Sem esse passo o
    usuário não vê o vídeo.

## Receita: produto montando em camadas (comercial curto)

1. Imagem grátis das **camadas separadas** a partir da foto final (mesmo fundo e câmera,
   camadas com espaço entre si, ingredientes reais do produto).
2. `flow_frames_video`: início = camadas, fim = foto final; camadas caem de baixo para cima,
   câmera travada. Confira e anote onde cortar.
3. `video_compose` (a `duration` de cada cena é o tempo de SAÍDA; com `speed` ela usa
   `duration × speed` do original, e o `plan_only` mostra esse trecho em `source`):
   - cena 1, a imagem das camadas com `motion: "path"` (câmera para em cada camada e sobe:
     pontos `{t, y, zoom}`) e legendas com seta (`arrow: left|right`, `y` da camada na tela,
     `tip` = x do ingrediente) nomeando cada ingrediente;
   - cena 2, a queda em câmera lenta, com o nome do produto embaixo;
   - cena 3, a foto final com zoom in e a logo entrando.
4. Com voz: escreva a fala para os tempos das cenas (`gemini_tts`), transcreva com
   `video_beats`/whisper se precisar dos tempos exatos, e passe em `voice`.

## Segurança

- Nunca imprima nem salve cookies, tokens ou a chave da API.
- Não publique nada nem gaste créditos sem o usuário confirmar.
- Nunca aprove sozinho um cartão de aprovação do Muse; quem aprova é o usuário, no muse.ai.
- Links do Flow (`flow-content.google/...`) são assinados e expiram; não os exponha.

Detalhes internos (RPCs, custos medidos, reCAPTCHA): [`FINDINGS.md`](../../FINDINGS.md) e
[`FINDINGS-muse.md`](../../FINDINGS-muse.md).
