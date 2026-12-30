"""Offline comparison only. No dispatch, browser, file access or balance mutations."""
from dataclasses import dataclass
from typing import Literal

Task = Literal["campanha", "roteiro", "imagem", "video", "edicao", "musica", "voz",
               "legendas", "revisao", "site", "automacao", "codigo", "planilha", "documento", "cotas"]
Mode = Literal["local", "leitura", "edicao", "geracao", "api", "catalogo"]


@dataclass(frozen=True)
class Option:
    nome: str
    tipo: Mode
    ferramentas: tuple[str, ...]
    condicao: str
    uso: str


LOCAL = Option("Montagem local", "local", ("video_compose",),
               "Sem geração remota. Verificar FFmpeg e NVENC.", "Renderizar com arquivos existentes.")
REVIEW = Option("Conferência local", "local", ("video_frame", "video_beats", "video_seam"),
                "Sem cota de IA.", "Conferir quadros, tempos e continuidade.")
SCRIPT = Option("Planejamento local", "local", ("refine_prompt",),
                "Não envia o texto.", "Validar um comando de imagem ou vídeo antes de gerar.")
VIDS = Option("Google Vids", "edicao", ("vids_inspecionar", "vids_editar", "vids_exportar"),
              "Alterações podem ser salvas no Drive. Não incluir ação gerar.",
              "Editar o projeto por cena e conferir a exportação.")
VIDS_AI = Option("Vids com IA", "geracao", ("vids_inspecionar", "vids_editar"),
                 "Cota própria não aferida. Exige roteiro ou comando exato e confirmação.",
                 "Conferir a configuração do painel e aprovar um único envio.")
VIDS_VIDEO = Option("Vids vídeo", "geracao", ("vids_gerar_video",),
                    "500 segundos por mês no AI Pro, com o saldo lido na tela do Vids. Incluso no plano.", "Um clipe de 3 a 15 s em MP4.")
VIDS_VOZ = Option("Vids narração", "geracao", ("vids_gerar_narracao", "vids_vozes"),
                  "Sem limite no AI Pro, sem chave.", "Uma fala de até 2.500 caracteres em arquivo.")
VIDS_MUSICA = Option("Vids música", "geracao", ("vids_gerar_musica",),
                     "50 clipes de 30 s ou 20 músicas por mês no AI Pro.", "Uma trilha em arquivo.")
AGY_IMAGE = Option("Antigravity imagem", "geracao", ("antigravity_generate_image",),
                   "Cota própria, limite de imagens não aparece. Ok a cada envio.", "Rascunho em cerca de 1K.")
MENU = Option("Onde criar", "leitura", ("google_onde_criar",),
              "Lê saldos, não envia.", "Comparar saldo e gasto e deixar a pessoa escolher.")
STUDIO = Option("AI Studio web", "geracao", ("studio_inspecionar", "studio_prompt"),
                "Sem chave. Limite diário do Playground desconhecido. Preparar já leva o texto ao site.",
                "Escolher o ID do modelo e limitar a entrada em tokens ou caracteres para Lyria.")
FLOW_IMAGE = Option("Flow imagem", "geracao", ("flow_generate_image",),
                    "Apenas x1 com preço zero confirmado na tela e liberação humana. Franquia diária em google_quota.",
                    "Obter um quadro com referências autorizadas.")
FLOW_VIDEO = Option("Flow vídeo", "geracao", ("flow_frames_video", "flow_ingredients_video", "flow_animate_image", "flow_ampliar_video"),
                    "Simular preço. Fixar orçamento do lote, teto por chamada e teto do ciclo.",
                    "Escolher uma única técnica conforme as referências.")
GEM_VIDEO = Option("App Gemini", "geracao", ("gemini_generate_video",),
                   "Verificar as duas janelas e desativação de excedentes.", "Um vídeo no app.")
GEM_IMAGE = Option("App Gemini", "geracao", ("gemini_generate_image",),
                   "Verificar as duas janelas e desativação de excedentes.",
                   "Até 10 variações num envio ou fundo transparente.")
API_TTS = Option("Gemini API", "api", ("gemini_tts",),
                 "Chave e cobrança possíveis. Sem repetição.", "Sintetizar uma fala autorizada.")
API_WATCH = Option("Gemini API", "api", ("video_watch",),
                   "Envia o arquivo à API. Cobrança possível.", "Análise de áudio e vídeo.")
BARS = Option("Painéis", "leitura", ("google_quota", "google_barras"),
              "Leitura de conta, sem geração.", "Distinguir consumo, saldo, pico e limites locais.")
CLI = Option("Terminal", "local", ("google_recursos",),
             "Consulta apenas o PATH.", "Identificar ferramentas presentes sem instalá-las ou executar agentes.")


def external(name, purpose):
    return Option(name, "catalogo", ("google_recursos",), "Apenas pesquisa. Acesso e custo a confirmar.", purpose)


