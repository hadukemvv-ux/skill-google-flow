# Muse, vídeo UGC de afiliado

Serviço da Meta, com cota própria. Antes de gerar, siga também as regras gerais do SKILL.md.

0. **Pergunte antes, numa mensagem só** (além da regra 1 do SKILL.md):
   - o **tipo exato** do produto, abrindo as opções quando o nome é amplo ("carregador de
     iPhone" pode ser cabo, fonte, MagSafe, base sem fio ou power bank: o problema e o roteiro
     mudam com cada um);
   - **marca e nome** como no anúncio, e a **foto** (e a da embalagem, se houver);
   - o **diferencial** que faz comprar (vira o centro da solução);
   - **preço ou oferta**, se for aparecer;
   - **quem aparece** (só mãos ou uma pessoa: idade e estilo) e se é **com fala** (as palavras)
     ou sem. Diga que esses dois são opcionais e qual é o padrão.
   Não pergunte onde vai postar nem o formato: UGC é sempre 9:16.
1. **Login uma vez:** `muse_login` abre o Edge do mesmo perfil no muse.ai; a pessoa entra
   com a conta Meta e fecha a janela.
2. **Comando em português**, como se falasse com uma pessoa: `spec` com `produto`, `pessoa`,
   `cena`, `acao` e `diferencial` (obrigatórios; o pedido abre com o objetivo: parar o feed, se
   reconhecer no problema e querer comprar por causa do diferencial), `luz`, `fala` (palavras
   exatas entre aspas, até ~25), `tom`,
   `camera` (padrão: celular na mão, vertical), `som`, `manter`, `evitar`. Pedido curto é
   recusado.
3. **Foto do produto vai em `references`** e o que não pode mudar em `spec.manter`. Sem foto,
   `manter` vai como "Manter do começo ao fim" (não fala de referências que não existem).
4. **Roteiro de venda (vídeo, com spec ou texto livre):** o Muse gera no máximo 10 s.
   `gancho` (0–2 s, a imagem que faz parar de rolar), `problema` (2–5 s, a dor bem visível,
   3 s inteiros), `solucao` (5–8 s, o produto entra no lugar da bagunça com a câmera parada no
   mesmo enquadramento: nada de zoom ou giro fazendo o antes e depois) e `fecho` (8–10 s, o fim
   que dá vontade de comprar). O que faltar vem do roteiro padrão de afiliado Shopee/TikTok,
   contado só por imagem, gesto e som ambiente claro e audível (potes, acrílico, gaveta), sem
   fala, sem música e sem texto na tela. Rótulos dos objetos saem pedidos em português correto.
   Desligar: `roteiro: "livre"` no spec, ou "sem roteiro" no texto livre; texto livre que já
   fala em gancho/roteiro fica com o roteiro dele.
5. **Cota:** `muse_quota`. 1 vídeo de 10 s gasta 2–3% do plano grátis semanal (~35–50 por
   semana). Confirme com o usuário antes de gerar; `dry_run` retorna plano local.
6. **Cada geração abre uma conversa paralela nova** (não mistura com a conversa principal).
7. **Para levar o vídeo ao Drive** use `drive_folder` (precisa do conector Google Drive ligado
   dentro do Muse; na primeira vez o Muse pede aprovação no muse.ai).
8. **Mudar só um pedaço:** o Muse não tem seleção. Edite a imagem com `flow_edit_image`
   (círculos + texto) e passe o resultado ao Muse como referência.
9. O Muse recusa criança gerada e pessoas reais. Nunca peça nada disso.
10. **Entregue o vídeo** ao usuário logo depois de gerar (regra 14 do SKILL.md).
11. **Papéis das referências:** cada item de `references` pode ser
    `{"arquivo": caminho, "papel": "produto" | "cenario" | "pessoa" | "estilo", "nota": "..."}`.
    O pedido lista as imagens na ordem em que foram anexadas e diz para que serve cada uma
    (ex.: folha do produto de frente, de lado e de cima; o armário bagunçado).
12. **Emendar clipes no mesmo cenário (`imagem_inicial` + `spec.partes`):**
    1. Com aprovação por imagem, gere no Flow a folha do produto e o cenário em cada estado, com a mesma luz.
    2. Clipe 1: `imagem_inicial` = cenário bagunçado, `partes: ["gancho","problema"]`
       (as partes se espalham pelos 10 s e o clipe termina aberto, com o último quadro nítido).
    3. `video_frame(clipe1, "fim")` salva o último quadro.
    4. Clipe 2: `imagem_inicial` = esse quadro, `partes: ["solucao","fecho"]` (continua, sem
       gancho novo).
    5. Cada vídeo com `imagem_inicial` volta com `emenda` (SSIM do primeiro quadro contra a
       imagem, veredito, cortes e a folha A | B | diferença). Rode também `video_seam(clipe1,
       clipe2)` e **olhe a folha**: o número não diz o que mudou. Mesmo com `imagem_inicial`, o Muse
       pode não começar no quadro dado; só a emenda medida diz se ele começou.

