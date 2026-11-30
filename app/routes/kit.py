"""Venda e entrega do Kit Laudo e Certificado de Caixa d'Água (produto digital).

Mesmo caminho do Pro das ferramentas: nome e e-mail -> Mercado Pago (Pix ou
cartão, à vista) -> webhook/retorno aprovam o pedido -> link de download com
token, na tela (mesmo navegador) e no e-mail. O .zip fica fora de static/ e só
sai por /kit-laudo-caixa-dagua/baixar/<token>.
"""
import hmac
import os
import re
import secrets
from urllib.parse import urlparse

from flask import (Blueprint, abort, current_app, flash, jsonify, make_response, redirect, render_template,
                   request, send_file, session, url_for)
from flask_login import current_user
from flask_wtf.csrf import CSRFError

from ..extensions import csrf, db, limiter
from ..models.kit import KitPedido
from ..models.order import Order
from ..services import kit_service as ks
from .ferramentas import (EMAIL_RE, NOME_PROIBIDO, ORIGEM_RE, _mascarar_email, _pagamentos_ativos, _sem_cache,
                          versao_estatico)

bp = Blueprint("kit", __name__)

PAGINA = ks.CAMINHO_PAGINA                     # /kit-laudo-caixa-dagua
SLUG = "kit-laudo"
TOKEN_RE = re.compile(r"^[A-Za-z0-9_\-]{20,80}$")
WA_ORIGEM = ks.WA_ORIGEM_KIT                     # 1ª linha de todo link wa.me daqui (origem do contato)


# ---------------------------------------------------------------------- apoio
@bp.context_processor
def _contexto_kit():
    return {"versao_estatico": versao_estatico, "wa_kit": _link_whatsapp,
            "email_contato_kit": ks.EMAIL_CONTATO_KIT,
            "termos_kit_url": url_for("ferramentas.termos") + "#" + ks.TERMOS_ANCORA_KIT}


def _link_whatsapp(extra="Olá!"):
    """wa.me com a mensagem pronta começando pela origem (regra do Rodrigo)."""
    return ks.link_whatsapp_kit(extra)


def _url_absoluta(endpoint, **valores):
    return current_app.config["BASE_URL"].rstrip("/") + url_for(endpoint, **valores)


def _origem():
    """?o= do link (anúncio, post, bio) guardado na sessão para os eventos seguintes."""
    bruto = (request.args.get("o") or "").strip().lower()[:40]
    if bruto and ORIGEM_RE.match(bruto) and not bruto.startswith("p:"):
        session["kit_origem"] = bruto
        return bruto
    return session.get("kit_origem")


def _registrar(tipo, order_id=None, detalhe=None):
    """Grava o evento no painel de tráfego (produto "kit"). Admin e HEAD não contam."""
    origem = _origem()
    if getattr(current_user, "is_admin", False) or request.method == "HEAD":
        return
    try:
        from ..models.traffic_event import TrafficEvent
        ref = urlparse(request.referrer or "").hostname
        if ref and ref not in (request.host or ""):
            detalhe = f"{detalhe or ''}:ref:{ref}".lstrip(":")
        TrafficEvent.registrar(tipo, request, order_id=order_id, produto="kit", slug=SLUG, detalhe=detalhe,
                               origem=origem)
    except Exception as e:                      # rastreio nunca derruba a página
        db.session.rollback()
        current_app.logger.warning(f"Rastreio do kit falhou: {e}")


def _sem_indice(resp):
    resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    return resp


