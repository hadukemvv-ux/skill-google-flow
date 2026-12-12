# skill-google-flow

Dirija o **Google Flow**, o **Gemini** e o **Muse** (agente da Meta) a partir do Claude ou de
qualquer agente que fale MCP, com as suas próprias contas. Uma porta só, `criar_midia`, escolhe a
ferramenta pelo pedido: UGC de afiliado no Muse, motion de propaganda e imagens no Flow (ilimitadas
no PRO), com o Gemini de reserva. Obriga o agente a escrever comandos refinados antes de gastar.

> ⭐ Se isso te for útil, deixa uma estrela.

Autor: **Hadukem** ([@hadukemv](https://twitter.com/hadukemv)) · Licença: [MIT](LICENSE)

> ⚠️ Uso **não oficial**. Dirige os sites com a sua sessão, pode quebrar quando o Google ou a
> Meta mudarem algo, gasta a cota do seu plano e pode ir contra os termos desses serviços. Use
> só na sua conta, por sua conta e risco. Não é afiliado ao Google, à Meta nem à Anthropic.

## O que faz

| Recurso | Custo |
|---|---|
| Gerar e editar imagens (com suas fotos de referência, em paralelo) | grátis no plano PRO |
| Vídeo a partir de imagem: Animar, Frames (início e fim fixos), Ingredientes | Omni 720p: 24 créditos (Veo Lite: 10) |
| Vídeo pelo Gemini, usando a cota dele primeiro | janela de uso do Gemini |
| Prolongar um vídeo (3–10 s) · editar vídeo por texto | 3 créditos/s · 24 créditos |
| Voz com emoção (sussurro, empolgação, riso...) pelo Gemini TTS | API do Gemini, plano grátis |
| Montagem final: cenas, câmera em foto, legendas com efeitos e setas, voz, música, logo | ffmpeg local, grátis |
| Revisão: você circula e comenta na imagem ou no vídeo, dentro do Claude | grátis |
| Vídeo UGC realista (pessoa com o produto, 8–10 s, com som) pelo Muse | ~2% do plano grátis semanal do Muse |
| `criar_midia`: um pedido, a skill escolhe Muse, Flow ou Gemini | o da ferramenta escolhida |

## Conteúdo

- [mcp_server/](mcp_server/): o servidor MCP (Edge invisível num perfil próprio). Instalação e
  ferramentas no [README do servidor](mcp_server/README.md).
- [skills/google-flow/SKILL.md](skills/google-flow/SKILL.md): as regras que o agente segue.
- [FINDINGS.md](FINDINGS.md): como o Flow funciona por dentro (chamadas, custos, reCAPTCHA).
- [FINDINGS-muse.md](FINDINGS-muse.md): como o Muse funciona por dentro (telas, cota, Drive).
- [ROADMAP.md](ROADMAP.md): decisões e próximos passos.

## Login e privacidade

Você faz login **uma vez**, num Edge normal: `flow_login` para o Google e `muse_login` para a
conta Meta (mesmo perfil). Depois tudo roda invisível. Os cookies ficam só na sua máquina; o MCP não digita senha nem contorna verificação.

## Créditos

Inspirado na ideia de [nano-banana-pro-skill](https://github.com/gustavo-henriq/nano-banana-pro-skill),
de Gustavo Henrique. Nenhum código de lá foi copiado; aqui tudo é escrito do zero sob MIT.
