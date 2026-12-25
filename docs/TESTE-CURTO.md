# Teste curto no PC

Teste curto da skill google-flow 2.8.0 neste PC (Windows). Não faça merge, não instale nada, não rode `install`, não gaste crédito pago. Trabalhe sozinho, sem agentes paralelos.
Gasto autorizado: 4 imagens da franquia do Gemini, em 2 aprovações (recorte e lote). A janela de aprovação é só da pessoa: nunca clique por ela. Vence em 10 minutos.

No PowerShell:

```powershell

$dir = "$HOME\Documents\teste-google-flow"
if (Test-Path $dir) { git -C $dir fetch origin; git -C $dir status --short --branch } else { git clone -b claude/novidades-google-dez-2026 https://github.com/hadukemvv-ux/skill-google-flow $dir }
git -C $dir pull --ff-only
cd $dir
$py = "$HOME\.google-flow-mcp\venv-npx\Scripts\python.exe"
$env:GOOGLE_FLOW_MCP_PREVIA_VIDEO = "0"
git log -1 --format=%h
$env:PYTHONPATH = "tests"
& $py -B -m unittest tests/test_novidades.py tests/test_gemini_recuperacao.py
& $py -B scripts/teste_real.py telas
& $py -B scripts/teste_real.py recorte
& $py -B scripts/teste_real.py lote

```

Regras:

1. Se a pasta tiver mudança local ou o pull recusar, não apague nem descarte nada: clone em "$HOME\Documents\teste-google-flow-2" e siga lá. Se $py não existir, pare.
2. Se os testes falharem, pare antes do recorte.
3. Antes de recorte e de lote, avise a pessoa que a janela vai abrir e rode o comando com limite de tempo de pelo menos 15 minutos, um de cada vez.
4. Passa se recorte traz 1 arquivo com transparencia_real true, e lote traz 3 arquivos com nomes diferentes, sem recuperação.
5. Se gerou e não baixou, não gere de novo: & $py -B scripts/teste_real.py recuperar LINK_DO_CHAT (o link vem na mensagem de erro).
6. Se o login do Google expirou, pare e avise: quem entra é a pessoa.
7. No fim, escreva aqui: resultado de cada passo, mensagens de erro completas, nomes dos arquivos, tamanho das imagens e se a saída de telas trouxe algo em `faltando`.
