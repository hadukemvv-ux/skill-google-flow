# Achados técnicos: Flow, Gemini e Muse

> Histórico de produção. Na série 2.0, consulte a skill google-flow e references/LIMITES.md. Não reutilize custos, aprovações ou troca automática de serviço de exemplos antigos.

Mapeado em 09/12/2026 e atualizado em 12/12/2026, quando o Flow mudou a geração para segundo
plano. Para as lições de qualidade (o que sai bom ou ruim), veja [APRENDIZADOS.md](APRENDIZADOS.md).

## Flow

Investigação feita no navegador, logado numa conta com plano **PRO**, observando
as chamadas de rede do Flow (flow.google.com, build `boq_labs-ai-sandbox-frontend_20261207.16_p2`).
Nada aqui é API oficial: são endpoints internos que podem mudar sem aviso.

> Dados sensíveis foram removidos: cookies, parâmetro `at` (XSRF), `f.sid`,
> tokens reCAPTCHA, URLs assinadas e dados da conta.

### Resumo

| Recurso | Funciona pelo navegador? | Chamada interna | Custo observado |
|---|---|---|---|
| Gerar imagem (Nano Banana 3) | Sim | `Z9cAtf` + andamento `iFxMud` (até 11/12: `ogiZ0b`) | **0 créditos** |
| Editar imagem (instrução ou marcação) | Sim | `Z9cAtf` + `iFxMud`; nova versão do mesmo item | **0 créditos** |
| Imagem → vídeo (Animar, Frames, Ingredientes) | Sim | `eb1hJf` + andamento `iFxMud` (até 11/12: `jwpduf`) | Omni 1.2 Flash 720p 8 s = **24**; Veo 3.1 Lite = 10 |
| Texto → vídeo | Visto na UI, não disparado | provavelmente `eb1hJf` | igual |
| Saldo de créditos | Sim | `nzlxg` | — |
| Música | Fora do Flow: botão leva a `flowmusic.app` (Lyria 3.5), não mapeado | — | — |
| Voz / narração | Sim, testado: 15 vozes no modo Ingredientes (ver "Mapa de funções extras") | `eb1hJf` | 24 créditos (Omni) |
| Prolongar / editar vídeo | Sim, testado 12/12 | versão nova no histórico do item | 3 cr/s; edição cresce com a duração (8 s = 24, 12 s = 42) |
| Dividir clipe e editar um trecho (`flow_fix_segment`) | Sim, testado 12/12 (3 s = 9) | — | **dividir vídeo com Prolongar refaz e cobra o prolongamento** |
| Ferramentas (SVG, camadas, mockup, resize, stringout...) | Listadas, não testadas | — | — |

### Gemini depois da mudança de 23/12/2026

- A imagem na conversa vem como `blob:` e a própria página não consegue mais ler esse endereço (`Failed to fetch`).
- Não há botão de baixar à mostra. Cada imagem (`single-image`) tem um botão "Mais opções", e o menu dele traz Transferir, Copiar, Partilhar e Animar. "Mostrar mais opções", no fim da resposta, é outro menu e não baixa.
- O arquivo baixado tem 2048x2048 no AI Pro, embora a prévia tenha 1024. Com fundo transparente vem PNG com transparência de verdade.
- Medido: 4 imagens não mexeram no percentual da janela de 5 h, que ficou em 0%. Um vídeo de 10 s levou a janela de 0% a 15%.
- Vídeo do app: 720x1280, 24 quadros por segundo, 10 s, com som.
- No Flow, o seletor de modelo de imagem se chama "Selecionar a família do modelo". Nano Banana 3 e 2.1 em 1K saíram com 1024x1024 e custo zero.
- Repetido em 25/12/2026 com o download pelo menu: 1 recorte PNG transparente e um lote de 3, todos em 2048x2048, sem recuperação e com nomes diferentes.
- 1K e 2K só aparecem no painel do Flow com o Nano Banana 3 escolhido. Com o 2.1 somem, porque o painel guarda o último modelo usado. Conferido ao vivo em 25/12/2026, sem gerar: com o 3, o 2K aparece e fica marcado, custo zero. Sem 2K disponível, o driver para antes de enviar.
- Em 9:16, o 2.1 entregou 768x1376 e o Nano Banana 3 em 2K entregou 1530x2720, com custo zero (25/12/2026). Desde então a skill só usa o 3. O editor de imagem (`flow_edit_image` com `item_id`) ainda não confere o modelo na tela.

