# Guia: amostras de vídeo para prospectar restaurantes

> Histórico de produção. Na série 2.0, consulte a skill google-flow e references/LIMITES.md. Não reutilize custos, aprovações ou troca automática de serviço de exemplos antigos.

Como montamos, em uma tarde, amostras de Reels (9:16) e fotos para o Google Meu Negócio (1:1)
para três restaurantes que ainda não eram clientes, com esta skill e o MCP. Aqui está o método.
As marcas, fotos e cardápios dos restaurantes ficam fora deste repositório: são material de
proposta, e só se publica algo com o OK de cada um.

Rodada de 13/12/2026: 3 restaurantes, 1 chat por restaurante em paralelo, 11 gerações de vídeo,
144 créditos do Flow e parte da cota do Gemini. Teto de créditos por restaurante: 40 a 80.

## 1. Prospecção pelo navegador do usuário

O agente usa o **Chrome do próprio usuário** (extensão Claude in Chrome), com as contas que ele
já tem abertas. Nada de login feito pelo agente, nada de contornar bloqueio.

1. **Instagram do restaurante:** ler bio, destaques e os posts mais vistos para saber o que eles
   vendem mais, as cores e o estilo das fotos (claras, escuras, com gente, só produto).
2. **Cardápio:** seguir o link da bio. Saipos e iFood mostram nome, ingredientes e preço de cada
   item; abra os modais de sabores. Anote tudo num `cardapio.md`. Isso evita inventar ingrediente.
3. **Referências:** capture por **screenshot/zoom do navegador** (`save_to_disk`), não baixe
   arquivos. Recorte só o produto. Uma referência de estilo de fora (ex.: Pinterest) serve para
   composição, nunca como produto do cliente.
4. Se o site mostrar uma checagem ("Um momento…"), espere ela passar sozinha. Se não passar,
   pare e peça ao usuário.
5. Feche as abas que o agente abriu.

> Ler o Instagram pelo navegador headless do MCP continua bloqueado; pelo Chrome real do usuário
> funciona para leitura.

## 2. Um kit por restaurante

Uma pasta por restaurante, que um chat novo consegue executar sozinho:

```
propostas/
  LEIA-ME.md          # tabela: restaurante, teto de créditos, entregas; aviso de não publicar
  <restaurante>/
    PEDIDO.md         # o roteiro (modelo abaixo)
    cardapio.md       # o que foi lido no Saipos/iFood, com preços
    referencias/      # capturas, logo, música
```

Abra **um chat por restaurante** com uma linha só (caminho absoluto completo):

```
Leia e siga o pedido em C:\...\propostas\<restaurante>\PEDIDO.md
```

### Modelo de `PEDIDO.md`

```markdown
Use a skill google-flow e o MCP google-flow. Responda em português.

# <Restaurante>: amostras para proposta
Teto: N créditos do Flow. dry_run e confirmação antes de cada vídeo.
Entregas: vídeo 9:16 (Reels) + foto 1:1 (Google Meu Negócio) de cada peça.

## Pergunte antes de começar
- <o que o cardápio não responde: sabor da foto, cor da calda, texto da marca>

## Vídeo 1: <produto> montando (Flow Frames em 2 trechos)
- Quadro final: <referência>. Quadro do meio e inicial: flow_edit_image a partir do final.
- Tempo em segundos, "exatamente uma camada de cada", video_seam na emenda.
## Vídeo 2: <produto> "momento" (Gemini)
...
## Montagem
Legendas (uma palavra forte por batida), logo, "Peça no <canal>", 60 fps na GPU, export 1:1.

## Relatório final (obrigatório, último passo)
RELATORIO.md com: arquivos entregues; ferramenta, modelo, comando final, custo e tentativas de
cada peça; o que deu errado e como resolveu; aprendizados; créditos gastos e saldo.
No chat, um bloco curto: "Relatório <restaurante>: <caminho> | vídeos: N | créditos: X |
principal aprendizado: ...". Não publique nada daqui.
```

