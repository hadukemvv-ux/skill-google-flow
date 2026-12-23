# Servidor MCP do Google Flow

[Pomelli, Stitch, NotebookLM e Flow Music](../skills/google-flow/references/ESTUDIOS.md) usam o Edge dedicado. As leituras não iniciam gerações. Cada envio conta nos limites locais e exige autorização individual ou por lote fechado. Use google_barras(fonte="labs") para as cotas visíveis. Pomelli sem saldo confirmado.

[Google Labs e CLI](../skills/google-flow/references/LABS-CLI.md) · google_recursos lista opções. google_barras lê o Antigravity e os picos da API. google_quota aceita incluir_barras=true.

Roda **sem janela** (Edge headless) num perfil próprio, `~/.google-flow-mcp/edge-profile`,
separado do seu Edge do dia a dia. Resultados vão para `~/Pictures/Google Flow` e `~/Videos/Google Flow` e voltam com
prévia na conversa.

## Instalar (Windows)

Precisa do **Microsoft Edge**, do **ffmpeg** no PATH e de uma **GPU NVIDIA** (a montagem codifica só com NVENC).

```powershell
pip install -r requirements.txt
python fonts.py
```

`fonts.py` baixa 16 fontes livres do Google Fonts para as legendas. Opcional:
`pip install faster-whisper` para o `gemini_tts` conferir cada áudio e devolver o tempo das
palavras.

1. Copie esta pasta para `~/.google-flow-mcp/mcp_server`.
2. Registre: `claude mcp add --scope user google-flow -- python $HOME\.google-flow-mcp\mcp_server\server.py`
3. Numa sessão nova, peça *"faça login no Flow"*: logue no Google no Edge que abrir e feche a janela.
   Para o Muse, peça *"faça login no Muse"*: entre com a conta Meta no muse.ai e feche a janela.
4. Voz e `video_watch` (opcional): use uma chave autorizada, sujeita a cobrança, em aistudio.google.com/apikey e salve
   numa linha em `~/.google-flow-mcp/gemini_api_key`.

Variáveis: `GOOGLE_FLOW_MCP_SHOW=1` mostra a janela (depurar), `GOOGLE_FLOW_MCP_OUT` muda a pasta
de saída.

## Aprovação

Leia [limites](../skills/google-flow/references/LIMITES.md). Exige Python com PySide6 Essentials para confirmar uma geração localmente. Consulte google_opcoes, studio_inspecionar e studio_prompt. Para Vids veja [VIDS.md](../skills/google-flow/references/VIDS.md).

## Fila e orçamento

Use `budget={"id":"lote-01","limit":48}` em todas as chamadas do mesmo trabalho, inclusive na
simulação. Use um identificador opaco diferente por campanha, com letras minúsculas sem acento,
dígitos, hífen ou sublinhado. O limite fica fixo a partir da primeira reserva. `max_credits`
continua limitando uma chamada. O orçamento é obrigatório para executar um vídeo do Flow. Despesas de outros aplicativos não entram no cálculo. Não use o saldo geral para atribuir gastos.

1. Consulte `google_quota`. Para vídeo no Gemini, a projeção inclui 16 pontos na janela de cinco
   horas e um ponto na semanal. É uma estimativa e o consumo real pode variar.
2. Em Frames, Ingredientes ou Animar, passe `defer=true` e `dry_run=true`. Confira rota e preço.
   Use apenas a ferramenta que corresponde ao serviço aprovado.
3. Após autorização, repita a mesma chamada com `dry_run=false`. O custo é reservado antes do
   clique. O resultado `status="pending"` traz o `item_id`. O Edge é liberado no fim da chamada.
   Em Frames, a pasta de destino acompanha a pendência. Nenhum processo fica baixando em segundo plano.
4. `flow_queue(budget_id="lote-01")` mostra as reservas e os itens locais, sem abrir o Edge. Para
   baixar, use `flow_download_video(item_id=..., budget_id="lote-01")` ou só o filtro de campanha.
   Se ainda estiver processando, consulte depois. Sem argumentos, a coleta abrange todas as campanhas.
5. Se não houver identificador confirmado, não reenvie. Verifique o projeto no perfil do MCP.
   As reservas são conservadoras, persistem em caso de dúvida e não comprovam cobrança. Não há
   estorno automático. Uma nova campanha usa outro identificador após conferir o gasto anterior.

Para testar offline rode `python -B tests/test_queue.py` na raiz do repositório.

## Ferramentas

O [índice de ferramentas do MCP](../docs/FERRAMENTAS.md) reúne todos os nomes registrados e os parâmetros. Confira [a central](../skills/google-flow/references/CENTRAL.md) para escolher uma rota. O quadro abaixo resume exemplos de produção.