### Cota do Gemini

A página `gemini.google.com/usage` mostra a cota em janelas de uso (atual de ~5 h e semanal,
em %). Um vídeo pelo "Criar vídeo" gasta ~16% da janela de 5 h e ~1% da semanal. Como a janela
repõe a cada ~5 h, o MCP gasta o Gemini primeiro.

### O bloqueio principal: reCAPTCHA Enterprise

Toda chamada de **geração** (`Z9cAtf`, `eb1hJf`; antes `ogiZ0b`) leva um token reCAPTCHA Enterprise
(string longa começando com `0cAFcWeA...`) gerado pela própria página no momento do clique.
As chamadas de leitura (`nzlxg`, `as29s`, `iFxMud`, `ngNC2`) **não** levam.

Consequência:
- **Chamadas HTTP soltas não funcionam para gerar**: o token só existe dentro de uma página real
  do Flow, e contornar reCAPTCHA está fora de questão.
- **Caminho adotado:** Playwright com o Edge invisível e perfil persistente do usuário, dirigindo
  a página real, que faz o próprio reCAPTCHA.

### Protocolo

Tudo passa por:

```
POST https://flow.google.com/_/AiSandboxAngularFrontend/data/batchexecute
     ?rpcids=<RPC>&source-path=<rota>&bl=<build>&f.sid=<sessão>&hl=pt-PT&_reqid=<n>&rt=c
body: f.req=[[["<RPC>","<payload JSON em string>",null,"generic"]]]&at=<XSRF>&
```

Resposta: prefixo `)]}'`, depois blocos `tamanho\n[["wrb.fr","<RPC>","<JSON em string>",...]]`.
Mesmo formato do Gemini (o que `gemini-webapi` já sabe ler). `f.sid`, `bl` e `at` vêm do HTML da página.

### RPCs mapeadas

#### `nzlxg` — saldo de créditos (sem reCAPTCHA)
Resposta: `[684, 1, 2, 2, null, 684, [1797291583, 79000000]]`
- `[0]` e `[5]` = créditos restantes
- `[6][0]` = timestamp Unix da reposição (aqui 14/12/2026 20:39) — **não é diário**
- `[1..3]` = provavelmente plano/tier (não confirmado)

#### `Z9cAtf` + `iFxMud` — gerar / editar imagem (desde 12/2026)
- `Z9cAtf` (com reCAPTCHA) cria um trabalho por imagem e responde na hora:
  `[[["<job>","<projeto>","<item>",null,null,[...]]]]`, estado `[6]`. Numa edição, `<item>` é o
  próprio item editado: o resultado é uma versão nova dele.
- A página consulta `iFxMud` com `[["<job>"],null,null,[1]]`: `null,[2],1` rodando, `[3]` pronto.
- Pronto, traz `https://lh3.googleusercontent.com/asb/<token>`. Sem sufixo vem uma prévia de
  512 px; com `=s0` vem o original (2720×1530 no 2K).
- O MCP aceita os dois protocolos (`_submit_images`); o antigo fica de reserva.

#### `ogiZ0b` — gerar / editar imagem (até 11/12/2026, com reCAPTCHA)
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

