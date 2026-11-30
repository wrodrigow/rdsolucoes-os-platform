"""Regras do Kit Laudo e Certificado de Caixa d'Água (produto digital, R$ 27).

O arquivo do kit fica FORA de static/ (app/private/kit_laudo/): só sai pelo
link de download com token, liberado quando o pagamento é aprovado. Como o
repositório é público, vai para o git só o kit.bin (o .zip cifrado, ver
kit_cofre.py), decifrado no servidor com o segredo das variáveis de ambiente.
"""
import hashlib
import os
import re
import secrets
import tempfile
import threading
import zipfile
from datetime import datetime, timezone
from urllib.parse import quote

from flask import current_app
from sqlalchemy import update

from ..extensions import db
from ..models.kit import KitPedido
from ..models.site_config import SiteConfig

PRODUTO_KIT_NOME = "Kit Laudo e Certificado de Caixa d'Água"
PRECO_PADRAO = 27.00
CHAVE_PRECO = "kit_laudo_preco"          # SiteConfig
MAX_DOWNLOADS = 50                      # por pedido; depois disso, fala com o suporte
CAMINHO_PAGINA = "/kit-laudo-caixa-dagua"
ARQUIVO_CIFRADO = "kit.bin"                                       # .zip cifrado, vai no git
NOME_DOWNLOAD = "Kit Laudo e Certificado de Caixa d'Agua - RD Solucoes.zip"

# Contato do kit: fixo aqui (páginas do kit, e-mail da compra e seção do kit nos termos).
# Não usa o site_email_contato do SiteConfig, que vale para o resto do site.
EMAIL_CONTATO_KIT = "contato@rdsolucoes.eco.br"
WA_ORIGEM_KIT = "Vim da página do kit de laudo."     # 1ª linha de todo link wa.me do kit (origem do contato)
WHATSAPP_PADRAO = "5511941579827"
TERMOS_ANCORA_KIT = "kit-laudo"                      # id da seção do kit em /ferramentas/termos

# Status do pagamento no Mercado Pago que ainda podem virar "approved" (Pix gerado e não pago,
# cartão em análise). Com um deles, o pedido não é dado como "falha" nem trocado por outro.
MP_STATUS_EM_ABERTO = ("pending", "in_process", "authorized")

# O que vem no kit: a página de venda, o e-mail da compra e os termos mostram esta lista.
ITENS_KIT = (
    "Guia rápido (PDF): qual documento usar, quem pode assinar, o que vale no estado de SP, na cidade de SP, "
    "no RJ e no país, o que perguntar na sua cidade, fotos e como preencher, com as fontes",
    "Relatório de execução de serviço de reparo (Word), para quem não tem registro em conselho",
    "Laudo técnico de reparo (Word), para profissional registrado (CREA com ART ou CRT com TRT)",
    "Exemplo preenchido de relatório de reparo (PDF), montado a partir de um serviço real da RD, com fotos e "
    "com os dados do cliente omitidos",
    "Termo de garantia do serviço (Word), seguindo o Código de Defesa do Consumidor",
    "Certificado de limpeza e desinfecção (Word), com campos para responsável técnico e ART ou TRT",
    "Relatório de serviço de limpeza (Word), para quem não tem responsável técnico",
    "Checklist de verificação e segurança (Word e PDF para imprimir)",
    "Comunicado aos moradores (Word)",
    "Orçamento prévio do serviço (Word)",
    "Etiquetas de limpeza e de reparo para a caixa d'água (Word e PDF para imprimir)",
    "Recibo de pagamento (Word)",
)
AVISO_KIT = ("Modelos editáveis para organizar e documentar o serviço. Não substituem responsável técnico, "
             "ART ou TRT, licenças ou orientação jurídica. As exigências variam por estado e cidade.")


