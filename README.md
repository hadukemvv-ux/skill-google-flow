# skill-google-flow

Dirija o **Google Flow** e o **Gemini** (imagem, edição, vídeo, voz) a partir do Claude ou de
qualquer agente que fale MCP, com a sua própria conta Google. Aproveita as **duas cotas** da
mesma assinatura e obriga o agente a escrever comandos refinados antes de gastar.

> ⭐ Se isso te for útil, deixa uma estrela.

Autor: **Hadukem** ([@hadukemv](https://twitter.com/hadukemv)) · Licença: [MIT](LICENSE)

> ⚠️ Uso **não oficial**. Dirige o site com a sua sessão, pode quebrar quando o Google mudar
> algo e gasta a cota do seu plano. Use só na sua conta. Não é afiliado ao Google nem à Anthropic.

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

## Conteúdo

- [mcp_server/](mcp_server/): o servidor MCP (Edge invisível num perfil próprio). Instalação e
  ferramentas no [README do servidor](mcp_server/README.md).
- [skills/google-flow/SKILL.md](skills/google-flow/SKILL.md): as regras que o agente segue.
- [FINDINGS.md](FINDINGS.md): como o Flow funciona por dentro (chamadas, custos, reCAPTCHA).
- [ROADMAP.md](ROADMAP.md): decisões e próximos passos.

## Login e privacidade

Você faz login **uma vez**, num Edge normal aberto pelo `flow_login`. Depois tudo roda
invisível. Os cookies ficam só na sua máquina; o MCP não digita senha nem contorna verificação.

## Créditos

Inspirado na ideia de [nano-banana-pro-skill](https://github.com/gustavo-henriq/nano-banana-pro-skill),
de Gustavo Henrique. Nenhum código de lá foi copiado; aqui tudo é escrito do zero sob MIT.
