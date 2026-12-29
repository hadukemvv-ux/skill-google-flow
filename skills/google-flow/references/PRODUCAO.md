# Preparação e conferência de uma geração

## Onde salvar (organização)

- Para testes de Labs, use Documents/Google Flow/<projeto>/<ordem>-<serviço>/ com 01-processo (pedido, autorização, link, custo antes/depois), 02-exportacoes (arquivos nativos ou cópias locais identificadas) e 03-conferencia (evidências). Nomeie cada arquivo com serviço, assunto e versão. Preserve versões anteriores. Informe caminho absoluto clicável, tamanho, formato, o que é editável e o que ficou online. Não afirme que baixou um workflow só porque salvou o prompt ou uma prévia. Se houver dados de conta inteira, não baixe para um teste individual.

- Primeiro chame `pasta_projeto(nome="<projeto>")` com o cliente da conversa. Reutilize o mesmo nome em cada chat ou tarefa desse cliente. Ao trocar de cliente, selecione novamente. Confirme o nome se houver dúvida.
- Confira `caminhos` na resposta. Flow, Gemini e Muse usam `~/Pictures/Google Flow/<projeto>/` para imagens, quadros e conferências. Em `~/Videos/Google Flow/<projeto>/` ficam brutos, montagens e áudio. Sem projeto definido, o MCP **recusa a geração** antes de abrir a aprovação. Se o projeto for incerto, pergunte. Não invente um nome só para liberar. Simulações, consultas e edição local continuam livres.
- **Áudio** fica em `Videos/Google Flow/<projeto>/audio`: narração na própria pasta, música em `audio/musicas` e efeito em `audio/efeitos`. O `gemini_tts` já salva no lugar certo. O Flow Music não baixa a faixa sozinho: depois que a pessoa baixar, chame `guardar_audio(arquivo, tipo="musica", origem="Flow Music")`. Ele copia, mantém o original e não gasta cota. Se o tipo não estiver claro, pergunte. Use na montagem o caminho devolvido.
- Use `pasta` somente para uma cópia extra solicitada. Informe os caminhos reais ao entregar. Para tarefas em fila, preserve o identificador e o orçamento.

## Quando o Gemini gera e o arquivo não chega

- Não gere de novo. Chame `gemini_recuperar()`: reabre o chat já existente, baixa a imagem ou o vídeo e fecha o Edge. Não envia nada e não gasta cota. `listar=true` mostra os pendentes do projeto. Passe `chat_url` se o pedido for de outra sessão antiga.
- O Edge continua fechando ao fim de cada chamada. O que fica guardado é só o link do chat, por 7 dias. Não mantenha o navegador aberto para esperar um arquivo.
- A janela de aprovação fica à frente das outras e avisa quando faltam 2 minutos e 30 segundos. Se o prazo de 10 minutos acabar, nada foi enviado. Avise a pessoa e só peça de novo quando ela estiver no computador.

## Imagem com as novidades de dezembro/2026

- **Escolha pela cota.** Antes de cada tarefa de imagem chame google_quota e leia `imagem`: quanto resta da franquia diária do Flow (estimativa local), a janela do Gemini e a `sugestao`. A sugestão não autoriza nem envia.
- **O Flow não é ilimitado.** No AI Pro o Nano Banana 3 dá 150 imagens por dia em 1K ou 75 em 2K, renovadas 24 h depois da primeira. Use só o Nano Banana 3: a skill não aceita outro modelo de imagem. Rascunho em 1K, peça final em 2K. O Nano Banana Pro saiu do Flow em 22/12/2026.
- **Fundo transparente:** gemini_generate_image com `transparente=true`. O arquivo é conferido. Se vier `transparencia_real=false`, avise e não reenvie sozinho. Testado ao vivo em 23/12/2026: PNG de 2048x2048.
- **Variações:** gemini_generate_image com `quantidade` de 2 a 10 num envio só. Cada uma gasta a janela do Gemini, então combine o número antes.
- **Trocar só um pedaço ou acertar a cor:** flow_edit_image com marcação e o código no comentário, como "mude o guardanapo para #1A73E8". Em foto real de prato, diga em `keep` que a comida fica idêntica.
- **Marca:** salve uma vez com google_estilos (cores com código, fontes, regras, até 3 imagens) e passe `estilo="nome"` no Flow ou no Gemini. Use só valores que a pessoa deu ou aprovou.
- **O site mudou?** google_conferir_tela mostra em `faltando` os botões de que a skill depende e que sumiram. Não gera e não mostra títulos nem a conta.
- **Planilha e arquivos .md do Drive** não têm integração aqui. google_recursos(tipo="novidades") mostra limites e fontes.

