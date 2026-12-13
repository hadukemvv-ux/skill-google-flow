# skill-google-flow

Dirija o **Google Flow**, o **Gemini** e o **Muse** (agente da Meta) a partir do Codex, do Claude Code ou de
qualquer agente que fale MCP, com as suas próprias contas. Uma porta só, `criar_midia`, escolhe a
ferramenta pelo pedido: UGC de afiliado no Muse, motion de propaganda e imagens no Flow (ilimitadas
no PRO), com o Gemini de reserva. Obriga o agente a escrever comandos refinados antes de gastar.

> ⭐ Se isso te for útil, deixa uma estrela.

Autor: **Hadukem** ([@hadukemv](https://twitter.com/hadukemv)) · Licença: [MIT](LICENSE)

> ⚠️ Uso **não oficial**. Dirige os sites com a sua sessão, pode quebrar quando o Google ou a
> Meta mudarem algo, gasta a cota do seu plano e pode ir contra os termos desses serviços. Use
> só na sua conta, por sua conta e risco. Não é afiliado ao Google, à Meta nem à Anthropic.

## Instale pelo terminal do Windows

Para o **Codex**, execute no PowerShell ou no Prompt de Comando, sem permissões de administrador. A versão do GitHub pode ser instalada diretamente.

```powershell
npx github:hadukemvv-ux/skill-google-flow install
```

Para usar o nome curto, confira primeiro se [o pacote publicado](https://www.npmjs.com/package/google-flow-mcp) aponta para este repositório. Enquanto o nome não estiver publicado, use a forma acima. Os demais comandos aceitam a mesma substituição.

```powershell
npx google-flow-mcp install
```

Para o **Claude Code**, use `npx google-flow-mcp install --agent claude`. Para configurar os dois de uma vez, use `npx google-flow-mcp install --agent both`.

1. Tenha Node.js 20 ou mais recente com npm, Python 3.11+ com pip e venv, Microsoft Edge e o agente escolhido. Para o Claude Code, o comando `claude` precisa estar no PATH.
2. Aceite a instalação do pacote pelo npx. Na primeira execução o instalador cria um ambiente Python isolado, instala as dependências, testa o servidor e configura a skill e o MCP. É preciso internet. O comando não pede a senha do Google.
3. Abra uma sessão nova no agente e peça **“Use google-flow e faça login no Flow”**. Entre pessoalmente na janela do Edge e feche-a. Para usar o Muse, peça também o login no Muse.
4. Peça para consultar as cotas antes de gerar. A instalação e o diagnóstico não geram mídia.

| Comando | Quando usar |
|---|---|
| `npx google-flow-mcp doctor` | Conferir os arquivos, o registro no Codex e a resposta do servidor sem abrir o Edge |
| `npx google-flow-mcp doctor --agent both` | Conferir Codex e Claude Code |
| `npx google-flow-mcp install --dry-run` | Ver o destino e quantos arquivos seriam gravados sem instalar |
| `npx google-flow-mcp install --fonts` | Incluir fontes do Google Fonts para as legendas |
| `npx google-flow-mcp@latest install` | Atualizar os arquivos gerenciados, preservando edições locais |

O servidor fica em `~/.google-flow-mcp/mcp_server`. O Codex usa `~/.codex/skills/google-flow` e o registro em `~/.codex/config.toml` com 900 segundos por chamada. O instalador respeita `CODEX_HOME` e `CLAUDE_CONFIG_DIR`. O Claude Code recebe o registro no escopo do usuário. Se encontrar um arquivo diferente sem histórico de instalação ou uma configuração incompatível, o instalador interrompe a atualização e identifica o conflito. Preserve as alterações locais antes de continuar.

Para edição local de vídeo, instale FFmpeg com FFprobe no PATH. A montagem requer NVIDIA com NVENC. A chave opcional para voz e análise de vídeo é configurada separadamente. Consulte o [guia do servidor](mcp_server/README.md) para os detalhes e o procedimento manual.

## O que faz

| Recurso | Custo |
|---|---|
| Gerar e editar imagens (com suas fotos de referência, em paralelo) | grátis no plano PRO |
| Vídeo a partir de imagem: Animar, Frames (início e fim fixos), Ingredientes | Omni 720p: 24 créditos (Veo Lite: 10) |
| Vídeo pelo Gemini, usando a cota dele primeiro | janela de uso do Gemini |
| Prolongar um vídeo (3–10 s) · corrigir um trecho · editar o vídeo inteiro por texto | 3 créditos/s · 3 créditos/s · 24 em 8 s (cresce com a duração) |
| Voz com emoção (sussurro, empolgação, riso...) pelo Gemini TTS | API do Gemini, plano grátis |
| Montagem final: cenas, câmera em foto, legendas com efeitos e setas, voz, música, logo | ffmpeg local, grátis |
| Revisão: você circula e comenta na imagem ou no vídeo, dentro do Claude | grátis |
| Vídeo UGC realista (pessoa com o produto, 8–10 s, com som) pelo Muse | ~2% do plano grátis semanal do Muse |
| `criar_midia`: um pedido, a skill escolhe Muse ou Flow (Gemini de reserva) | o da ferramenta escolhida |

## Casos de uso

| Quero | Como sai | Custo típico |
|---|---|---|
| Foto de cardápio ou delivery melhor, a partir da foto real | `flow_generate_image` com a foto em `references` | grátis |
| Thumbnails, capas, banners, variações de uma arte | `flow_generate_images` (várias em paralelo) | grátis |
| Trocar um detalhe numa imagem (cor, objeto, luz) | `flow_edit_image` por instrução ou marcando o ponto | grátis |
| Comercial curto de restaurante (12–20 s, vertical) | imagens grátis → `flow_frames_video` → `video_compose` com legendas, setas, música e logo | 24–40 créditos |
| Vídeo mais longo com continuidade | `flow_extend_video` (+3 a 10 s) ou câmera lenta na montagem | 3 créditos/s ou grátis |
| Ajustar um vídeo pronto (noite, luz, fundo) ou só um trecho | `flow_edit_video` · `flow_fix_segment` | 24 em 8 s · 9 em 3 s |
| Vídeo UGC de afiliado (Shopee, TikTok) | `muse_generate_video` com roteiro de venda em 10 s | ~2% do plano grátis semanal |
| Narração com emoção | `gemini_tts` → `voice` no `video_compose` | grátis (API) |
| O cliente marcar o que mudar | `review_open` → `review_result` → editar | grátis |

## Documentação

| Arquivo | Para quem | O que tem |
|---|---|---|
| [skills/google-flow/SKILL.md](skills/google-flow/SKILL.md) | a IA | as regras que o agente segue e qual ferramenta usar |
| [mcp_server/README.md](mcp_server/README.md) | quem instala | instalação e a lista de ferramentas |
| [APRENDIZADOS.md](APRENDIZADOS.md) | todos | o que os testes reais mostraram e o porquê de cada regra |
| [FINDINGS.md](FINDINGS.md) | quem mantém | como Flow, Gemini e Muse funcionam por dentro e o que fazer quando quebrar |
| [GUIA-PROPOSTAS.md](GUIA-PROPOSTAS.md) | quem vende | passo a passo de amostras de Reels para prospectar restaurantes |
| [ROADMAP.md](ROADMAP.md) | quem mantém | decisões, o que funciona hoje e o que falta |

## Login e privacidade

Você faz login **uma vez**, num Edge normal: `flow_login` para o Google e `muse_login` para a
conta Meta (mesmo perfil). Depois tudo roda invisível. Os cookies ficam só na sua máquina; o MCP não digita senha nem contorna verificação.

## Créditos

Inspirado na ideia de [nano-banana-pro-skill](https://github.com/gustavo-henriq/nano-banana-pro-skill),
de Gustavo Henrique. Nenhum código de lá foi copiado; aqui tudo é escrito do zero sob MIT.
