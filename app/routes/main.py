from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from ..extensions import csrf, limiter
from ..models.key import Key
from ..models.site_config import SiteConfig
from ..models.download import Download

bp = Blueprint("main", __name__)

# Eventos de comportamento aceitos pelo beacon da LP. Whitelist fechada:
# qualquer outro valor é descartado sem gravar nada.
LP_EVENTOS_PERMITIDOS = {
    "lp_scroll_25", "lp_scroll_50", "lp_scroll_75", "lp_scroll_100",
    "lp_viu_oferta", "lp_form_focus", "lp_cta_hero", "lp_cta_bar", "lp_whatsapp",
}


@bp.route("/")
def home():
    """O domínio raiz é o endereço impresso nas artes e nos PDFs grátis antigos
    das ferramentas, então abre as ferramentas. A página do sistema desktop mudou
    para /sistema; clique de anúncio do Google (gclid) que ainda aponte para cá
    vai para lá. fbclid não conta: o Facebook e o Instagram o colocam em TODO
    link clicado, inclusive post orgânico e bio, que é justamente quem procura
    as ferramentas."""
    from urllib.parse import urlparse
    from flask import session
    from .ferramentas import META_IDIOMA, com_query, pagina_inicio
    if request.args.get("gclid"):
        return redirect(com_query(url_for("main.sistema")))
    # "Digitou só o domínio" só quando não veio de uma página do próprio site
    # (logout, páginas de erro e links internos também trazem para cá)
    ref = urlparse(request.referrer or "").hostname
    externo = not ref or ref != (request.host or "").split(":")[0]
    idioma = request.accept_languages.best_match(["pt", "es", "en"], default="pt")
    if idioma in ("es", "en"):
        destino = url_for(META_IDIOMA[idioma]["endpoint"])
        if externo and not session.get("ferr_origem"):
            destino = url_for(META_IDIOMA[idioma]["endpoint"], o="raiz")
        return redirect(destino)
    return pagina_inicio(origem_padrao="raiz" if externo else None)


@bp.route("/sistema")
def sistema():
    # visita para o painel Acessos: evento próprio (sistema_view) para não entrar no funil da
    # LP de anúncio (/lp) do painel de Tráfego. Não conta o admin, HEAD, nem quem chega aqui
    # redirecionado pelo próprio site (depois de sair da conta ou de um acesso negado).
    from flask import session
    from flask_login import current_user
    # lido antes de gravar a visita: vai na mesma transação do INSERT (depois do commit
    # seria outra transação, com mais idas e voltas ao banco)
    keys_disponiveis = Key.total_disponiveis()
    redirecionado = session.pop("sem_visita", None)
    if not (redirecionado or request.method == "HEAD" or getattr(current_user, "is_admin", False)):
        from ..models.traffic_event import TrafficEvent
        TrafficEvent.registrar("sistema_view", request, produto="rd_os", slug="sistema")
    cfg = SiteConfig.get_all()
    return render_template("marketing/home.html",
                           keys_disponiveis=keys_disponiveis, cfg=cfg)


@bp.route("/recursos")
def recursos():
    return render_template("marketing/recursos.html")


@bp.route("/como-funciona")
def como_funciona():
    return render_template("marketing/como_funciona.html")


@bp.route("/planos")
def planos():
    keys_disponiveis = Key.total_disponiveis()
    return render_template("marketing/planos.html", keys_disponiveis=keys_disponiveis)


@bp.route("/faq")
def faq():
    return render_template("marketing/faq.html")


@bp.route("/contato", methods=["GET", "POST"])
def contato():
    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        email = request.form.get("email", "").strip()
        mensagem = request.form.get("mensagem", "").strip()
        if nome and email and mensagem:
            from ..services.email_service import send_email
            send_email(
                to=current_app.config.get("MAIL_USERNAME", ""),
                subject=f"Contato via Site — {nome}",
                template="emails/contato_interno.html",
                nome=nome, email=email, mensagem=mensagem,
            )
            flash("Mensagem enviada! Retornaremos em até 24h.", "success")
        else:
            flash("Preencha todos os campos.", "danger")
        return redirect(url_for("main.contato"))
    return render_template("marketing/contato.html")


