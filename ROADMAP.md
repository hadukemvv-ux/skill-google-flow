# Roadmap

## 2.13.0 · Duas conversas ao mesmo tempo e tempo por cena

- Escrito e testado só em simulação: `projeto` e `peca` em cada pedido, voz sem o chiado no fim, caderno do Gemini criado quando falta, duração decidida pelas cenas e Flow até 15 s.
- [ ] No Windows: criar o caderno pela lista lateral, Flow acima de 10 s, continuar duas vezes no Gemini.

## 2.12.1 · Botão do vídeo no Gemini

- Com a organização ligada, a skill reabria a conversa do pedido que falhou e esperava 30 s por um botão. Agora começa outra conversa. Testado só em simulação.
- [x] Um vídeo no Gemini de ponta a ponta com a organização ligada, em 30/12/2026: 77 s, 720×1280, sem crédito.

## 2.12.0 · Organização, preços e falhas do Gemini

- [x] No Windows em 30/12/2026: preços do Flow, vídeo de 3 s em 360p, ampliação para 720p, projeto do Flow criado e com nome, vozes do Vids.
- [ ] Legendas e YouTube numa conta real. Falta a pessoa ligar a conta dela.
- [ ] Criar no Flow Music e música completa do Vids.

## 2.11.0 · Mais motores do Google

- Feito e testado em páginas simuladas: narração, música e imagem no Vids, criar e baixar no Flow Music, menu para narração e música, vídeo demorado do Gemini.
- [ ] Ler os botões reais com `scripts/teste_real.py ler` e fazer o [teste curto](docs/TESTE-CURTO.md).
- [ ] Próximos: música no app Gemini e resumo em áudio do NotebookLM. Motivos em [PLANO.md](skills/google-flow/references/PLANO.md).

## 2.10.0 · Usar o plano inteiro

- Feito e testado sem rede: menu com saldo, gasto e sugestão, vídeo no Vids, imagem no Antigravity, envio adiado no Gemini, modo celular e tetos pelo chat.
- [x] Teste real no Windows em 27/12/2026: tela de vídeo do Gemini, vídeo de 3 s em 720p no Vids e uma imagem no Antigravity. 1080p no Vids também passou, com 8 s.
- [x] Vids conta como incluso no plano, porque gastou só os segundos da franquia. Antigravity segue pedindo ok a cada imagem.

## 2.9.0 · Aprovar pelo celular

- Modo celular em `mcp_server/celular.py`, desligado em instalação nova. Nenhuma ferramenta MCP liga o modo nem aumenta teto.
- `gasto_previsto` em todos os planos (`mcp_server/gastos.py`).
- Limite conhecido: o programa não prova que o ok veio da pessoa. Um aviso direto no telefone, fora do agente, resolveria isso e ainda não existe.

## 2.8.0 · Novidades do Google de dezembro/2026

- Feito e testado sem rede: franquia diária de imagens, sugestão entre Flow e Gemini, modelo de rascunho no Flow, fundo transparente conferido, até 10 variações por envio, estilos de marca locais e leitura dos botões das telas.
- [x] Teste real no Windows em 23/12/2026: 6 imagens e 1 vídeo. Seletor de modelo do Flow, transparência (2048x2048) e 3 imagens num envio funcionaram, com zero créditos do Flow.
- [x] Corrigido depois do teste: download pelo menu de cada imagem, nomes repetidos no mesmo instante e nomes privados na leitura das telas.
- [x] Erros dizem se algo foi enviado e o que fazer. Simulação devolve o comando final. Exemplos testados. Modo de treino em `scripts/simulador.py`. Testes no Windows com Edge a cada envio ao GitHub.
- [ ] Repetir o teste real com a correção do download já nesta versão.
- [ ] Mapear no Flow: Extrair (remover fundo), Cor e camadas, com os nomes reais dos botões.
- [ ] Gerar e exportar um clipe do Vids e anotar a franquia que o painel mostrar.
- Fora do MCP: Preencher com Gemini no Sheets e arquivos .md no Drive.

## 2.5.0 · Minhas criações

Acervo local com origem, projetos, favoritos e retomada pela LLM.

## Central de controle · 2.4.0

Interface Qt com visão geral, busca de modelos, limites e projetos separados. Atalho opcional, nome e foto configuráveis e comando panel.

## Central de controle · 2.3.0

Tetos recorrentes e editáveis por serviço, orçamento mensal por projeto, consulta de barras e lotes de comandos definidos. Consulte [o guia](skills/google-flow/references/LIMITES.md).

## Estúdios · 2.1.0 · 17/12/2026

[Pomelli, Stitch, NotebookLM e Flow Music](skills/google-flow/references/ESTUDIOS.md) usam o Edge dedicado. As leituras não iniciam gerações. Cada envio conta nos limites locais e exige autorização individual ou por lote fechado. Use google_barras(fonte="labs") para as cotas visíveis. Pomelli sem saldo confirmado. Próxima etapa pendente de autorização específica para validar os envios reais.

