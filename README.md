# skill-google-flow

Um lugar só para dirigir as ferramentas de IA do Google — **Gemini** (Nano Banana Pro)
e **Google Flow** (imagem, edição e vídeo) — a partir de um agente como o Claude, por MCP.
Sem chave de API: usa a sua própria sessão do Google.

> ⭐ Se isso te for útil, deixa uma estrela — é o que ajuda o projeto a crescer.

Autor: **Hadukem** ([@hadukemv](https://twitter.com/hadukemv)) · Licença: [MIT](LICENSE)

> ⚠️ Uso **não oficial**. Dirige endpoints internos do Google com a sua sessão, pode quebrar
> quando o Google mudar o site, e gasta a cota do seu próprio plano. Use só na sua conta e
> dentro dos termos do Google. Não é afiliado ao Google nem à Anthropic.

## O que já funciona

| Recurso | Gemini | Google Flow |
|---|---|---|
| Gerar imagem | ✅ | ✅ (grátis no plano PRO) |
| Editar imagem por texto | — | ✅ |
| Gerar vídeo | ✅ (~360 créditos) | ✅ (Veo 3.1 Lite = 10 créditos) |
| Ler a cota | ✅ | ✅ |
| Automação por script puro | ✅ | ❌ (geração exige navegador real — reCAPTCHA) |

Comparando: o Flow é **muito** mais barato para vídeo (10 vs 360) e faz imagem de graça;
o Gemini é o que dá para automatizar sem navegador. A ideia do projeto é juntar os dois
atrás de uma interface só.

## Como está o projeto

Fase de **investigação e protótipo**. O que existe hoje:

- [skills/google-flow/SKILL.md](skills/google-flow/SKILL.md) — a skill: ensina um agente (ex.: Claude) a operar o Flow pelo navegador (gerar imagem, editar, animar vídeo, ver cota).
- [FINDINGS.md](FINDINGS.md) — como o Flow funciona por dentro: chamadas internas, custos e o bloqueio de reCAPTCHA.
- [tools/capture-hook.js](tools/capture-hook.js) — snippet de console usado para mapear as chamadas do Flow.

- [mcp_server/](mcp_server/) — **servidor MCP do Flow** (funcionando): `flow_login`, `flow_quota`
  e `flow_generate_image`. Roda sem janela, com um perfil próprio do Edge. Instruções no
  [README do servidor](mcp_server/README.md).

Próximos passos: edição de imagem e vídeo no MCP do Flow, e as ferramentas do Gemini.

## Autenticação (planejado)

Login **uma vez** numa janela de navegador do próprio tool (perfil dedicado, Playwright);
depois roda invisível. Os cookies ficam só na sua máquina, com permissão restrita, e nunca
saem dela.

## Créditos

Inspirado na ideia de [nano-banana-pro-skill](https://github.com/gustavo-henriq/nano-banana-pro-skill),
de Gustavo Henrique. Nenhum código daquele repositório foi copiado (ele é "All rights reserved");
aqui tudo é escrito do zero sob licença MIT.
