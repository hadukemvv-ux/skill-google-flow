# Teste curto no PC

Teste da skill google-flow 2.10.0 neste PC (Windows), a partir da branch `claude/plano-google-inteiro`. Não faça merge, não instale nada, não rode `install`. Trabalhe sozinho, sem agentes paralelos. Não gaste crédito do Flow nem crédito pago.

Gasto que a pessoa autorizou ao colar este pedido: 1 vídeo de 3 s no Google Vids (3 segundos do saldo do mês) e 1 imagem no Antigravity (o Google não mostra quanto gasta). Os outros passos não gastam nada.

```powershell
$dir = "$HOME\Documents\teste-google-flow-2-10"
if (!(Test-Path $dir)) { git clone -b claude/plano-google-inteiro https://github.com/hadukemvv-ux/skill-google-flow $dir }
cd $dir
$py = "$HOME\.google-flow-mcp\venv-npx\Scripts\python.exe"
$env:GOOGLE_FLOW_MCP_PREVIA_VIDEO = "0"
$env:PYTHONUTF8 = "1"
git log -1 --format=%h
& $py -B scripts/comparar_instalacao.py origin/main
& $py -B -m unittest tests/test_menu.py tests/test_vids_video.py tests/test_celular.py
& $py -B scripts/teste_real.py menu
& $py -B scripts/teste_real.py tela-video
& $py -B scripts/teste_real.py tela-vids
& $py -B scripts/teste_real.py vids
& $py -B scripts/teste_real.py agy
```

Regras:

1. Rode um comando de cada vez, com limite de pelo menos 20 minutos. Se `$py` não existir ou a pasta já tiver mudança local, pare e avise. Não apague nada.
2. `comparar_instalacao` diz o que no computador está diferente do GitHub. Copie a lista inteira no relato, sem mexer nos arquivos.
3. Se os testes falharem, pare antes de `tela-video`.
4. Se `tela-vids` disser que falta um botão, não rode `vids`. Chame `vids_inspecionar` no documento criado, com painel `video`, e anote os nomes dos botões.
5. `vids` já vem no plano e segue sem código. `agy` responde "Falta o ok da pessoa no chat" com um código. Se a mensagem disser que é uma exceção à regra de subagentes dela, pergunte exatamente isso, porque este pedido não vale como resposta. Libere com `& $py -B scripts/teste_real.py ok CODIGO "..."`, usando as palavras dela, e repita o mesmo passo uma vez. Se a janela de aprovação abrir, quem clica é a pessoa.
6. Se o Antigravity não estiver instalado ou sem login, anote e siga. Não instale.
7. Nunca gere duas vezes. Com `enviado: "sim"` ou `"incerto"`, abra o documento ou a conversa e confira.
8. No fim, conte em poucas linhas: o que passou, o que parou e a mensagem de erro completa, o texto do menu, o tamanho dos arquivos e a leitura do Antigravity antes e depois. Diga se alguma tela falou em crédito, compra ou upgrade.