## Central de produção · 2.0.0 · 17/12/2026

- Planejamento sem rede para 13 tarefas. A escolha de uma rota não inicia produção. As quatro ferramentas compostas antigas foram mantidas apenas para planejamento.
- Aprovação local por tentativa, teto por categoria, limite de lote e ciclo do Flow, leitura separada de API e Antigravity e conferência de texto antes de enviar vídeo.
- Vids com leitura, plano de edição, execução e exportação. Testes em projeto separado incluíram texto, trajetória de forma, seleção de voz e avatar e exportação MP4. Ainda faltam testes reais de IA, importação, legendas, transições, cortes e GIF.
- AI Studio com catálogo, leitura de controles e preparação sem Run em texto, imagem, vídeo e música. Não foram executadas gerações para validar coleta ou custo. Live, voz, transcrição e Decisions ficam em inspeção. Saldo diário do Playground indisponível na interface consultada.
- Labs e CLI têm inventário consultivo. Próximos estudos por prioridade: campanhas com Pomelli, identidade visual com Stitch e trilha com Flow Music. Verificar acesso, termos e cotas em cada serviço antes de automatizar operações.
- Validação local pelo protocolo stdio, testes offline, simulação no Edge sem rede e inspeção do conteúdo do pacote. A distribuição no GitHub é independente do registro npm.

As seções anteriores à série 2.0 são histórico. Para execução atual, prevalecem [CENTRAL.md](skills/google-flow/references/CENTRAL.md) e [LIMITES.md](skills/google-flow/references/LIMITES.md).


Uso diário pelo autor: quando algo quebrar, investigamos e corrigimos. Toda mudança vai para o
GitHub junto com a atualização deste arquivo. O histórico detalhado está no `git log`; as lições
de qualidade em [APRENDIZADOS.md](APRENDIZADOS.md); como funciona por dentro em [FINDINGS.md](FINDINGS.md).

## Organização por mídia · 1.2.0

- Flow, Gemini e Muse separam arquivos em Imagens e Vídeos por projeto. O servidor informa as seis pastas em `caminhos` e respeita a raiz personalizada.
- Novas tarefas na fila do Flow registram o projeto de origem, com restauração do contexto após a coleta.
- Atualização pelo GitHub documentada no README. O histórico de downloads permanece intacto.

## Detecção automática no Windows · 13/12/2026

- Versão 1.1.0 com instalação nos perfis detectados por padrão. A seleção por nome aceita vários agentes e mantém `--agent both` para Codex e Claude Code.
- Onze destinos de registro, além do modo genérico para clientes MCP locais. O comando `detect` mostra os destinos, `config` exporta JSON e `serve` inicia o servidor instalado por stdio.
- Mesclagem de JSON e JSONC com preservação de comentários e servidores existentes. Conflitos locais ficam identificados por cliente.
- Testados registros em perfis isolados, repetição da instalação e descoberta de ferramentas por MCP. A validação da interface de cada aplicativo fica pendente.

## Instalador para Windows · 13/12/2026

- Versão 1.0.0 com o nome @hadukem/google-flow-mcp para distinguir o instalador de outro pacote com grafia semelhante no npm.
- CLI npm com instalação no Codex, Claude Code ou ambos, simulação e diagnóstico local pelo protocolo MCP.
- Ambiente virtual Python por usuário, proteção contra alterações locais, verificação do registro e restauração de arquivos se o teste falhar.
- Testes locais em `tests/test_installer.py` e instalação em perfil separado com espaços e acento no caminho. Login e geração ficam fora da instalação.

## Atualização de 13/12/2026

- Frames, Animar e Ingredientes aceitam envio assíncrono opcional. Consulte a fila local com
  `flow_queue` e recupere pelo identificador exato. O modo síncrono continua disponível.
- Orçamento acumulado por campanha nas operações pagas do Flow. Reserva local antes do clique,
  inclusive quando o retorno fica incerto. Informe o mesmo orçamento em todas as chamadas.
- O download só sai da fila após gravação. O Gemini considera o custo projetado nas duas janelas.
- Validação local com respostas simuladas e processos concorrentes em `tests/test_queue.py`.
  Falta verificar o envio assíncrono e a coleta na próxima produção autorizada pelo usuário.

## Decisões

- **Tudo no Edge**, num perfil dedicado (`~/.google-flow-mcp/edge-profile`), invisível. Um
  login Google vale para Flow e Gemini.
- **Uma assinatura, duas cotas** (créditos do Flow e janelas do Gemini). O agente escolhe onde
  gerar pelo custo e pelo saldo. Gerações em paralelo, nunca em fila.
- **Coordenação pelo agente escolhido**. O Codex pode cuidar das gerações e repassar os arquivos e tempos ao Claude para a montagem.
- **Vídeo padrão: Omni 1.2 Flash, 720p, 1 vídeo (24 créditos).** Veo Lite só quando pedido.
- **Imagem resolve, vídeo só anima.** Ingredientes, layout e quadros inicial e final se acertam
  na imagem (grátis); o vídeo (Frames) só inventa o movimento entre elas.