def itens_kit_resumo() -> str:
    """Nomes dos itens numa frase (para os termos): "guia rápido, relatório ... e recibo de pagamento"."""
    nomes = [item.split(" (")[0] for item in ITENS_KIT]
    nomes = [n[:1].lower() + n[1:] for n in nomes]
    return ", ".join(nomes[:-1]) + " e " + nomes[-1]


def link_whatsapp_kit(extra="Olá!") -> str:
    """wa.me do kit com a mensagem pronta começando pela origem (regra do Rodrigo).
    O número é o do site (SiteConfig site_whatsapp)."""
    numero = re.sub(r"\D", "", SiteConfig.get("site_whatsapp") or "") or WHATSAPP_PADRAO
    return f"https://wa.me/{numero}?text=" + quote(f"{WA_ORIGEM_KIT}\n{extra}".strip(), safe="")


def preco_kit() -> float:
    """Preço atual (SiteConfig ``kit_laudo_preco``). Valor vazio, inválido ou
    zerado no banco volta para R$ 27: nunca abre um pagamento de R$ 0."""
    try:
        valor = float(str(SiteConfig.get(CHAVE_PRECO, PRECO_PADRAO)).replace(",", "."))
    except (TypeError, ValueError):
        return PRECO_PADRAO
    return valor if valor > 0 else PRECO_PADRAO


def preco_kit_formatado() -> str:
    """R$ 27 / R$ 29,90 — sem centavos quando o valor é redondo."""
    v = preco_kit()
    if abs(v - round(v)) < 0.005:
        return f"R$ {int(round(v))}"
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pedido_do_kit(order):
    if order is None:
        return None
    return db.session.get(KitPedido, order.id)


def eh_pedido_kit(order) -> bool:
    return pedido_do_kit(order) is not None


def link_download(token) -> str:
    """Link absoluto, com o domínio de produção (BASE_URL), para o e-mail e a tela."""
    return f"{current_app.config['BASE_URL'].rstrip('/')}{CAMINHO_PAGINA}/baixar/{token}"


def liberar_kit(order) -> str:
    """Cria o link de download do pedido (uma vez só) e devolve o link absoluto.
    Idempotente: o Mercado Pago pode avisar o mesmo pagamento várias vezes."""
    kp = pedido_do_kit(order)
    if kp is None:                         # não deveria acontecer: o checkout cria a marcação
        kp = KitPedido(order_id=order.id)
        db.session.add(kp)
    if not kp.token:
        kp.token = secrets.token_urlsafe(32)
    kp.revogado = False                    # pago de novo depois de um reembolso
    db.session.commit()
    return link_download(kp.token)


def revogar_kit(order) -> bool:
    """Reembolso ou estorno: o link de download para de funcionar."""
    kp = pedido_do_kit(order)
    if kp is not None and not kp.revogado:
        kp.revogado = True
        db.session.commit()
        return True
    return False


def contar_download(kp) -> bool:
    """Soma 1 download num UPDATE condicional: dois cliques ao mesmo tempo nunca
    passam do limite. False = o limite já tinha sido atingido."""
    mudou = db.session.execute(
        update(KitPedido)
        .where(KitPedido.order_id == kp.order_id, KitPedido.downloads < MAX_DOWNLOADS,
               KitPedido.revogado.is_(False))
        .values(downloads=KitPedido.downloads + 1, ultimo_download_em=datetime.now(timezone.utc))
    ).rowcount
    db.session.commit()
    if mudou:
        db.session.refresh(kp)
    return bool(mudou)


def zerar_downloads(order):
    """Suporte (admin): volta o contador de downloads do pedido a zero.
    Devolve quantos downloads havia antes, ou None se o pedido não é do kit."""
    kp = pedido_do_kit(order)
    if kp is None:
        return None
    antes = kp.downloads or 0
    kp.downloads = 0
    db.session.commit()
    return antes


def caminho_cifrado() -> str:
    """kit.bin: o .zip cifrado que vai no repositório (app/private/kit_laudo/kit.bin).
    app.config["KIT_LAUDO_CIFRADO"] troca o caminho (usado nos testes)."""
    configurado = current_app.config.get("KIT_LAUDO_CIFRADO")
    if configurado:
        return os.path.abspath(configurado)
    return os.path.join(current_app.root_path, "private", "kit_laudo", ARQUIVO_CIFRADO)


