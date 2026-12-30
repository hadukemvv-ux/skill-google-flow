"""O que fazer depois de um erro. Diz se algo já saiu do computador, para ninguém gerar duas vezes.

A tabela abaixo também gera references/ERROS.md (python scripts/guia_erros.py).
"""
from __future__ import annotations

import re

NAO, SIM, INCERTO = "não", "sim", "incerto"
# (nome, trecho da mensagem, enviado, o que significa, o que fazer). A primeira linha que casar vale.
CASOS = (
    ("Falta o ok no chat", r"Falta o ok da pessoa no chat", NAO,
     "Modo celular: este envio gasta crédito ou não tem preço conhecido.",
     "Mostre à pessoa serviço, quantidade e gasto e pergunte se pode. Com a resposta dela, chame google_ok com o código e as palavras dela, e repita a mesma chamada sem mudar nada. Nunca responda por ela."),
    ("Envios parados", r"Envios parados pela pessoa", NAO,
     "A pessoa mandou parar tudo.",
     "Não envie nada. Só ela manda voltar. Aí chame google_aprovacao com acao=voltar."),
    ("Enviado e não baixado", r"JÁ FOI ENVIADO|já foi enviado", SIM,
     "O Gemini gerou, mas o arquivo não chegou.",
     "Chame gemini_recuperar com o chat_url da mensagem. Só baixa. Se vier `faltam`, o chat mostra menos imagens que o pedido: avise a pessoa. Não gere de novo."),
    ("Prolongamento refeito pelo Flow", r"começou a refazer um prolongamento", SIM,
     "Dividir a cena fez o Flow refazer o Prolongar, que gasta créditos.",
     "Pare e confira a cena no Flow com a pessoa. Não divida de novo."),
    ("Flow em pausa", r"atividade incomum ou pedidos rápidos", SIM,
     "O Google freou os envios desta conta no Flow por um tempo.",
     "Pare todos os envios no Flow, inclusive imagem, por pelo menos 1 hora. Confira o saldo com google_quota. Não tente de novo nem por outro caminho."),
    ("Ainda em produção", r"não ficou pront[oa] em|aceitou o pedido|ainda não apareceu no projeto|créditos debitados|Envio sem (confirmação|item_id)|Resposta eb1hJf inesperada|não entregou a mídia", SIM,
     "O pedido foi aceito e pode terminar sozinho. No Flow os créditos já saíram.",
     "Espere alguns minutos e chame flow_download_video com o item_id da mensagem, ou sem argumentos se ele não veio, ou gemini_recuperar se foi no Gemini. Imagem do Flow aparece no projeto dele. Não gere de novo."),
    ("Vídeo ainda sem player", r"Não achei o player do vídeo", SIM,
     "O vídeo já foi pedido e a página dele ainda não mostra o arquivo.",
     "Espere alguns minutos e chame flow_download_video com o mesmo item_id. Não gere de novo."),
    ("Arquivo pronto, download falhou", r"mas não consegui (baixar|emendar)|Falha ao baixar|sem vídeo MP4 válido|Download vazio|falhou ao emendar"
     r"|não confirmou o quadro salvo", SIM,
     "A mídia existe no serviço ou já está na pasta. Só a cópia ou a emenda falhou.",
     "Tente só baixar: flow_download_video no Flow, gemini_recuperar no Gemini, a Biblioteca no Muse. Emenda se refaz com video_compose, sem gerar."),
    ("Aprovação vencida ou fechada", r"prazo de \d+ minutos|sem aprovar|Sem confirmação local|janela de confirmação falhou", NAO,
     "A janela de aprovação fechou sem um sim.",
     "Avise a pessoa e ofereça aprovar pelo chat: se ela quiser, chame google_aprovacao com acao=chat e as palavras dela. Senão, peça de novo quando ela estiver no computador. Nunca clique por ela."),
    ("Projeto não definido", r"Projeto não definido", NAO,
     "Toda geração precisa de uma pasta de projeto.",
     "Pergunte o projeto se houver dúvida, chame pasta_projeto(nome=\"...\") e repita o mesmo pedido."),
    ("Teto local atingido", r"Teto (insuficiente|inválido|mudou|de créditos esgotado|de .*restam)|acima do teto|bloqueado|Teto já definido|Exige orçamento|Informe budget", NAO,
     "O limite que a pessoa definiu na central não cobre este envio.",
     "Mostre o limite e pare. Só a pessoa muda o teto, no chat com google_limite e as palavras dela, ou em google_central. Não troque de lote nem de serviço para contornar."),
    ("Sem login", r"[Nn]ão está logado|Perfil não configurado|rode a ferramenta de login|rode muse_login", NAO,
     "A sessão do site expirou no perfil dedicado do Edge.",
     "Chame flow_login (ou muse_login). A pessoa entra e fecha a janela. Depois repita o pedido."),
    ("Franquia ou cota no fim", r"[Cc]ota indisponível|Sem margem|limit reached|Saldo ou (ciclo|renovação)|Saldo insuficiente|Não consegui ler (o saldo|os limites|a utilização)", NAO,
     "Falta cota, ou a leitura do saldo falhou.",
     "Chame google_quota, mostre quando renova e ofereça esperar ou outro serviço. Não troque sozinho."),
    ("Excedente pago", r"[Ee]xcedente pago", NAO,
     "A cobrança extra do Gemini está ligada ou não pôde ser lida.",
     "Pare. A pessoa desliga a utilização adicional em gemini.google.com/usage."),
    ("Custo inesperado", r"custaria \d+ créditos|abortei para não gastar", NAO,
     "O preço na tela não é o esperado, ou não apareceu.",
     "Mostre o preço e pergunte. Não aumente max_credits por conta própria."),
    ("Arquivo não encontrado", r"(Referência|Arquivo|imagem_inicial) não encontrad[ao]|Referência sem arquivo", NAO,
     "O caminho informado não existe neste computador.",
     "Confira o caminho absoluto com a pessoa ou em google_criacoes. Não gere sem a foto dela."),
    ("Publicação não confirmada", r"Confira o YouTube Studio", INCERTO,
     "O vídeo pode já estar no YouTube.",
     "Não publique de novo. Abra o YouTube Studio com a pessoa e veja se o vídeo está lá."),
    ("Arquivo não subiu", r"não terminou de subir|não subiu ao Gemini", NAO,
     "A referência não chegou inteira ao Gemini, então nada foi enviado.",
     "Confira a internet e o tamanho do arquivo e repita o pedido."),
    ("Comando vago", r"impreciso\. Faltam|comentário vago|Campos desconhecidos|não descreva a aparência|câmera não pode mostrar|Pedido vago|Faltam campos", NAO,
     "Faltam detalhes, ou o pedido faria o modelo inventar.",
     "Complete os campos citados com o que a pessoa disse. Pergunte o que não souber, numa mensagem só. Repita o pedido."),
    ("Texto alterado na tela", r"Comando divergente|O editor mudou ou truncou|O comando mudou|Comando com caractere|Comando vazio", NAO,
     "O texto na página ficou diferente do aprovado.",
     "Encurte o comando, tire quebras de linha e peça uma nova aprovação."),
    ("Edge ausente", r"Microsoft Edge não encontrado", NAO, "O navegador que a skill usa não está instalado.",
     "Avise a pessoa. Não instale nem use outro navegador."),
    ("Dados locais bloqueados", r"Estado local indisponível", NAO, "O arquivo de fila ou de estado não pôde ser lido.",
     "Não apague nada em ~/.google-flow-mcp. Feche os outros chats que usam a skill e tente de novo."),
    ("Prolongar impede o conserto", r"tem um Prolongar ligado", NAO, "Dividir este vídeo faria o Flow cobrar o prolongamento de novo.",
     "Corte o trecho no video_compose, sem custo, ou conserte uma versão sem Prolongar."),
    ("Marcação sem objeto", r"não reconheceu nada nesse ponto", NAO, "O Flow não achou objeto no ponto marcado.",
     "Mova o ponto para o centro do objeto, ou use só instruction descrevendo o que mudar."),
    ("Aprovação dentro do Muse", r"Muse parou pedindo aprovação", INCERTO, "O muse.ai espera um clique da pessoa.",
     "Peça que ela aprove no muse.ai. Nunca aprove por ela. Depois confira a conversa antes de repetir."),
    ("Vídeo perdido no Gemini", r"pode ter se perdido no Gemini", SIM, "Passou muito tempo e o chat não tem vídeo.",
     "Mostre o link do chat à pessoa. Só ela decide se gera de novo, porque gasta cota outra vez."),
    ("Sem pendência", r"não está pendente neste orçamento|ainda não mostra imagem nem vídeo", INCERTO, "Não há arquivo pronto para baixar aqui.",
     "Confira flow_queue ou gemini_recuperar(listar=true). Espere alguns minutos se o pedido é recente."),
    ("Perfil ocupado", r"perfil do Edge está ocupado|Não consegui abrir o perfil", NAO,
     "Outro chat está usando o mesmo Edge dedicado.",
     "Espere a outra tarefa terminar. Não abra outro navegador nem encerre processos."),
    ("Botão mudou no site", r"não (ofereceu|mostrou|abriu|apareceu)|Não consegui (escolher|trocar|ler a duração)|Não achei|não aparece no seletor|não ficou disponível|não terminou de dividir|Não consegui (pôr|abrir uma conversa)|não abriu|não oferece|não carregou os botões"
     r"|Quantidade de imagens não confirmada|não está em x1", NAO,
     "O Google mudou a tela, ou a página carregou pela metade.",
     "Chame google_conferir_tela para ver o que falta. Se repetir, avise a pessoa e registre o nome do botão. Não insista."),
    ("Antigravity sem imagem", r"Antigravity respondeu sem criar imagem", SIM,
     "O pedido chegou e pode ter gasto cota, mas não existe imagem para baixar.",
     "Conte à pessoa o motivo citado. Não repita e não contorne a regra dela. Ofereça o Gemini ou o Flow."),
    ("Falha passageira do Gemini", r"Falha passageira no Gemini", SIM,
     "O Gemini tropeçou sozinho. Isso vai e volta no lado do Google e não acusa o texto nem a cota.",
     "A skill já pediu uma vez, na mesma conversa, para tentar de novo. Não repita sozinho e não reescreva o pedido por causa disso. Conte à pessoa e ofereça o Google Vids (google_onde_criar), ou o mesmo pedido no Gemini depois de 10 minutos, só com o ok dela."),
    ("Vídeo do Gemini em pausa", r"O vídeo do Gemini falhou no Google há", NAO,
     "O Gemini falhou há pouco e a skill espera 10 minutos antes de outro vídeo nele.",
     "Diga à pessoa e ofereça o Google Vids com o saldo de google_onde_criar. Imagem no Gemini segue normal."),
    ("Recusa do serviço", r"não gerou|Não reconheci imagem|pode ter sido recusada|não respondeu ao pedido", INCERTO,
     "O serviço recusou ou respondeu sem mídia.",
     "Leia a resposta citada e confira o histórico no site. Mude o pedido com a pessoa antes de uma nova tentativa."),
    ("Ampliação parada", r"[Aa] ampliação só é gratuita|O Flow só amplia|para ampliar \(", NAO,
     "Este vídeo não entra na ampliação gratuita do Flow.",
     "Conte o motivo à pessoa. Só vídeo gerado em 360p e de até 10 s amplia sem crédito. Não tente outro caminho que gaste."),
    ("Entrada fora do permitido", r"vai de \d+ a \d+|Informe o item_id|deve ser|deve ficar|inválid|só aceita|aceita de|Use uma destas|[Uu]se: |Opções: |Nada para editar|entre 0 e 1|pelo menos (1 s|uma imagem)|trechos de até|Informe o link|só vale para|Voz .* não encontrada", NAO,
     "Um valor está fora das opções aceitas.",
     "Troque pelo valor listado na mensagem e repita."),
)
PADRAO = ("Falha sem classificação", "", INCERTO, "Não deu para saber se o pedido saiu.",
          "Confira antes de repetir: flow_queue no Flow, gemini_recuperar(listar=true) no Gemini, o histórico no site nos demais.")


