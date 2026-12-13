# Aprendizados

O que os testes reais mostraram, com o porquê de cada regra da [skill](skills/google-flow/SKILL.md).
Cada linha veio de um erro ou acerto medido. Quando um teste novo contradisser algo, troque a
linha e cite a data.

## Antes de gerar

- **Todo comando diz pra que serve** e é específico em câmera, luz, ritmo em segundos e som em
  camadas; o MCP recusa o que faltar (12/12). Números batem adjetivos: 50 mm, 3200 K, 0–2 s.

- **Pergunte, não deduza.** No hambúrguer da Lá de Casa, o "queijo" era cream cheese e a "batata
  palha" era farofa de bacon. Nome, ingredientes, preço e texto da marca vêm do usuário.
- **Imagem resolve, vídeo só anima.** Imagem é grátis e ilimitada no Flow PRO; vídeo gasta.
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
  uma segunda farofa, e as camadas pousaram quase juntas. Ainda em aberto.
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
