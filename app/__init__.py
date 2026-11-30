import os
from flask import Flask
from .config import config
from .extensions import db, login_manager, mail, csrf, migrate, limiter


from flask import Request as _RequestFlask


class _Requisicao(_RequestFlask):
    """Limites de corpo da requisição. O padrão do site era 500 MB (por causa do
    instalador do RD OS), o que deixava qualquer rota ler um corpo enorme na
    memória (inclusive enviado em partes, sem Content-Length) e derrubar a
    instância de 512 MB — com a Gestão junto. Agora só o upload do instalador
    aceita arquivo grande."""
    max_form_memory_size = 2 * 1024 * 1024          # campos de formulário (não arquivos)

    @property
    def max_content_length(self):
        if self.endpoint == "admin.nova_versao":
            return 500 * 1024 * 1024
        return 20 * 1024 * 1024


def create_app(env=None):
    env = env or os.environ.get("FLASK_ENV", "default")
    app = Flask(__name__, instance_relative_config=True)
    app.request_class = _Requisicao
    app.config.from_object(config[env])

    # ProxyFix: necessário para funcionar atrás de proxy reverso (Passenger/nginx)
    # x_prefix=1 faz Flask respeitar o SCRIPT_NAME setado pelo Passenger (/rdos)
    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    # Extensões
    db.init_app(app)
    login_manager.init_app(app)
    mail.init_app(app)
    csrf.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)

    login_manager.login_view = "auth.login"
    login_manager.login_message = "Faça login para acessar esta página."
    login_manager.login_message_category = "warning"

    # Blueprints
    from .routes.main import bp as main_bp
    from .routes.auth import bp as auth_bp
    from .routes.client import bp as client_bp
    from .routes.admin import bp as admin_bp
    from .routes.checkout import bp as checkout_bp
    from .routes.payment import bp as payment_bp
    from .routes.tracking import bp as tracking_bp
    from .routes.blog_api import bp as blog_api_bp
    from .routes.gestao import bp as gestao_bp
    from .routes.ferramentas import bp as ferramentas_bp
    from .routes.kit import bp as kit_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(client_bp, url_prefix="/cliente")
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(checkout_bp, url_prefix="/checkout")
    app.register_blueprint(payment_bp, url_prefix="/payment")
    app.register_blueprint(tracking_bp, url_prefix="/api/tracking")
    app.register_blueprint(blog_api_bp, url_prefix="/api/blog")
    app.register_blueprint(gestao_bp, url_prefix="/gestao")
    app.register_blueprint(ferramentas_bp)  # /antes-e-depois, /es/…, /en/…, /ferramentas/…
    app.register_blueprint(kit_bp)          # /kit-laudo-caixa-dagua (venda e download do kit de laudo)

    # Contexto global para templates
    @app.context_processor
    def inject_globals():
        from .models.site_config import SiteConfig
        try:
            cfg = SiteConfig.get_all()
        except Exception:
            db.session.rollback()        # sem isso, a próxima consulta da requisição dá PendingRollbackError
            cfg = {}
        return {"site_cfg": cfg, "site_name": app.config["SITE_NAME"]}

    # Security headers
    @app.after_request
    def set_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' https://sdk.mercadopago.com https://www.googletagmanager.com "
            "https://www.googleadservices.com https://googleads.g.doubleclick.net https://connect.facebook.net "
            "https://www.clarity.ms https://*.clarity.ms; "
            "style-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com https://fonts.googleapis.com; "
            "font-src 'self' https://cdnjs.cloudflare.com https://fonts.gstatic.com; "
            "img-src 'self' data: blob: https:; "
            "frame-src https://www.mercadopago.com.br https://www.mercadolibre.com https://td.doubleclick.net https://www.googletagmanager.com; "
            "connect-src 'self' https://api.mercadopago.com https://www.facebook.com https://connect.facebook.net "
            "https://www.google-analytics.com https://www.googleadservices.com https://googleads.g.doubleclick.net https://www.google.com "
            "https://*.clarity.ms;"
        )
        return response

    # Handlers de erro
    @app.errorhandler(403)
    def forbidden(e):
        from flask import render_template
        return render_template("403.html"), 403

    @app.errorhandler(404)
    def not_found(e):
        from flask import render_template
        return render_template("404.html"), 404

    @app.errorhandler(429)
    def too_many_requests(e):
        from flask import render_template
        return render_template("429.html"), 429

    @app.errorhandler(500)
    def server_error(e):
        """A página de erro também consulta o banco (context processors). Se o erro
        foi uma conexão que caiu no meio da requisição, a transação fica inválida:
        desfaz antes de renderizar e, se ainda assim falhar, responde texto simples."""
        from flask import render_template
        try:
            db.session.rollback()
        except Exception:
            pass
        try:
            return render_template("500.html"), 500
        except Exception:
            return ("Tivemos um problema momentâneo. Recarregue a página em alguns segundos.", 500,
                    {"Content-Type": "text/plain; charset=utf-8"})

    # Criar tabelas e dados iniciais
    with app.app_context():
        _criar_tabelas()
        _ensure_schema_upgrades()
        _seed_initial_data(app)

    return app


