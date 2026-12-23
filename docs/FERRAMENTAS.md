# Ferramentas do Google Flow MCP

Referência de 63 ferramentas obtida via stdio sem executar ações. Para atualizar, rode `python scripts/tool_index.py`. Para conferir, acrescente `--check`.

Comece com [CENTRAL.md](../skills/google-flow/references/CENTRAL.md). Os parâmetros opcionais também podem ser obrigatórios para um envio real. Consulte [controle de cotas](../skills/google-flow/references/LIMITES.md) antes de gerar.

| Ferramenta | Obrigatórios | Opcionais |
|---|---|---|
| `criar_midia` | `pedido` | `prompt`, `spec`, `references`, `formato`, `ferramenta`, `fallback`, `dry_run`, `imagem_inicial`, `budget`, `defer` |
| `flow_animate_image` | `item_id` | `prompt`, `spec`, `aspect`, `model`, `resolution`, `max_credits`, `dry_run`, `budget`, `defer` |
| `flow_apply_video_notes` | `video_item_id`, `marks` | `motion_prompt`, `motion_spec`, `instruction`, `max_credits`, `dry_run`, `aspect`, `budget` |
| `flow_download_video` | — | `item_id`, `budget_id` |
| `flow_edit_image` | — | `marks`, `instruction`, `item_id`, `file`, `references`, `pasta`, `executar` |
| `flow_edit_video` | `item_id` | `instruction`, `spec`, `max_credits`, `dry_run`, `budget` |
| `flow_extend_video` | `item_id` | `prompt`, `spec`, `seconds`, `max_credits`, `dry_run`, `budget` |
| `flow_fix_segment` | `item_id`, `start`, `end` | `instruction`, `spec`, `original_file`, `max_credits`, `dry_run`, `budget` |
| `flow_frames_video` | `start_file` | `end_file`, `prompt`, `spec`, `aspect`, `model`, `resolution`, `max_credits`, `dry_run`, `pasta`, `budget`, `defer` |
| `flow_generate_image` | — | `prompt`, `spec`, `aspect`, `count`, `resolution`, `references`, `pasta`, `executar`, `modelo`, `estilo` |
| `flow_generate_images` | — | `prompts`, `specs`, `aspect`, `resolution`, `pasta` |
| `flow_ingredients_video` | — | `references`, `voice`, `prompt`, `spec`, `aspect`, `model`, `resolution`, `max_credits`, `dry_run`, `budget`, `defer` |
| `flow_login` | — | — |
| `flow_music_biblioteca` | — | `filtro` |
| `flow_music_criar` | `sessao`, `comando` | `executar` |
| `flow_queue` | — | `budget_id` |
| `flow_quota` | — | — |
| `flow_zoom_out` | `file` | `amount`, `instruction`, `pasta`, `executar` |
| `gemini_generate_image` | — | `prompt`, `spec`, `aspect`, `references`, `executar`, `quantidade`, `transparente`, `estilo` |
| `gemini_generate_video` | — | `prompt`, `spec`, `aspect`, `references`, `dry_run` |
| `gemini_recuperar` | — | `chat_url`, `listar` |
| `gemini_tts` | `text` | `voice`, `style`, `speakers`, `executar` |
| `google_barras` | — | `fonte`, `modelo` |
| `google_central` | — | — |
| `google_conferir_tela` | — | `tela` |
| `google_criacao` | `id` | — |
| `google_criacoes` | — | `busca`, `projeto`, `origem`, `tipo`, `favoritos`, `desde`, `ate`, `incluir_apoio`, `limite`, `inicio`, `atualizar` |
| `google_estilos` | — | `acao`, `nome`, `cores`, `fontes`, `regras`, `referencias` |
| `google_generate_video` | `start_file` | `prompt`, `spec`, `end_file`, `aspect`, `service`, `dry_run`, `budget`, `defer` |
| `google_lote` | `servico`, `projeto`, `identificador`, `comandos` | `destino`, `executar` |
| `google_opcoes` | — | — |
| `google_planejar` | `tarefa` | `somente_local`, `saldo_flow`, `custo_unitario`, `teto_lote`, `quantidade` |
| `google_quota` | — | `incluir_barras`, `modelo_api` |
| `google_recursos` | — | `tipo` |
| `guardar_audio` | `arquivo` | `tipo`, `origem` |
| `labs_abrir` | `servico` | — |
| `labs_painel` | `servico` | `link`, `filtro`, `detalhes` |
| `labs_status` | `servico` | — |
| `muse_generate_image` | — | `prompt`, `spec`, `aspect`, `references`, `drive_folder`, `dry_run` |
| `muse_generate_video` | — | `prompt`, `spec`, `aspect`, `references`, `imagem_inicial`, `drive_folder`, `dry_run` |
| `muse_login` | — | — |
| `muse_quota` | — | — |
| `notebooklm_ler` | `link` | `trecho`, `limite` |
| `notebooklm_perguntar` | `link`, `pergunta` | `executar` |
| `pasta_projeto` | — | `nome` |
| `pomelli_perfil` | — | `site`, `executar` |
| `refine_prompt` | `kind` | `spec`, `prompt` |
| `review_open` | `file` | `where` |
| `review_result` | `review_id` | `wait_s` |
| `show_media` | `file` | — |
| `stitch_design` | `comando` | `executar` |
| `stitch_projeto` | `titulo` | — |
| `studio_inspecionar` | — | `painel`, `catalogo`, `categoria` |
| `studio_prompt` | `modelo`, `comando` | `painel`, `ferramentas`, `executar`, `teto_entrada` |
| `video_beats` | `file` | `start`, `end`, `every` |
| `video_compose` | `spec` | `plan_only` |
| `video_frame` | `file` | `at` |
| `video_seam` | `a`, `b` | — |
| `video_watch` | `file` | `question`, `fps`, `executar` |
| `vids_criar` | `nome` | `formato`, `executar` |
| `vids_editar` | `documento`, `passos` | `executar`, `geracao_autorizada` |
| `vids_exportar` | `documento` | `formato`, `executar` |
| `vids_inspecionar` | `documento` | `painel`, `menu`, `foto`, `aba` |