def _json_ld(canonical, og_image, preco):
    return {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": ks.PRODUTO_KIT_NOME,
        "description": "Modelos prontos para preencher, baseados em normas e orientações oficiais, com indicação "
                       "das fontes. São 12 itens. Modelos editáveis em Word: relatório de execução de serviço de "
                       "reparo (para quem não tem registro em conselho), laudo técnico de reparo (para profissional "
                       "registrado), termo de garantia, certificado e relatório de limpeza e desinfecção, checklist "
                       "de verificação e segurança, comunicado aos moradores, orçamento prévio, etiquetas de limpeza "
                       "e de reparo e recibo de pagamento. Em PDF: guia rápido e exemplo preenchido. O checklist e "
                       "as etiquetas também vêm em PDF para imprimir.",
        "brand": {"@type": "Brand", "name": "RD Soluções"},
        "image": og_image,
        "url": canonical,
        "offers": {
            "@type": "Offer",
            "price": f"{preco:.2f}",
            "priceCurrency": "BRL",
            "availability": "https://schema.org/InStock",
            "url": canonical,
            "seller": {"@type": "Organization", "name": "RD Soluções"},
            # Produto digital: entrega na hora, sem frete, no Brasil.
            "shippingDetails": {
                "@type": "OfferShippingDetails",
                "shippingRate": {"@type": "MonetaryAmount", "value": "0", "currency": "BRL"},
                "shippingDestination": {"@type": "DefinedRegion", "addressCountry": "BR"},
                "deliveryTime": {
                    "@type": "ShippingDeliveryTime",
                    "handlingTime": {"@type": "QuantitativeValue", "minValue": 0, "maxValue": 0, "unitCode": "DAY"},
                    "transitTime": {"@type": "QuantitativeValue", "minValue": 0, "maxValue": 0, "unitCode": "DAY"},
                },
            },
            # Desistência em 7 dias com devolução integral (CDC, art. 49), como na página e nos termos.
            "hasMerchantReturnPolicy": {
                "@type": "MerchantReturnPolicy",
                "applicableCountry": "BR",
                "returnPolicyCategory": "https://schema.org/MerchantReturnFiniteReturnWindow",
                "merchantReturnDays": 7,
                "returnFees": "https://schema.org/FreeReturn",
                "refundType": "https://schema.org/FullRefund",
            },
        },
    }


# ---------------------------------------------------------------------- página de venda
@bp.route(PAGINA)
def pagina():
    _registrar("lp_view")
    preco = ks.preco_kit()
    canonical = _url_absoluta("kit.pagina")
    og_image = _url_absoluta("static", filename="kit-laudo/og-kit-laudo.jpg")
    resp = make_response(render_template(
        "kit/pagina.html",
        preco=preco, preco_fmt=ks.preco_kit_formatado(), pagamentos_ativos=_pagamentos_ativos(),
        canonical=canonical, og_image=og_image, json_ld=_json_ld(canonical, og_image, preco),
        max_downloads=ks.MAX_DOWNLOADS, itens_kit=ks.ITENS_KIT, aviso_kit=ks.AVISO_KIT,
    ))
    # logado, o formulário mostra o e-mail da conta: não pode ir para cache compartilhado
    return _sem_cache(resp) if current_user.is_authenticated else resp


