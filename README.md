# skill-google-flow

Um lugar só para dirigir as ferramentas de IA do Google — **Gemini** e **Google Flow**
(imagem, edição, vídeo, voz) — a partir de qualquer agente que fale MCP, como o Claude.
Sem chave de API: usa a sua própria sessão do Google, e aproveita as **duas cotas** da mesma
assinatura. O agente é obrigado a escrever comandos refinados antes de gerar.

> ⭐ Se isso te for útil, deixa uma estrela — é o que ajuda o projeto a crescer.

Autor: **Hadukem** ([@hadukemv](https://twitter.com/hadukemv)) · Licença: [MIT](LICENSE)

> ⚠️ Uso **não oficial**. Dirige endpoints internos do Google com a sua sessão, pode quebrar
> quando o Google mudar o site, e gasta a cota do seu próprio plano. Use só na sua conta e
> dentro dos termos do Google. Não é afiliado ao Google nem à Anthropic.

## O que já funciona

| Recurso | Gemini | Google Flow |
|---|---|---|
| Gerar imagem (com suas fotos de referência) | ✅ | ✅ grátis no plano PRO, até 8 em paralelo |
| Editar imagem (comentando em cima do objeto) | — | ✅ grátis |
| Gerar vídeo a partir de uma imagem | ✅ Gemini Omni, usa a cota do Gemini | ✅ Omni 1.2 Flash, 24 créditos (Veo 3.1 Lite, 10) |
| Vídeo entre imagem inicial e final (Frames) | — | ✅ 24 créditos |
| Vídeo com locução ou fala (15 vozes) | — | ✅ 24 créditos |
| Prolongar um vídeo (3–10 s, com continuidade) | — | ✅ 3 créditos por segundo |
| Editar um vídeo por texto (noite, fundo, luz) | — | ✅ 24 créditos |
| Ler a cota | ✅ janelas de uso (5 h e semanal) | ✅ créditos |
| Montagem final (transições, legendas, música) | ffmpeg local, grátis | ffmpeg local, grátis |

`google_quota` mostra as duas cotas lado a lado, e `google_generate_video` escolhe onde gerar:
primeiro a cota do Gemini (que repõe a cada ~5 h), depois os créditos do Flow.

## O que tem aqui

- [mcp_server/](mcp_server/) — **o servidor MCP** (23 ferramentas). Roda com um Edge invisível
  num perfil próprio. Instalação e lista de ferramentas no [README do servidor](mcp_server/README.md).
- [skills/google-flow/SKILL.md](skills/google-flow/SKILL.md) — a skill: as regras de uso para o
  agente (referências, comandos refinados, custos) e como dirigir o site sem o MCP.
- [FINDINGS.md](FINDINGS.md) — como o Flow e o Gemini funcionam por dentro: chamadas internas,
  custos medidos e o reCAPTCHA.
- [tools/capture-hook.js](tools/capture-hook.js) — snippet de console usado para mapear as chamadas do Flow.

Próximos passos e decisões: veja o [ROADMAP](ROADMAP.md).

## Login

Você faz login **uma vez**, num Edge normal aberto pelo `flow_login`, no perfil do próprio MCP.
Depois tudo roda invisível. Um login vale para o Flow e o Gemini. Os cookies ficam só na sua
máquina e nunca saem dela; o MCP não digita senha nem contorna nenhuma verificação.

## Créditos

Inspirado na ideia de [nano-banana-pro-skill](https://github.com/gustavo-henriq/nano-banana-pro-skill),
de Gustavo Henrique. Nenhum código daquele repositório foi copiado (ele é "All rights reserved");
aqui tudo é escrito do zero sob licença MIT.
