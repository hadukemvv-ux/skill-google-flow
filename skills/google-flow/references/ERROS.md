# Quando dá erro

Toda falha das ferramentas de geração volta com `tipo`, `enviado` e `o_que_fazer`. Leia `enviado` primeiro.

- `não`: nada saiu do computador. Corrija e repita.
- `sim`: o serviço já recebeu. Só recupere o arquivo. Gerar de novo gasta duas vezes.
- `incerto`: confira o histórico antes de qualquer nova tentativa.

| Tipo | Enviado | O que significa | O que fazer |
|---|---|---|---|
| Falta o ok no chat | não | Modo celular: este envio gasta crédito ou não tem preço conhecido. | Mostre à pessoa serviço, quantidade e gasto e pergunte se pode. Com a resposta dela, chame google_ok com o código e as palavras dela, e repita a mesma chamada sem mudar nada. Nunca responda por ela. |
| Envios parados | não | A pessoa mandou parar tudo. | Não envie nada. Só ela manda voltar. Aí chame google_aprovacao com acao=voltar. |
| Enviado e não baixado | sim | O Gemini gerou, mas o arquivo não chegou. | Chame gemini_recuperar com o chat_url da mensagem. Só baixa. Se vier `faltam`, o chat mostra menos imagens que o pedido: avise a pessoa. Não gere de novo. |
| Prolongamento refeito pelo Flow | sim | Dividir a cena fez o Flow refazer o Prolongar, que gasta créditos. | Pare e confira a cena no Flow com a pessoa. Não divida de novo. |
| Flow em pausa | sim | O Google freou os envios desta conta no Flow por um tempo. | Pare todos os envios no Flow, inclusive imagem, por pelo menos 1 hora. Confira o saldo com google_quota. Não tente de novo nem por outro caminho. |
| Ainda em produção | sim | O pedido foi aceito e pode terminar sozinho. No Flow os créditos já saíram. | Espere alguns minutos e chame flow_download_video com o item_id da mensagem, ou sem argumentos se ele não veio, ou gemini_recuperar se foi no Gemini. Imagem do Flow aparece no projeto dele. Não gere de novo. |
| Vídeo ainda sem player | sim | O vídeo já foi pedido e a página dele ainda não mostra o arquivo. | Espere alguns minutos e chame flow_download_video com o mesmo item_id. Não gere de novo. |
| Arquivo pronto, download falhou | sim | A mídia existe no serviço ou já está na pasta. Só a cópia ou a emenda falhou. | Tente só baixar: flow_download_video no Flow, gemini_recuperar no Gemini, a Biblioteca no Muse. Emenda se refaz com video_compose, sem gerar. |
| Aprovação vencida ou fechada | não | A janela de aprovação fechou sem um sim. | Avise a pessoa e ofereça aprovar pelo chat: se ela quiser, chame google_aprovacao com acao=chat e as palavras dela. Senão, peça de novo quando ela estiver no computador. Nunca clique por ela. |
| Projeto não definido | não | Toda geração precisa de uma pasta de projeto. | Pergunte o projeto se houver dúvida, chame pasta_projeto(nome="...") e repita o mesmo pedido. |
| Teto local atingido | não | O limite que a pessoa definiu na central não cobre este envio. | Mostre o limite e pare. Só a pessoa muda o teto, no chat com google_limite e as palavras dela, ou em google_central. Não troque de lote nem de serviço para contornar. |
| Sem login | não | A sessão do site expirou no perfil dedicado do Edge. | Chame flow_login (ou muse_login). A pessoa entra e fecha a janela. Depois repita o pedido. |
| Franquia ou cota no fim | não | Falta cota, ou a leitura do saldo falhou. | Chame google_quota, mostre quando renova e ofereça esperar ou outro serviço. Não troque sozinho. |
| Excedente pago | não | A cobrança extra do Gemini está ligada ou não pôde ser lida. | Pare. A pessoa desliga a utilização adicional em gemini.google.com/usage. |
| Custo inesperado | não | O preço na tela não é o esperado, ou não apareceu. | Mostre o preço e pergunte. Não aumente max_credits por conta própria. |
| Arquivo não encontrado | não | O caminho informado não existe neste computador. | Confira o caminho absoluto com a pessoa ou em google_criacoes. Não gere sem a foto dela. |
| Publicação não confirmada | incerto | O vídeo pode já estar no YouTube. | Não publique de novo. Abra o YouTube Studio com a pessoa e veja se o vídeo está lá. |
| Arquivo não subiu | não | A referência não chegou inteira ao Gemini, então nada foi enviado. | Confira a internet e o tamanho do arquivo e repita o pedido. |
| Comando vago | não | Faltam detalhes, ou o pedido faria o modelo inventar. | Complete os campos citados com o que a pessoa disse. Pergunte o que não souber, numa mensagem só. Repita o pedido. |
| Texto alterado na tela | não | O texto na página ficou diferente do aprovado. | Encurte o comando, tire quebras de linha e peça uma nova aprovação. |
| Edge ausente | não | O navegador que a skill usa não está instalado. | Avise a pessoa. Não instale nem use outro navegador. |
| Dados locais bloqueados | não | O arquivo de fila ou de estado não pôde ser lido. | Não apague nada em ~/.google-flow-mcp. Feche os outros chats que usam a skill e tente de novo. |
| Prolongar impede o conserto | não | Dividir este vídeo faria o Flow cobrar o prolongamento de novo. | Corte o trecho no video_compose, sem custo, ou conserte uma versão sem Prolongar. |
| Marcação sem objeto | não | O Flow não achou objeto no ponto marcado. | Mova o ponto para o centro do objeto, ou use só instruction descrevendo o que mudar. |
| Aprovação dentro do Muse | incerto | O muse.ai espera um clique da pessoa. | Peça que ela aprove no muse.ai. Nunca aprove por ela. Depois confira a conversa antes de repetir. |
| Vídeo perdido no Gemini | sim | Passou muito tempo e o chat não tem vídeo. | Mostre o link do chat à pessoa. Só ela decide se gera de novo, porque gasta cota outra vez. |
| Sem pendência | incerto | Não há arquivo pronto para baixar aqui. | Confira flow_queue ou gemini_recuperar(listar=true). Espere alguns minutos se o pedido é recente. |
| Perfil ocupado | não | Outro chat está usando o mesmo Edge dedicado. | Espere a outra tarefa terminar. Não abra outro navegador nem encerre processos. |
| Botão mudou no site | não | O Google mudou a tela, ou a página carregou pela metade. | Chame google_conferir_tela para ver o que falta. Se repetir, avise a pessoa e registre o nome do botão. Não insista. |
| Antigravity sem imagem | sim | O pedido chegou e pode ter gasto cota, mas não existe imagem para baixar. | Conte à pessoa o motivo citado. Não repita e não contorne a regra dela. Ofereça o Gemini ou o Flow. |
| Falha passageira do Gemini | sim | O Gemini tropeçou sozinho. Isso vai e volta no lado do Google e não acusa o texto nem a cota. | A skill já pediu uma vez, na mesma conversa, para tentar de novo. Não repita sozinho e não reescreva o pedido por causa disso. Conte à pessoa e ofereça o Google Vids (google_onde_criar), ou o mesmo pedido no Gemini depois de 10 minutos, só com o ok dela. |
| Vídeo do Gemini em pausa | não | O Gemini falhou há pouco e a skill espera 10 minutos antes de outro vídeo nele. | Diga à pessoa e ofereça o Google Vids com o saldo de google_onde_criar. Imagem no Gemini segue normal. |
| Recusa do serviço | incerto | O serviço recusou ou respondeu sem mídia. | Leia a resposta citada e confira o histórico no site. Mude o pedido com a pessoa antes de uma nova tentativa. |
| Ampliação parada | não | Este vídeo não entra na ampliação gratuita do Flow. | Conte o motivo à pessoa. Só vídeo gerado em 360p e de até 10 s amplia sem crédito. Não tente outro caminho que gaste. |
| Entrada fora do permitido | não | Um valor está fora das opções aceitas. | Troque pelo valor listado na mensagem e repita. |
| Falha sem classificação | incerto | Não deu para saber se o pedido saiu. | Confira antes de repetir: flow_queue no Flow, gemini_recuperar(listar=true) no Gemini, o histórico no site nos demais. |

Esta página é gerada de `mcp_server/erros.py` com `python scripts/guia_erros.py`. Edite lá.
