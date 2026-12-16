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

## Instalar ou atualizar para a versão 1.2.0 pelo GitHub

No Windows com Git e os requisitos abaixo, use o mesmo comando para instalar e atualizar.

```powershell
npx -y github:hadukemvv-ux/skill-google-flow#v1.2.0 install
```

Se configurou apenas um cliente, repita a opção usada antes, por exemplo `--agent codex`. Para conferir a atualização, substitua `install` por `doctor`. Se houver conflito com arquivos editados manualmente, confira o aviso e preserve suas alterações. Reinicie o agente e abra uma conversa nova.

Peça ao agente para chamar `pasta_projeto` com o nome do projeto e mostrar `caminhos`. Flow, Gemini e Muse passam a salvar os novos arquivos nestas pastas do perfil de usuário.

| Pasta | Conteúdo |
|---|---|
| `~/Pictures/Google Flow/<projeto>/` | `imagens`, `quadros`, `conferencia` |
| `~/Videos/Google Flow/<projeto>/` | `brutos`, `montagens`, `audio` |

O acervo anterior permanece no lugar. Sem cliente definido, a pasta é `_sem-projeto`. A variável opcional `GOOGLE_FLOW_MCP_OUT` mantém a estrutura de pasta única. Novos vídeos pendentes do Flow guardam o projeto de origem mesmo quando outro chat faz a coleta.

## Instalar a versão publicada no npm

```powershell
npx @hadukem/google-flow-mcp install
```

A partir da versão 1.1.0, o comando configura **todos os agentes detectados** no perfil do Windows. Se preferir escolher um só, acrescente `--agent cursor`, por exemplo. Para conferir os destinos antes de instalar, rode `npx @hadukem/google-flow-mcp detect`.

1. Tenha Node.js 20+ com npm, Python 3.11+ com pip e venv, Microsoft Edge e acesso à internet. Use o PowerShell ou Prompt de Comando como usuário comum.
2. Aceite a instalação pelo npx. O instalador cria um ambiente Python isolado, registra o servidor MCP local e copia a skill nos destinos indicados abaixo. Ele testa o protocolo sem gerar mídia.
3. Reabra o agente, confira se o servidor `google-flow` está habilitado e peça **“Use google-flow e faça login no Flow”**. Entre pessoalmente no Edge e feche a janela de login. Para o Muse, peça também o login no Muse.
4. Consulte as cotas antes de gerar. Cada agente pode pedir autorização para iniciar o MCP ou usar ferramentas.

### Agentes reconhecidos

A detecção consulta comandos no PATH e arquivos ou pastas conhecidos do usuário. Pode identificar um perfil antigo ou deixar de encontrar uma instalação portátil. A tabela usa `~` para a pasta do usuário. A coluna final indica onde o instalador coloca a pasta `google-flow` da skill.

| Agente | `--agent` | Registro do MCP | Pasta de skills |
|---|---|---|---|
| Codex | `codex` | `~/.codex/config.toml` | `~/.codex/skills` |
| Claude Code | `claude` | `claude mcp` no PATH, escopo do usuário | `~/.claude/skills` |
| [Claude Desktop](https://py.sdk.modelcontextprotocol.io/get-started/real-host/) | `claude-desktop` | `%APPDATA%/Claude/claude_desktop_config.json` | Só MCP |
| [Cursor](https://cursor.com/guides/coding-agent-mcp) | `cursor` | `~/.cursor/mcp.json` | `~/.cursor/skills` |
| [Windsurf](https://grafana.com/docs/grafana/latest/ai-tools/mcp/clients/windsurf/) | `windsurf` | `~/.codeium/windsurf/mcp_config.json` | `~/.codeium/windsurf/skills` |
| [Gemini CLI](https://geminicli.com/docs/tools/mcp-server/) | `gemini` | `~/.gemini/settings.json` | `~/.gemini/skills` |
| [Antigravity](https://antigravity.google/docs/mcp/) | `antigravity` | `~/.gemini/config/mcp_config.json` | `~/.gemini/config/skills` |
| [Kiro](https://kiro.dev/docs/mcp/configuration/) | `kiro` | `~/.kiro/settings/mcp.json` | `~/.kiro/skills` |
| GitHub Copilot | `copilot` | `~/.copilot/mcp-config.json` | `~/.copilot/skills` |
| [OpenCode](https://opencode.ai/docs/mcp-servers/) | `opencode` | `~/.config/opencode/opencode.json` ou `.jsonc` | `~/.config/opencode/skills` |
| [VS Code](https://code.visualstudio.com/docs/agents/reference/mcp-configuration) | `vscode` | `%APPDATA%/Code/User/mcp.json` | Só MCP |

Com a extensão do Copilot detectada, o modo automático escolhe o registro compartilhado do Copilot para evitar duplicação no VS Code. O Antigravity mantém o diretório antigo `~/.gemini/antigravity` se só houver registro ali. O instalador respeita `CODEX_HOME`, `CLAUDE_CONFIG_DIR`, `COPILOT_HOME` e `XDG_CONFIG_HOME`. O carregamento de skills depende da versão do cliente.

### Outros clientes MCP

Se nenhum agente for reconhecido, o comando instala o servidor e exibe um JSON para copiar. Para usar esse modo mesmo quando há outros agentes instalados, rode `npx @hadukem/google-flow-mcp install --agent generic`. A skill fica em `~/.google-flow-mcp/skills/google-flow`.

No cliente, adicione um servidor **local (stdio)** chamado `google-flow`. Importe o JSON ou copie o valor de `command` e cada item de `args` nos campos correspondentes. O comando `npx @hadukem/google-flow-mcp config` imprime novamente o JSON com os caminhos deste computador. Também é possível iniciar o servidor instalado com `npx -y @hadukem/google-flow-mcp serve`. Clientes que exigem uma URL remota precisam de outro tipo de conexão.

Para gravar em um arquivo específico, substitua o caminho pelo arquivo do cliente. Use `--format servers` se a chave esperada for `servers`. O padrão é `mcpServers`. Também há formatos `opencode` e `copilot`.

```powershell
npx @hadukem/google-flow-mcp install --config "C:\MeuAgente\mcp.json" --format servers
```

### Verificação e atualização

| Comando | Quando usar |
|---|---|
| `npx @hadukem/google-flow-mcp install --dry-run` | Simular a instalação sem gravar arquivos dos agentes |
| `npx @hadukem/google-flow-mcp install --agent codex --agent cursor` | Escolher mais de um destino |
| `npx @hadukem/google-flow-mcp install --agent both` | Selecionar Codex e Claude Code |
| `npx @hadukem/google-flow-mcp doctor` | Conferir arquivos, registros detectados e resposta do servidor sem abrir o Edge |
| `npx @hadukem/google-flow-mcp install --fonts` | Incluir fontes do Google Fonts para as legendas |
| `npx @hadukem/google-flow-mcp@latest install` | Atualizar pelo [npm](https://www.npmjs.com/package/@hadukem/google-flow-mcp) |
| `npx github:hadukemvv-ux/skill-google-flow install` | Instalar diretamente da branch principal do GitHub |

Para conferir uma seleção específica, repita as opções de destino com `doctor`. O diagnóstico verifica o protocolo e os arquivos locais. Confirme a conexão na interface do agente, especialmente no modo manual.

O servidor compartilhado fica em `~/.google-flow-mcp/mcp_server`. Uma alteração local nele interrompe a instalação. No modo automático, um registro incompatível ou uma skill modificada faz o instalador pular aquele cliente e avisar. Os demais seguem normalmente. A configuração preserva outros servidores e comentários JSONC.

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