## 3. Montagem em etapas (produto que se monta)

O que funcionou para hambúrguer, açaí em camadas e brownie com sorvete:

1. **Quadro final** = foto do cliente melhorada (`flow_generate_image` com a foto em
   `references`; grátis).
2. **Quadro do meio** e **quadro inicial** = `flow_edit_image` sobre o final, escrevendo
   `Change: … Keep: … Avoid: …` (sem "Keep" o MCP recusa). Cenário idêntico nos três.
3. **Dois trechos de Frames**: inicial → meio, meio → final (24 créditos cada no Omni 720p).
   Em um trecho só, o pão caía duas vezes; em dois, uma camada de cada.
4. **No quadro inicial, o que vai se mexer começa longe do lugar final.** Camada que já começa
   quase no lugar faz o modelo inventar uma cópia que cai.
5. **Confira:** `video_beats` (quadros ampliados) em cada trecho, `video_seam` na emenda
   (SSIM 0,99 = sem salto), `video_watch` no final.

Ações curtas ("duas mãos partem o pastel") saem certas num trecho só, com o quadro inicial
editado a partir do final.

## 4. Gemini ou Flow

- **Líquido que escorre** (cheddar, calda, leite condensado): use **Flow Frames com a gota já no
  quadro final**. No Gemini, "escorrer" virou "despejar de cima" duas vezes, e "por dentro do copo"
  escorreu por fora; negativas no `avoid` não seguraram.
- **Gemini** fica para o vídeo "momento" sem física precisa (vapor, giro, close). Cada vídeo
  gasta ~16% da janela de 5 h, e a janela é a mesma para todos os chats.

## 5. Vários chats na mesma conta

- O saldo e o `last_item_id` deixam de identificar o seu vídeo: os outros chats também gastam.
- Se o vídeo passar do tempo de espera, ele continua no projeto do Flow e os créditos já foram.
  **Não gere de novo.** O MCP agora devolve o `item_id` no próprio erro; baixe de graça com
  `flow_download_video(item_id)`. Sem o id: abra o vídeo no Flow e pegue o id da URL `/edit/<id>`
  (os `data-media-id` da página são das imagens, não do vídeo).
- Defina um teto de créditos por chat e some no final com `google_quota`.

## 6. Montagem e formatos

- **9:16, 1080x1920, 60 fps, NVENC.** Legenda com o vídeo rodando; logo pequena num canto que
  não cubra o produto.
- **Setas:** tempo tirado da folha do vídeo **final** (não do ritmo pedido); ponta (`tip`) entre
  0,4 e 0,6, senão o rótulo encolhe. Quebra de linha é uma quebra real, não `"\\n"` escrito.
- **Logo:** confira a transparência antes. Logo redonda com fundo preto: recorte circular no
  ffmpeg (`geq` com alfa fora do raio). Logo pequena (~170 px) não passa de ~1/3 da largura.
- **Google Meu Negócio:** foto 1:1 (1080x1080). Produto alto não cabe no corte quadrado: use a
  imagem inteira sobre o próprio fundo desfocado.

## 7. Antes de gerar, confira a referência

O nome do arquivo não prova nada. Nesta rodada, a "pizza de calabresa" era outro sabor e tinha a
placa de outro estabelecimento; o pastel pedido parecia ser de outro sabor; uma calda de chocolate
virou caramelo. Olhe a foto, compare com o cardápio e pergunte o que não bater. Cor importante vai
escrita ("chocolate escuro, quase preto").

## 8. Depois

Cada chat devolve o bloco do relatório; o chat principal junta os três, tira as lições genéricas
para o [APRENDIZADOS.md](APRENDIZADOS.md) e o [ROADMAP.md](ROADMAP.md), e guarda o material dos
clientes num repositório privado.
