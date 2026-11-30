import os
import re
import csv
import io
from datetime import datetime, timedelta, timezone
from collections import OrderedDict
from functools import wraps
from flask import (Blueprint, render_template, redirect, url_for, flash,
                   request, current_app, Response, jsonify, session)
from flask_login import login_required, current_user
from ..extensions import db
from ..models.user import User
from ..models.order import Order
from ..models.key import Key
from ..models.license import License
from ..models.download import Download
from ..models.log import Log
from ..models.site_config import SiteConfig
from ..models.traffic_event import TrafficEvent

bp = Blueprint("admin", __name__)


def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_admin:
            flash("Acesso restrito a administradores.", "danger")
            session["sem_visita"] = True        # não conta como visita em /sistema
            return redirect(url_for("main.sistema"))
        return fn(*args, **kwargs)
    return wrapped


# ── Dashboard ──────────────────────────────────────────────────────────────────

@bp.route("/")
@bp.route("/dashboard")
@admin_required
def dashboard():
    from sqlalchemy import func, extract
    now = datetime.now()

    receita_total = db.session.query(func.sum(Order.valor)).filter_by(status="approved").scalar() or 0.0
    pedidos_aprovados = Order.query.filter_by(status="approved").count()
    receita_mes = db.session.query(func.sum(Order.valor)).filter(
        Order.status == "approved",
        extract("month", Order.approved_at) == now.month,
        extract("year", Order.approved_at) == now.year,
    ).scalar() or 0.0
    ticket_medio = (receita_total / pedidos_aprovados) if pedidos_aprovados else 0.0

    stats = {
        "total_clientes": User.query.filter_by(is_admin=False).count(),
        "total_pedidos": Order.query.count(),
        "pedidos_aprovados": pedidos_aprovados,
        "keys_disponiveis": Key.total_disponiveis(),
        "receita_total": float(receita_total),
        "receita_mes": float(receita_mes),
        "ticket_medio": float(ticket_medio),
    }

    # Gráfico: últimos 12 meses
    from calendar import month_abbr
    meses_labels = []
    meses_values = []
    for i in range(11, -1, -1):
        import calendar
        m = (now.month - i - 1) % 12 + 1
        y = now.year - ((now.month - i - 1) // 12 + (1 if (now.month - i - 1) < 0 else 0))
        if (now.month - i - 1) < 0:
            y = now.year - 1
            m = (now.month - i - 1) % 12 + 1
        total = db.session.query(func.sum(Order.valor)).filter(
            Order.status == "approved",
            extract("month", Order.approved_at) == m,
            extract("year", Order.approved_at) == y,
        ).scalar() or 0
        meses_labels.append(f"{month_abbr[m]}/{str(y)[2:]}")
        meses_values.append(float(total))

    pedidos_recentes = Order.query.order_by(Order.created_at.desc()).limit(10).all()
    logs_recentes = Log.query.order_by(Log.created_at.desc()).limit(20).all()

    return render_template("admin/dashboard.html",
                           stats=stats,
                           grafico_labels=meses_labels,
                           grafico_values=meses_values,
                           pedidos_recentes=pedidos_recentes,
                           logs_recentes=logs_recentes)


# ── Clientes ───────────────────────────────────────────────────────────────────

@bp.route("/clientes")
@admin_required
def clientes():
    if request.args.get("export") == "csv":
        return _exportar_clientes_csv()

    q = request.args.get("q", "").strip()
    tem_licenca = request.args.get("tem_licenca", "")
    page = request.args.get("page", 1, type=int)

    from sqlalchemy import exists as sa_exists
    query = User.query.filter_by(is_admin=False)
    if q:
        query = query.filter(
            (User.nome.ilike(f"%{q}%")) | (User.email.ilike(f"%{q}%"))
        )
    if tem_licenca == "1":
        subq = sa_exists().where(License.user_id == User.id)
        query = query.filter(subq)
    elif tem_licenca == "0":
        subq = sa_exists().where(License.user_id == User.id)
        query = query.filter(~subq)

    pagination = query.order_by(User.created_at.desc()).paginate(page=page, per_page=25, error_out=False)
    return render_template("admin/clientes.html", clientes=pagination.items,
                           pagination=pagination, q=q, tem_licenca=tem_licenca)


def _exportar_clientes_csv():
    users = User.query.filter_by(is_admin=False).order_by(User.created_at.desc()).all()
    output = io.StringIO()
    w = csv.writer(output)
    w.writerow(["Nome", "Email", "Telefone", "Empresa", "Cadastrado em"])
    for u in users:
        w.writerow([u.nome, u.email, u.telefone or "", u.empresa or "",
                    u.created_at.strftime("%d/%m/%Y %H:%M")])
    output.seek(0)
    return Response(output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=clientes.csv"})


# ── Pedidos ────────────────────────────────────────────────────────────────────

@bp.route("/pedidos")
@admin_required
def pedidos():
    if request.args.get("export") == "csv":
        return _exportar_pedidos_csv()

    q = request.args.get("q", "").strip()
    status_filter = request.args.get("status", "")
    page = request.args.get("page", 1, type=int)
    user_id = request.args.get("user_id", "")

    query = Order.query
    if q:
        query = query.filter(Order.numero_pedido.ilike(f"%{q}%"))
    if status_filter:
        query = query.filter_by(status=status_filter)
    if user_id:
        query = query.filter_by(user_id=user_id)

    pagination = query.order_by(Order.created_at.desc()).paginate(page=page, per_page=25, error_out=False)
    # Kit de laudo: marca os pedidos do kit da página (downloads usados, link cancelado)
    from ..models.kit import KitPedido
    ids = [p.id for p in pagination.items]
    kits = {kp.order_id: kp for kp in KitPedido.query.filter(KitPedido.order_id.in_(ids)).all()} if ids else {}
    from ..services.kit_service import MAX_DOWNLOADS
    return render_template("admin/pedidos.html", pedidos=pagination.items,
                           pagination=pagination, q=q, status_filter=status_filter,
                           kits=kits, kit_max_downloads=MAX_DOWNLOADS)


def _exportar_pedidos_csv():
    orders = Order.query.order_by(Order.created_at.desc()).all()
    output = io.StringIO()
    w = csv.writer(output)
    w.writerow(["Número", "Cliente", "E-mail", "Valor", "Status", "Método", "Data"])
    for o in orders:
        w.writerow([o.numero_pedido, o.user.nome if o.user else "", o.user.email if o.user else "",
                    f"{float(o.valor):.2f}", o.status, o.mp_payment_method or "",
                    o.created_at.strftime("%d/%m/%Y %H:%M")])
    output.seek(0)
    return Response(output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=pedidos.csv"})


@bp.route("/pedidos/<string:order_id>/reenviar-email", methods=["POST"])
@admin_required
def reenviar_email(order_id):
    order = Order.query.get_or_404(order_id)
    from ..services import kit_service as ks
    if ks.eh_pedido_kit(order):
        # Kit de laudo: reenvia o e-mail com o link de download (o mesmo link; cria se faltar)
        if order.status != "approved":
            flash(f"Pedido {order.numero_pedido} do kit não está aprovado: não há link para reenviar.", "warning")
            return redirect(url_for("admin.pedidos"))
        from ..services.email_service import enviar_kit_laudo
        link = ks.liberar_kit(order)
        ok = enviar_kit_laudo(order, order.user, link)
        Log.registrar("kit_email_reenviado" if ok else "kit_email_falhou",
                      f"order={order.numero_pedido} user={order.user.email} admin={current_user.email}",
                      user_id=order.user_id)
        if ok:
            flash(f"E-mail do kit reenviado para {order.user.email} com o link de download.", "success")
        else:
            flash(f"Não consegui reenviar o e-mail do kit para {order.user.email}. Veja os logs.", "danger")
        return redirect(url_for("admin.pedidos"))
    if order.status != "approved" or not order.license:
        flash("Pedido não aprovado ou sem licença.", "warning")
        return redirect(url_for("admin.pedidos"))
    from ..services.email_service import enviar_confirmacao_compra
    ok = enviar_confirmacao_compra(order, order.license, order.user)
    flash("E-mail reenviado!" if ok else "Erro ao reenviar e-mail.", "success" if ok else "danger")
    return redirect(url_for("admin.pedidos"))


@bp.route("/pedidos/<string:order_id>/kit-zerar-downloads", methods=["POST"])
@admin_required
def kit_zerar_downloads(order_id):
    """Kit de laudo: o cliente atingiu o limite de downloads e pediu ajuda (suporte)."""
    order = Order.query.get_or_404(order_id)
    from ..services import kit_service as ks
    antes = ks.zerar_downloads(order)
    if antes is None:
        flash("Este pedido não é do kit de laudo.", "warning")
        return redirect(url_for("admin.pedidos"))
    Log.registrar("kit_downloads_zerados",
                  f"order={order.numero_pedido} antes={antes} admin={current_user.email}", user_id=order.user_id)
    flash(f"Contador de downloads do pedido {order.numero_pedido} zerado (estava em {antes}).", "success")
    return redirect(url_for("admin.pedidos"))


# ── Keys ────────────────────────────────────────────────────────────────────────

@bp.route("/keys")
@admin_required
def keys():
    status_filter = request.args.get("status_filter", "")
    page = request.args.get("page", 1, type=int)
    query = Key.query
    if status_filter:
        query = query.filter_by(status=status_filter)

    pagination = query.order_by(Key.id.desc()).paginate(page=page, per_page=50, error_out=False)
    total_disponiveis = Key.query.filter_by(status="disponivel").count()
    total_vendidas = Key.query.filter_by(status="vendida").count()
    total_reservadas = Key.query.filter_by(status="reservada").count()
    total_geral = Key.query.count()

    return render_template("admin/keys.html",
                           keys=pagination.items,
                           pagination=pagination,
                           status_filter=status_filter,
                           total_disponiveis=total_disponiveis,
                           total_vendidas=total_vendidas,
                           total_reservadas=total_reservadas,
                           total_geral=total_geral)


@bp.route("/keys/importar", methods=["POST"])
@admin_required
def importar_keys():
    raw = ""
    file = request.files.get("keys_file")
    if file and file.filename:
        raw = file.read().decode("utf-8", errors="ignore")
    else:
        raw = request.form.get("keys_texto", "")

    # Extrai somente tokens no formato XXXX-XXXX-XXXX-XXXX de cada linha
    KEY_RE = re.compile(r'\b([A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4})\b')
    linhas = [l.strip() for l in raw.replace(",", "\n").splitlines()]
    candidatas = list(dict.fromkeys(
        match.group(1)
        for linha in linhas
        if linha and not linha.startswith("#")
        for match in [KEY_RE.search(linha.upper())]
        if match
    ))

    if not candidatas:
        flash("Nenhuma key válida encontrada no arquivo.", "warning")
        return redirect(url_for("admin.keys"))

    # 1 query para buscar todas as já existentes de uma vez
    existentes = {k.key for k in Key.query.filter(Key.key.in_(candidatas)).all()}
    novas = [k for k in candidatas if k not in existentes]
    duplicadas = len(candidatas) - len(novas)

    now = datetime.now(timezone.utc)
    for k in novas:
        db.session.add(Key(key=k, status="disponivel", created_at=now))
    db.session.commit()
    importadas = len(novas)
    flash(f"{importadas} keys importadas. {duplicadas} duplicadas ignoradas.", "success")
    return redirect(url_for("admin.keys"))


# ── Licenças ───────────────────────────────────────────────────────────────────

@bp.route("/licencas")
@admin_required
def licencas():
    q = request.args.get("q", "").strip()
    status_filter = request.args.get("status_filter", "")
    page = request.args.get("page", 1, type=int)

    query = License.query.join(User)
    if q:
        query = query.filter(
            (User.nome.ilike(f"%{q}%")) | (User.email.ilike(f"%{q}%"))
        )
    if status_filter:
        query = query.filter(License.status == status_filter)

    pagination = query.order_by(License.created_at.desc()).paginate(page=page, per_page=25, error_out=False)
    return render_template("admin/licencas.html",
                           licencas=pagination.items,
                           pagination=pagination,
                           q=q,
                           status_filter=status_filter)


@bp.route("/licencas/<string:lic_id>/status", methods=["POST"])
@admin_required
def alterar_status_licenca(lic_id):
    lic = License.query.get_or_404(lic_id)
    novo = request.form.get("novo_status")
    if novo in ("ativa", "suspensa", "cancelada"):
        lic.status = novo
        db.session.commit()
        flash(f"Licença atualizada para '{novo}'.", "success")
    return redirect(url_for("admin.licencas"))


# ── Downloads ──────────────────────────────────────────────────────────────────

@bp.route("/downloads")
@admin_required
def downloads():
    versoes = Download.query.order_by(Download.created_at.desc()).all()
    return render_template("admin/downloads.html", versoes=versoes)


@bp.route("/downloads/nova", methods=["POST"])
@admin_required
def nova_versao():
    versao = request.form.get("versao", "").strip()
    nome = request.form.get("nome", "").strip()
    changelog = request.form.get("changelog", "").strip()
    ativo = bool(request.form.get("ativo"))
    url_externa = request.form.get("url_externa", "").strip()

    arquivo = request.files.get("arquivo")
    nome_arquivo = ""
    tamanho = "—"
    if arquivo and arquivo.filename:
        nome_arquivo = arquivo.filename
        folder = os.path.join(current_app.root_path, "static", "uploads", "versoes")
        os.makedirs(folder, exist_ok=True)
        dest = os.path.join(folder, nome_arquivo)
        arquivo.save(dest)
        size_bytes = os.path.getsize(dest)
        tamanho = f"{size_bytes / 1024 / 1024:.1f} MB"
    elif url_externa:
        nome_arquivo = url_externa.split("/")[-1].split("?")[0] or f"instalador_{versao}.exe"

    if not versao or (not nome_arquivo and not url_externa):
        flash("Versão e URL de download (ou arquivo) são obrigatórios.", "danger")
        return redirect(url_for("admin.downloads"))

    if ativo:
        Download.query.update({"ativo": False})

    d = Download(versao=versao, nome=nome or f"RD Soluções OS {versao}",
                 nome_arquivo=nome_arquivo, tamanho=tamanho, changelog=changelog,
                 ativo=ativo, url_externa=url_externa or None)
    db.session.add(d)
    db.session.commit()

    if ativo:
        SiteConfig.set("produto_versao_atual", versao)

    flash(f"Versão {versao} publicada!", "success")
    return redirect(url_for("admin.downloads"))


@bp.route("/downloads/<int:versao_id>/ativar", methods=["POST"])
@admin_required
def ativar_versao(versao_id):
    Download.query.update({"ativo": False})
    d = Download.query.get_or_404(versao_id)
    d.ativo = True
    db.session.commit()
    SiteConfig.set("produto_versao_atual", d.versao)
    flash(f"Versão {d.versao} definida como ativa.", "success")
    return redirect(url_for("admin.downloads"))


# ── Financeiro ─────────────────────────────────────────────────────────────────

@bp.route("/financeiro")
@admin_required
def financeiro():
    from sqlalchemy import func, extract
    from calendar import month_name as month_names
    now = datetime.now()

    receita_total = float(db.session.query(func.sum(Order.valor)).filter_by(status="approved").scalar() or 0)
    total_vendas = Order.query.filter_by(status="approved").count()
    ticket_medio = (receita_total / total_vendas) if total_vendas else 0.0

    receita_mes_atual = float(db.session.query(func.sum(Order.valor)).filter(
        Order.status == "approved",
        extract("month", Order.approved_at) == now.month,
        extract("year", Order.approved_at) == now.year,
    ).scalar() or 0)

    # Últimos 12 meses para gráfico
    grafico_labels = []
    grafico_values = []
    for i in range(11, -1, -1):
        offset = now.month - 1 - i
        y = now.year + offset // 12
        m = offset % 12 + 1
        if offset < 0:
            y = now.year - 1
            m = 12 + offset + 1
        total = float(db.session.query(func.sum(Order.valor)).filter(
            Order.status == "approved",
            extract("month", Order.approved_at) == m,
            extract("year", Order.approved_at) == y,
        ).scalar() or 0)
        from calendar import month_abbr
        grafico_labels.append(f"{month_abbr[m]}/{str(y)[2:]}")
        grafico_values.append(total)

    # Detalhamento mensal
    mensal = (
        db.session.query(
            extract("year", Order.approved_at).label("ano"),
            extract("month", Order.approved_at).label("mes"),
            func.sum(Order.valor).label("total"),
            func.count(Order.id).label("qtd"),
        )
        .filter(Order.status == "approved")
        .group_by("ano", "mes")
        .order_by(db.text("ano DESC, mes DESC"))
        .limit(24)
        .all()
    )

    meses_pt = ["", "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
                "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]

    detalhamento = []
    for row in mensal:
        rec = float(row.total or 0)
        qtd = row.qtd or 0
        detalhamento.append({
            "mes_label": f"{meses_pt[int(row.mes)]} {int(row.ano)}",
            "qtd": qtd,
            "receita": rec,
            "ticket": rec / qtd if qtd else 0,
            "pct": (rec / receita_total * 100) if receita_total else 0,
        })

    return render_template("admin/financeiro.html",
                           receita_total=receita_total,
                           receita_mes_atual=receita_mes_atual,
                           total_vendas=total_vendas,
                           ticket_medio=ticket_medio,
                           grafico_labels=grafico_labels,
                           grafico_values=grafico_values,
                           detalhamento=detalhamento)


# ── Configurações ──────────────────────────────────────────────────────────────

@bp.route("/configuracoes", methods=["GET", "POST"])
@admin_required
def configuracoes():
    if request.method == "POST":
        chaves_editaveis = [
            "site_name", "site_slogan", "site_email_contato", "site_whatsapp",
            "site_telefone", "site_url", "site_cnpj", "seo_title", "seo_description",
            "seo_keywords", "ga_id", "meta_pixel_id", "gads_id", "gads_conversion_label", "clarity_id", "clarity_api_token",
            "gads_developer_token", "gads_client_id", "gads_client_secret", "gads_refresh_token",
            "gads_customer_id", "gads_login_customer_id", "gads_campaign_id",
            "produto_nome", "produto_preco",
            "produto_versao", "mail_sender_name", "mail_footer", "mail_suporte",
        ]
        for chave in chaves_editaveis:
            valor = request.form.get(chave, "").strip()
            SiteConfig.set(chave, valor)

        vendas_abertas = "1" if request.form.get("vendas_abertas") else "0"
        SiteConfig.set("vendas_abertas", vendas_abertas)

        flash("Configurações salvas!", "success")
        return redirect(url_for("admin.configuracoes"))

    # fresco: o formulário mostra o que está no banco agora, nunca o cache do outro worker
    # (salvar de novo a partir de valores velhos desfaria a mudança recém-gravada)
    cfg = SiteConfig.get_all(fresco=True)
    return render_template("admin/configuracoes.html", cfg=cfg)


# ── Simular Compra ─────────────────────────────────────────────────────────────

@bp.route("/clientes/<string:user_id>/simular-compra", methods=["POST"])
@admin_required
def simular_compra(user_id):
    from ..services.key_service import assign_key
    from ..services.email_service import enviar_confirmacao_compra

    user = User.query.get_or_404(user_id)

    if user.is_admin:
        flash("Não é possível simular compra para um administrador.", "warning")
        return redirect(url_for("admin.clientes"))

    licenca_existente = License.query.filter_by(user_id=user_id, status="ativa").first()
    if licenca_existente:
        flash(f"{user.nome} já possui uma licença ativa.", "warning")
        return redirect(url_for("admin.clientes"))

    if Key.total_disponiveis() == 0:
        flash("Não há keys disponíveis. Importe keys antes de simular.", "danger")
        return redirect(url_for("admin.keys"))

    try:
        now = datetime.now(timezone.utc)
        order = Order(
            numero_pedido=Order.gerar_numero(),
            user_id=user_id,
            produto_nome="RD Soluções OS — Licença Vitalícia",
            valor=297.00,
            status="approved",
            mp_payment_id="SIMULADO",
            mp_status="approved",
            mp_payment_method="SIMULADO",
            mp_payment_type="TESTE",
            approved_at=now,
        )
        db.session.add(order)
        db.session.flush()

        license_ = assign_key(order)

        Log.registrar(
            acao="COMPRA_SIMULADA",
            detalhes=f"Admin {current_user.email} simulou compra para {user.email} | pedido {order.numero_pedido} | key {license_.key_obj.key}",
            user_id=user_id,
            ip=request.remote_addr,
        )

        enviar_email = request.form.get("enviar_email") == "1"
        if enviar_email:
            enviar_confirmacao_compra(order, license_, user)

        flash(
            f"✅ Compra simulada para {user.nome}! "
            f"Pedido: {order.numero_pedido} | Key: {license_.key_obj.key}"
            + (" | E-mail de confirmação enviado." if enviar_email else ""),
            "success"
        )
    except Exception as e:
        db.session.rollback()
        flash(f"Erro ao simular compra: {e}", "danger")

    return redirect(url_for("admin.pedidos", user_id=user_id))


# ── Logs ───────────────────────────────────────────────────────────────────────

@bp.route("/logs")
@admin_required
def logs():
    q = request.args.get("q", "").strip()
    acao_filter = request.args.get("acao_filter", "")
    page = request.args.get("page", 1, type=int)

    query = Log.query
    if q:
        query = query.filter(
            (Log.acao.ilike(f"%{q}%")) | (Log.detalhes.ilike(f"%{q}%"))
        )
    if acao_filter:
        query = query.filter(Log.acao.ilike(f"%{acao_filter}%"))

    pagination = query.order_by(Log.created_at.desc()).paginate(page=page, per_page=50, error_out=False)
    return render_template("admin/logs.html",
                           logs=pagination.items,
                           pagination=pagination,
                           q=q,
                           acao_filter=acao_filter)


# ── Tráfego (Google Ads / LP) ────────────────────────────────────────────────

@bp.route("/trafego")
@admin_required
def trafego():
    return render_template("admin/trafego.html", produtos=TrafficEvent.PRODUTOS)


# ── Blog (conteúdo publicado em rdsolucoes.eco.br/blog) ─────────────────────

@bp.route("/blog")
@admin_required
def blog():
    from ..models.blog import BlogArticle, BlogLead, BlogSubscriber
    page = request.args.get("page", 1, type=int)
    artigos = (BlogArticle.query
               .order_by(BlogArticle.published_at.desc())
               .paginate(page=page, per_page=25, error_out=False))
    inscritos = (BlogSubscriber.query
                 .order_by(BlogSubscriber.created_at.desc())
                 .limit(50).all())
    leads = (BlogLead.query
             .order_by(BlogLead.created_at.desc())
             .limit(50).all())
    return render_template("admin/blog.html",
                           artigos=artigos,
                           inscritos=inscritos,
                           leads=leads,
                           total_inscritos=BlogSubscriber.query.count(),
                           total_leads=BlogLead.query.count())


@bp.route("/blog/trafego")
@admin_required
def blog_trafego():
    """Comportamento do usuário no blog: qual post foi visto, cliques em
    afiliado/interno/WhatsApp, por artigo. Reaproveita TrafficEvent (produto
    'blog') registrado via /api/tracking/evento pelo script embutido no
    base.html do blog estático."""
    from ..models.blog import BlogArticle
    from sqlalchemy import func

    agora = datetime.now(timezone.utc)
    inicio_24h = agora - timedelta(hours=24)
    base_q = TrafficEvent.query.filter(TrafficEvent.produto == "blog", TrafficEvent.is_bot.is_(False))

    def contagem_por_slug(tipo, desde=None):
        q = base_q.filter(TrafficEvent.event_type == tipo)
        if desde:
            q = q.filter(TrafficEvent.created_at >= desde)
        linhas = (q.with_entities(TrafficEvent.slug, func.count(TrafficEvent.id))
                  .group_by(TrafficEvent.slug).all())
        return {slug or "(desconhecido)": n for slug, n in linhas}

    views_total = contagem_por_slug("lp_view")
    views_24h = contagem_por_slug("lp_view", inicio_24h)
    whatsapp_por_slug = contagem_por_slug("whatsapp_click")
    afiliado_por_slug = contagem_por_slug("click_afiliado")
    interno_por_slug = contagem_por_slug("click_interno")
    scroll100_por_slug = contagem_por_slug("scroll_100")

    artigos_por_slug = {a.slug: a for a in BlogArticle.query.all()}
    max_views = max(views_total.values()) if views_total else 1

    posts = []
    todos_slugs = set(views_total) | set(whatsapp_por_slug) | set(afiliado_por_slug) | set(interno_por_slug)
    for slug in todos_slugs:
        artigo = artigos_por_slug.get(slug)
        v = views_total.get(slug, 0)
        posts.append({
            "slug": slug,
            "titulo": artigo.title if artigo else slug,
            "categoria": artigo.category if artigo else None,
            "url": artigo.url if artigo else None,
            "views": v,
            "views_24h": views_24h.get(slug, 0),
            "whatsapp": whatsapp_por_slug.get(slug, 0),
            "afiliado": afiliado_por_slug.get(slug, 0),
            "interno": interno_por_slug.get(slug, 0),
            "scroll100": scroll100_por_slug.get(slug, 0),
            "taxa_scroll": round(scroll100_por_slug.get(slug, 0) / v * 100) if v else 0,
            "barra_pct": round(v / max_views * 100) if max_views else 0,
        })
    posts.sort(key=lambda p: p["views"], reverse=True)

    # Produtos de afiliado mais clicados (detalhe = texto do link ou URL)
    top_afiliados_rows = (base_q.filter(TrafficEvent.event_type == "click_afiliado")
                           .with_entities(TrafficEvent.detalhe, func.count(TrafficEvent.id))
                           .group_by(TrafficEvent.detalhe)
                           .order_by(func.count(TrafficEvent.id).desc())
                           .limit(15).all())
    top_afiliados = [{"detalhe": d or "(sem descrição)", "cliques": n} for d, n in top_afiliados_rows]

    totais = {
        "views_24h": sum(views_24h.values()),
        "views_total": sum(views_total.values()),
        "whatsapp_total": sum(whatsapp_por_slug.values()),
        "afiliado_total": sum(afiliado_por_slug.values()),
        "interno_total": sum(interno_por_slug.values()),
        "posts_com_trafego": len(todos_slugs),
        "posts_publicados": BlogArticle.query.count(),
    }

    recentes_rows = (base_q.order_by(TrafficEvent.created_at.desc()).limit(40).all())
    recentes = []
    for ev in recentes_rows:
        artigo = artigos_por_slug.get(ev.slug)
        recentes.append({
            "tipo": ev.event_type,
            "slug": ev.slug,
            "titulo": (artigo.title if artigo else ev.slug) or "(página do blog)",
            "detalhe": ev.detalhe,
            "device": ev.device,
            "created_at": ev.created_at,
        })

    return render_template("admin/blog_trafego.html",
                           posts=posts, top_afiliados=top_afiliados,
                           totais=totais, recentes=recentes)


BRT = timezone(timedelta(hours=-3))  # Horário de Brasília (sem horário de verão desde 2019)


_GADS_CACHE = {"data": None, "fetched_at": None}
_GADS_CACHE_TTL = timedelta(minutes=20)
_GADS_CACHE_TTL_ERRO = timedelta(minutes=5)


def _buscar_metricas_google_ads():
    """Gasto/cliques/impressões reais via Google Ads API (REST + OAuth refresh
    token). Se GADS_CAMPAIGN_ID estiver configurado, filtra só essa campanha
    (a conta pode ter outras campanhas de outros produtos/clientes, como
    aconteceu no Meta Ads); senão, agrega a conta inteira com um aviso."""
    import requests

    dev_token = SiteConfig.get("gads_developer_token")
    client_id = SiteConfig.get("gads_client_id")
    client_secret = SiteConfig.get("gads_client_secret")
    refresh_token = SiteConfig.get("gads_refresh_token")
    customer_id = (SiteConfig.get("gads_customer_id") or "").replace("-", "").strip()
    login_customer_id = (SiteConfig.get("gads_login_customer_id") or "").replace("-", "").strip()
    campaign_id = SiteConfig.get("gads_campaign_id")

    faltando = [n for n, v in [
        ("Developer Token", dev_token), ("Client ID", client_id), ("Client Secret", client_secret),
        ("Refresh Token", refresh_token), ("Customer ID", customer_id),
    ] if not v]
    if faltando:
        return {"disponivel": False, "erro": f"Configuração pendente: {', '.join(faltando)}."}

    agora = datetime.now(timezone.utc)
    cache = _GADS_CACHE
    if cache["data"] is not None and cache["fetched_at"]:
        ttl = _GADS_CACHE_TTL if cache["data"].get("disponivel") else _GADS_CACHE_TTL_ERRO
        if (agora - cache["fetched_at"]) < ttl:
            return cache["data"]

    def _erro(msg):
        resultado = {"disponivel": False, "erro": msg}
        cache.update(data=resultado, fetched_at=agora)
        return resultado

    try:
        token_resp = requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": client_id, "client_secret": client_secret,
                "refresh_token": refresh_token, "grant_type": "refresh_token",
            },
            timeout=8,
        )
        token_data = token_resp.json()
        if token_resp.status_code != 200 or "access_token" not in token_data:
            return _erro(f"Falha ao renovar token OAuth: {token_data.get('error_description', token_data.get('error', 'erro desconhecido'))}. Gere um novo Refresh Token.")
        access_token = token_data["access_token"]
    except requests.RequestException as e:
        return _erro(f"Falha ao conectar com o Google OAuth: {e}")

    query = (
        "SELECT campaign.id, campaign.name, campaign.status, metrics.impressions, "
        "metrics.clicks, metrics.cost_micros, metrics.ctr, metrics.average_cpc "
        "FROM campaign WHERE segments.date DURING LAST_30_DAYS"
    )
    if campaign_id:
        query += f" AND campaign.id = {int(campaign_id)}"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "developer-token": dev_token,
        "Content-Type": "application/json",
    }
    if login_customer_id:
        headers["login-customer-id"] = login_customer_id

    try:
        resp = requests.post(
            f"https://googleads.googleapis.com/v18/customers/{customer_id}/googleAds:search",
            headers=headers, json={"query": query}, timeout=10,
        )
        data = resp.json()
    except (requests.RequestException, ValueError) as e:
        return _erro(f"Falha ao conectar com o Google Ads: {e}")

    if resp.status_code != 200:
        detalhes = data.get("error", {}).get("message", "erro desconhecido") if isinstance(data, dict) else str(data)
        dica = ""
        if resp.status_code in (401, 403):
            dica = " Confira o Developer Token — tokens recém-criados ficam em 'Test access' e só funcionam com contas de teste até serem aprovados pelo Google."
        return _erro(f"Erro {resp.status_code} do Google Ads: {detalhes}.{dica}")

    linhas = data.get("results", [])
    impressoes = cliques = 0
    custo_micros = 0
    for linha in linhas:
        m = linha.get("metrics", {})
        impressoes += int(m.get("impressions", 0))
        cliques += int(m.get("clicks", 0))
        custo_micros += int(m.get("costMicros", 0))

    gasto = custo_micros / 1_000_000
    ctr = (cliques / impressoes * 100) if impressoes else 0.0
    cpc = (gasto / cliques) if cliques else 0.0

    resultado = {
        "disponivel": True,
        "erro": None,
        "gasto": f"R$ {gasto:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
        "impressoes": impressoes,
        "cliques": cliques,
        "cpc": f"R$ {cpc:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
        "ctr": f"{ctr:.2f}%",
        "campanhas": len(linhas),
        "filtrado": bool(campaign_id),
    }
    cache.update(data=resultado, fetched_at=agora)
    return resultado


_CLARITY_CACHE = {"data": None, "fetched_at": None}
_CLARITY_CACHE_TTL = timedelta(hours=3)  # sucesso: API permite só 10 chamadas/dia — 3h mantém bem abaixo disso
_CLARITY_CACHE_TTL_ERRO = timedelta(minutes=5)  # erro (ex.: token recém-gerado ainda propagando): reconsulta logo


def _buscar_metricas_clarity():
    """Métricas agregadas de comportamento via Clarity Data Export API
    (sessões, tempo ativo, scroll, rage/dead clicks). NÃO traz gravações
    nem imagem de mapa de calor — isso a Microsoft não expõe por API,
    só dentro do próprio clarity.microsoft.com. Cacheado em memória por
    algumas horas porque a API só permite 10 chamadas/dia por projeto."""
    import requests

    token = SiteConfig.get("clarity_api_token")
    if not token:
        return {"disponivel": False, "erro": "Token da API do Clarity não configurado."}

    agora = datetime.now(timezone.utc)
    cache = _CLARITY_CACHE
    if cache["data"] is not None and cache["fetched_at"]:
        idade = agora - cache["fetched_at"]
        ttl = _CLARITY_CACHE_TTL if cache["data"].get("disponivel") else _CLARITY_CACHE_TTL_ERRO
        if idade < ttl:
            return cache["data"]

    try:
        resp = requests.get(
            "https://www.clarity.ms/export-data/api/v1/project-live-insights",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            params={"numOfDays": 3},
            timeout=8,
        )
        if resp.status_code == 401:
            resultado = {"disponivel": False, "erro": "Token ausente, inválido ou expirado (401). Gere um novo token em clarity.microsoft.com → Settings → Data Export."}
            cache.update(data=resultado, fetched_at=agora)
            return resultado
        if resp.status_code == 403:
            resultado = {"disponivel": False, "erro": "Token não autorizado para esta operação (403). Confira se ele foi gerado no mesmo projeto do Clarity ID configurado, ou gere um novo token."}
            cache.update(data=resultado, fetched_at=agora)
            return resultado
        if resp.status_code == 429:
            resultado = {"disponivel": False, "erro": "Cota diária da API do Clarity esgotada (limite: 10 chamadas/dia). Tente novamente mais tarde."}
            cache.update(data=resultado, fetched_at=agora)
            return resultado
        resp.raise_for_status()
        linhas = resp.json()
    except (requests.RequestException, ValueError) as e:
        resultado = {"disponivel": False, "erro": f"Falha ao conectar com o Clarity: {e}"}
        cache.update(data=resultado, fetched_at=agora)
        return resultado

    por_metrica = {item.get("metricName"): (item.get("information") or []) for item in (linhas or []) if isinstance(item, dict)}

    def _num(lista, chave, padrao=0):
        try:
            return type(padrao)(lista[0].get(chave, padrao))
        except (IndexError, KeyError, TypeError, ValueError):
            return padrao

    trafego = por_metrica.get("Traffic", [])
    engaj = por_metrica.get("EngagementTime", [])
    scroll = por_metrica.get("ScrollDepth", [])
    dead = por_metrica.get("DeadClickCount", [])
    rage = por_metrica.get("RageClickCount", [])
    quickback = por_metrica.get("QuickbackClick", [])
    erros = por_metrica.get("ScriptErrorCount", [])

    resultado = {
        "disponivel": True,
        "erro": None,
        "sessoes": _num(trafego, "totalSessionCount"),
        "sessoes_bot": _num(trafego, "totalBotSessionCount"),
        "usuarios_unicos": _num(trafego, "distinctUserCount"),
        "tempo_ativo_seg": _num(engaj, "activeTime"),
        "scroll_medio_pct": round(_num(scroll, "averageScrollDepth", 0.0), 1),
        "dead_click_pct": round(_num(dead, "sessionsWithMetricPercentage", 0.0), 1),
        "rage_click_pct": round(_num(rage, "sessionsWithMetricPercentage", 0.0), 1),
        "quickback_pct": round(_num(quickback, "sessionsWithMetricPercentage", 0.0), 1),
        "erros_script": _num(erros, "sessionsCount"),
    }
    cache.update(data=resultado, fetched_at=agora)
    return resultado


def _buscar_metricas_meta_ads():
    """Gasto/cliques/impressões reais da campanha no Meta Ads, via Graph API.
    Retorna erro=None em caso de sucesso; qualquer falha (token ainda não
    propagado, conta sem permissão, timeout) é reportada em vez de derrubar
    o painel de tráfego inteiro."""
    import requests

    token = current_app.config.get("META_ACCESS_TOKEN")
    campaign_id = current_app.config.get("META_CAMPAIGN_ID")
    if not token:
        return {"disponivel": False, "erro": "META_ACCESS_TOKEN não configurado."}

    try:
        resp = requests.get(
            f"https://graph.facebook.com/v21.0/{campaign_id}/insights",
            params={
                "fields": "spend,impressions,clicks,cpc,ctr,reach",
                "date_preset": "maximum",
                "access_token": token,
            },
            timeout=8,
        )
        data = resp.json()
    except requests.RequestException as e:
        return {"disponivel": False, "erro": f"Falha ao conectar com o Meta Ads: {e}"}

    if "error" in data:
        return {"disponivel": False, "erro": data["error"].get("message", "Erro desconhecido na API do Meta.")}

    linhas = data.get("data") or []
    if not linhas:
        return {
            "disponivel": True,
            "erro": None,
            "gasto": "R$ 0,00",
            "impressoes": 0,
            "cliques": 0,
            "cpc": "R$ 0,00",
            "ctr": "0%",
            "alcance": 0,
        }

    m = linhas[0]
    gasto = float(m.get("spend", 0))
    cpc = float(m.get("cpc", 0))
    ctr = float(m.get("ctr", 0))
    return {
        "disponivel": True,
        "erro": None,
        "gasto": f"R$ {gasto:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
        "impressoes": int(m.get("impressions", 0)),
        "cliques": int(m.get("clicks", 0)),
        "cpc": f"R$ {cpc:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
        "ctr": f"{ctr:.2f}%",
        "alcance": int(m.get("reach", 0)),
    }


@bp.route("/trafego/dados")
@admin_required
def trafego_dados():
    now = datetime.now(timezone.utc)
    now_local = now.astimezone(BRT)
    desde = now - timedelta(hours=24)

    # produto="" (ou valor inválido) = "Todos" — soma tudo, comportamento
    # idêntico ao existente antes do filtro por produto ter sido criado.
    produto = request.args.get("produto", "").strip()
    if produto not in TrafficEvent.PRODUTOS:
        produto = ""

    def _por_produto(query):
        return query.filter(TrafficEvent.produto == produto) if produto else query

    # RD Soldas não tem Order/checkout (é geração de lead via WhatsApp, não
    # licença vendida) — a seção de vendas/receita, que é 100% baseada em
    # Order, só faz sentido para "Todos" (histórico é todo RD OS) ou "RD OS"
    # explicitamente. Ver PRODUTOS em models/traffic_event.py.
    mostrar_vendas = produto in ("", "rd_os", "ferramentas", "kit")

    eventos = (
        _por_produto(TrafficEvent.query).filter(TrafficEvent.created_at >= desde)
        .order_by(TrafficEvent.created_at.asc())
        .all()
    )

    buckets = OrderedDict()
    for i in range(23, -1, -1):
        hora_dt = (now_local - timedelta(hours=i)).replace(minute=0, second=0, microsecond=0)
        buckets[hora_dt.strftime("%d/%m %Hh")] = {"real": 0, "bot": 0}

    lp_real = lp_bot = checkout_start = checkout_success = checkout_fail = 0
    leads_whatsapp_24h = 0  # conversão de produtos sem checkout (ex.: RD Soldas)
    device_mobile = device_desktop = 0
    canal_visitas_24h = {"google_ads": 0, "meta_ads": 0, "direto": 0}
    # Eventos de comportamento na LP (beacon do front): quanto rolam, se
    # chegam à oferta, se focam o formulário e onde clicam.
    comportamento = {k: 0 for k in (
        "lp_scroll_25", "lp_scroll_50", "lp_scroll_75", "lp_scroll_100",
        "lp_viu_oferta", "lp_form_focus", "lp_cta_hero", "lp_cta_bar", "lp_whatsapp",
    )}

    for e in eventos:
        # created_at é salvo em UTC; convertemos para horário local antes de exibir
        criado_local = e.created_at.replace(tzinfo=timezone.utc).astimezone(BRT)
        if e.event_type == "lp_view":
            hora_dt = criado_local.replace(minute=0, second=0, microsecond=0)
            label = hora_dt.strftime("%d/%m %Hh")
            if label in buckets:
                buckets[label]["bot" if e.is_bot else "real"] += 1
            if e.is_bot:
                lp_bot += 1
            else:
                lp_real += 1
                canal_visitas_24h[e.canal or "direto"] += 1
                if e.device == "mobile":
                    device_mobile += 1
                elif e.device == "desktop":
                    device_desktop += 1
        elif e.event_type == "checkout_start":
            checkout_start += 1
        elif e.event_type == "checkout_success":
            checkout_success += 1
        elif e.event_type == "checkout_fail":
            checkout_fail += 1
        elif e.event_type == "whatsapp_click" and not e.is_bot:
            leads_whatsapp_24h += 1
        elif e.event_type in comportamento and not e.is_bot:
            comportamento[e.event_type] += 1

    total_lp = lp_real + lp_bot
    insights = []
    if lp_real > 0 and checkout_start == 0:
        insights.append({
            "tipo": "warning",
            "texto": f"{lp_real} visita(s) real(is) na LP nas últimas 24h, mas nenhuma tentativa de checkout. "
                     f"Pode ser preço, copy ou oferta — considere revisar a página ou testar um novo anúncio.",
        })
    if checkout_start > 0 and checkout_success == 0:
        insights.append({
            "tipo": "danger",
            "texto": f"{checkout_start} tentativa(s) de checkout iniciada(s), nenhuma concluída. "
                     f"O atrito está no Mercado Pago (ou o comprador desistiu no meio do pagamento), não na sua LP.",
        })
    if checkout_fail > 0:
        insights.append({
            "tipo": "danger",
            "texto": f"{checkout_fail} retorno(s) de falha/cancelamento do Mercado Pago nas últimas 24h.",
        })
    if total_lp > 0 and (lp_bot / total_lp) > 0.4:
        pct = round(lp_bot / total_lp * 100)
        insights.append({
            "tipo": "info",
            "texto": f"{lp_bot} de {total_lp} acessos à LP ({pct}%) são tráfego de robô/crawler "
                     f"(ex.: verificação automática do Google Ads), não cliques pagos reais.",
        })
    if not insights:
        insights.append({"tipo": "success", "texto": "Nenhum alerta no momento — funil sem gargalos aparentes nas últimas 24h."})

    eventos_recentes = [
        {
            "hora": e.created_at.replace(tzinfo=timezone.utc).astimezone(BRT).strftime("%d/%m %H:%M"),
            "tipo": e.event_type,
            "bot": e.is_bot,
            "device": e.device or "—",
        }
        for e in reversed(eventos[-40:])
    ]

    # Totais gerais (desde sempre, não só as últimas 24h) — dão o panorama
    # completo de acessos e vendas para acompanhamento contínuo da campanha.
    total_acessos_reais = _por_produto(TrafficEvent.query).filter(
        TrafficEvent.event_type == "lp_view", TrafficEvent.is_bot == False
    ).count()
    total_acessos_bot = _por_produto(TrafficEvent.query).filter(
        TrafficEvent.event_type == "lp_view", TrafficEvent.is_bot == True
    ).count()

    canal_visitas_total = {}
    for canal_key in ("google_ads", "meta_ads", "direto"):
        canal_visitas_total[canal_key] = _por_produto(TrafficEvent.query).filter(
            TrafficEvent.event_type == "lp_view",
            TrafficEvent.is_bot == False,
            TrafficEvent.canal == canal_key,
        ).count()

    CANAL_LABELS = {"google_ads": "Google Ads", "meta_ads": "Meta Ads", "direto": "Direto/Outro"}

    # Vendas/receita vêm de Order, que hoje não tem noção de produto (só o
    # RD OS vende licença via checkout) — só faz sentido mostrar esta seção
    # para "Todos" ou "RD OS". Para produtos sem checkout (ex.: RD Soldas,
    # que converte por clique no WhatsApp), mostramos a contagem de
    # conversões do próprio TrafficEvent no lugar.
    total_conversoes_whatsapp = 0
    if mostrar_vendas:
        # Pedidos do Pro das ferramentas (R$ 10) são marcados em ferr_pedidos_pro:
        # "RD OS" mostra só o desktop, "Ferramentas online" só o Pro, "Todos" os dois.
        from ..models.ferramentas import FerrPedidoPro
        from ..models.kit import KitPedido
        vendas_q = Order.query.filter(Order.status == "approved")
        pedidos_pro = db.session.query(FerrPedidoPro.order_id)
        pedidos_kit = db.session.query(KitPedido.order_id)       # Kit de laudo (R$ 27), em kit_pedidos
        if produto == "rd_os":
            vendas_q = vendas_q.filter(~Order.id.in_(pedidos_pro), ~Order.id.in_(pedidos_kit))
        elif produto == "ferramentas":
            vendas_q = vendas_q.filter(Order.id.in_(pedidos_pro))
        elif produto == "kit":
            vendas_q = vendas_q.filter(Order.id.in_(pedidos_kit))
        vendas_aprovadas = vendas_q.order_by(Order.approved_at.desc()).all()
        total_vendas = len(vendas_aprovadas)
        receita_total = sum(float(o.valor) for o in vendas_aprovadas)

        # O canal de uma venda vem do evento "checkout_start" ligado ao pedido
        # (o gclid/fbclid só está disponível no clique que trouxe o comprador
        # até o formulário, não depois — por isso olhamos o checkout_start, não
        # o checkout_success).
        canal_por_order_id = {
            ev.order_id: ev.canal
            for ev in TrafficEvent.query.filter(TrafficEvent.event_type == "checkout_start").all()
            if ev.order_id
        }
        canal_vendas_total = {"google_ads": 0, "meta_ads": 0, "direto": 0}
        for o in vendas_aprovadas:
            canal_vendas_total[canal_por_order_id.get(o.id, "direto")] += 1

        vendas_recentes = [
            {
                "numero_pedido": o.numero_pedido,
                "cliente": o.user.nome if o.user else "—",
                "email": o.user.email if o.user else "—",
                "valor": o.valor_formatado(),
                "canal": CANAL_LABELS.get(canal_por_order_id.get(o.id, "direto"), "Direto/Outro"),
                "data": (o.approved_at or o.created_at).replace(tzinfo=timezone.utc).astimezone(BRT).strftime("%d/%m/%Y %H:%M"),
            }
            for o in vendas_aprovadas[:15]
        ]
    else:
        total_vendas = 0
        receita_total = 0.0
        canal_vendas_total = {"google_ads": 0, "meta_ads": 0, "direto": 0}
        vendas_recentes = []
        total_conversoes_whatsapp = _por_produto(TrafficEvent.query).filter(
            TrafficEvent.event_type == "whatsapp_click", TrafficEvent.is_bot == False
        ).count()

    return jsonify({
        "chart_labels": list(buckets.keys()),
        "chart_real": [v["real"] for v in buckets.values()],
        "chart_bot": [v["bot"] for v in buckets.values()],
        "funil": {
            "lp_real": lp_real,
            "lp_bot": lp_bot,
            "checkout_start": checkout_start,
            "checkout_success": checkout_success,
            "checkout_fail": checkout_fail,
            "leads_whatsapp": leads_whatsapp_24h,
        },
        "device": {"mobile": device_mobile, "desktop": device_desktop},
        "comportamento": comportamento,
        "canal": {
            "visitas_24h": canal_visitas_24h,
            "visitas_total": canal_visitas_total,
            "vendas_total": canal_vendas_total,
        },
        "insights": insights,
        # Métricas reais de Meta/Google Ads hoje são de uma única campanha
        # (configurada globalmente) — ainda não existe campanha paga para
        # outros produtos, então só exibimos quando a seção de vendas
        # (RD OS) está ativa. Ver "Fora do escopo" no plano de tráfego por produto.
        "meta_ads": _buscar_metricas_meta_ads() if produto in ("", "rd_os") else {"disponivel": False, "erro": "Sem campanha configurada para este produto ainda."},
        "google_ads": _buscar_metricas_google_ads() if produto in ("", "rd_os") else {"disponivel": False, "erro": "Sem campanha configurada para este produto ainda."},
        "clarity": _buscar_metricas_clarity(),
        "clarity_url": f"https://clarity.microsoft.com/projects/view/{SiteConfig.get('clarity_id')}/dashboard" if SiteConfig.get("clarity_id") else "https://clarity.microsoft.com/",
        "eventos_recentes": eventos_recentes,
        "mostrar_vendas": mostrar_vendas,
        "totais": {
            "acessos_reais": total_acessos_reais,
            "acessos_bot": total_acessos_bot,
            "total_vendas": total_vendas,
            "receita_total": f"R$ {receita_total:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
            "conversoes_whatsapp": total_conversoes_whatsapp,
        },
        "vendas_recentes": vendas_recentes,
        "origens": _ferr_origens_para_painel() if produto == "ferramentas" else None,
        "atualizado_em": now_local.strftime("%H:%M:%S"),
    })


def _ferr_origens_para_painel():
    """Tabela "de onde vieram" das ferramentas (desde sempre), pela coluna origem."""
    from ..models.ferramentas import FerrCodigo
    parceiros = {"p:" + c.slug: c.parceiro for c in FerrCodigo.query.all()}
    linhas = []
    for origem, ev in _ferr_contagem_por_origem().items():
        if origem is None:
            rotulo = "Sem origem no link (direto, busca, redes)"
        elif origem in parceiros:
            rotulo = f"Parceiro: {parceiros[origem]}"
        else:
            rotulo = ORIGENS_LABELS.get(origem, origem)
        linhas.append({
            "origem": origem or "", "rotulo": rotulo, "visitas": ev.get("lp_view", 0),
            "artes": ev.get("gerou_arte", 0), "pdfs": ev.get("gerou_pdf", 0),
            "saidas": sum(ev.get(k, 0) for k in ("baixou", "compartilhou", "baixou_pdf", "compartilhou_pdf")),
            "pro": ev.get("clicou_pro", 0) + ev.get("checkout_start", 0), "codigos": ev.get("resgatou_codigo", 0),
        })
    linhas.sort(key=lambda l: (l["origem"] == "", -l["visitas"]))
    return linhas[:30]


# ── Manutenção: limpar dados de teste ────────────────────────────────────────

def _pedidos_de_teste_query():
    """Pedidos de teste/incompletos: a venda simulada (fictícia) e qualquer
    pedido que nunca foi de fato aprovado com pagamento real (pendente,
    cancelado, em processamento). Vendas realmente aprovadas (não simuladas)
    nunca são tocadas por esta rotina."""
    from ..models.ferramentas import FerrAcessoPro
    return Order.query.filter(
        db.or_(
            Order.mp_payment_id == "SIMULADO",
            Order.status.in_(["pending", "cancelled", "in_process"]),
        ),
        # pedido que liberou o Pro das ferramentas nunca é apagado
        ~Order.id.in_(db.session.query(FerrAcessoPro.order_id).filter(FerrAcessoPro.order_id.isnot(None))),
    )


def _logs_removiveis_query():
    """Logs que a limpeza apaga. Ficam: "pagamento_duplicado" (cliente pagou duas vezes e
    precisa de reembolso) e os do kit de laudo ("kit_*": e-mail que falhou, valor divergente,
    arquivo que não decifrou, contador zerado...), que são o histórico de suporte das vendas do kit."""
    return Log.query.filter(
        Log.acao != "pagamento_duplicado",
        ~Log.acao.startswith("kit_", autoescape=True),
    )


@bp.route("/manutencao/limpar-testes", methods=["GET", "POST"])
@admin_required
def limpar_testes():
    pedidos_teste = _pedidos_de_teste_query().order_by(Order.created_at.desc()).all()
    total_logs = _logs_removiveis_query().count()
    total_traffic_events = TrafficEvent.query.count()

    if request.method == "POST":
        if request.form.get("confirmar") != "CONFIRMAR":
            flash("Digite CONFIRMAR (em maiúsculas) para prosseguir com a limpeza.", "warning")
            return redirect(url_for("admin.limpar_testes"))

        total_logs_removidos = _logs_removiveis_query().delete(synchronize_session=False)
        total_traffic_removidos = TrafficEvent.query.delete()

        keys_liberadas = 0
        pedidos_removidos = 0
        for o in pedidos_teste:
            if o.license and o.license.key_obj:
                k = o.license.key_obj
                k.status = "disponivel"
                k.order_id = None
                k.user_id = None
                k.data_venda = None
                keys_liberadas += 1
            from ..models.ferramentas import FerrPedidoPro
            FerrPedidoPro.query.filter_by(order_id=o.id).delete()   # marcação do Pro (checkout abandonado)
            db.session.delete(o)  # cascade remove a License associada
            pedidos_removidos += 1

        db.session.commit()

        flash(
            f"Limpeza concluída: {total_logs_removidos} log(s), {total_traffic_removidos} evento(s) de "
            f"tráfego e {pedidos_removidos} pedido(s) de teste removidos. {keys_liberadas} key(s) "
            f"liberada(s) de volta ao estoque disponível.",
            "success",
        )
        return redirect(url_for("admin.dashboard"))

    return render_template(
        "admin/limpar_testes.html",
        pedidos_teste=pedidos_teste,
        total_logs=total_logs,
        total_traffic_events=total_traffic_events,
    )


# ── Ferramentas: códigos de cortesia do Pro (um por parceiro) ────────────────

# rótulos das origens conhecidas (?o= dos links); o resto aparece como veio
ORIGENS_LABELS = {
    "marca": "Marca d'água da arte (pt)", "marca-es": "Marca d'água da arte (es)",
    "marca-en": "Marca d'água da arte (en)", "pdf-orc": "PDF de orçamento (QR ou link)",
    "pdf-os": "PDF de ordem de serviço (QR ou link)", "raiz": "Digitou só o domínio",
}
FERR_EVENTOS_ORIGEM = ("lp_view", "gerou_arte", "gerou_pdf", "baixou", "compartilhou", "baixou_pdf",
                       "compartilhou_pdf", "clicou_pro", "checkout_start", "resgatou_codigo")


def _ferr_contagem_por_origem(filtro_origem=None):
    """{origem: {evento: n}} das ferramentas, sem robôs, desde sempre."""
    from sqlalchemy import func
    q = (TrafficEvent.query
         .filter(TrafficEvent.produto == "ferramentas", TrafficEvent.is_bot == False,  # noqa: E712
                 TrafficEvent.event_type.in_(FERR_EVENTOS_ORIGEM)))
    if filtro_origem is not None:
        q = q.filter(filtro_origem)
    linhas = (q.with_entities(TrafficEvent.origem, TrafficEvent.event_type, func.count(TrafficEvent.id))
              .group_by(TrafficEvent.origem, TrafficEvent.event_type).all())
    saida = {}
    for origem, tipo, n in linhas:
        saida.setdefault(origem, {})[tipo] = n
    return saida


@bp.route("/ferramentas/codigos", methods=["GET", "POST"])
@admin_required
def ferr_codigos():
    import secrets
    from datetime import date
    from ..models.ferramentas import FerrCodigo, FerrCodigoUso
    from ..services import ferramentas_service as fs

    if request.method == "POST":
        codigo = fs.normalizar_codigo(request.form.get("codigo"))
        if not codigo:
            alfabeto = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"          # sem 0/O e 1/I, que confundem
            codigo = "RD" + "".join(secrets.choice(alfabeto) for _ in range(6))
        parceiro = re.sub(r"[\x00-\x1f<>]", "", request.form.get("parceiro") or "").strip()[:80]
        try:
            limite = max(1, min(int(request.form.get("limite") or 100), 1000))
            dias = max(0, min(int(request.form.get("dias") or 60), 3650))
        except ValueError:
            flash("Limite e validade precisam ser números.", "danger")
            return redirect(url_for("admin.ferr_codigos"))
        if len(parceiro) < 2:
            flash("Escreva o nome do parceiro (aparece para quem chega pelo link).", "danger")
            return redirect(url_for("admin.ferr_codigos"))
        if not fs.CODIGO_RE.match(codigo):
            flash("O código precisa ter de 3 a 24 letras ou números.", "danger")
            return redirect(url_for("admin.ferr_codigos"))
        if FerrCodigo.query.filter_by(codigo=codigo).first():
            flash(f"O código {codigo} já existe.", "danger")
            return redirect(url_for("admin.ferr_codigos"))
        db.session.add(FerrCodigo(codigo=codigo, parceiro=parceiro, limite_usos=limite,
                                  valido_ate=(date.today() + timedelta(days=dias)) if dias else None))
        db.session.commit()
        Log.registrar("ferr_codigo_criado", f"{codigo} parceiro={parceiro} limite={limite} dias={dias}",
                      user_id=current_user.id)
        flash(f"Código {codigo} criado. Link do parceiro: {current_app.config['BASE_URL']}/p/{codigo.lower()}", "success")
        return redirect(url_for("admin.ferr_codigos"))

    codigos = FerrCodigo.query.order_by(FerrCodigo.criado_em.desc()).all()
    por_origem = _ferr_contagem_por_origem(TrafficEvent.origem.like("p:%"))
    linhas = (db.session.query(FerrCodigoUso, User, FerrCodigo)
              .join(User, User.id == FerrCodigoUso.user_id)
              .join(FerrCodigo, FerrCodigo.id == FerrCodigoUso.codigo_id)
              .order_by(FerrCodigoUso.criado_em.desc()).limit(100).all())
    usos = [(uso, user, cod, uso.criado_em.replace(tzinfo=timezone.utc).astimezone(BRT).strftime("%d/%m %H:%M"))
            for uso, user, cod in linhas]
    return render_template("admin/ferr_codigos.html", codigos=codigos, por_origem=por_origem, usos=usos,
                           hoje=date.today(), base_url=current_app.config["BASE_URL"])


@bp.route("/ferramentas/codigos/<int:codigo_id>/ativo", methods=["POST"])
@admin_required
def ferr_codigo_ativo(codigo_id):
    from ..models.ferramentas import FerrCodigo
    codigo = db.session.get(FerrCodigo, codigo_id)
    if codigo is None:
        flash("Código não encontrado.", "danger")
        return redirect(url_for("admin.ferr_codigos"))
    codigo.ativo = not codigo.ativo
    db.session.commit()
    Log.registrar("ferr_codigo_ativo" if codigo.ativo else "ferr_codigo_encerrado", codigo.codigo, user_id=current_user.id)
    flash(f"Código {codigo.codigo} {'reativado' if codigo.ativo else 'encerrado'}.", "success")
    return redirect(url_for("admin.ferr_codigos"))


@bp.route("/ferramentas/codigos/<int:codigo_id>/qr.svg")
@admin_required
def ferr_codigo_qr(codigo_id):
    """QR do link do parceiro, em SVG (nítido no display de balcão e no cartão)."""
    from reportlab.graphics import renderSVG
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing
    from ..models.ferramentas import FerrCodigo
    codigo = db.session.get(FerrCodigo, codigo_id)
    if codigo is None:
        return "", 404
    link = f"{current_app.config['BASE_URL']}/p/{codigo.slug}"
    w = QrCodeWidget(link, barLevel="M")
    x0, y0, x1, y1 = w.getBounds()
    lado = 600
    d = Drawing(lado, lado, transform=[lado / (x1 - x0), 0, 0, lado / (y1 - y0), 0, 0])
    d.add(w)
    resp = Response(renderSVG.drawToString(d), mimetype="image/svg+xml")
    resp.headers["Content-Disposition"] = f'inline; filename="qr-{codigo.slug}.svg"'
    return resp


@bp.route("/ferramentas/codigos/uso/<int:uso_id>/parar", methods=["POST"])
@admin_required
def ferr_uso_parar(uso_id):
    """A pessoa pediu para não receber mais novidades: apaga o WhatsApp do resgate."""
    from ..models.ferramentas import FerrCodigoUso
    uso = db.session.get(FerrCodigoUso, uso_id)
    if uso is not None:
        uso.aceita_contato = False
        uso.whatsapp = None
        db.session.commit()
        Log.registrar("ferr_contato_parou", f"uso={uso_id} user={uso.user_id}", user_id=current_user.id)
        flash("Pronto: essa pessoa não recebe mais novidades e o WhatsApp dela foi apagado do resgate.", "success")
    return redirect(url_for("admin.ferr_codigos"))


# ── Acessos: visão geral de todos os sites (site, blog, ferramentas, sistema) ─

@bp.route("/acessos")
@admin_required
def acessos():
    from ..services.acessos import BRT as _BRT, PERIODOS, marco_zero
    marco = marco_zero()
    return render_template("admin/acessos.html", periodos=PERIODOS,
                           marco=marco.astimezone(_BRT).strftime("%d/%m/%Y às %H:%M") if marco else None)


@bp.route("/acessos/marco-zero", methods=["POST"])
@admin_required
def acessos_marco_zero():
    """Zera a contagem do painel a partir de agora (ou volta a mostrar tudo).
    Não apaga nada: só muda de quando o painel começa a contar."""
    from ..services.acessos import CHAVE_MARCO
    if request.form.get("acao") == "zerar":
        agora = datetime.now(timezone.utc).isoformat(timespec="seconds")
        SiteConfig.set(CHAVE_MARCO, agora)
        Log.registrar("acessos_marco_zero", f"contando a partir de {agora}", user_id=current_user.id)
        flash("Contagem zerada. O painel passa a contar só o que acontecer a partir de agora; "
              "o histórico continua guardado.", "success")
    elif request.form.get("acao") == "tudo":
        SiteConfig.set(CHAVE_MARCO, "")
        Log.registrar("acessos_marco_zero", "voltou a mostrar todo o histórico", user_id=current_user.id)
        flash("O painel voltou a mostrar todo o histórico.", "info")
    return redirect(url_for("admin.acessos"))


@bp.route("/acessos/dados")
@admin_required
def acessos_dados():
    from ..services.acessos import resumo
    resp = jsonify(resumo(request.args.get("periodo", "7")))
    resp.headers["Cache-Control"] = "no-store"
    return resp
