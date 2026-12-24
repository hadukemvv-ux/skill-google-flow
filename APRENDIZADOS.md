# Aprendizados

> Histórico de produção. Na série 2.0, consulte a skill google-flow e references/LIMITES.md. Não reutilize custos, aprovações ou troca automática de serviço de exemplos antigos.

O que os testes reais mostraram, com o porquê de cada regra da [skill](skills/google-flow/SKILL.md).
Cada linha veio de um erro ou acerto medido. Quando um teste novo contradisser algo, troque a
linha e cite a data.

## Antes de gerar

- **Todo comando diz pra que serve** e é específico em câmera, luz, ritmo em segundos e som em
  camadas; o MCP recusa o que faltar (12/12). Números batem adjetivos: 50 mm, 3200 K, 0–2 s.

- **Pergunte, não deduza.** No hambúrguer da Lá de Casa, o "queijo" era cream cheese e a "batata
  palha" era farofa de bacon. Nome, ingredientes, preço e texto da marca vêm do usuário.
- **Imagem resolve, vídeo só anima.** Imagem não gasta crédito no Flow, mas tem franquia diária (150 em 1K ou 75 em 2K no AI Pro); vídeo gasta crédito.
  Acerte ingredientes, layout e quadros na imagem antes de pagar o vídeo.
- **Custo antes:** `dry_run` em todo vídeo. A trava `max_credits` já salvou uma edição que
  custaria 42 em vez de 24 (12/12).

## Imagem

- **Na imagem, o refinamento dá controle, não qualidade.** "Gato na praia olhando o pôr do sol"
  cru, no Gemini, já sai bonito. O comando completo serve para acertar o que você quer: tamanho,
  posição, luz. No vídeo ele pesa muito mais: o que não é dito vira câmera girando, ritmo errado,
  som inventado (12/12).
- **Enquadramento em números.** "Wide shot" e "small silhouette" deram um gato grande no centro.
  Com "12% da altura, na linha do terço esquerdo, lente 24 mm a 4 m" o gato ficou pequeno e no
  terço, e o sol no terço direito; o modelo ainda deixou o gato com ~25% e o horizonte no meio
  em vez do terço de baixo. Números aproximam, não garantem: confira e refaça se importar (12/12).

| Situação | O que acontece | Faça assim |
|---|---|---|
| Referência com calda escura | o Flow fez calda de caramelo (13/12) | escreva a cor: "chocolate escuro, quase preto" |
| `flow_generate_images` (lote) com foto do cliente | o lote não aceita referências (13/12) | uma imagem por vez no `flow_generate_image` |
| `flow_edit_image` sem "Keep" | o MCP recusa (13/12) | diga o que muda e o que fica igual. `Change: … Keep: …` ou uma frase com "keep … identical" |
| Foto de referência pelo nome do arquivo | a "calabresa" era outro sabor e tinha placa de outra loja (13/12) | olhe a foto e compare com o cardápio antes de gerar |
| Pedir "zoom out" no `flow_generate_image` | devolve a mesma foto | `flow_zoom_out` (borda cinza local + outpaint) |
| Zoom out sem trava de marca | inventou um rótulo de Coca-Cola (11/12) | o prompt já proíbe marca e rótulo inventados; confira mesmo assim |
| Editar por marcação um objeto que se repete | trocou **todas** as azeitonas, não só a marcada (12/12) | descreva qual (a da esquerda, a maior) ou edite por instrução |
| Foto local que não veio do Flow | marcação não funciona | `flow_edit_image` com `file` + `instruction` (vira geração com a foto de referência) |
| "Fatia levantada" pedida em imagem | sai em pé, virada, com buraco | peça a fatia só um pouco erguida, ainda presa por fios de queijo |

## Vídeo (Flow)

- **Frames é o caminho para produto real:** quadro final = foto do usuário, quadro inicial =
  imagem grátis feita dela. O modelo só inventa o movimento entre as duas.
- **Objeto inteiro nos dois quadros.** Com a borda da pizza fora do quadro, o modelo inventou uma
  borda do nada. As linhas de corte precisam estar visíveis já no quadro inicial.
- **Câmera parada.** Pan, órbita e ângulo novo fazem o modelo inventar o ambiente. Quem se mexe é
  o produto. O vapor da pizza com câmera parada saiu limpo (12/12).
- **Com foto, descreva só movimento, física, câmera e som.** Descrever a aparência faz o modelo
  redesenhar o produto.
- **Diga como cada material se comporta** (queijo estica, frango em fiapos, pão quica). Sem isso
  tudo cai como bloco rígido.
- **Comercial em camadas (10/12):** o pão caiu uma vez só, mas surgiram um segundo cream cheese e
  uma segunda farofa, e as camadas pousaram quase juntas.
- **Camadas em dois trechos (13/12):** inicial → meio → final, com o quadro do meio grátis
  (`flow_edit_image` do final). O pão pousou uma vez, uma camada de cada, emenda com SSIM 0,997.
  Funcionou em hambúrguer, açaí e brownie com sorvete. Mas no trecho em que tomate e frango
  começavam quase no lugar final, o modelo inventou um segundo frango caindo: **o que vai se
  mexer começa longe do lugar final.**
- **Ação curta num trecho só (13/12):** "duas mãos partem o pastel" saiu certo de primeira, com
  o quadro inicial (pastel fechado) editado a partir do final. O recheio não mudou.
