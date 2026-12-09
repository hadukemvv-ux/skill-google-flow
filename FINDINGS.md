# Google Flow — achados da investigação (09/12/2026)

Investigação feita no navegador, logado numa conta com plano **PRO**, observando
as chamadas de rede do Flow (flow.google.com, build `boq_labs-ai-sandbox-frontend_20261207.16_p2`).
Nada aqui é API oficial: são endpoints internos que podem mudar sem aviso.

> Dados sensíveis foram removidos: cookies, parâmetro `at` (XSRF), `f.sid`,
> tokens reCAPTCHA, URLs assinadas e dados da conta.

## Resumo

| Recurso | Funciona pelo navegador? | Chamada interna | Custo observado |
|---|---|---|---|
| Gerar imagem (Nano Banana 3) | Sim, testado 3x | `ogiZ0b` | **0 créditos** |
| Editar imagem por texto | Sim, testado | `ogiZ0b` (com imagem de origem) | **0 créditos** |
| Imagem → vídeo (Animar) | Sim, testado (Veo 3.1 Lite) | `eb1hJf` + polling `jwpduf` | **10 créditos** |
| Texto → vídeo | Visto na UI, não disparado | provavelmente `eb1hJf` | Omni 1.2 Flash 720p 8 s = 24; Veo 3.1 Lite = 10 |
| Saldo de créditos | Sim | `nzlxg` | — |
| Música | Fora do Flow: botão leva a `flowmusic.app` (Lyria 3.5), não mapeado | — | — |
| Voz / narração | Sim, testado: 15 vozes no modo Ingredientes (ver "Mapa de funções extras") | `eb1hJf` | 24 créditos (Omni) |
| Prolongar / editar vídeo | Sim, testado | versão nova no histórico do item | 3 cr/s; edição 24 |
| Ferramentas (SVG, camadas, mockup, resize, stringout...) | Listadas, não testadas | — | — |

## Custo de vídeo: Flow vs Gemini (medido)

O mesmo vídeo (imagem → vídeo, 8 s, Veo) custa cotas muito diferentes nos dois produtos:

- **Flow (Veo 3.1 Lite):** 10 créditos (saldo caiu de 684 → 674). Omni 1.2 Flash 720p = 24.
- **Gemini (`--video` da skill nano-banana):** **360 créditos** da cota diária (caiu de 2349 → 1989, de 2400).

São cotas separadas, sem transferência entre produtos.

> **Atualização (09/12, app do Gemini):** a página `gemini.google.com/usage` mostra a cota em
> **janelas de uso** (atual de ~5 h e semanal, em %). Um vídeo pelo "Criar vídeo" do app gastou
> ~16% da janela de 5 h e ~1% da semanal. Como a janela repõe a cada ~5 h, o MCP gasta o Gemini
> primeiro e guarda os créditos do Flow (que repõem uma vez no ciclo).

## O bloqueio principal: reCAPTCHA Enterprise

Toda chamada de **geração** (`ogiZ0b` e `eb1hJf`) leva um token reCAPTCHA Enterprise
(string longa começando com `0cAFcWeA...`) gerado pela própria página no momento do clique.
As chamadas de leitura (`nzlxg`, `as29s`, `jwpduf`, `ngNC2`) **não** levam.

Consequência:
- **Chamadas HTTP soltas (como a skill do Gemini faz) não funcionam para gerar.** Não há como
  obter esse token fora de uma página real do Flow, e contornar reCAPTCHA está fora de questão.
- **Leitura dá para fazer headless** com cookies (saldo, status de vídeo, listar mídia) — a confirmar fora do navegador.
- **Geração precisa de um navegador real e logado**, com a página do Flow fazendo o próprio
  reCAPTCHA. Caminho adotado (funciona, inclusive com o Edge invisível): automação de navegador (Playwright com perfil persistente
  do usuário), dirigindo a interface ou chamando as funções da página de dentro dela.

## Protocolo

Tudo passa por:

```
POST https://flow.google.com/_/AiSandboxAngularFrontend/data/batchexecute
     ?rpcids=<RPC>&source-path=<rota>&bl=<build>&f.sid=<sessão>&hl=pt-PT&_reqid=<n>&rt=c
body: f.req=[[["<RPC>","<payload JSON em string>",null,"generic"]]]&at=<XSRF>&
```

