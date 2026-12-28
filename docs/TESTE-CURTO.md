# Teste curto no PC

Teste da skill google-flow 2.11.0 neste PC (Windows), a partir da branch `claude/mais-motores-google`. Não faça merge, não instale nada, não rode `install`. Trabalhe sozinho, sem agentes paralelos. Não gaste crédito do Flow, do Flow Music nem crédito pago.

| Passo | O que faz | Gasta |
|---|---|---|
| `menu-som` | menu de narração e música | nada |
| `ler` | anota os nomes reais dos botões | nada, cria um documento em branco no Drive |
| `tela-musica` | preenche a música e para | nada, cria um documento |
| `narracao` | 1 narração curta | nada, sem limite no plano |
| `musica` | 1 clipe de 30 s | 1 dos 50 do mês no Vids |
| `imagem-vids` | 1 imagem no documento | 1 das 30 do mês no Vids |
| `baixar-musica` | baixa uma música que já existe no Flow Music | nada |

```powershell
$dir = "$HOME\Documents\teste-google-flow-2-11"
if (!(Test-Path $dir)) { git clone -b claude/mais-motores-google https://github.com/hadukemvv-ux/skill-google-flow $dir }
cd $dir
$py = "$HOME\.google-flow-mcp\venv-npx\Scripts\python.exe"
$env:PYTHONUTF8 = "1"
git log -1 --format=%h
& $py -B -m unittest tests/test_menu.py tests/test_vids_som.py tests/test_gemini_recuperacao.py
& $py -B scripts/teste_real.py menu-som
& $py -B scripts/teste_real.py ler
& $py -B scripts/teste_real.py tela-musica
& $py -B scripts/teste_real.py narracao
& $py -B scripts/teste_real.py musica
& $py -B scripts/teste_real.py imagem-vids
& $py -B scripts/teste_real.py baixar-musica
```

Regras:

1. Rode um comando de cada vez, com limite de pelo menos 20 minutos. Se `$py` não existir ou a pasta já tiver mudança local, pare e avise. Não apague nada.
2. Copie a saída inteira de `ler`: ela mostra se os nomes que o código procura existem na tela.
3. Se um passo disser que falta um botão, nada foi enviado. Anote a mensagem e siga para o próximo motor. Não conserte o código.
4. Se `tela-musica` falhar, não rode `musica`.
5. Se a biblioteca do Flow Music estiver vazia, pule `baixar-musica`. Não crie música lá.
6. Nunca gere duas vezes. Com `enviado: "sim"` ou `"incerto"`, abra o documento e confira.
7. No fim, diga para cada motor só se enviou, gerou e baixou, com o tamanho e a duração do arquivo e a mensagem de erro completa. Não avalie a qualidade. Diga se alguma tela falou em crédito, compra ou upgrade.