@bp.route("/lp")
def lp():
    """Landing page de conversão (tráfego pago) — sem menu, um único CTA."""
    from ..models.traffic_event import TrafficEvent
    keys_disponiveis = Key.total_disponiveis()      # antes do commit da visita: mesma transação
    TrafficEvent.registrar("lp_view", request)

    # Sem preço "De": nunca houve um preço anterior praticado (decisão do Rodrigo, 28/09/2026)
    preco = float(SiteConfig.get("produto_preco", "297.00"))
    parcela = preco * 1.2 / 12  # 12x com acréscimo embutido (~20%)

    def _fmt(v):
        return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

    return render_template(
        "marketing/lp.html",
        preco=preco,
        preco_fmt=_fmt(preco),
        parcela_fmt=_fmt(parcela),
        keys_disponiveis=keys_disponiveis,
    )


@bp.route("/lp/evento", methods=["POST"])
@csrf.exempt  # beacon anônimo via sendBeacon — não carrega token CSRF
@limiter.limit("60 per minute")  # visita normal gera no máx. 9 eventos
def lp_evento():
    """Registra eventos de comportamento na LP (scroll, oferta visível,
    foco no formulário, cliques em CTA). Sem dados pessoais: só o tipo
    do evento + device/IP que o TrafficEvent já registra para visitas."""
    tipo = (request.form.get("tipo") or "").strip()
    if tipo not in LP_EVENTOS_PERMITIDOS:
        return "", 204
    from ..models.traffic_event import TrafficEvent
    TrafficEvent.registrar(tipo, request)
    return "", 204


@bp.route("/privacidade")
def privacidade():
    return render_template("marketing/privacidade.html")


@bp.route("/termos")
def termos():
    return render_template("marketing/termos.html")


@bp.route("/health")
def health():
    from flask import jsonify
    return jsonify({"status": "ok"}), 200


@bp.route("/google406f49718ddc28fe.html")
def google_search_console():
    """Verificação da propriedade https://rdos.rdsolucoes.eco.br/ no Google Search
    Console (conta do Rodrigo, 30/11/2026). Não remover: o Google confere de tempos
    em tempos e a propriedade perde a verificação sem este arquivo."""
    from flask import Response
    return Response("google-site-verification: google406f49718ddc28fe.html", mimetype="text/html")


@bp.route("/robots.txt")
def robots():
    from flask import Response
    base = current_app.config["BASE_URL"]
    content = (f"User-agent: *\nDisallow: /admin/\nDisallow: /auth/\nDisallow: /payment/\n"
               f"Disallow: /kit-laudo-caixa-dagua/baixar/\nSitemap: {base}/sitemap.xml\n")
    return Response(content, mimetype="text/plain")


@bp.route("/sitemap.xml")
def sitemap():
    from flask import Response
    base = current_app.config["BASE_URL"]
    # a raiz não entra: ela mostra as ferramentas, cujo endereço canônico é /ferramentas
    pages = ["/ferramentas", "/orcamento", "/ordem-de-servico", "/ferramentas/pro", "/kit-laudo-caixa-dagua",
             "/sistema", "/recursos", "/como-funciona", "/planos", "/faq", "/contato"]
    urls = "\n".join(f"  <url><loc>{base}{p}</loc></url>" for p in pages)

    # Gerador de antes e depois: as três versões apontam umas para as outras (hreflang)
    versoes = [("pt-BR", "/antes-e-depois"), ("es", "/es/antes-y-despues"), ("en", "/en/before-and-after")]
    alternadas = "".join(
        f'\n    <xhtml:link rel="alternate" hreflang="{h}" href="{base}{c}"/>' for h, c in versoes
    ) + f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{base}/en/before-and-after"/>'
    urls += "".join(f"\n  <url><loc>{base}{c}</loc>{alternadas}\n  </url>" for _, c in versoes)

    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">
{urls}
</urlset>"""
    return Response(xml, mimetype="application/xml")