Resposta: prefixo `)]}'`, depois blocos `tamanho\n[["wrb.fr","<RPC>","<JSON em string>",...]]`.
Mesmo formato do Gemini (o que `gemini-webapi` já sabe ler). `f.sid`, `bl` e `at` vêm do HTML da página.

## RPCs mapeadas

### `nzlxg` — saldo de créditos (sem reCAPTCHA)
Resposta: `[684, 1, 2, 2, null, 684, [1797291583, 79000000]]`
- `[0]` e `[5]` = créditos restantes
- `[6][0]` = timestamp Unix da reposição (aqui 14/12/2026 20:39) — **não é diário**
- `[1..3]` = provavelmente plano/tier (não confirmado)

### `ogiZ0b` — gerar / editar imagem (com reCAPTCHA)
Payload (geração simples):
```
[null,[[null,null,null,<seed>,3,"BELUGA_THINKING_MED",null,
  [null,22,null,null,null,"<projectId>",null,null,null,null,["<RECAPTCHA>"]], ...prompt...]]]
```
Payload (edição): igual, mas com `[["<mediaId de origem>",null,null,null,2]]` na 3ª posição,
e o prompt vira a instrução (`"make the frog wear a tiny red beanie"`).
Resposta (~18 s, síncrona): mediaId, seed, prompt, **URL assinada** em
`https://flow-content.google/image/<mediaId>?Expires=...&Signature=...`, dimensões `[2720,1530]`, título automático.

Configuração vista na telemetria (`WuwhI`, `MEDIA_GENERATION_SETTINGS`):
```json
{"imageModelKey":"BELUGA_THINKING_MED","aspectRatio":3,"seed":1753759051,"count":1,
 "structuredPrompt":{"parts":[{"text":"..."}]},"imageResolution":"2k","thinkingLevel":"medium"}
```
- `BELUGA_THINKING_MED` = Nano Banana 3 com raciocínio médio (UI: Baixo / Médio / Alto)
- resolução 1K / 2K; quantidade x1–x4; `aspectRatio` 3 = 16:9

### `eb1hJf` — gerar vídeo (com reCAPTCHA)
```
[[[[null,null,[[["<prompt>"]]]],"veo_3_1_i2v_lite",2,null,
   [null,"<mediaId da imagem inicial>",null,null,null,[null,null,1,1]], [...ids...]]],
 [null,22,null,null,null,"<projectId>",null,null,null,null,["<RECAPTCHA>",1]], ["<batchId>",2]]
```
- `veo_3_1_i2v_lite` = Veo 3.1 Lite, image-to-video
- Resposta imediata (assíncrona): **`[null, 674, ...]` → saldo já debitado (684 → 674)**, ids do vídeo.

### `jwpduf` — status do vídeo (sem reCAPTCHA)
Payload: `[null,null,[["<videoMediaId>"]]]`. A página consulta a cada ~6 s.
Status observado em `[...][2]` → `[2]` processando, `[3]` pronto. Duração em `[[8]]`.
Vídeo de 8 s/720p ficou pronto em ~30–40 s.

### Outras
| RPC | Uso |
|---|---|
| `jHPbke` | criar projeto (retorna projectId + nome) |
| `ngNC2` | atualizar projeto / mídia principal |
| `as29s` | detalhes de uma mídia (prompt, thumbnail `lh3.googleusercontent.com/asb/...`) |
| `mYWVGd` | atualizar metadados de um "batch" (ex.: imagem principal após edição) |
| `o30O0e` | dados da conta logada |
| `WuwhI` | telemetria (ignorar, mas revela configurações) |
| `QLXvEd`, `KV2T2d`, `xI9TVb`, `NfrxTb` | flags/configuração da UI |

## Modelos e custos vistos na UI (plano PRO)

| Modo | Modelo | Opções | Créditos |
|---|---|---|---|
| Imagem | Nano Banana 3 | 1K/2K, raciocínio baixo/médio/alto, x1–x4, 16:9 / 9:16 | 0 |
| Vídeo | Omni 1.2 Flash | 360p/720p, duração (8 s padrão), x1–x4 | 24 (720p, 8 s, x1) |
| Vídeo | Veo 3.1 - Lite | x1–x4 | 10 |

