import threading
import time

from flask import current_app, g

from ..extensions import db

# Segundos que as configurações ficam guardadas na memória de cada processo.
# Por quê: o servidor (Render, Oregon) fica longe do banco (Supabase, São Paulo) e
# cada consulta custa ~180 ms. As páginas liam o SiteConfig de 5 a 9 vezes por visita.
# Agora: no máximo 1 consulta (todas as chaves de uma vez) a cada TTL, por processo.
# Consequência: produção roda 2 workers do gunicorn; uma mudança feita no admin vale
# na hora no worker que gravou e em até TTL segundos no outro (preço, mp_ativo, textos).
# Ajuste por variável de ambiente SITE_CONFIG_CACHE_TTL (0 desliga o cache).
TTL_PADRAO = 30
_CHAVE_APP = "rd_site_config_cache"       # app.extensions: um cache por app (testes criam vários)
_CHAVE_G = "_rd_site_config"              # flask.g: a mesma foto vale a requisição inteira


class SiteConfig(db.Model):
    __tablename__ = "site_config"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    chave = db.Column(db.String(80), unique=True, nullable=False, index=True)
    valor = db.Column(db.Text, nullable=True)

    # ------------------------------------------------------------------ leitura (com cache)
    @classmethod
    def get(cls, chave, default=None, fresco=False):
        """Valor da chave (None se a linha existe com valor nulo; `default` se não existe).
        fresco=True lê do banco agora (telas do admin que mostram o que acabou de ser gravado)."""
        dados = cls._tabela(fresco=fresco)
        return dados[chave] if chave in dados else default

    @classmethod
    def get_all(cls, fresco=False):
        """{chave: valor} de todas as configurações (cópia: quem recebe pode mexer)."""
        return dict(cls._tabela(fresco=fresco))

    @classmethod
    def aquecer_cache(cls):
        """Carrega o cache se ele venceu (uma consulta), senão não faz nada. Usado antes de um
        commit no meio da requisição, para a leitura ir na mesma transação (ver TrafficEvent)."""
        cls._tabela()

    @classmethod
    def limpar_cache(cls):
        """Esquece o cache deste processo e da requisição atual. Chamado depois de gravar."""
        estado = cls._estado_cache()
        with estado["trava"]:
            estado["geracao"] += 1
            estado["dados"] = None
        g.pop(_CHAVE_G, None)

    # ------------------------------------------------------------------ escrita
    @classmethod
    def set(cls, chave, valor):
        try:
            obj = cls.query.filter_by(chave=chave).first()
            if obj:
                obj.valor = valor
            else:
                obj = cls(chave=chave, valor=valor)
                db.session.add(obj)
            db.session.commit()
        finally:
            cls.limpar_cache()

    @classmethod
    def set_if_missing(cls, chave, valor):
        # confere no banco, não no cache: é escrita e o outro worker pode ter acabado de criar
        if not cls.query.filter_by(chave=chave).first():
            try:
                db.session.add(cls(chave=chave, valor=valor))
                db.session.commit()
            finally:
                cls.limpar_cache()

    # ------------------------------------------------------------------ cache (interno)
    @staticmethod
    def _estado_cache():
        ext = current_app.extensions
        estado = ext.get(_CHAVE_APP)
        if estado is None:
            estado = ext.setdefault(_CHAVE_APP, {"dados": None, "carregado_em": 0.0, "geracao": 0,
                                                 "trava": threading.Lock()})
        return estado

    @classmethod
    def _tabela(cls, fresco=False):
        """Todas as chaves. Ordem: foto desta requisição (flask.g) -> cache do processo
        (dentro do TTL) -> banco (uma consulta só, guardada nos dois)."""
        if not fresco and _CHAVE_G in g:
            return g.get(_CHAVE_G)
        estado = cls._estado_cache()
        ttl = current_app.config.get("SITE_CONFIG_CACHE_TTL", TTL_PADRAO)
        agora = time.monotonic()
        dados = estado["dados"]
        if fresco or dados is None or ttl <= 0 or agora - estado["carregado_em"] >= ttl:
            geracao = estado["geracao"]
            linhas = db.session.execute(db.select(cls.chave, cls.valor)).all()
            dados = {chave: valor for chave, valor in linhas}
            with estado["trava"]:
                if estado["geracao"] == geracao:      # ninguém gravou enquanto lia
                    estado["dados"] = dados
                    estado["carregado_em"] = agora
        setattr(g, _CHAVE_G, dados)
        return dados

    def __repr__(self):
        return f"<SiteConfig {self.chave}={self.valor}>"