def _segredo_e_origem():
    """(segredo, de onde veio). O nome da origem pode ir para log; o segredo, nunca."""
    for origem, valor in (("config KIT_LAUDO_CHAVE", current_app.config.get("KIT_LAUDO_CHAVE")),
                          ("KIT_LAUDO_CHAVE", os.environ.get("KIT_LAUDO_CHAVE")),
                          ("BLOG_API_TOKEN", os.environ.get("BLOG_API_TOKEN"))):
        if valor and str(valor).strip():
            return str(valor).strip(), origem
    return "", None


def _segredo_do_kit() -> str:
    """Segredo do kit.bin, lido na hora (como o blog_api.py): KIT_LAUDO_CHAVE ou,
    sem ela, BLOG_API_TOKEN. app.config["KIT_LAUDO_CHAVE"] tem prioridade (testes).
    Nunca vai para log."""
    return _segredo_e_origem()[0]


# versões do kit.bin cuja falha já foi gravada na tabela Log neste processo
_FALHAS_REGISTRADAS = set()
_TRAVA_FALHAS = threading.Lock()


def _registrar_falha_decifrar(bin_path: str, motivo: str):
    """Falha ao decifrar o kit.bin: vai para o logger sempre e para a tabela Log
    (Admin > Logs, acao "kit_decifrar_falhou") no máximo 1 vez por processo e por
    versão do kit.bin. ``motivo`` nunca traz o segredo."""
    current_app.logger.error(f"kit_decifrar_falhou: {motivo}")
    try:
        est = os.stat(bin_path)
        versao = (os.path.abspath(bin_path), est.st_mtime_ns, est.st_size)
    except OSError:
        versao = (os.path.abspath(bin_path), None, None)
    with _TRAVA_FALHAS:
        if versao in _FALHAS_REGISTRADAS:
            return
        _FALHAS_REGISTRADAS.add(versao)
    try:
        from ..models.log import Log
        quando = (datetime.fromtimestamp(versao[1] / 1e9, timezone.utc).strftime("%d/%m/%Y %H:%M UTC")
                  if versao[1] else "?")
        Log.registrar("kit_decifrar_falhou",
                      f"{motivo} | kit.bin com {versao[2]} bytes, gravado em {quando}. "
                      f"Os compradores recebem a página 'estamos preparando o arquivo' (503).")
    except Exception as e:                     # o registro nunca derruba o download
        db.session.rollback()
        current_app.logger.warning(f"kit_decifrar_falhou: não gravou na tabela Log ({type(e).__name__})")


# kit.bin já decifrado neste processo: {"chave": (caminho, mtime, tamanho, impressão do segredo), "caminho": ...}
_CACHE_DECIFRADO = {"chave": None, "caminho": None}
_TRAVA_DECIFRAR = threading.Lock()


