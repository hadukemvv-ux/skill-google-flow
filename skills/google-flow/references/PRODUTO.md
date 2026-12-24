# Vídeo de produto: gesto, emenda e receita em camadas

Para comercial curto a partir de foto real. As regras 6 a 12 do SKILL.md continuam valendo.

## Receita: produto montando em camadas (comercial curto, ~12 s)

O vídeo roda o tempo todo; legenda e seta entram por cima, no momento de cada queda.
1. **Imagens (uma por escolha):** a foto final melhorada e, a partir dela, as **camadas separadas**
   (mesmo fundo e câmera, espaço entre as camadas, só os ingredientes reais, com o objeto
   inteiro no quadro). Mostre as duas e espere o ok.
2. **`flow_frames_video`**. Para várias camadas, derive também o quadro do meio e faça dois trechos com câmera travada. Simule ambos e confirme o total antes de gerar (referência de 2 × 24 créditos). Confira a emenda e anote onde cortar.
3. **`video_compose`** (a `duration` de cada cena é o tempo de SAÍDA; com `speed` ela usa
   `duration × speed` do original, e o `plan_only` mostra esse trecho em `source`):
   - abertura: o começo do clipe com o título;
   - quedas em câmera lenta (`speed` 0.5), com uma seta (`tip`) nomeando cada
     ingrediente no momento em que ele pousa;
   - fechamento: a foto final com zoom in e a logo entrando (`smoothup` antes).
4. **Voz (só se pedirem):** `gemini_tts` com a fala nos tempos das cenas; o `words` do
   resultado dá o tempo de cada palavra; passe em `voice`.

## Direção do gesto e conferência da tomada

Para um comercial com referência real, separe o que precisa permanecer idêntico do que vai se transformar. Marque um ponto de contato na imagem, a trajetória até ele e a reação do material. Na foto estática, confira a direção da sombra, os contornos, a escala do produto e a região livre para a composição posterior. Reinsira letreiros e marcas aprovadas na montagem se o gerador perder fidelidade. Nunca redesenhe uma interface real para preencher uma lacuna.

Antes de gerar outra tomada, prove a passagem com os quadros disponíveis. Imagine a última posição reconhecível, o instante de maior oclusão e o resultado que precisa ficar nítido. Exemplo para produto em camadas, com a foto já anexada e câmera fixa:

> A peça superior desce, desacelera ligeiramente ao tocar a base e comprime a camada de baixo. A base permanece no lugar. A camada comprimida recupera parte da altura. A câmera mantém o eixo. Sustente o resultado no final.

Ao avaliar a saída, conte quantas vezes cada parte entrou, acompanhe as bordas ocultas e examine os quadros vizinhos da emenda. Duas imagens semelhantes podem esconder uma parada dupla ou uma inversão de velocidade. Se o corte repetir o mesmo contato, ajuste o ponto de edição local e confira o novo arquivo antes de cogitar geração adicional.

Na montagem com áudio autorizado, marque a ação no tempo de saída. Se o trecho começa em 1 s da fonte e entra em 4 s do filme a velocidade constante 0,5, o contato em 2 s da fonte cai em 6 s do filme. Confirme a posição depois de sobreposições e transições. Alinhe o ataque audível, preservando a preparação anterior. Respeite peças sem trilha ou sem fala.

Se o módulo local Cinetic do Cinema Vivo já estiver disponível, use opcionalmente `python "$HOME/.codex/skills/cinema-vivo/cinetic/scripts/tempo.py" "corte.mp4" --tail 0` na pasta do vídeo. O diagnóstico exige Python, NumPy, FFmpeg e ffprobe. Compara imagens a 0,2 s de distância. Sem o módulo, faça a mesma inspeção no editor.

Inspecione o trecho sugerido no arquivo entregue, inclusive os instantes de maior alteração. Diferença visual alta pode significar textura instável, objeto duplicado ou salto de luz. Baixa pode ser uma pausa de leitura. A medida isolada não autoriza regeneração, mudança de provedor ou nova despesa. As preferências e exclusões explícitas do usuário prevalecem sobre o roteamento padrão.