- **Líquido no Gemini (13/12):** "escorrer" virou "despejar de cima" nas duas tentativas, e
  "escorre por dentro do copo" escorreu por fora. Negativas no `avoid` não seguraram. Líquido
  vai para o Frames com a gota já no quadro final.
- **Tempo de espera estourado (13/12):** em dois chats o Frames passou de 420 s; os créditos já
  tinham ido e o vídeo estava pronto no projeto. Com vários chats na mesma conta, o saldo e o
  `last_item_id` não serviam para achar o vídeo, e os `data-media-id` da página eram de imagens.
  Os chats acabaram pedindo ao usuário login no Chrome dele para achar o vídeo, o que não é a
  ideia do MCP. Agora o MCP guarda o `item_id` da resposta do envio, espera mais 90 s e baixa
  sozinho; se ainda faltar, `flow_download_video()` sem argumentos baixa os pendentes depois.
- **Vários chats = fila no perfil do Edge (13/12).** Cada chat roda seu MCP, mas só um navegador
  usa o perfil por vez (`profile.lock`). Enquanto um chat espera um vídeo de 7 min, os outros
  esperam a vez. Próximo passo: enviar o vídeo e soltar o perfil, e baixar depois.
- **Nunca emende duas gerações da mesma ação**: a emenda aparece. Para alongar, use câmera lenta
  (grátis) ou Prolongar.
- **Prolongar** (3 créditos/s) continua do último quadro sem emenda visível (8 s + 4 s, 12/12).
  **Nunca divida no editor do Flow um vídeo prolongado**: ele refaz o prolongamento e cobra
  (48 créditos perdidos).
- **Editar vídeo cobra pela duração**: 24 créditos em 8 s, 42 em 12 s. Edite antes de prolongar.
  Objeto citado no pedido vira objeto: "como se iluminado por uma luminária" desenhou a luminária
  no lugar da garrafa (12/12).
- **Corrigir só um trecho** (`flow_fix_segment`): 3 s = 9 créditos, só o trecho mudou e a duração
  ficou igual (12/12).

## Conferência

- **Olhe os quadros ampliados**, não só a folha pequena: borda inventada e ingrediente duplicado
  só aparecem no recorte.
- **`video_watch` é alerta, não veredito.** Acerta áudio, sincronia e defeito grande. Já deixou
  passar uma borda inventada, mudou de opinião sobre setas iguais e ouviu respiração como palavra.
  Tempos dele erram ~0,5 s.

## Montagem

- **60 fps.** Em 30 fps a câmera lenta trava (de 24 para 30 repete quadros). A Lá de Casa foi
  aprovada em 60.
- **Só GPU (NVENC).** libx264 com interpolação automática na CPU travou o notebook. Na GPU, uma
  montagem de 7,5 s leva ~12 s, com o ffmpeg em no máximo 3,6 núcleos.
- **Interpolação só se pedirem**: roda só na CPU, ~35 s por segundo de vídeo.
- **Legenda com o vídeo rodando**, nunca tour de câmera sobre foto parada. Uma palavra forte por
  batida, com 1–2 batidas de respiro.
- **Música se escolhe com o cliente.** A Lá de Casa não gostou da música do comercial aprovado.
- **Duas versões:** com texto (redes) e sem texto (hero do site).
- **Seta:** tempo tirado da folha do vídeo final, não do ritmo pedido (no pedido o cream cheese
  pousava antes); `tip` entre 0,4 e 0,6: perto da borda o rótulo encolhe até sumir (13/12).
- **Logo:** confira a transparência. PNG redondo com fundo preto → recorte circular no ffmpeg
  (`geq`, alfa fora do raio). Logo de ~170 px não passa de ~1/3 da largura (13/12).
- **Foto 1:1 (Google Meu Negócio):** produto alto não cabe no corte quadrado; use a imagem
  inteira sobre o próprio fundo desfocado (13/12).

## Voz (`gemini_tts`)

- `[sighs]` vira um "Ai" falado. `style` longo é lido em voz alta: use 3 a 5 palavras.
- O `words` às vezes transcreve errado ("pede" como "pé-de") e fica uma respiração audível entre
  frases. Em aberto.

## Muse (UGC)

- **Problema precisa de 3 s.** No primeiro teste o problema durou ~1 s, o antes e depois veio como
  movimento de câmera e os rótulos saíram com erros. Por isso o roteiro fixa gancho 0–2,
  problema 2–5, solução 5–8, fecho 8–10, câmera parada e rótulos em português correto.
- **`imagem_inicial` não garante o primeiro quadro.** Só a emenda medida (`video_seam` e a folha
  A | B | diferença) diz se o Muse começou no quadro dado.
- **Roteiro padrão genérico.** O primeiro padrão foi escrito no teste do organizador ("bagunça",
  "prateleira", "potes batendo") e não servia para um carregador. Agora o produto, o diferencial e a
  cena dizem o problema; o padrão só dá a estrutura e os tempos (12/12).
- **Recusa** criança gerada e pessoas reais.
- **Cota:** 1 vídeo de 10 s gasta 2–3% do plano grátis semanal (~35–50 por semana).

## Quando o Google muda o site

Aconteceu em 11/12: a imagem passou a ser gerada em segundo plano e o aviso de "vídeo pronto"
mudou de nome. Sintoma: tempo esgotado, mas a imagem ou o vídeo aparece no projeto do Flow
(e os créditos foram debitados). Como investigar está em [FINDINGS.md](FINDINGS.md#quando-quebrar).