ROUTES = {
    "campanha": (SCRIPT, LOCAL, VIDS, Option("Pomelli", "geracao", ('google_barras', 'labs_status', 'labs_painel', 'pomelli_perfil'), "Leitura sem geração. Envio separado com confirmação e verificação de cota.", "Conferir ou iniciar perfil de marca."),
                 FLOW_IMAGE, FLOW_VIDEO, Option("Muse", "geracao", ("muse_quota", "muse_generate_video"),
                 "Serviço externo à Google com cota própria.", "Vídeo com apresentador.")),
    "roteiro": (SCRIPT, Option("Gemini Notebook", "geracao", ('google_barras', 'labs_status', 'labs_painel', 'notebooklm_ler', 'notebooklm_perguntar'), "Leitura sem geração. Envio separado com confirmação e verificação de cota.", "Ler o notebook ou perguntar ao chat."), STUDIO),
    "imagem": (MENU, SCRIPT, FLOW_IMAGE, GEM_IMAGE, AGY_IMAGE, STUDIO, VIDS_AI),
    "video": (MENU, LOCAL, VIDS, GEM_VIDEO, VIDS_VIDEO, FLOW_VIDEO, STUDIO),
    "edicao": (LOCAL, VIDS, Option("Flow edição", "geracao", ("flow_edit_video", "flow_extend_video"),
             "Altera o histórico do item e pode consumir créditos.", "Editar ou prolongar uma tomada.")),
    "musica": (MENU, LOCAL, VIDS_MUSICA, STUDIO, Option("Flow Music", "geracao", ('google_barras', 'labs_status', 'labs_painel', 'flow_music_biblioteca', 'flow_music_criar', 'flow_music_baixar'), "Leitura sem geração. Envio separado com confirmação e verificação de cota.", "Listar faixas ou preparar trilha.")),
    "voz": (MENU, LOCAL, VIDS_VOZ, API_TTS, external("AI Studio voz", "Inspecionar o painel de voz sem gerar.")),
    "legendas": (LOCAL, VIDS, external("AI Studio transcrição", "Inspecionar suporte a tempos e falantes.")),
    "revisao": (REVIEW, API_WATCH, external("Stax", "Desenhar avaliação de prompts, sem executar lotes.")),
    "site": (CLI, Option("Stitch", "geracao", ('google_barras', 'labs_status', 'labs_painel', 'stitch_projeto', 'stitch_design'), "Leitura sem geração. Envio separado com confirmação e verificação de cota.", "Inspecionar projeto ou propor design."),
             external("Firebase", "Avaliar emuladores antes de publicar.")),
    "automacao": (CLI, external("gwscli", "Consultar capacidades das APIs do Workspace."),
                  external("clasp", "Versionar Apps Script.")),
    "codigo": (CLI, BARS, external("Antigravity", "Revisar cotas de grupo antes de iniciar uma tarefa.")),
    "planilha": (external("Google Sheets, Preencher com Gemini", "Até 3.000 células com fonte. Feito na planilha, fora do MCP."),),
    "documento": (external("Arquivos .md no Drive", "Editar pelo conector do Drive do cliente."),),
    "cotas": (BARS, CLI),
}


def google_planejar(tarefa: Task, somente_local: bool = False,
                    saldo_flow: int | None = None, custo_unitario: int | None = None,
                    teto_lote: int | None = None, quantidade: int = 1) -> dict:
    """Compare rotas sem enviar dados. Valores de Flow fornecidos pelo usuário são simulação.
    Quantidade serve só para comparar. Não executa, autoriza ou reserva. Pergunte qual opção usar."""
    if tarefa not in ROUTES:
        raise ValueError("Tarefa desconhecida")
    options = [o for o in ROUTES[tarefa] if not somente_local or o.tipo == "local"]
    result = dict(tarefa=tarefa, envios=0, reservas=0, autorizado=False,
                  opcoes=[dict(nome=o.nome, tipo=o.tipo, ferramentas=list(o.ferramentas),
                              condicao=o.condicao, uso=o.uso) for o in options],
                  proximo="Escolha uma opção e confirme o escopo." if options else
                          "Nenhuma opção local para esta tarefa. Não abrir serviços.")
    values = (saldo_flow, custo_unitario, teto_lote)
    if type(quantidade) is not int or quantidade < 1:
        raise ValueError("Quantidade inválida")
    if any(v is not None for v in values) or quantidade != 1:
        if not any(o.nome in ("Flow vídeo", "Flow edição") for o in options):
            raise ValueError("quantidade e os campos de crédito só simulam vídeo do Flow (tarefa video ou edicao). "
                             "Para as demais tarefas, chame sem eles.")
        if any(type(v) is not int or v < 0 for v in values) or custo_unitario == 0:
            raise ValueError("Informe saldo, preço positivo e teto do lote em créditos inteiros.")
        total = custo_unitario * quantidade
        result["simulacao_flow"] = dict(total=total, saldo_projetado=saldo_flow-total,
            cabe_no_saldo=total<=saldo_flow, cabe_no_teto=total<=teto_lote,
            aviso="Não inclui reservas pendentes ou outros limites. Cada envio exige aprovação própria.")
    return result
