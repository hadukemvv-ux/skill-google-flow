# Teste curto no PC

Teste da skill google-flow 2.11.0 neste PC (Windows), a partir da branch `claude/mais-motores-google`. Não faça merge, não instale nada, não rode `install`. Trabalhe sozinho, sem agentes paralelos. Não gaste crédito do Flow, do Flow Music nem crédito pago.

| Passo | O que faz | Gasta |
|---|---|---|
| `gratis` | confere a rede e os botões de Flow, Gemini, Vids e Flow Music, preenche os três painéis do Vids sem gerar e baixa uma música que já existe | nada, cria 4 documentos no Drive |
| `gera` | 1 narração, 1 música de 30 s e 1 imagem no Vids, só do que passou em `gratis` | 1 das 50 músicas e 1 das 30 imagens do mês. Narração não tem limite |

```powershell
$dir = "$HOME\Documents\teste-google-flow-2-11"
if (!(Test-Path $dir)) { git clone -b claude/mais-motores-google https://github.com/hadukemvv-ux/skill-google-flow $dir }
cd $dir
git pull --ff-only
$py = "$HOME\.google-flow-mcp\venv-npx\Scripts\python.exe"
$env:PYTHONUTF8 = "1"
git log -1 --format=%h
& $py -B scripts/teste_real.py gratis
& $py -B scripts/teste_real.py gera
```

Regras:

1. Os testes automáticos já passaram no Windows pelo GitHub. Não precisa repetir aqui. Se `$py` não existir ou a pasta tiver mudança local, pare e avise. Não apague nada.
2. Rode um comando de cada vez, com limite de pelo menos 30 minutos. Leia a saída de `gratis` antes de `gera`.
3. Se alguma tela falar em crédito, compra ou upgrade, não rode `gera`.
4. `gera` só envia cada item uma vez, mesmo se for chamado de novo. Não apague o registro dele e não gere por outro caminho.
5. Se um passo falhar, a resposta traz `tela` com os botões que ela viu. Copie inteira e siga. Não conserte o código.
6. No fim copie a saída inteira dos dois comandos e diga, por motor: enviou, gerou, baixou, tamanho, duração, `baixado_por` e `tempos_s`. Não avalie a qualidade.