def _decifrar_para_cache(bin_path: str, segredo: str):
    """Decifra o kit.bin para tempfile.gettempdir()/rd-kit-laudo-<12 hex>.zip (uma vez
    por processo e por versão do kit.bin) e devolve o caminho. ValueError se não decifrar."""
    from . import kit_cofre

    est = os.stat(bin_path)
    impressao = hashlib.sha256(segredo.encode("utf-8")).hexdigest()   # só na memória, nunca em log
    chave = (bin_path, est.st_mtime_ns, est.st_size, impressao)
    pronto = _CACHE_DECIFRADO["caminho"]
    if _CACHE_DECIFRADO["chave"] == chave and pronto and os.path.isfile(pronto):
        return pronto

    with _TRAVA_DECIFRAR:
        pronto = _CACHE_DECIFRADO["caminho"]
        if _CACHE_DECIFRADO["chave"] == chave and pronto and os.path.isfile(pronto):
            return pronto
        with open(bin_path, "rb") as f:
            blob = f.read()
        dados = kit_cofre.decifrar(blob, segredo)          # confere a tag antes de tudo
        destino = os.path.join(tempfile.gettempdir(),
                               f"rd-kit-laudo-{hashlib.sha256(blob).hexdigest()[:12]}.zip")
        if not (os.path.isfile(destino) and os.path.getsize(destino) == len(dados)):
            # grava num nome temporário e troca de uma vez: quem está baixando nunca vê arquivo pela metade
            temporario = f"{destino}.{os.getpid()}.{secrets.token_hex(4)}.tmp"
            fd = os.open(temporario, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
            try:
                with os.fdopen(fd, "wb") as f:
                    f.write(dados)
                os.replace(temporario, destino)
            except OSError:
                # Windows: o destino pode estar aberto por outro download; se já está completo, serve
                if os.path.exists(temporario):
                    os.remove(temporario)
                if not (os.path.isfile(destino) and os.path.getsize(destino) == len(dados)):
                    raise
        _CACHE_DECIFRADO.update(chave=chave, caminho=destino)
        return destino


def _localizar_kit():
    """(caminho absoluto do .zip ou None, origem "arquivo" | "kit.bin")."""
    configurado = current_app.config.get("KIT_LAUDO_ARQUIVO")
    if configurado and os.path.isfile(configurado):
        return os.path.abspath(configurado), "arquivo"

    bin_path = caminho_cifrado()
    if not os.path.isfile(bin_path):
        return None, "kit.bin"
    segredo, origem_segredo = _segredo_e_origem()
    if not segredo:
        _registrar_falha_decifrar(bin_path, "sem segredo (defina KIT_LAUDO_CHAVE ou BLOG_API_TOKEN)")
        return None, "kit.bin"
    try:
        return _decifrar_para_cache(bin_path, segredo), "kit.bin"
    except (ValueError, OSError) as e:
        _registrar_falha_decifrar(bin_path, f"segredo lido de {origem_segredo}: {type(e).__name__}: {e}")
        return None, "kit.bin"


def caminho_do_kit():
    """Caminho absoluto do .zip para o download, ou None se não houver arquivo.

    1. app.config["KIT_LAUDO_ARQUIVO"] (.zip comum), se estiver definido e existir;
    2. senão, o kit.bin do repositório, decifrado com o segredo (KIT_LAUDO_CHAVE ou
       BLOG_API_TOKEN) para um .zip na pasta temporária do sistema;
    3. sem arquivo, sem segredo ou com segredo errado: None (a rota mostra a página
       "estamos preparando o arquivo", HTTP 503). Falha ao decifrar vai para o
       logger e para a tabela Log ("kit_decifrar_falhou", 1 vez por versão do kit.bin)."""
    return _localizar_kit()[0]


def verificar_kit() -> dict:
    """Confere, sem devolver o arquivo, se o download do kit vai funcionar:
    {ok, tamanho (bytes do .zip), sha256 (12 primeiros hex), arquivos (entradas do zip),
    origem ("kit.bin" ou "arquivo")}. ok=False se não decifrar ou se o zip estiver ruim."""
    caminho, origem = _localizar_kit()
    resultado = {"ok": False, "tamanho": 0, "sha256": "", "arquivos": 0, "origem": origem}
    if not caminho or not os.path.isfile(caminho):
        return resultado
    soma = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            soma.update(bloco)
    resultado["tamanho"] = os.path.getsize(caminho)
    resultado["sha256"] = soma.hexdigest()[:12]
    try:
        with zipfile.ZipFile(caminho) as z:
            resultado["arquivos"] = len(z.infolist())
            integro = z.testzip() is None          # confere o CRC de cada arquivo do zip
    except Exception:                            # zip ruim (BadZipFile, CRC, zlib...): não está pronto
        return resultado
    resultado["ok"] = bool(integro and resultado["arquivos"] > 0)
    return resultado
