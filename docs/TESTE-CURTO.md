# Teste curto no PC

Vídeo do Flow em 360p com ampliação, e as vozes do Vids. A partir da branch `claude/flow-360-e-vozes`, numa pasta de teste. Não faça merge e não instale esta branch. Trabalhe sozinho, sem agentes paralelos.

| Passo | O que faz | Gasta |
|---|---|---|
| `vozes` | lista as vozes brasileiras do Vids | nada, cria 1 documento no Drive |
| `flow-custo` | lê o preço de 3 s em 360p e o saldo | nada |
| `flow-360` | 1 vídeo de 3 s em 360p | 3 créditos do Flow, no máximo |
| `ampliar-tela` | abre o vídeo e lê as opções de ampliar | nada |
| `ampliar` | amplia para 1080p e baixa | nada, segundo a ajuda do Google |

```powershell
$dir = "$HOME\Documents\teste-google-flow-2-11"
cd $dir
git fetch origin claude/flow-360-e-vozes
git checkout claude/flow-360-e-vozes
git pull --ff-only
$py = "$HOME\.google-flow-mcp\venv-npx\Scripts\python.exe"
$env:PYTHONUTF8 = "1"
git log -1 --format=%h
& $py -B scripts/teste_real.py vozes
& $py -B scripts/teste_real.py flow-custo
& $py -B scripts/teste_real.py flow-360
& $py -B scripts/teste_real.py ampliar-tela
& $py -B scripts/teste_real.py ampliar
```

Regras:

1. Rode um comando de cada vez, com limite de pelo menos 15 minutos, e leia a saída antes do próximo.
2. Só rode `flow-360` se `flow-custo` mostrar `credits_cost` 3. Outro valor, ou erro: pare.
3. `flow-360` roda uma vez só. O teto de 3 créditos fica guardado, e uma segunda chamada é recusada. Não troque o teto nem gere por outro caminho.
4. Se `flow-360` pedir o ok no chat, rode `& $py -B scripts/teste_real.py ok CODIGO "PALAVRAS DA PESSOA"` com as palavras dela e repita `flow-360`.
5. Só rode `ampliar` se `ampliar-tela` não mostrar crédito nem oferta de plano.
6. Se um passo falhar, copie a resposta inteira e siga só com os que não gastam. Não conserte o código.
7. No fim diga: preço lido, créditos antes e depois, se gerou, se ampliou, resolução do arquivo, tempos e `chamadas_do_envio`. Não avalie a qualidade.
