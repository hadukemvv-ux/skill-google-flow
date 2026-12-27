# Central de produção Google Flow MCP 2.0

## Comece pela decisão

Para uma imagem ou um vídeo, vá direto a `google_onde_criar`: ele mostra no chat saldo, gasto e sugestão de cada serviço. A central é um extra do computador, e nada depende dela.

Use `google_planejar` antes de abrir um serviço. Recebe uma categoria, sem o briefing, as fotos ou a identidade do cliente. Retorna apenas alternativas registradas e uma indicação de custo ou requisito. Não escolhe serviço, não roda CLI, não consulta conta e não cria reservas.

| Necessidade | Valor de tarefa | Primeiro passo |
|---|---|---|
| Anúncio com material aprovado | campanha | Separar fotos próprias, preço e marca. Mostrar uma rota local e uma opção de criação |
| Pesquisa e narrativa | roteiro | Conferir fatos nas fontes, separar hipótese de evidência e depois montar as cenas |
| Quadro ou imagem | imagem | Conferir referências, enquadramento e o que deve ficar idêntico |
| Filme e montagem | video, edicao | Conferir duração e material já existente antes de propor geração |
| Som, locução e texto | musica, voz, legendas | Distinguir uso de faixa pronta, criação de áudio e sincronização |
| Qualidade | revisao | Inspecionar quadros e emendas localmente antes de discutir envio à API |
| Produto digital | site, automacao, codigo | Identificar ferramentas instaladas, permissões e projeto alvo |
| Disponibilidade | cotas | Escolher a fonte de leitura. Não abrir múltiplos serviços por padrão |

### Exemplos sem rede

| Chamada | Efeito esperado |
|---|---|
| `google_planejar(tarefa="video", somente_local=true)` | Oferece montagem com arquivos existentes |
| `google_planejar(tarefa="video", saldo_flow=100, custo_unitario=12, teto_lote=20, quantidade=2)` | Exemplo fictício. 24 créditos no total e 76 projetados. Não cabe no lote |
| `google_planejar(tarefa="campanha")` | Mostra alternativas locais, integradas e apenas catalogadas |
| `google_recursos(tipo="cli")` | Procura executáveis no PATH. Nenhum comando é executado |

A quantidade simula cenários. Aprovar um cenário não libera o lote. Os valores são informados pelo solicitante, não são a cotação do site. Uma resposta vazia em modo local não autoriza migrar para a nuvem.

## O que cada opção permite

- **Local**. Preparação, composição e revisão de arquivos sem inferência remota. Alguns recursos exigem FFmpeg, FFprobe, fontes ou NVENC.
- **Leitura**. `google_quota` consulta Flow e o app Gemini. `incluir_barras=true` adiciona os dados da API e do Antigravity. Para uma fonte isolada use `google_barras`. A tabela da API indica picos por projeto. A CLI mostra o restante por grupo. O Playground não tem saldo diário verificável no painel consultado.
- **Edição**. `vids_inspecionar` lê a cena. Primeiro simule `vids_editar`. Verifique o alvo antes de executar, pois há salvamento automático. Consulte [Vids](VIDS.md).
- **Geração**. Confirme serviço, modelo, entrada, quantidade, preço ou incerteza, destino e teto com o usuário. No modo celular o ok vem pelo chat. A janela local é exclusiva da pessoa. Nunca a opere ou dispare novamente para investigar. Consulte [limites](LIMITES.md).
- **API**. Análise remota e síntese por chave podem ser cobradas e transferem conteúdo. Não há garantia de preço zero nem de teto em dinheiro.
- **Catálogo**. [Pomelli, Stitch, NotebookLM e Flow Music](ESTUDIOS.md) usam o Edge dedicado. As leituras não iniciam gerações. Cada envio conta nos limites locais e exige autorização individual ou por lote fechado. Use google_barras(fonte="labs") para as cotas visíveis. Pomelli sem saldo confirmado. O catálogo não executa agentes ou comandos. Consulte [Labs e CLI](LABS-CLI.md).

## Três fluxos práticos

### Comercial com fotos reais

1. Confirme a finalidade, o produto, os dados da oferta e o direito de usar cada arquivo. Selecione `pasta_projeto`.
2. Compare a montagem local com a edição no Vids. Use pomelli_perfil para verificar o estágio de configuração.
3. Se faltar movimento, escolha uma tomada. Mostre a comparação de custo, faça a simulação específica depois de escolher o serviço e pare antes do envio.
4. Após aprovação e execução, confira som, texto, fidelidade do produto e duração. Não publique automaticamente.

### Vídeo explicativo

1. Organize uma tabela de afirmações, fonte, data e limitações. Use pesquisa ou NotebookLM somente com materiais permitidos.
2. Separe roteiro, falas, imagens, legendas e trilha. A aprovação de uma categoria não se estende às demais.
3. Confira o tempo de leitura e a continuidade com arquivos locais. Não repita uma geração para resolver um ajuste possível na montagem.

### Site e automação

1. Use `google_recursos` para inventário. Stitch pode apoiar o design e DESIGN.md pode registrar a identidade visual. Nem o site nem seu código são enviados ao Stitch pela consulta.
2. Prefira a integração autorizada existente. Para Workspace avalie gwscli, para Apps Script avalie clasp. Identifique projeto e permissões antes de alterar qualquer coisa.
3. Separe teste local, conexão à conta, gravação de dados e publicação. Cada etapa precisa estar no escopo do pedido.

## Recuperação e compatibilidade

- Se faltar `google_planejar`, o processo pode ser antigo. Verifique o executável e o caminho configurados, reinicie o cliente e confira a lista de ferramentas antes de gerar.
- Na migração da série 1.x, `criar_midia`, `google_generate_video`, `flow_generate_images` e `flow_apply_video_notes` passaram a oferecer apenas planejamento. Não implemente repetição automática por fora do MCP.
- Em falhas, procure o item no histórico do serviço ou em `flow_queue`. Use o identificador registrado. Não confunda reserva com cobrança. Não apague o banco de limites ou a fila para retomar trabalho.
- Não publique telas, e-mails, nomes de projetos, saldos, cookies, links assinados ou históricos reais como exemplos públicos.
