# skill-google-flow

Pesquisa para uma skill/MCP que concentre as ferramentas de IA do Google (Flow: imagem,
edição, vídeo; depois música e outras) num só lugar, automatizável por agentes.

Status: **investigação**. Ainda não há código de geração.

- [FINDINGS.md](FINDINGS.md) — o que o Flow faz, quais chamadas internas usa, custos e o bloqueio de reCAPTCHA.
- [tools/capture-hook.js](tools/capture-hook.js) — snippet para colar no console do Flow e registrar
  as chamadas `batchexecute` (com cookies, XSRF e reCAPTCHA mascarados), usado nesta investigação.

## Conclusão curta

- Imagem e edição: grátis no plano PRO, chamada `ogiZ0b`.
- Vídeo: `eb1hJf` (assíncrono) + `jwpduf` (status); Veo 3.1 Lite custa 10 créditos.
- Saldo: `nzlxg`.
- **Toda geração exige token reCAPTCHA criado pela página**, então gerar precisa de um navegador
  real e logado (Playwright com perfil persistente). Leitura pode ser headless.

Inspirado na ideia de [nano-banana-pro-skill](https://github.com/gustavo-henriq/nano-banana-pro-skill)
(nenhum código copiado; aquele repositório é "All rights reserved").

Uso não oficial, apenas na própria conta e dentro dos termos do Google.