| Ferramenta | O que faz |
|---|---|
| `pasta_projeto` | Seleciona o projeto e devolve as pastas de imagem e vídeo em `caminhos`. Chame primeiro, com o nome do cliente |
| `flow_login` · `flow_quota` · `google_quota` | Login (uma vez) · créditos do Flow · as duas cotas lado a lado |
| `refine_prompt` | Mostra o comando final sem gerar. Toda geração recusa comando vago e aceita um `spec` estruturado |
| `flow_generate_image` · `flow_generate_images` | Imagem x1 com custo zero confirmado. A versão plural só planeja |
| `gemini_generate_image` | Imagem pelo app do Gemini (gasta a cota dele): somente com escolha explícita |
| `flow_edit_image` | Edita comentando em cima do objeto (pontos e/ou instrução); confirme o custo. Foto local só com instrução |
| `flow_zoom_out` | Afasta a câmera numa foto (outpaint) para manter o objeto inteiro com margem antes de um Frames |
| `review_open` · `review_result` | Revisão no painel do Claude: o usuário circula e comenta (no vídeo, com o segundo) |
| `flow_animate_image` | Imagem → vídeo de 8 s com som. Omni 720p (24) por padrão; `dry_run` lê o custo |
| `flow_frames_video` | Vídeo entre imagem inicial e final: o melhor para produto real |
| `flow_ingredients_video` | Vídeo a partir de referências, com voz do Flow opcional |
| `guardar_audio` | Copia narração, música ou efeito para a pasta de áudio do projeto |
| `gemini_recuperar` | Baixa a mídia de um chat do Gemini já existente, sem enviar nem gastar cota |
| `google_generate_video` · `gemini_generate_video` | Planejamento sem execução · direto no Gemini |
| `flow_extend_video` | Prolongar 3–10 s com continuidade (3 créditos/s) |
| `flow_edit_video` | Edita o vídeo inteiro por texto (noite, fundo, luz): custa pela duração, 24 em 8 s, 42 em 12 s |
| `flow_fix_segment` · `flow_apply_video_notes` | Editar só um trecho (3 créditos/s; 3 s = 9; recusa vídeo com Prolongar) · notas apenas para planejar etapas individuais |
| `flow_queue` | Lista pendências e reservas locais. Filtro opcional por `budget_id` |
| `flow_download_video` | Baixa por `item_id`, por `budget_id` ou todas as pendências |
| `gemini_tts` | Voz com emoção por etiquetas (`[excited]`, `[whispers]`, `[laughs]`...), 30 vozes, diálogo; WAV + tempo de cada palavra |
| `video_compose` | Montagem local grátis: cenas, transições, câmera em foto (zoom, pan, `path` por pontos), câmera lenta, cor, legendas (24 fontes, 7 efeitos, 9 animações, setas), voz, música com ducking, logo animada. 1080p, 60 fps, encode só na GPU NVIDIA (NVENC), −14 LUFS; interpolação só se pedida (CPU) |
| `criar_midia` | Planejamento somente. Sem fallback |
| `muse_login` · `muse_quota` | Login na conta Meta (uma vez) · uso do plano grátis e dos tokens adicionais do Muse |
| `muse_generate_video` · `muse_generate_image` | UGC realista pelo agente do Muse, numa conversa nova; vídeo com roteiro de venda em 10 s (gancho 0–2, problema 2–5, solução 5–8, fecho 8–10) sem fala, música nem texto, também em texto livre ("sem roteiro" desliga); `drive_folder` salva também no Google Drive; `references` com papel (`produto`, `cenario`...), `imagem_inicial` (primeiro quadro, conferido em `emenda`) e `spec.partes` para dividir o roteiro entre clipes emendados |
| `video_watch` | O Gemini assiste ao vídeo em movimento e ouve o áudio (sua chave da API): pega fantasma em transição, ingrediente duplicado, narração picotada, voz fora de sincronia. Também confere uma voz do `gemini_tts`. Tempos aproximados (~0,5 s) |
| `video_frame` · `video_seam` | Salva um quadro (o último, por padrão) para começar o próximo clipe · mede a emenda entre A e B (SSIM pequeno e desfocado, cortes dentro de B, folha A \| B \| diferença). Grátis, local |
| `video_beats` · `show_media` | Momentos de impacto + folha de quadros com intervalo à escolha (0,1–2 s), para conferir e cronometrar · mostrar mídia no chat |

## Como funciona

- O login é feito por você, num Edge normal. O MCP só reaproveita a sessão.
- Cada geração passa pelo reCAPTCHA da própria página do Flow; nada aqui o contorna.
- No Muse, o MCP escreve o pedido na conversa como uma pessoa e baixa pelo botão Salvar. Ele
  nunca responde sozinho a um cartão de aprovação do Muse.
- **Anexo de vídeo não é automático.** Um MCP não consegue pôr um vídeo como anexo na conversa
  (o cliente só exibe imagens vindas do MCP). Todo resultado com arquivo traz `anexar` (caminhos)
  e um `resource_link` por arquivo, e o agente envia os arquivos com a ferramenta do próprio
  cliente (no Claude, `SendUserFile`).
- Várias sessões do Claude esperam a vez para usar o perfil (trava entre processos).
- Vídeo editado ou prolongado continua com o mesmo `item_id` (versão nova no histórico).
- A página de revisão roda só em `127.0.0.1`, com endereço aleatório.