## Trabalhos simultâneos

- O Edge dedicado fecha todas as abas ao fim de cada chamada, inclusive em erro ou cancelamento.
  Não deixe abas abertas nem abra outro navegador para os mesmos serviços. A janela de login é a
  única que a pessoa fecha.
- Antes de produzir, consulte `google_quota`. A margem projetada do Gemini considera ambas as janelas.
  Fixe o serviço aprovado na execução para que uma mudança de cota não altere o custo.
- O teto é obrigatório. Informe em todas as chamadas pagas do Flow, inclusive nas simulações,
  `budget={"id":"lote-01","limit":48}` com o identificador da campanha e o valor autorizado.
  Use o mesmo identificador nos chats da campanha. Sem esse campo não há teto acumulado.
- Para enviar Frames, Animar ou Ingredientes sem prender o Edge durante a renderização, passe
  `defer=true`. Simule, mostre o comando e o preço e espere o OK. Execute mantendo os parâmetros
  aprovados e registre o `item_id`. Ausência de arquivo com `status="pending"` é esperada.
- Confira `flow_queue(budget_id="lote-01")` e colete com `flow_download_video(item_id=..., budget_id="lote-01")`.
  Sem filtro a coleta é global. Um erro de envio pode manter uma reserva sem comprovar cobrança.
  Não repita a geração nem troque de orçamento para contornar o teto. Confira o projeto primeiro.

## Regras

1. **Pergunte antes de chutar.** Comercial, produto e tudo que depende de informação exata:
   antes de gerar, pergunte numa mensagem só o que mudaria o resultado e você não sabe com certeza (sem resposta, vale "Dúvidas comuns"):
   nome do produto, ingredientes ou componentes de verdade (o que é cada coisa que aparece na
   foto), preço ou oferta, texto da marca, formato (16:9 ou 9:16) e o que não pode mudar.
   Nunca deduza ingrediente pela foto: no hambúrguer, "queijo" era cream cheese e "batata
   palha" era farofa de bacon. Só use nomes genéricos se o usuário disser que é teste.
2. **Foto do usuário = referência.** Para criar algo com ela, passe o caminho em `references` e diga em `spec.keep` o
   que fica idêntico (logo, bandeira, embalagem, cores). Para melhorar a própria foto, use `file` e `instruction` em `flow_edit_image`. Anexo do chat: use o caminho de origem
   ("Image: source: ..."). Nunca gere "parecido" sem a foto.
3. **Comando completo é obrigatório:** prefira `spec`; `prompt` vago é recusado. Todo comando
   diz **pra que** serve e o que quem vê deve sentir (`purpose`), e é específico em cada
   dimensão: imagem com estilo, assunto, cenário, composição, **câmera** (lente, distância,
   foco) e **luz** (fonte, direção, temperatura, sombra); vídeo com movimento, física, câmera,
   **ritmo em segundos** (`pace`: 0–2 s, 2–6 s...) e **som em camadas** (música com estilo e
   ritmo ou "sem música", ambiente, efeito em cada momento); sem foto de referência, também
   cenário e luz; edição com o que muda e **o que manter**. Números batem adjetivos (50 mm,
   3200 K, 0–2 s). Antes de gerar, mostre o plano resumido, com o custo.
