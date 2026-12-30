# Organização: onde fica cada coisa nos sites do Google

Serve para qualquer IA ou pessoa pegar um trabalho e continuar do lugar certo.

## O padrão

- **Projeto** é o cliente ou a marca. **Peça** é um trabalho dele.
- O nome é o mesmo em todo lugar: `Projeto - peça - AAAA-MM-DD`. Exemplo: `Loja Exemplo - vídeo do forno - 2026-12-30`.
- Sem peça, os pedidos do dia vão juntos para `Projeto - avulsos - data`, em vez de um lugar por pedido.

| Site | Um por projeto | Um por peça |
|---|---|---|
| Gemini | caderno com o nome do projeto | uma conversa |
| Flow | um projeto do Flow | coleção, feita à mão |
| Vids | uma pasta no Drive | um documento por formato (vertical ou horizontal) |
| Antigravity | um projeto | as conversas começam com o nome da peça |

## O mapa

- `google_mapa(projeto)` diz onde continuar, os últimos pedidos e o que ficou pela metade. Comece por ele.
- `google_origem(arquivo)` vai do arquivo para a conversa, o pedido e as referências.
- `MAPA.md`, na pasta de vídeos do projeto, é a mesma informação para quem não tem esta skill. É cópia: editar não muda o mapa.
- O mapa fica só no computador da pessoa. Nunca envie para repositório ou página pública. Pedido antigo é histórico, não autorização.

## Duas conversas ao mesmo tempo

O mesmo servidor pode atender várias conversas. Repita `projeto` e `peca` em cada ferramenta que gera ou grava. Sem eles, se há mais de um projeto em
uso, a skill recusa antes de enviar e diz quais são.

## Os dois modos

`google_organizacao()` mostra o modo. **simular** é o padrão: anota no mapa e não muda nada nos sites. **ligado** faz a skill continuar no lugar
certo e dar nome ao que ela mesma cria. Mude só quando a pessoa pedir. Nenhum modo renomeia, move ou apaga o que já existia.

## O que a skill ainda não faz sozinha

- Mover o documento do Vids para a pasta e separar por coleção no Flow. Faltam as telas reais.
- Dar nome no Gemini e no Flow e pôr a conversa no caderno foi escrito pela [ajuda do Gemini](https://support.google.com/gemini/answer/13666746) e do
  [Flow](https://support.google.com/flow/answer/16935308), sem teste na tela em português. Se não achar o botão, desiste e o mapa mostra `nome_aplicado: 0`.
- O Flow não documenta como passar um item de um projeto para outro. Itens antigos continuam no projeto antigo, e a skill os abre lá.
- Apagar um caderno no app Gemini apaga também as conversas dele. A skill não apaga cadernos.
