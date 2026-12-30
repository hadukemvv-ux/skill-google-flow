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
| 1 | `recuperar LINK_DO_CHAT` | tenta baixar o vídeo do Gemini já enviado | nada |
| 1 | `gem-editar` e `gem-prolongar` | uma mudança no vídeo, e mais 5 s. Só se o `recuperar` baixou | 1 vídeo do Gemini cada |
| 2 | `flow-custo` | lê o preço de 3 s em 360p e o saldo | nada |
| 2 | `flow-360` | 1 vídeo de 3 s em 360p | 3 créditos do Flow, no máximo |
| 2 | `ampliar-tela` | abre o vídeo e lê as opções de ampliar | nada |
| 2 | `ampliar` | amplia para 1080p e baixa | nada, segundo a ajuda do Google |
| 2 | `vozes` | lista as vozes brasileiras do Vids | nada, cria 1 documento no Drive |
| 3 | `contar`, `flow`, `vids`, `gemini` | cria 1 projeto de teste no Flow e 1 documento de teste no Vids, com nome | nada |
| 3 | `tela-organizar` (em `teste_real.py`) | lê os menus de renomear, caderno e mover. Cria 1 documento em branco | nada |
| 4 | `cota` | lê a janela de uso do Gemini | nada |

Regras:

1. Um comando de cada vez, com limite de pelo menos 15 minutos. Leia a saída antes do próximo.
2. Gemini: teto de 3 vídeos e 5 imagens enviados no total, contando os que já saíram, sem crédito pago. Uma recusa conta como envio. Recusou: guarde o texto e não mande mais vídeo.
3. `recuperar` com `status: "pending"`: guarde `tela_diz`, siga para a parte 2 e tente mais uma vez no fim.
4. Só rode `flow-360` se `flow-custo` mostrar `credits_cost` 3. Outro valor, ou erro: pare o Flow. Ele roda uma vez só, e o teto de 3 créditos fica guardado. Não troque o teto nem gere por outro caminho.
5. Só rode `ampliar` se `ampliar-tela` não mostrar crédito nem oferta de plano.
6. Se um passo pedir o ok no chat, rode `ok CODIGO "PALAVRAS DA PESSOA"` com as palavras dela e repita o passo.
7. Não mexa em conversa, projeto ou documento que já existia. Não mova, não renomeie e não apague nada dela.
8. Um passo falhou: copie a resposta inteira e siga com os que não dependem dele. Não conserte o código.
9. No fim diga, por passo: enviou, gerou, baixou, tempos, dimensões, preço lido, créditos e janela de uso antes e depois, e os nomes do que foi criado. Não avalie a qualidade.
