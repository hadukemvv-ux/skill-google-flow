# Ferramentas do Google Flow MCP

Referência de 82 ferramentas obtida via stdio sem executar ações. Para atualizar, rode `python scripts/tool_index.py`. Para conferir, acrescente `--check`.

Comece com [CENTRAL.md](../skills/google-flow/references/CENTRAL.md). Os parâmetros opcionais também podem ser obrigatórios para um envio real. Depois do sinal de igual vem o valor padrão. A descrição de cada ferramenta no cliente traz os valores aceitos. Consulte [controle de cotas](../skills/google-flow/references/LIMITES.md) antes de gerar.

| Ferramenta | Obrigatórios | Opcionais |
|---|---|---|
| `antigravity_generate_image` | — | `prompt`, `spec`, `aspect="1:1"`, `references`, `executar=false`, `projeto`, `peca` |
| `criar_midia` | `pedido` | `prompt`, `spec`, `references`, `formato="9:16"`, `ferramenta="auto"`, `fallback=false`, `dry_run=true`, `imagem_inicial`, `budget`, `defer=false` |
| `flow_ampliar_video` | `item_id` | `resolucao="1080p"`, `executar=false`, `conferir_tela=false`, `projeto`, `peca` |
| `flow_animate_image` | `item_id` | `prompt`, `spec`, `aspect`, `model="omni"`, `resolution="720p"`, `max_credits=30`, `dry_run=true`, `budget`, `defer=false`, `projeto`, `peca` |
| `flow_apply_video_notes` | `video_item_id`, `marks` | `motion_prompt`, `motion_spec`, `instruction`, `max_credits=30`, `dry_run=true`, `aspect`, `budget`, `projeto`, `peca` |
| `flow_download_video` | — | `item_id`, `budget_id`, `projeto`, `peca` |
| `flow_edit_image` | — | `marks`, `instruction`, `item_id`, `file`, `references`, `pasta`, `executar=false`, `projeto`, `peca` |
| `flow_edit_video` | `item_id` | `instruction`, `spec`, `max_credits=30`, `dry_run=true`, `budget`, `projeto`, `peca` |
| `flow_extend_video` | `item_id` | `prompt`, `spec`, `seconds=4`, `max_credits=30`, `dry_run=true`, `budget`, `projeto`, `peca` |
| `flow_fix_segment` | `item_id`, `start`, `end` | `instruction`, `spec`, `original_file`, `max_credits=30`, `dry_run=true`, `budget`, `projeto`, `peca` |
| `flow_frames_video` | `start_file` | `end_file`, `prompt`, `spec`, `aspect="9:16"`, `model="omni"`, `resolution="720p"`, `max_credits=30`, `dry_run=true`, `pasta`, `budget`, `defer=false`, `segundos`, `projeto`, `peca` |
| `flow_generate_image` | — | `prompt`, `spec`, `aspect="16:9"`, `count=1`, `resolution="2K"`, `references`, `pasta`, `executar=false`, `modelo="nb3"`, `estilo`, `projeto`, `peca` |
| `flow_generate_images` | — | `prompts`, `specs`, `aspect="16:9"`, `resolution="2K"`, `pasta`, `projeto`, `peca` |
| `flow_ingredients_video` | — | `references`, `voice`, `prompt`, `spec`, `aspect="9:16"`, `model="omni"`, `resolution="720p"`, `max_credits=30`, `dry_run=true`, `budget`, `defer=false`, `segundos`, `projeto`, `peca` |
| `flow_login` | — | — |
| `flow_music_baixar` | — | `titulo`, `formato="auto"`, `posicao=1`, `projeto`, `peca` |
| `flow_music_biblioteca` | — | `filtro` |
| `flow_music_criar` | — | `sessao`, `comando`, `executar=false`, `formato="auto"`, `esperar_s=300`, `projeto`, `peca` |
| `flow_queue` | — | `budget_id` |
| `flow_quota` | — | — |
| `flow_zoom_out` | `file` | `amount=0.7`, `instruction`, `pasta`, `executar=false`, `projeto`, `peca` |
| `gemini_continuar` | — | `chat_url`, `pedido`, `acao="editar_video"`, `segundos=10`, `references`, `executar=false`, `defer=false`, `projeto`, `peca` |
| `gemini_generate_image` | — | `prompt`, `spec`, `aspect="16:9"`, `references`, `executar=false`, `quantidade=1`, `transparente=false`, `estilo`, `projeto`, `peca` |
| `gemini_generate_video` | — | `prompt`, `spec`, `aspect="9:16"`, `references`, `dry_run=true`, `defer=false`, `segundos`, `projeto`, `peca` |
| `gemini_recuperar` | — | `chat_url`, `listar=false`, `projeto`, `peca` |
| `gemini_tts` | `text` | `voice="Kore"`, `style`, `speakers`, `executar=false`, `projeto`, `peca` |
| `google_aprovacao` | — | `acao="ver"`, `resposta` |
| `google_barras` | — | `fonte="todas"`, `modelo` |
| `google_central` | — | — |
| `google_conferir_tela` | — | `tela="gemini_imagens"` |
| `google_criacao` | `id` | — |
| `google_criacoes` | — | `busca`, `projeto`, `origem`, `tipo`, `favoritos=false`, `desde`, `ate`, `incluir_apoio=false`, `limite=20`, `inicio=0`, `atualizar=true` |
| `google_estilos` | — | `acao="listar"`, `nome`, `cores`, `fontes`, `regras`, `referencias` |
| `google_generate_video` | `start_file` | `prompt`, `spec`, `end_file`, `aspect="9:16"`, `service="auto"`, `dry_run=true`, `budget`, `defer=false` |
| `google_limite` | `alvo`, `valor`, `resposta` | `periodo="dia"` |
| `google_lote` | `servico: notebooklm / stitch / flow_music`, `projeto`, `identificador`, `comandos` | `destino`, `executar=false` |
| `google_mapa` | — | `projeto`, `peca`, `limite=15` |
| `google_ok` | `codigo`, `resposta` | — |
| `google_onde_criar` | — | `tipo="video"`, `quantidade=1`, `segundos=8`, `resolucao="2K"`, `referencias=0`, `quadro_final=false`, `transparente=false`, `atualizar=false`, `cenas` |
| `google_opcoes` | — | — |
| `google_organizacao` | — | `modo`, `antigravity_projeto` |
| `google_origem` | `arquivo` | — |
| `google_planejar` | `tarefa: campanha / roteiro / imagem / video / edicao / musica / voz / legendas / revisao / site / automacao / codigo / planilha / documento / cotas` | `somente_local=false`, `saldo_flow`, `custo_unitario`, `teto_lote`, `quantidade=1` |
| `google_quota` | — | `incluir_barras=false`, `modelo_api` |
| `google_recursos` | — | `tipo="todos"` |
| `guardar_audio` | `arquivo` | `tipo`, `origem`, `projeto`, `peca` |
| `labs_abrir` | `servico: stitch / notebooklm / pomelli / flow_music` | — |
| `labs_painel` | `servico: stitch / notebooklm / pomelli / flow_music` | `link`, `filtro`, `detalhes=false` |
| `labs_status` | `servico: stitch / notebooklm / pomelli / flow_music` | — |
| `legendas_da_voz` | `file` | `idioma="pt-BR"`, `palavras_por_legenda=4`, `executar=false`, `projeto`, `peca` |
| `muse_generate_image` | — | `prompt`, `spec`, `aspect="9:16"`, `references`, `drive_folder`, `dry_run=true`, `projeto`, `peca` |
| `muse_generate_video` | — | `prompt`, `spec`, `aspect="9:16"`, `references`, `imagem_inicial`, `drive_folder`, `dry_run=true`, `projeto`, `peca` |
| `muse_login` | — | — |
| `muse_quota` | — | — |
| `notebooklm_ler` | `link` | `trecho`, `limite=5000` |
| `notebooklm_perguntar` | `link`, `pergunta` | `executar=false` |
| `pasta_projeto` | — | `nome`, `peca` |
| `pomelli_perfil` | — | `site`, `executar=false` |
| `refine_prompt` | `kind` | `spec`, `prompt` |
| `review_open` | `file` | `where="claude"` |
| `review_result` | `review_id` | `wait_s=60` |
| `show_media` | `file` | — |
| `stitch_design` | `comando` | `executar=false` |
| `stitch_projeto` | `titulo` | — |
| `studio_inspecionar` | — | `painel="playground"`, `catalogo=false`, `categoria="All"` |
| `studio_prompt` | `modelo`, `comando` | `painel="playground"`, `ferramentas`, `executar=false`, `teto_entrada=0`, `projeto`, `peca` |
| `video_beats` | `file` | `start=0`, `end`, `every=0.5` |
| `video_compose` | `spec` | `plan_only=false`, `projeto`, `peca` |
| `video_frame` | `file` | `at="fim"`, `projeto`, `peca` |
| `video_seam` | `a`, `b` | — |
| `video_watch` | `file` | `question`, `fps=4`, `executar=false` |
| `vids_criar` | `nome` | `formato="horizontal"`, `executar=false` |
| `vids_editar` | `documento`, `passos` | `executar=false`, `geracao_autorizada=false` |
| `vids_exportar` | `documento` | `formato="mp4"`, `executar=false`, `projeto`, `peca` |
| `vids_gerar_imagem` | `comando` | `aspect="16:9"`, `documento`, `executar=false`, `conferir_tela=false`, `projeto`, `peca` |
| `vids_gerar_musica` | `comando` | `duracao="30s"`, `documento`, `executar=false`, `conferir_tela=false`, `projeto`, `peca` |
| `vids_gerar_narracao` | `texto` | `voz="Mata"`, `documento`, `executar=false`, `conferir_tela=false`, `projeto`, `peca` |
| `vids_gerar_video` | — | `prompt`, `spec`, `aspect="9:16"`, `segundos=8`, `resolucao="720p"`, `references`, `documento`, `dry_run=true`, `conferir_tela=false`, `projeto`, `peca` |
| `vids_inspecionar` | `documento` | `painel`, `menu`, `foto=true`, `aba` |
| `vids_vozes` | — | `filtro="Português (Brasil)"`, `documento` |
| `youtube_conectar` | — | `acao="ver"` |
| `youtube_publicar` | `file`, `titulo` | `descricao`, `visibilidade="privado"`, `para_criancas`, `conteudo_ia`, `publicidade`, `publicar_em`, `tags`, `capa`, `avisar_inscritos=false`, `executar=false` |
