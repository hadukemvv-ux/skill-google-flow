# Teste curto no PC

A partir da branch `claude/organizacao`, numa pasta de teste. Não faça merge e não instale esta branch. Trabalhe sozinho, sem agentes paralelos.

```powershell
cd "$HOME\Documents\teste-google-flow-2-11"
git fetch origin claude/organizacao
git checkout claude/organizacao
git pull --ff-only
$py = "$HOME\.google-flow-mcp\venv-npx\Scripts\python.exe"
$env:PYTHONUTF8 = "1"
git log -1 --format=%h
```

Cada passo é `& $py -B scripts/teste_real.py PASSO`, menos os da parte 3, que usam `scripts/teste_organizacao.py PASSO`.

| Parte | Passo | O que faz | Gasta |
|---|---|---|---|
| 1 | `flow-precos` | lê no painel o preço de 3, 5 e 8 s em 360p e 720p | nada |
| 1 | `flow-custo` | lê o preço de 3 s em 360p e o saldo | nada |
| 1 | `flow-360` | 1 vídeo de 3 s em 360p. Só se o preço lido for 3 | 3 créditos do Flow, no máximo |
| 1 | `ampliar-tela` e `ampliar` | amplia para 1080p, ou 720p se o Flow só oferecer isso, e baixa. Só depois do `flow-360` | nada, segundo a ajuda do Google |
| 2 | `gem-video-curto` | a mesma cena, 5 s, pedida numa frase simples | 1 vídeo do Gemini |
| 2 | `gem-editar` | uma mudança no vídeo. Só se o anterior baixou | 1 vídeo do Gemini |
| 3 | `flow` | cria 1 projeto de teste no Flow, com nome | nada |
| 3 | `tela-organizar` (em `teste_real.py`) | lê os menus, sem clicar em mover. Cria 1 documento em branco | nada |
| 4 | `cota` | lê a janela de uso do Gemini | nada |

**Rodada de 30/12/2026, só leitura e organização:** as partes 1 e 2 já foram feitas e não se repetem. Rode:

- `teste_real.py gem-diagnostico LINK...`: lê a tela de Criar vídeo e as conversas de vídeo que falharam e que saíram. Não escreve nem envia.
- `teste_real.py gem-video-final`: 1 vídeo curto no Gemini, o terceiro e último do teto. Uma vez só. A skill pode pedir "tente novamente" uma vez, dentro do mesmo pedido. Se falhar, copie `error`, `tipo` e `diagnostico` inteiros.
- `teste_organizacao.py nome`: põe o nome no projeto de teste que o passo `flow` criou. Não cria outro.

Regras:

1. Um comando de cada vez, com limite de pelo menos 15 minutos. Leia a saída antes do próximo.
2. Gemini: teto de 3 vídeos e 5 imagens enviados no total, contando os que já saíram, sem crédito pago. Uma recusa conta como envio. Recusou: guarde o texto e não mande mais vídeo.
3. Resposta com `status: "pending"`: guarde `tela_diz`, siga para a parte 3 e rode `recuperar LINK_DO_CHAT` no fim. Ele só baixa.
4. Só rode `flow-360` se `flow-custo` mostrar `credits_cost` 3. Outro valor, ou erro: pare o Flow. Ele roda uma vez só, e o teto de 3 créditos fica guardado. Não troque o teto nem gere por outro caminho.
   `flow-precos` em 360p deve dar 3, 5 e 8 créditos, e em 720p 9, 15 e 24. Copie a tabela inteira, com a posição da barra.
5. Só rode `ampliar` se `ampliar-tela` não mostrar crédito nem oferta de plano.
6. Se um passo pedir o ok no chat, rode `ok CODIGO "PALAVRAS DA PESSOA"` com as palavras dela e repita o passo.
7. Não mexa em conversa, projeto ou documento que já existia. Não mova, não renomeie e não apague nada dela.
8. Um passo falhou: copie a resposta inteira e siga com os que não dependem dele. Não conserte o código.
9. No fim diga, por passo: enviou, gerou, baixou, tempos, dimensões, preço lido, créditos e janela de uso antes e depois, e os nomes do que foi criado. Não avalie a qualidade.