@bp.route(PAGINA + "/comprar", methods=["POST"])
@limiter.limit("15 per hour;5 per minute")
def comprar():
    """Pede nome e e-mail (ou usa a conta logada) e manda para o Mercado Pago.
    Conta nova é criada com senha aleatória; o kit não precisa de login."""
    from ..models.user import User

    destino_form = url_for("kit.pagina") + "#comprar"
    if not _pagamentos_ativos():
        flash("As vendas estão pausadas por alguns minutos. Tente de novo daqui a pouco.", "warning")
        return redirect(destino_form)

    if current_user.is_authenticated:
        user = current_user._get_current_object()
    else:
        nome = (request.form.get("nome") or "").strip()[:120]
        email = (request.form.get("email") or "").strip().lower()[:180]
        telefone = (request.form.get("whatsapp") or "").strip()[:20]     # coluna users.telefone: 20
        if len(nome) < 3 or NOME_PROIBIDO.search(nome):
            flash("Escreva o seu nome (só letras, números e pontuação comum).", "danger")
            return redirect(destino_form)
        if not EMAIL_RE.match(email):
            flash("Escreva um e-mail válido: é nele que chega o link do kit.", "danger")
            return redirect(destino_form)

        user = User.query.filter_by(email=email).first()
        if not user:
            user = User(nome=nome, email=email, telefone=telefone)
            user.set_senha(secrets.token_urlsafe(32))
            db.session.add(user)
            db.session.commit()

    preco = ks.preco_kit()
    # Pedido deste navegador: se já foi pago, mostra o download em vez de cobrar de novo;
    # se ficou pendente (voltou do Mercado Pago sem pagar) e o preço é o mesmo, reaproveita.
    # Também reaproveita o pedido "cancelled" com um pagamento ainda em aberto no Mercado Pago
    # (cartão recusado e depois um Pix gerado e não pago no mesmo checkout): assim o Pix antigo
    # e o novo pagamento caem no MESMO pedido, e um 2º pagamento aprovado vira "pagamento_duplicado".
    # Pedido de outro navegador nunca é reaproveitado (a tela de retorno mostra o download).
    order = None
    anterior = db.session.get(Order, session.get("kit_pedido")) if session.get("kit_pedido") else None
    if anterior and anterior.user_id == user.id and ks.eh_pedido_kit(anterior):
        kp = ks.pedido_do_kit(anterior)
        if anterior.status == "approved" and not kp.revogado:
            flash("Você já comprou o kit neste navegador. O download está aqui.", "success")
            return redirect(url_for("kit.retorno", situacao="sucesso", external_reference=anterior.id))
        em_aberto = anterior.status == "pending" or (anterior.status == "cancelled"
                                                     and anterior.mp_status in ks.MP_STATUS_EM_ABERTO)
        if em_aberto and abs(float(anterior.valor) - preco) < 0.005:
            order = anterior
            order.status = "pending"            # checkout novo para o mesmo pedido
    if not order:
        order = Order(numero_pedido=Order.gerar_numero(), user_id=user.id,
                      produto_nome=ks.PRODUTO_KIT_NOME, valor=preco, status="pending")
        db.session.add(order)
        db.session.flush()
        db.session.add(KitPedido(order_id=order.id))
    db.session.commit()
    session["kit_pedido"] = order.id

    try:
        from ..services.payment_service import criar_preferencia
        preference = criar_preferencia(
            order, user,
            item_id="rd-kit-laudo-caixa-dagua",
            descricao="Modelos editáveis (Word e PDF) de laudo de reparo, certificado e relatório de limpeza, "
                      "checklist e comunicado",
            retorno=PAGINA,
            descritor="RD KIT LAUDO",
            parcelas=1,
            tipos_excluidos=("ticket", "atm"),      # boleto demora dias e custa caro numa venda de R$ 27
        )
        order.mp_preference_id = preference.get("id")
        db.session.commit()
        init_point = preference.get("init_point") or preference.get("sandbox_init_point")
        if not init_point:
            raise RuntimeError("init_point não retornado pelo Mercado Pago.")
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Erro ao criar preferência MP (kit de laudo): {e}")
        flash("Não consegui abrir o pagamento agora. Tente de novo em instantes.", "danger")
        return redirect(destino_form)

    _registrar("checkout_start", order_id=order.id)
    return redirect(init_point)


# ---------------------------------------------------------------------- volta do Mercado Pago
@bp.route(PAGINA + "/<situacao>")
@limiter.limit("30 per minute")
def retorno(situacao):
    """Volta do Mercado Pago (sucesso, pendente ou falha)."""
    if situacao not in ("sucesso", "pendente", "falha"):
        abort(404)
    order_id = request.args.get("external_reference") or session.get("kit_pedido")
    order = db.session.get(Order, order_id) if order_id else None
    if order and not ks.eh_pedido_kit(order):
        order = None

    # Não espera o webhook: confere o pagamento direto no Mercado Pago. É idempotente
    # e usa o external_reference que vem do próprio Mercado Pago, não o da URL.
    payment_id = request.args.get("payment_id") or request.args.get("collection_id") or ""
    if order and order.status != "approved" and situacao != "falha" and payment_id.isdigit():
        try:
            from .payment import _processar_pagamento
            _processar_pagamento(payment_id)
            db.session.refresh(order)
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Conferência do pagamento {payment_id} no retorno (kit) falhou: {e}")

    kp = ks.pedido_do_kit(order)
    # Cartão recusado (o webhook cancelou o pedido) e depois um Pix gerado e não pago no mesmo
    # checkout: o pagamento ainda pode ser aprovado. Não é "falha" ("Nada foi cobrado / Tentar de
    # novo" levaria a pagar duas vezes): fica "pendente", com a página se atualizando sozinha.
    pagamento_em_aberto = bool(order and order.status == "cancelled"
                               and order.mp_status in ks.MP_STATUS_EM_ABERTO)
    if order and order.status == "approved" and kp and not kp.revogado:
        estado = "aprovado"
    elif order and (order.status == "refunded" or (kp and kp.revogado)):
        estado = "reembolsado"
    elif situacao == "falha" or (order and order.status == "cancelled" and not pagamento_em_aberto):
        estado = "falha"
    else:
        estado = "pendente"

    # o botão de download só aparece no navegador que fez a compra; nos outros, só o aviso do e-mail
    mesmo_navegador = bool(order and session.get("kit_pedido") == order.id)
    link = ks.link_download(kp.token) if estado == "aprovado" and mesmo_navegador and kp.token else None

    if situacao == "sucesso" and estado == "aprovado":
        _registrar("checkout_success", order_id=order.id)
    elif situacao == "falha":
        _registrar("checkout_fail", order_id=order.id if order else None)

    resp = make_response(render_template(
        "kit/retorno.html",
        estado=estado, situacao=situacao, order=order, link=link,
        email_mascarado=_mascarar_email(order.user.email) if order and order.user else "",
        max_downloads=ks.MAX_DOWNLOADS,
        wa_suporte=_link_whatsapp(f"Comprei o kit (pedido {order.numero_pedido}) e preciso de ajuda."
                                  if order else "Preciso de ajuda com a compra do kit."),
    ))
    return _sem_indice(_sem_cache(resp))