Modos de vídeo: **Frames** (imagem inicial/final) e **Ingredientes** (referências).
A conta mostra "créditos repostos a 14/12 à(s) 20:39" — o ciclo parece semanal/mensal, não diário.
Imagem foi grátis nas 4 gerações; se há limite diário de imagens, não o atingimos.

## Música e voz

- O Flow **não tem** ferramenta de música nem de voz.
- O áudio vem do modelo de vídeo (Veo 3.x gera som junto). Pedimos "a soft ukulele melody"
  no prompt; **não verificamos** se o arquivo final tem áudio.
- Música dedicada fica em outro produto do Google (Lyria / MusicFX em labs.google) — **não investigado**.
  Seria outro módulo, com sua própria investigação.

## Ferramentas do Flow (aba Ferramentas → Modelos)

Imagem: SVG Editor, Image Extract (camadas), Parallax Poster, Image Brush, Collage, Sticker Maker,
Form Fill, Simple Sketch, Scene Explorer, Mockup, Image Editor, Shot Explorer, Mask Magic.
Vídeo: Shader Effects, Type Overlays, Poster Designer, Video Sketch, Transition Machine,
Video Resizer, **Stringout Creator (juntar clipes)**, efeitos experimentais.
Comandos: Storyboard Studio, Style Writer, Prompt Tree, Story Sketch.
Nenhuma foi testada; cada uma deve ter suas próprias chamadas.

## Mapa de funções extras (2026-12-09, só leitura, nada gerado)

### Flow: editor de vídeo (abrir um vídeo → botão `add` na linha do tempo)
- **Prolongar** (`keyboard_double_arrow_right`): continua o vídeo a partir do último quadro.
  Caixa "O que acontece a seguir?", controle de duração **3 a 10 s** e **3 créditos por segundo**
  no Omni 1.2 Flash (3 s = 9, 4 s = 12, 10 s = 30). Com isso um vídeo de 8 s vira 18 s com
  continuidade real.
- **Adicionar clipe**: abre "Selecione o conteúdo multimédia" (vídeos do projeto ou upload),
  com corte de início e fim, e "Adicionar multimédia". A caixa vira "Descreva como editar este
  vídeo…": **edição de vídeo por texto** no Omni. Custo ainda não lido.
- A linha do tempo tem corte (`content_cut`) e zoom; o vídeo final junta os clipes.
- Na imagem, o editor tem também **recortar** (moldura com "Recortar") e um seletor de objeto.

### Flow: modo Ingredientes (Vídeo → Ingredientes, 24 créditos no Omni 720p)
Abas do seletor: Tudo, Estilo, Imagens, Vídeos, **Vozes**, **Personagens**, **Avatares**, Carregamentos.
- **Vozes**: vozes prontas com prévia (Achernar, Achird, Algenib, Algieba, Alnilam, Aoede,
  Autonoe, Callirrhoe, Charon, Despina, Enceladus, Erinome, Fenrir, Gacrux, Iapetus…), cada
  uma com descrição ("Male, friendly, mid pitch"). Vai para o comando como ingrediente:
  locução e diálogo no vídeo sem gravar.
- **Personagens**: vazio até criar um (personagem fixo entre vídeos).
- **Avatares**: "Eu" (o avatar da própria conta).
- Várias referências ao mesmo tempo: produto, pessoa, estilo e voz juntos.

### Gemini: "Criar vídeo" (Gemini Omni)
- Orientação Horizontal 16:9 / Vertical 9:16; formato **Vídeo ou GIF**.
- Aceita **imagens e vídeos** como entrada (input `image/*,video/*`): vídeo seu como base.
- Galeria de modelos prontos: Estilo, GIFs, Celebração, Criadores.
- Tela de abertura cita avatar ("Apareça em qualquer cena") e refinar o vídeo conversando.
- Sem controle de duração (o teste saiu com 10 s). Sem quadro final.

## Próximos passos sugeridos

1. Confirmar leitura headless (`nzlxg`, `jwpduf`) só com cookies do Firefox.
2. Protótipo com Playwright + perfil persistente: gerar imagem, editar, animar, baixar.
3. Verificar áudio no vídeo gerado.
4. Investigar Lyria/MusicFX para música, e então decidir a arquitetura do MCP unificado.
