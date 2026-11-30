"""Kit Laudo e Certificado de Caixa d'Água: produto digital (arquivo .zip) vendido
por pagamento único no Mercado Pago.

Tabela própria (``kit_pedidos``), como ``ferr_pedidos_pro``: o projeto não tem
Alembic e ``create_all`` não altera tabelas existentes, então nada aqui mexe em
``orders`` — só aponta para ela. O webhook consulta esta tabela para decidir se
o pagamento aprovado libera o download do kit (e não uma chave do desktop).
"""
from datetime import datetime, timezone

from ..extensions import db


def _agora():
    return datetime.now(timezone.utc)


class KitPedido(db.Model):
    """Marca um pedido como compra do kit e guarda o link de download dele."""
    __tablename__ = "kit_pedidos"

    # CASCADE: se um pedido de teste/abandonado for apagado, a marcação vai junto
    order_id = db.Column(db.String(36), db.ForeignKey("orders.id", ondelete="CASCADE"), primary_key=True)
    # link de download (secrets.token_urlsafe(32)); vazio até o pagamento ser aprovado
    token = db.Column(db.String(64), unique=True, nullable=True, index=True)
    downloads = db.Column(db.Integer, nullable=False, default=0)
    ultimo_download_em = db.Column(db.DateTime, nullable=True)
    # reembolso ou estorno: o link deixa de funcionar
    revogado = db.Column(db.Boolean, nullable=False, default=False)
    criado_em = db.Column(db.DateTime, default=_agora, nullable=False)