#### Outros nomes para gerar vídeo e a barra de duração (relato de 30/12/2026; barra e preços confirmados nesta conta no mesmo dia)
- Segundo o [gflow-cli](https://github.com/ffroliva/gflow-cli/blob/main/docs/FLOW_WIRE_RPCS.md), cada tipo usa uma chamada: `YhhmEf` texto, `eb1hJf` quadro inicial,
  `nprQif` inicial e final, `MZZa6b` ingredientes, `jIps6` editar, `fZytfe` prolongar. O MCP aceita as seis.
- A barra de duração do Omni vai da posição 0 à 12, e 0 vale 3 s. Em 30/12/2026 a tela pediu 6 créditos para "3 s" em 360p, o que combina com
  a posição 3 lida como segundos. O MCP agora soma os 3 e compara o preço com a tabela do Google antes de enviar.
- Confirmado depois, na tela: 3, 5 e 8 s ficam nas posições 0, 2 e 5. Em 360p custam 3, 5 e 8 créditos. Em 720p, 9, 15 e 24.

#### `eb1hJf` — gerar vídeo (com reCAPTCHA)
```
[[[[null,null,[[["<prompt>"]]]],"veo_3_1_i2v_lite",2,null,
   [null,"<mediaId da imagem inicial>",null,null,null,[null,null,1,1]], [...ids...]]],
 [null,22,null,null,null,"<projectId>",null,null,null,null,["<RECAPTCHA>",1]], ["<batchId>",2]]
```
- `veo_3_1_i2v_lite` = Veo 3.1 Lite, image-to-video
- Resposta imediata (assíncrona): **`[null, 674, ...]` → saldo já debitado (684 → 674)**, e
  `[job, projeto, item]` do vídeo. O andamento vem no `iFxMud` desse `job`; o arquivo continua em
  `flow-content.google/video/<job>`.

#### `jwpduf` — status do vídeo (até 11/12/2026; hoje é o `iFxMud`, mesmo formato)
Payload: `[null,null,[["<videoMediaId>"]]]`. A página consulta a cada ~6 s.
Status observado em `[...][2]` → `[2]` processando, `[3]` pronto. Duração em `[[8]]`.
Vídeo de 8 s/720p ficou pronto em ~30–40 s.

#### Outras
| RPC | Uso |
|---|---|
| `jHPbke` | criar projeto (retorna projectId + nome) |
| `ngNC2` | atualizar projeto / mídia principal |
| `as29s` | detalhes de uma mídia e de suas versões (a edição por marcação consulta aqui) |
| `mYWVGd` | atualizar metadados de um "batch" (ex.: imagem principal após edição) |
| `o30O0e` | dados da conta logada |
| `WuwhI` | telemetria (ignorar, mas revela configurações) |
| `QLXvEd`, `KV2T2d`, `xI9TVb`, `NfrxTb` | flags/configuração da UI |

### Modelos e custos vistos na UI (plano PRO)

| Modo | Modelo | Opções | Créditos |
|---|---|---|---|
| Imagem | Nano Banana 3 | 1K/2K, raciocínio baixo/médio/alto, x1–x4, 14 formatos (16:9, 9:16, 1:1, 4:5...) | 0 |
| Vídeo | Omni 1.2 Flash | 360p/720p, duração (8 s padrão), x1–x4 | 24 (720p, 8 s, x1) |
| Vídeo | Veo 3.1 - Lite | x1–x4 | 10 |

Modos de vídeo: **Frames** (imagem inicial/final) e **Ingredientes** (referências).
A conta mostra "créditos repostos a 14/12 à(s) 20:39" — o ciclo parece semanal/mensal, não diário.
Imagem foi grátis nas 4 gerações. O limite diário existe e está na ajuda do Google: 150 em 1K ou 75 em 2K no AI Pro (conferido em 23/12/2026).

### Música e voz

- O áudio dos vídeos vem do modelo (Omni e Veo geram som junto).
- Voz no Flow: 15 vozes no modo Ingredientes. Voz com emoção fora do Flow: Gemini TTS pela API
  (`gemini_tts`), etiquetas como `[whispers]` e `[excited]`; texto de estilo solto ou numa
  etiqueta no começo é lido em voz alta. Desde o 3.8 TTS o estilo vai separado do texto falado,
  em `speech_metadata`, e só risada, suspiro, pausa e parecidos ficam no texto, como `<laugh>`.
- Música: o botão Flow Music leva a `flowmusic.app` (Lyria 3.5, créditos diários), não mapeado.

### Ferramentas do Flow (aba Ferramentas → Modelos)

Imagem: SVG Editor, Image Extract (camadas), Parallax Poster, Image Brush, Collage, Sticker Maker,
Form Fill, Simple Sketch, Scene Explorer, Mockup, Image Editor, Shot Explorer, Mask Magic.
Vídeo: Shader Effects, Type Overlays, Poster Designer, Video Sketch, Transition Machine,
Video Resizer, **Stringout Creator (juntar clipes)**, efeitos experimentais.
Comandos: Storyboard Studio, Style Writer, Prompt Tree, Story Sketch.
Nenhuma foi testada; cada uma deve ter suas próprias chamadas.

### Mapa de funções extras (mapeado em 09/12; Prolongar, edição e trecho testados em 12/12)

#### Flow: editor de vídeo (abrir um vídeo → botão `add` na linha do tempo)
- **Prolongar** (`keyboard_double_arrow_right`): continua o vídeo a partir do último quadro.
  Caixa "O que acontece a seguir?", controle de duração **3 a 10 s** e **3 créditos por segundo**
  no Omni 1.2 Flash (3 s = 9, 4 s = 12, 10 s = 30). Com isso um vídeo de 8 s vira 18 s com
  continuidade real.
- **Adicionar clipe**: abre "Selecione o conteúdo multimédia" (vídeos do projeto ou upload),
  com corte de início e fim, e "Adicionar multimédia". A caixa vira "Descreva como editar este
  vídeo…": **edição de vídeo por texto** no Omni; custa conforme a duração (8 s = 24, 12 s = 42).
- A linha do tempo tem corte (`content_cut`) e zoom; o vídeo final junta os clipes.
- Na imagem, o editor tem também **recortar** (moldura com "Recortar") e um seletor de objeto.

#### Flow: modo Ingredientes (Vídeo → Ingredientes, 24 créditos no Omni 720p)
Abas do seletor: Tudo, Estilo, Imagens, Vídeos, **Vozes**, **Personagens**, **Avatares**, Carregamentos.
- **Vozes**: vozes prontas com prévia (Achernar, Achird, Algenib, Algieba, Alnilam, Aoede,
  Autonoe, Callirrhoe, Charon, Despina, Enceladus, Erinome, Fenrir, Gacrux, Iapetus…), cada
  uma com descrição ("Male, friendly, mid pitch"). Vai para o comando como ingrediente:
  locução e diálogo no vídeo sem gravar.
- **Personagens**: vazio até criar um (personagem fixo entre vídeos).
- **Avatares**: "Eu" (o avatar da própria conta).
- Várias referências ao mesmo tempo: produto, pessoa, estilo e voz juntos.

#### Gemini: "Criar vídeo" (Gemini Omni)
- Orientação Horizontal 16:9 / Vertical 9:16; formato **Vídeo ou GIF**.
- Aceita **imagens e vídeos** como entrada (input `image/*,video/*`): vídeo seu como base.
- Galeria de modelos prontos: Estilo, GIFs, Celebração, Criadores.
- Tela de abertura cita avatar ("Apareça em qualquer cena") e refinar o vídeo conversando.
- Sem controle de duração (o teste saiu com 10 s). Sem quadro final.


## Muse (muse.ai)

Mapeado à mão em 11/12/2026, interface em português, plano grátis, no Windows. Nada aqui é API
oficial: são telas e chamadas internas que a Meta pode mudar a qualquer momento.

### Resumo

| Item | O que foi visto |
|---|---|
| Disponível no Brasil | Sim, desde 03/12/2026 (web muse.ai, apps, Mac, WhatsApp) |
| Como se gera | Pedindo ao agente numa conversa. Não há botão de modelo, duração ou formato |
| Vídeo | 8 a 10 s, com som, 9:16 quando pedido; ~2 min do envio ao pronto |
| Cota | Configurações → Geral → Utilização: "Plano gratuito X% usado, redefine em …" e "Tokens adicionais X% usados (restam N tokens)" |
| Gasto medido | 1 vídeo UGC de 10 s = 2–3% do plano grátis semanal (~35–50 vídeos/semana; 2026-12-10: 7% → 10% num vídeo de 51 s de geração). O grátis é gasto antes dos tokens adicionais |
| Verificação anti-robô | Nenhuma vista ao navegar nem ao gerar (sem reCAPTCHA) |
| Recusas | O agente recusa alguns pedidos (ex.: criança gerada, pessoas reais) |
| Edição de um pedaço | Não existe máscara, pincel nem seleção: tudo é pedido por texto e ele refaz a mídia inteira |

### Rotas

| Rota | Tela |
|---|---|
| `/` | Conversa principal + painel da direita (Atividade, Aprovações, Identidade) |
| `/thread/<id>` | Conversa paralela (criada por `Conversas` → `Nova conversa paralela`) |
| `/library/media?view=video` | Biblioteca → Vídeos (`view=image` para imagens). Aceita `&file=/workspace/imagine_media/<nome>.mp4` |
| Configurações (janela) | Geral, Navegador, Conectores, Carteira, Armazenamento seguro, Permissões, Canais, Dispositivos, Dados |

### Rótulos usados pelo módulo

- Caixa de texto: `Mensagem` · anexar: `Anexar arquivo` · ditado: `Ditar uma mensagem`
- Conversa nova: botão `Conversas` → `Nova conversa paralela`
- Mídia pronta na conversa: `Abrir vídeo animado media-generation-…` / `Abrir imagem gerada ….png`
- Visualizador: `Mais opções` (…) → `Salvar` (baixa pelo navegador). Vídeo: Salvar, Excluir, Compartilhar
- Aprovação de conector: cartão com `Criar` / `Sempre permitir` / `Não criar`

### Rede

App Next.js em `https://muse.ai/api/...` (`hatch/vm/wake`, `hatch/token`, `session?vm_state=live`,
`auth/check`). Cada usuário tem uma máquina do agente; os arquivos ficam nela em
`/workspace/imagine_media/` e `/workspace/your_files/`. A mídia chega à página como `blob:`, sem link
mp4 público, por isso o módulo baixa pelo botão `Salvar`, como uma pessoa.

### Levar o vídeo para fora do PC (Google Drive)

1. Configurações → Conectores → Google Drive → `Conectar`. O Google pede acesso a todos os arquivos
   do Drive (ver, editar, criar e apagar). Feito uma vez.
2. Na conversa do vídeo: "Salve este vídeo no meu Google Drive, na pasta X". O agente para em
   `Aprovações` na primeira vez; `Sempre permitir` libera as próximas.
3. Em ~1 min o arquivo aparece no Drive, privado. `drive_folder` em `muse_generate_video` faz isso.

Depois de ligar um conector, o agente pode sugerir tarefas sozinho (vimos uma tarefa aberta sem pedido,
que só preparou opções). Vale olhar a aba Atividade de vez em quando.

## Conferência de rede e botões

`python scripts/teste_real.py ler` abre Flow, Gemini, Vids e Flow Music, só lê, e compara com o que o código espera. As listas ficam em
`mcp_server/endpoints.py`. Ele mostra nomes, nunca cookie, corpo, token, conta, título ou link assinado.

| Serviço | Depende de nome de chamada | Situação em 29/12/2026 |
|---|---|---|
| Flow, saldo | `nzlxg` | igual em 29/12/2026 |
| Flow, imagem | `Z9cAtf`, `iFxMud`, reserva `ogiZ0b` | só aparece gerando. Imagem gasta a franquia do dia, zero crédito |
| Flow, vídeo | `eb1hJf`, `iFxMud`, reserva `jwpduf` | só aparece gerando. O mais barato gasta 10 créditos |
| Flow, foto de referência | `maseQ` | só aparece ao enviar uma foto |
| Flow, guardar quadro | `jeNy9c` | só aparece ao guardar um quadro |
| Gemini, Vids, Flow Music | não | dirigidos pelos botões. O arquivo vem direto da resposta da página quando ela o entrega |

Telas do Vids lidas em 27/12/2026: o quadro de duração da música cobre o botão Gerar e só fecha no botão que o abriu. O botão Criar da
imagem não liga com texto colado, só com teclas de verdade. A voz é escolhida em cartões, com campo de busca. No Flow Music o menu da
faixa se chama "More options for <título>".

### Teste real de 29/12/2026

| Motor | Preparar | Google | Baixar | Resultado |
|---|---|---|---|---|
| Narração no Vids | 3,2 s | 8,5 s | 0 s | WAV de 2,6 s, da própria página |
| Música no Vids, 30 s | 5,2 s | 14,2 s | 6,2 s | WAV de 28,9 s, da própria página |
| Imagem no Vids, 16:9 | 3,9 s | 15 s | não baixa | ficou no documento |
| Flow Music, baixar | | | 9,8 s no total | WAV de 50,6 s, do endereço da música |

- Os três motores do Vids geram por `genai/generate` e põem no documento por `insertmedia`. São nomes vistos, o código não os chama.
- **Som no documento.** A resposta dizia que o som não tinha entrado, mas o tamanho dos dois documentos no Drive era o do som mais menos de
  1 KB. O texto da linha do tempo não serve de prova para som. Agora vale a resposta boa de `insertmedia` depois do clique. Isso também corta
  cerca de 10 s de espera.
- **Tempo escondido.** A narração levou 58,1 s, e as fases somavam 29,9 s. Os outros 28 s passaram antes de o documento ser criado: fila
  do navegador, abertura do Edge ou autorização. `tempos_s` agora separa `autorizar`, `fila`, `navegador` e `total`.
- **Saldo de som e imagem.** Os painéis não mostram quanto resta. Ao abrir, a página chama `genai/quotaSummary`. A conferência agora mostra a
  forma dessa resposta em `saldo_na_rede`, sem textos, para saber se dá para ler o saldo dali.
- **Flow.** Ao abrir apareceram 11 chamadas novas, agora em `CONHECIDAS`. Nenhuma que o código usa ao abrir mudou. As de gerar continuam sem
  conferir.
- **Flow Music.** O botão "Select song" não aparece na busca por papel, provavelmente porque só fica visível com o ponteiro na linha. A
  conferência passou a usar o mesmo seletor do código. `com_esse_titulo` contava a biblioteca toda quando o pedido vinha sem título.

### Teste real de 30/12/2026

| Motor | Tempo | Custo | Resultado |
|---|---|---|---|
| Flow, 3 s em 360p com foto | 70 s, mais 20 s para baixar | 3 créditos | MP4 de 360×640 |
| Flow, ampliar esse vídeo | 44 s | 0 | MP4 de 720×1280. O menu só ofereceu 720p, não 1080p |
| Gemini, vídeo com pedido longo | | incluso | erro do Google |
| Gemini, vídeo com uma frase | 26 s | incluso | erro do Google, com outro texto |

- **Player atrasado.** O Google deu o vídeo por pronto, mas a página do item ficou 5 s sem player e o MCP desistiu. Agora espera até 60 s e
  recarrega a cada 15 s. Toda falha depois do envio devolve o `item_id`.
- **Página inicial do Flow.** Ela pode abrir na aba "Fluxos rápidos", com um passeio por cima. O botão Novo projeto não aparece ali. O MCP
  agora fecha o passeio e abre a aba "Projetos". Visto no PC no mesmo dia: "Novo projeto" criou o projeto, e o botão de nome se chama
  "Editar título do projeto".
  Sem o botão, o pedido segue no projeto de sempre e a resposta avisa em `organizacao`.
- **Gemini.** O pedido curto falhou como o longo, então o tamanho do texto sozinho não explica o erro. A causa não foi achada.
  Lidas depois, sem enviar, seis conversas: das cinco que falharam, quatro não têm registro de que o gerador de vídeo foi chamado. O modelo de
  texto respondeu com o erro sozinho. Uma foi recusa do próprio gerador. A que saiu, em 27/12, tinha foto e o pedido mais longo, mas é um caso só.
  No mesmo dia, o mesmo pedido feito à mão no celular falhou e, minutos depois, ao que parece deu certo. Tudo indica que a falha vai e volta no Google.
  A skill agora separa as duas falhas, segura outro vídeo no Gemini por 10 min, avisa no menu por 1 h e sugere o Vids. 
  **"Tente novamente" funciona.** A pessoa abriu uma conversa que tinha falhado, escreveu isso e o Gemini começou o vídeo. A skill faz o mesmo,
  uma vez só, na mesma conversa e sem mudar o pedido. Não insiste quando a resposta cita limite, idade, pessoa real, direitos ou outra regra.
  Agora a skill confere que "Criar vídeo" segue ligado logo antes do envio. Numa falha, `diagnostico` traz os botões da caixa, o estado da
  chamada, os números de erro e uma foto só da resposta, guardada no PC. `teste_real.py gem-diagnostico` lê as conversas já feitas sem enviar.
- **Caderno do Gemini.** A janela "Mova o chat" só lista os que existem, sem botão de criar. A conversa entra num caderno que já tenha o nome
  do projeto. Sem ele, fica só com o nome certo.

## Quando quebrar

Sintoma típico: tempo esgotado, mas a mídia aparece no projeto (e o vídeo foi cobrado). Foi
assim em 11/12. Para achar o que mudou sem gastar à toa:

1. Rode a função do `flow_driver` num script, com um ouvinte em `page.on("response")` que grava
   o `rpcids` de cada `batchexecute`, o pedido e o fim da resposta (sem cookies, `at` nem
   token do reCAPTCHA).
2. Compare os nomes com as tabelas acima e procure na resposta o id do trabalho, o estado
   (`[2]`, `[3]`) e o endereço da mídia.
3. Imagem é grátis: teste quantas vezes precisar. Vídeo: grave o tráfego já no primeiro teste
   e, se o código não perceber o fim, baixe com `flow_download_video` (não cobra de novo).
4. Corrija aceitando o nome novo e mantendo o antigo, teste ao vivo, publique e anote aqui.

## Clique parado antes do envio no Gemini (30/12/2026)

- Visto: `gem-video-final` com a organização ligada parou em `Locator.click: Timeout 30000ms`, `enviado: não`, cota igual antes e depois.
- Causa provável, não provada: a skill voltou à conversa já usada pelo projeto, a de um pedido que tinha falhado, e o botão esperado não estava lá. O erro antigo não dizia qual botão.
- Mudança (2.12.1): conversa cujo último pedido terminou sem arquivo não recebe pedido novo; se o menu de vídeo não abre numa conversa antiga, a skill usa uma nova; cada clique espera 8 s e o erro diz o nome do botão.
- Resultado no mesmo dia, já com a 2.12.1: o vídeo saiu e baixou de primeira, em 77 s, sem precisar do "tente novamente". Pediu 5 s em palavras e veio com 10 s.

## Consertos da 2.13.0 (30/12/2026)

- **Pasta trocada.** O programa pode abrir um servidor só para várias conversas, e o projeto ficava guardado nele. Arquivos de uma conversa caíram na pasta da outra. Agora o projeto fica preso do começo ao fim de cada chamada, e com mais de um projeto em uso a skill recusa antes do envio e pede `projeto`.
- **Chiado na voz.** Em três narrações, os últimos 0,17 s eram a etiqueta de conteúdo do Google (C2PA, SynthID) gravada como som. A resposta crua da API não foi vista: o corte só acontece quando a etiqueta é reconhecida.
- **Caderno do Gemini.** A janela da conversa só lista os que existem. A skill agora tenta criar pela lista lateral. O nome do botão é suposição, sem leitura da tela. Se não achar, diz qual caderno criar.
- **Flow de 11 a 15 s.** Pela tabela do Google, cada segundo acima de 10 custa o dobro. A skill compara com o preço da tela e para se for diferente. Sem teste real.
