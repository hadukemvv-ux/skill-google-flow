# Google Labs, AI Studio e ferramentas de terminal

[Pomelli, Stitch, NotebookLM e Flow Music](ESTUDIOS.md) usam o Edge dedicado. As leituras não iniciam gerações. Cada envio conta nos limites locais e exige autorização individual ou por lote fechado. Use google_barras(fonte="labs") para as cotas visíveis. Pomelli sem saldo confirmado.

Revisão de 17 de dezembro de 2026. Este guia separa as leituras disponíveis das integrações que ainda precisam de autorização. Consultar opções não autoriza subir arquivos, aceitar termos, instalar software ou chamar um modelo.

## Como consultar

- google_opcoes mostra as rotas. google_recursos com tipo labs, cli ou todos traz sugestões e identifica executáveis no PATH sem iniciá-los.
- google_quota com incluir_barras=true agrega Flow, aplicativo Gemini, Antigravity e API Gemini. Use modelo_api para filtrar a tabela da API. Para uma consulta mais curta, use google_barras com fonte api, antigravity ou playground. Exemplo de filtro em google_barras com fonte api e modelo gemini-4-hydrogen.
- No [Playground](https://aistudio.google.com/prompts/new_chat), o contador indica contexto. O Google [anunciou limites diários por modelo](https://discuss.ai.google.dev/t/daily-usage-limits-for-models-in-ai-studio/185935). A conta consultada não exibiu saldo numérico diário no seletor, configurações ou painéis de uso. Nunca dispare pedidos para deduzir limites. Se a interface mudar, valide o período, o modelo e a origem antes de exibir uma barra.
- O [painel Uso](https://aistudio.google.com/usage) exclui uso do Studio sem chave. Em [Limite de taxa](https://aistudio.google.com/rate-limit), o MCP seleciona 1 dia, expande a tabela e restaura o período anterior. As colunas RPM, TPM e RPD mostram picos de requisições por minuto, tokens por minuto e requisições por dia frente aos limites do projeto. Pode haver atraso de 15 minutos. 0/0 não libera uso. Não subtraia pico de teto para calcular saldo. O [Google documenta](https://ai.google.dev/gemini-api/docs/rate-limits) a renovação diária da API à meia-noite do Pacífico.
- [Antigravity CLI](https://antigravity.google/docs/cli/commands/usage/) mostra o percentual restante compartilhado entre modelos do mesmo grupo nas janelas de cinco horas e semanal. O leitor aceita somente a consulta nativa, exige zero turnos e tokens e omite datas de 1970. Créditos extras e franquia são distintos. Verifique os [excedentes](https://antigravity.google/docs/plans) antes de trabalhar. Nunca ative compras, chaves ou consumo adicional por conta própria.
- Os tetos de LIMITES.md valem para gerações mediadas pelo MCP local atualizado. O CLI executado à parte, o uso manual dos sites e as outras integrações estão fora dessa trava.

## Três aplicações prioritárias

1. **Campanhas de restaurante**. Organizar as fotos próprias aprovadas, preços e termos de marca. [Pomelli](https://blog.google/innovation-and-ai/models-and-research/google-labs/pomelli-features-update/) pode montar uma peça vertical de fotos ou selecionar destaques de clipes. A tela inicial pode solicitar aceite e informar sobre análise de dados. Não avançar sem escolha humana. Conferir ingredientes, preços e logotipo na saída. Como alternativa, montar o mesmo material localmente.
2. **Vitrines e cardápios**. Prototipar mobile e especificar identidade visual com [Stitch](https://stitch.google.com/). Usar [DESIGN.md](https://blog.google/innovation-and-ai/models-and-research/google-labs/stitch-design-md/) para organizar tipografia, cores e espaçamentos. O [SDK e MCP do Stitch](https://github.com/google-labs-code/stitch-sdk) são possibilidades futuras. Não publicar ou ligar um agente contínuo implicitamente.
3. **Vídeos explicativos e de comunidade**. [NotebookLM](https://notebooklm.google/) para organizar fontes, roteiro com fatos verificados e lista de cenas. [Flow Music](https://www.flowmusic.app/) para editar uma trilha por trechos, antes de montar no Vids ou localmente. Verificar créditos e licença comercial antes de gerar ou publicar. Não presumir cota comum com Flow ou Lyria no AI Studio.

## Outros experimentos

O [catálogo do Google Labs](https://labs.google/) inclui Stax para avaliar prompts e modelos, Tabletop para organização colaborativa, Pillowfort para protótipos de jogos e Project Genie para ambientes exploráveis. O Playground de jogos do Labs é diferente do AI Studio. Avaliações em lote e agentes contínuos podem executar vários pedidos. Comece com critérios e exemplos locais. Segundo o [FAQ do Opal](https://developers.google.com/opal/faq), o site foi encerrado e a proposta migrou para skills no Gemini.

## Terminal e automação

| Ferramenta | Uso indicado | Limite |
|---|---|---|
| [Antigravity CLI](https://antigravity.google/docs/cli/reference/) | Consultar cotas com agy usage --json em versões compatíveis | Sem delegar tarefas durante diagnóstico. Imagem só por `antigravity_generate_image`, com ok a cada envio. Veja [PLANO.md](PLANO.md) |
| [Gemini CLI](https://developers.google.com/gemini-code-assist/docs/deprecations/code-assist-individuals) | Identificar fluxos legados | Login Google de consumidor descontinuado em 18/06/2026. Não ligar a API para compensar |
| [gwscli](https://developers.google.com/workspace/guides/workspace-cli) | CLI oficial para Drive, Docs e Sheets. Útil para catálogo e relatórios | Usa quotas Workspace. Diferente do projeto comunitário gws. Preferir conectores existentes |
| [clasp](https://developers.google.com/apps-script/guides/clasp) | Versionar Apps Script para rotinas em planilhas | Separar código local de publicação |
| [Firebase CLI](https://firebase.google.com/docs/cli) | Testes locais de vitrines | Não fazer deploy automático |
| [gcloud](https://docs.cloud.google.com/sdk/gcloud) e bq | Projetos Cloud e análise de dados | Confirmar projeto, permissões e custo de consultas |
| adb | Verificar layout no Android físico | Usar só em dispositivo autorizado |

O inventário não testa autenticação nem procura todo o disco. Nenhum programa listado é habilitado para executar tarefas pelo catálogo.