4. **Imagem exige escolha, franquia e confirmação** (`flow_generate_image`, `flow_edit_image`, `flow_zoom_out`). Resolva
   tudo o que der na imagem antes do vídeo: ingredientes certos, layout, quadro inicial e final.
   Use o salvamento automático. Para afastar a câmera use `flow_zoom_out` (pedir
   "zoom out" no `flow_generate_image` devolve a mesma foto). Foto local que não veio do Flow:
   `flow_edit_image` com `file` + `instruction` (sem marcações). A marcação vale para todos os
   objetos iguais (marcar uma azeitona troca todas): diga qual no comentário.
5. **Vídeo**. Confira google_quota. Mostre a estimativa, a quantidade, o saldo e o teto. Para Flow use a ferramenta específica, simule, confirme o preço e informe budget e max_credits. Nunca faça lote automático. A reserva permanece se o envio ficar incerto.
6. **Produto real = `flow_frames_video`.** Quadro final = a foto do usuário (a versão
   melhorada, se houver); quadro inicial = imagem aprovada feita a partir dela (ex.: camadas
   separadas). O modelo só inventa o movimento entre as duas.
   **Produto que se parte ou se separa** (fatia, camadas): os dois quadros mostram o objeto
   INTEIRO, com todas as bordas e margem em volta (foto cortada → `flow_zoom_out` antes). Sem
   a borda no quadro, o modelo inventa uma do nada. As divisões ficam visíveis já no quadro
   inicial (linhas de corte da pizza): sem elas o modelo não sabe onde a fatia termina. Fatia
   vista de lado funciona melhor que de frente; "fatia levantada" pedida em imagem sai em pé,
   virada, com buraco: peça a fatia só um pouco erguida, ainda presa por fios de queijo.
   Antes de gastar, confira se o contorno completo do que vai se mexer está nos dois quadros.
   **Produto que se monta em camadas** (hambúrguer, açaí, sobremesa): dois trechos de Frames,
   inicial → meio → final, com o quadro do meio e o inicial feitos por `flow_edit_image` a partir
   do final (`Change: … Keep: … Avoid: …`). Num trecho só o pão caía duas vezes; em dois, uma
   camada de cada (13/12). Se só UMA peça se move (o pão que fecha), um trecho basta. No quadro inicial, o que vai se mexer começa LONGE do lugar final:
   camada que já começa quase no lugar faz o modelo inventar uma cópia. Emenda pelo quadro do
   meio é a mesma imagem nos dois trechos: confira com `video_seam` (SSIM ~0,99 = sem salto).
   **Líquido que escorre** (cheddar, calda, leite condensado) vai para o Frames com a gota já no
   quadro final: no Gemini, "escorrer" virou "despejar de cima" e "por dentro do copo" escorreu
   por fora, mesmo com negativas (13/12).
   **Se o vídeo passar do tempo de espera**, os créditos já foram e ele continua no projeto do
   MCP. O MCP espera mais um pouco e baixa sozinho; se ainda não estiver pronto, guarda o vídeo
   como pendente: chame `flow_download_video()` sem argumentos minutos depois (grátis, pelo Edge
   do MCP). Nunca gere de novo e **nunca peça para o usuário logar no Flow em outro navegador**
   (Chrome, painel do app) só para achar o vídeo. Com vários chats na mesma conta, saldo e
   `last_item_id` não identificam o seu vídeo.
7. **Com foto, o comando descreve só movimento, física, câmera e som**, nunca a aparência
   (descrever faz o modelo redesenhar). **Câmera parada**: estática, zoom in ou zoom out até o
   enquadramento original; pan, órbita e ângulo novo fazem o modelo inventar o ambiente. Quem se
   mexe é o produto. Diga como cada material se comporta (`spec.physics`): queijo estica,
   frango se solta em fiapos, folhas dobram, pão quica, migalhas voam. Sem isso tudo cai como
   bloco rígido.