# ---------------------------------------------------------------------- download
@bp.route(PAGINA + "/baixar/<token>")
@limiter.limit("60 per hour;10 per minute")
def baixar(token):
    if not TOKEN_RE.match(token or ""):
        abort(404)
    kp = KitPedido.query.filter_by(token=token).first()
    if kp is None:
        abort(404)
    order = db.session.get(Order, kp.order_id)

    def aviso(estado, codigo):
        numero = order.numero_pedido if order else ""
        resp = make_response(render_template(
            "kit/aviso.html", estado=estado, numero=numero, max_downloads=ks.MAX_DOWNLOADS,
            wa_suporte=_link_whatsapp(f"Não consegui baixar o kit (pedido {numero})." if numero
                                      else "Não consegui baixar o kit."),
        ), codigo)
        if estado == "preparando":
            resp.headers["Retry-After"] = "300"
        return _sem_indice(_sem_cache(resp))

    if order is None or order.status != "approved" or kp.revogado:
        return aviso("cancelado", 410)
    if kp.downloads >= ks.MAX_DOWNLOADS:
        return aviso("limite", 403)

    caminho = ks.caminho_do_kit()          # .zip comum ou kit.bin decifrado; None se indisponível
    if not caminho or not os.path.isfile(caminho):
        current_app.logger.error(f"Kit de laudo: arquivo indisponível (pedido {order.numero_pedido}).")
        return aviso("preparando", 503)

    if request.method != "HEAD":          # HEAD (prévia de link, verificador) não gasta download
        if not ks.contar_download(kp):
            return aviso("limite", 403)
        _registrar("download", order_id=order.id)

    try:
        # conditional=False: sem Range (206) nem 304. Cada GET entrega o arquivo inteiro e conta 1
        # download; gerenciador de download que pede o arquivo em partes não gasta vários.
        resp = send_file(caminho, as_attachment=True, download_name=ks.NOME_DOWNLOAD, max_age=0,
                         mimetype="application/zip", conditional=False)
    except OSError as e:                  # apagado entre a conferência e o envio
        current_app.logger.error(f"Kit de laudo: falha ao enviar {caminho}: {e}")
        return aviso("preparando", 503)
    resp.headers["Accept-Ranges"] = "none"
    return _sem_indice(_sem_cache(resp))


# ---------------------------------------------------------------------- verificação no ar
def _token_blog_valido():
    """Mesmo cabeçalho e variável do blog_api.py (X-Blog-Token e BLOG_API_TOKEN), com compare_digest."""
    esperado = os.environ.get("BLOG_API_TOKEN", "")
    recebido = request.headers.get("X-Blog-Token", "")
    return bool(esperado) and hmac.compare_digest(recebido.encode("utf-8"), esperado.encode("utf-8"))


@bp.route("/api/kit/verificar")
@csrf.exempt
@limiter.limit("10 per minute")
def api_verificar():
    """Confere no ar, antes da 1ª venda, se o servidor consegue abrir o arquivo do kit.
    Responde só tamanho, começo do sha256, número de arquivos do zip e origem: nunca o arquivo."""
    if not _token_blog_valido():
        resp = jsonify({"ok": False, "erro": "não autorizado"})
        resp.status_code = 401
    else:
        dados = ks.verificar_kit()
        resp = jsonify(dados)
        resp.status_code = 200 if dados["ok"] else 503
    return _sem_indice(_sem_cache(resp))


# ---------------------------------------------------------------------- erros
@bp.errorhandler(CSRFError)
def _csrf_vencido(e):
    """Formulário aberto por muito tempo: volta à página com um aviso, sem a página crua de erro 400."""
    flash("A página ficou aberta por muito tempo. Tente de novo.", "warning")
    return redirect(url_for("kit.pagina") + "#comprar")