def explicar(mensagem: str, clicou: bool | None = None, recuperando: str = "") -> dict:
    """{'error', 'tipo', 'enviado', 'o_que_fazer'} for any message. Never raises.

    clicou: whether the browser had already pressed the button that sends. It beats the wording, because
    the same message ("não está logado") can come before or after the send.
    recuperando: SIM or INCERTO when the call only downloads something requested earlier. It never answers
    "não", because an agent would read that as leave to generate again."""
    r = _pela_mensagem(mensagem)
    if recuperando and r["tipo"] == "Recusa do serviço":  # there is no file to try again
        r["enviado"] = SIM
        return r
    if recuperando:
        if r["enviado"] != SIM:
            r["enviado"] = recuperando
            r["o_que_fazer"] += " Depois repita só o download. Não gere de novo."
        return r
    if clicou is False and r["enviado"] == INCERTO:
        r["enviado"] = NAO
    elif clicou and r["enviado"] == NAO:
        r["enviado"] = SIM
        r["o_que_fazer"] = "O pedido saiu antes desta falha. " + PADRAO[4]
    return r


def _pela_mensagem(mensagem: str) -> dict:
    texto = str(mensagem)
    for nome, padrao, enviado, _, acao in CASOS:
        if re.search(padrao, texto):
            if enviado != SIM and re.search(r"[Rr]eserva mantida|Não reenvie|pode ter sido enviado", texto):
                enviado = INCERTO
            return {"error": texto, "tipo": nome, "enviado": enviado, "o_que_fazer": acao}
    nome, _, enviado, _, acao = PADRAO
    if re.search(r"Nada (foi )?enviado|Nenhum envio", texto):
        enviado = NAO
    return {"error": texto, "tipo": nome, "enviado": enviado, "o_que_fazer": acao}


def guia() -> str:
    linhas = ["# Quando dá erro", "",
              "Toda falha das ferramentas de geração volta com `tipo`, `enviado` e `o_que_fazer`. Leia `enviado` primeiro.", "",
              "- `não`: nada saiu do computador. Corrija e repita.",
              "- `sim`: o serviço já recebeu. Só recupere o arquivo. Gerar de novo gasta duas vezes.",
              "- `incerto`: confira o histórico antes de qualquer nova tentativa.", "",
              "| Tipo | Enviado | O que significa | O que fazer |", "|---|---|---|---|"]
    linhas += [f"| {n} | {e} | {s} | {a} |" for n, _, e, s, a in CASOS]
    n, _, e, s, a = PADRAO
    linhas += [f"| {n} | {e} | {s} | {a} |", "",
               "Esta página é gerada de `mcp_server/erros.py` com `python scripts/guia_erros.py`. Edite lá.", ""]
    return "\n".join(linhas)