- **Com foto, câmera parada** (estática ou zoom); o produto é que se mexe.
- **Texto no vídeo = legenda + música.** Voz só quando pedida, pelo `gemini_tts`.
- **Nunca emendar duas gerações da mesma ação.** Alongar com câmera lenta.
- **Montagem em 60 fps, codificada só na GPU** (`h264_nvenc` p7 hq, ffmpeg com 4 threads, sem
  cair para a CPU): libx264 + interpolação automática na CPU derrubava o notebook. Interpolação
  só quando o usuário pede, com aviso do tempo (roda só na CPU, ~35 s por segundo de vídeo).
  Medido em 11/12: montagem de 7,5 s em ~12 s, ffmpeg no máximo 3,6 núcleos, NVENC até 100%.
- **Quando o Google mudar o site, aceitar o novo e manter o antigo** como reserva, testar ao vivo
  e publicar no mesmo dia (11–12/12: geração em segundo plano; detalhes em FINDINGS).
- **Imagem onde sobra mais franquia** (`google_quota` → `imagem.sugestao`), com escolha da pessoa. Fundo
  transparente e várias variações por envio só no Gemini.
- **Perguntar antes de chutar**: nome, ingredientes e preço vêm do usuário, nunca da foto.
- **Conferir antes de entregar**: quadros (`video_beats` + recorte ampliado) e som
  (`video_watch`, que é alerta e não veredito).
- **Legenda com o vídeo rodando**, nunca tour de câmera sobre foto parada.

## Funciona hoje (testado ao vivo em 12/12/2026)

- **Imagem (grátis):** gerar, várias em paralelo, com referências, editar por instrução ou
  marcação, zoom out, salvar na pasta do usuário. Gemini de reserva.
- **Vídeo (créditos):** Frames, Prolongar, editar vídeo, corrigir um trecho; Animar e
  Ingredientes pelo mesmo caminho do Frames; vídeo pela cota do Gemini.
- **Muse:** UGC com roteiro de venda, referências com papel, imagem inicial e emenda medida.
- **Local (grátis):** montagem 60 fps na GPU com legendas, setas, voz, música e logo; voz com
  emoção; conferência por quadros e pelo Gemini; revisão com marcações no painel do Claude.

## Em aberto

- [x] Organização: cada chat salva em `google-flow/<projeto>/<tipo>` (`pasta_projeto`, 15/12)

- [x] Comercial em camadas no Frames: dois trechos com quadro do meio grátis (13/12). Fica a
      regra de começar as camadas longe do lugar final
- [x] Vídeo que passa do tempo de espera: o erro traz o `item_id` para baixar sem gerar de novo
- [ ] `flow_generate_images` com referências (o lote recusa; hoje é uma por vez)
- [x] Teto opcional por campanha compartilhado por vários chats
- [x] Vídeo assíncrono para Frames, Animar e Ingredientes quando o Flow retorna o identificador
- [ ] `flow_apply_video_notes`: falta um teste real até o fim
- [ ] Testar ao vivo, depois da mudança de 11/12, Animar, Ingredientes e vídeo pelo Gemini
- [ ] Roteiro do Muse (problema de 3 s, câmera parada, rótulos certos): confirmar numa geração
- [ ] `gemini_tts`: `words` transcreve "pede" como "pé-de" e fica uma respiração entre frases
- [ ] `review_open`: `show_pane` falhou num chat ("janela indisponível")
- [ ] Música própria: mapear o Google Flow Music (`flowmusic.app`, Lyria 3.5, créditos diários)
- [ ] Planejador de vídeo de ~1 min: custo, clipes em paralelo (Frames do quadro N ao N+1), montagem
- [ ] Vídeos em paralelo e em lote dividido entre Gemini e Flow
- [ ] Final com o produto girando · referências em `flow_generate_images`
- [ ] Personagens fixos, avatares, texto → vídeo direto
- [ ] Prospecção no Instagram pela API oficial (Business Discovery) + Google Places

## Descartado

- Site no GitHub Pages (demo do sapo e do gato): a pasta `docs/` saiu na limpeza e o Pages foi
  desligado em 11/12 (cada push gerava um e-mail de build falho)
- Revisão de vídeo pelo app do Gemini: pede aceite manual a cada envio (pela API, com a chave
  do usuário, funciona: `video_watch`).
- Profundidade 2.5D (parallax): recorte com bordas duras.
- Ler o Instagram pelo navegador headless do MCP: bloqueado. Pelo Chrome real do usuário
  (Claude in Chrome) a leitura funciona: ver [GUIA-PROPOSTAS.md](GUIA-PROPOSTAS.md).

## Limitações

- Não oficial: mudanças no site quebram até ajustarmos. Windows + Edge, interface em português.
- O login expira às vezes: rode `flow_login` de novo.
- A cota grátis do `gemini_tts` é pequena; quando acaba ele passa para o modelo anterior.