8. **Confira antes de entregar**, em duas frentes:
   - **Quadros:** `video_beats` (folha de quadros) e, para o que se mexe e para cada seta,
     recorte ampliado (`ffmpeg -vf crop=...,scale=...` em vários instantes); a folha pequena não
     basta. Defeitos comuns: borda ou objeto que surge do nada, ingrediente duplicado, camada que
     sobe de novo, segundo pão caindo. Corte o trecho ruim no `video_compose` e feche na foto
     final. Nunca emende duas gerações da mesma ação.
   - **Com som:** `video_watch` (o Gemini vê o vídeo em movimento e ouve o áudio, pela chave do
     usuário; o arquivo é apagado depois) somente se houver autorização de API específica para cada vídeo, montagem ou
     voz do `gemini_tts`. É **alerta, não veredito**: acerta áudio, sincronia, palavra a mais e
     defeito grande de movimento, mas já deixou passar uma borda inventada, mudou de opinião
     sobre setas iguais e ouviu respiração como palavra. Tempos dele são aproximados (~0,5 s);
     tempo exato vem do `video_beats` e do `words` do TTS. Transição `slideup` mostra a tela
     dividida de propósito: avise na pergunta.
9. **Mais longo:** câmera lenta grátis (`speed` 0.5–0.6) ou `flow_extend_video`
   (Prolongar, 3 créditos/s). **Nunca divida no editor do Flow um vídeo com Prolongar**: o Flow
   refaz o prolongamento e cobra. Corrigir só um trecho: `flow_fix_segment` (3 créditos/s).
   Editar o vídeo inteiro cobra pela duração (8 s = 24, 12 s = 42): edite antes de prolongar e
   não cite objetos que não quer ver (citar "luminária" desenhou uma).
10. **Texto no vídeo = legenda + música.** Voz só se o usuário pedir: `gemini_tts` (etiquetas de
    emoção como `[excited]`, `[surprised]`, `[softly]`, `[whispers]`, `[laughs]`; `[sighs]` vira
    um "Ai" falado), `style` curto de 3 a 5 palavras (longo é lido em voz alta), depois
    `video_compose` com `voice` (a música abaixa sozinha sob a voz).
    A montagem sai em **60 fps**, codificada **só na GPU NVIDIA** (`h264_nvenc`), com o ffmpeg
    limitado a 4 threads; se o NVENC falhar ela para e avisa, nunca cai para a CPU. Leva
    ~15 s. **Interpolação fica desligada**: só use `interpolate: true` se o usuário pedir. Ela
    roda só na CPU (~35 s por segundo de vídeo); o `plan_only` e a primeira tentativa devolvem
    `interpolacao` com a estimativa: avise o usuário e só repita com `interpolate_ok: true`
    depois do ok dele.
11. **Legenda entra no momento que ela nomeia** (tempos do `video_beats` divididos pela
    `speed`), **sempre com o vídeo rodando** por baixo, nunca sobre foto parada. Uma fonte de
    impacto + uma de marca. Animação pelo sentido: `drop` quando algo pousa, `stamp` para preço,
    `words` para frase, `blur`/`spread` para a marca. Efeitos: sombra, sombra3d, relevo, neon,
    contorno, degrade. `*palavra*` ganha a cor de destaque.
    **Seta no ingrediente:** meça o alvo na folha de quadros do vídeo final e passe `y` (altura)
    e `tip` (x onde a ponta encosta). O rótulo fica do lado `arrow` e encolhe ou quebra em duas
    linhas sozinho para caber.
12. **Marca no fechamento:** logo em PNG sem fundo, `logo` com `start` (entra com quique).
    `width` é a largura final na tela (0,45 = 45%); `position`: `top`, `bottom`, `center` ou um
    dos quatro cantos.