def _criar_tabelas(tentativas=3):
    """create_all com os 2 workers do gunicorn subindo juntos: quando os dois
    tentam criar a mesma tabela nova, o segundo recebe "already exists" (ou
    "duplicate key" no catálogo do Postgres) e o worker não subiria. Na nova
    tentativa a tabela já existe e o create_all passa direto."""
    import time
    for tentativa in range(tentativas):
        try:
            db.create_all()
            return
        except Exception as e:
            texto = str(e).lower()
            if tentativa == tentativas - 1 or not any(x in texto for x in ("already exists", "duplicate")):
                raise
            db.session.rollback()
            time.sleep(0.5 * (tentativa + 1))


def _adicionar_coluna(tabela, coluna, tipo):
    """ALTER TABLE ... ADD COLUMN seguro com os 2 workers do gunicorn subindo
    juntos: no Postgres usa IF NOT EXISTS; em outro banco, ignora "já existe"."""
    from sqlalchemy import text
    postgres = db.engine.dialect.name == "postgresql"
    sql = f"ALTER TABLE {tabela} ADD COLUMN {'IF NOT EXISTS ' if postgres else ''}{coluna} {tipo}"
    try:
        with db.engine.begin() as conn:
            conn.execute(text(sql))
    except Exception as e:
        if "duplicate" not in str(e).lower() and "already exists" not in str(e).lower():
            raise


def _ensure_schema_upgrades():
    """Adiciona colunas novas em tabelas já existentes em produção.
    Não há Alembic configurado (só create_all, que não altera tabelas
    existentes), então colunas novas de um model precisam ser adicionadas
    aqui manualmente — idempotente, seguro rodar em todo boot."""
    from sqlalchemy import inspect, text
    inspector = inspect(db.engine)
    tabelas = inspector.get_table_names()

    # ferr_marcas: dados da empresa para o orçamento e a OS das ferramentas (Pro)
    if "ferr_marcas" in tabelas:
        existentes = {c["name"] for c in inspector.get_columns("ferr_marcas")}
        novas = {"cnpj": "VARCHAR(30)", "email": "VARCHAR(120)", "endereco": "VARCHAR(200)", "condicoes": "TEXT"}
        for coluna, tipo in novas.items():
            if coluna not in existentes:
                _adicionar_coluna("ferr_marcas", coluna, tipo)

    if "traffic_events" not in tabelas:
        return
    colunas_existentes = {c["name"] for c in inspector.get_columns("traffic_events")}
    with db.engine.begin() as conn:
        if "fbclid" not in colunas_existentes:
            conn.execute(text("ALTER TABLE traffic_events ADD COLUMN fbclid VARCHAR(300)"))
        if "canal" not in colunas_existentes:
            conn.execute(text("ALTER TABLE traffic_events ADD COLUMN canal VARCHAR(20) NOT NULL DEFAULT 'direto'"))
        if "produto" not in colunas_existentes:
            conn.execute(text("ALTER TABLE traffic_events ADD COLUMN produto VARCHAR(20) NOT NULL DEFAULT 'rd_os'"))
        if "slug" not in colunas_existentes:
            conn.execute(text("ALTER TABLE traffic_events ADD COLUMN slug VARCHAR(200)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_traffic_events_slug ON traffic_events (slug)"))
        if "detalhe" not in colunas_existentes:
            conn.execute(text("ALTER TABLE traffic_events ADD COLUMN detalhe VARCHAR(300)"))
    if "origem" not in colunas_existentes:
        # fora do bloco acima: os 2 workers sobem juntos e o IF NOT EXISTS evita a disputa
        _adicionar_coluna("traffic_events", "origem", "VARCHAR(60)")


def _seed_initial_data(app):
    from .models.site_config import SiteConfig
    from .models.download import Download

    defaults = {
        "site_nome": "RD Soluções OS",
        "site_email_contato": "contato@rdsolucoes.eco.br",
        "site_telefone": "(11) 94157-9827",
        "site_whatsapp": "5511941579827",
        "hero_headline": "Chega de Bagunça. Gerencie Sua Empresa com Profissionalismo.",
        "hero_subheadline": "Orçamentos, Ordens de Serviço, Controle Financeiro e Cadastro de Clientes — tudo em um único sistema. Sem internet. Sem mensalidade.",
        "produto_preco": "297.00",
        "produto_nome": "RD Soluções OS — Licença Vitalícia",
        "produto_versao_atual": "v1.19",
        "mp_ativo": "1",
        "manutencao_ativa": "0",
        "ferr_pro_preco": "10.00",  # Pro das ferramentas online (pagamento único)
        "kit_laudo_preco": "27.00",  # Kit Laudo e Certificado de Caixa d'Água (pagamento único)
    }
    for k, v in defaults.items():
        SiteConfig.set_if_missing(k, v)

    # O padrão antigo gravava o e-mail com o domínio errado (.com.br). Corrige só
    # esse valor exato (30/11/2026, pedido do Rodrigo); outro e-mail escolhido no
    # admin não é tocado.
    if SiteConfig.get("site_email_contato") == "contato@rdsolucoes.com.br":
        SiteConfig.set("site_email_contato", "contato@rdsolucoes.eco.br")

    # Versão inicial do download
    if not Download.query.first():
        d = Download(
            versao="v1.19",
            nome="RD Soluções OS v1.19",
            nome_arquivo="OrcamentosRD_Instalador_v1.19.exe",
            tamanho="60.5 MB",
            changelog="Versão inicial oficial. Inclui Orçamentos, Ordens de Serviço e Controle Financeiro.",
            ativo=True,
        )
        from .extensions import db
        db.session.add(d)
        db.session.commit()
