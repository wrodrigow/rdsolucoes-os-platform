import re
import socket
import traceback
from flask import current_app, render_template
from flask_mail import Message
from ..extensions import mail


def _html_to_text(html):
    """Converte HTML em plain-text limpo para versão alternativa do e-mail."""
    t = re.sub(r'<br\s*/?>', '\n', html, flags=re.IGNORECASE)
    t = re.sub(r'<(?:p|div|tr|li)[^>]*>', '\n', t, flags=re.IGNORECASE)
    t = re.sub(r'</(?:p|div|tr|li)>', '\n', t, flags=re.IGNORECASE)
    t = re.sub(r'<h[1-6][^>]*>', '\n\n', t, flags=re.IGNORECASE)
    t = re.sub(r'</h[1-6]>', '\n', t, flags=re.IGNORECASE)
    t = re.sub(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', r'\2 (\1)', t, flags=re.IGNORECASE | re.DOTALL)
    t = re.sub(r'<[^>]+>', '', t)
    t = t.replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>').replace('&nbsp;', ' ').replace('&#39;', "'")
    t = re.sub(r'\n{3,}', '\n\n', t)
    return t.strip()


def send_email(to, subject, template, **kwargs):
    """Envia e-mail via Resend API (se RESEND_API_KEY estiver definida) ou SMTP."""
    try:
        html_body = render_template(template, **kwargs)
        text_body = _html_to_text(html_body)
        api_key = current_app.config.get("RESEND_API_KEY", "")
        if api_key:
            return _send_via_resend(api_key, to, subject, html_body, text_body)
        return _send_via_smtp(to, subject, html_body, text_body)
    except Exception as e:
        current_app.logger.error(
            f"[EMAIL] {type(e).__name__} ao enviar para {to}: {e}\n"
            + traceback.format_exc()
        )
        return False


def _send_via_resend(api_key, to, subject, html_body, text_body):
    import resend
    resend.api_key = api_key
    sender = current_app.config.get("MAIL_DEFAULT_SENDER", "")
    params = {
        "from": sender,
        "to": [to] if isinstance(to, str) else to,
        "subject": subject,
        "html": html_body,
        "text": text_body,
    }
    response = resend.Emails.send(params)
    if response.get("id"):
        return True
    current_app.logger.error(f"[EMAIL/Resend] resposta inesperada: {response}")
    return False


def _send_via_smtp(to, subject, html_body, text_body):
    # Flask-Mail 0.10 ignora MAIL_TIMEOUT em configure_host(); usamos
    # socket.setdefaulttimeout para não travar o worker gunicorn.
    msg = Message(
        subject=subject,
        recipients=[to] if isinstance(to, str) else to,
        html=html_body,
        body=text_body,
        sender=current_app.config["MAIL_DEFAULT_SENDER"],
    )
    _old = socket.getdefaulttimeout()
    socket.setdefaulttimeout(10)
    try:
        mail.send(msg)
    finally:
        socket.setdefaulttimeout(_old)
    return True


def enviar_confirmacao_compra(order, license_, user, set_password_url=None):
    """Dispara o e-mail de confirmação de compra com a KEY."""
    try:
        from ..models.download import Download
        from ..models.site_config import SiteConfig
        download = Download.get_ativo()
        suporte_email = SiteConfig.get("site_email_contato") or current_app.config.get("MAIL_USERNAME", "")
        mail_footer = SiteConfig.get("mail_footer") or "RD Soluções — rdsolucoes.eco.br"
        key_obj = license_.key_obj if license_ else None

        return send_email(
            to=user.email,
            subject=f"✅ Sua licença está pronta! Pedido {order.numero_pedido}",
            template="emails/compra_confirmada.html",
            user=user,
            order=order,
            license=license_,
            key=key_obj,
            download=download,
            base_url=current_app.config["BASE_URL"],
            suporte_email=suporte_email,
            mail_footer=mail_footer,
            set_password_url=set_password_url,
        )
    except Exception as e:
        current_app.logger.error(f"Erro em enviar_confirmacao_compra para {user.email}: {e}")
        return False


def enviar_confirmacao_cortesia(email, nome, codigo, parceiro, link):
    """Link para confirmar o Pro de cortesia (o resgate só acontece no clique)."""
    try:
        from ..models.site_config import SiteConfig
        mail_footer = SiteConfig.get("mail_footer") or "RD Soluções — rdsolucoes.eco.br"
        return send_email(
            to=email,
            subject="Confirme para liberar o seu Pro (cortesia)",
            template="emails/ferramentas_confirmar_cortesia.html",
            nome=nome,
            codigo=codigo,
            parceiro=parceiro,
            link=link,
            mail_footer=mail_footer,
        )
    except Exception as e:
        current_app.logger.error(f"Erro em enviar_confirmacao_cortesia para {email}: {e}")
        return False


def enviar_pro_cortesia(user, parceiro, set_password_url=None):
    """E-mail do Pro liberado por código de cortesia (sem pedido nem pagamento)."""
    try:
        from ..models.site_config import SiteConfig
        suporte_email = SiteConfig.get("site_email_contato") or current_app.config.get("MAIL_USERNAME", "")
        mail_footer = SiteConfig.get("mail_footer") or "RD Soluções — rdsolucoes.eco.br"
        return send_email(
            to=user.email,
            subject="✅ Seu Pro está liberado (cortesia)",
            template="emails/ferramentas_pro_confirmada.html",
            user=user,
            order=None,
            parceiro=parceiro,
            base_url=current_app.config["BASE_URL"],
            suporte_email=suporte_email,
            mail_footer=mail_footer,
            set_password_url=set_password_url,
        )
    except Exception as e:
        current_app.logger.error(f"Erro em enviar_pro_cortesia para {user.email}: {e}")
        return False


def enviar_confirmacao_pro(order, user, set_password_url=None):
    """E-mail da compra do Pro das ferramentas online (sem chave de desktop)."""
    try:
        from ..models.site_config import SiteConfig
        suporte_email = SiteConfig.get("site_email_contato") or current_app.config.get("MAIL_USERNAME", "")
        mail_footer = SiteConfig.get("mail_footer") or "RD Soluções — rdsolucoes.eco.br"
        return send_email(
            to=user.email,
            subject=f"✅ Seu Pro está liberado! Pedido {order.numero_pedido}",
            template="emails/ferramentas_pro_confirmada.html",
            user=user,
            order=order,
            base_url=current_app.config["BASE_URL"],
            suporte_email=suporte_email,
            mail_footer=mail_footer,
            set_password_url=set_password_url,
        )
    except Exception as e:
        current_app.logger.error(f"Erro em enviar_confirmacao_pro para {user.email}: {e}")
        return False


def enviar_kit_laudo(order, user, link):
    """E-mail da compra do Kit Laudo e Certificado de Caixa d'Água: link de download.
    Sem link de senha: o kit não precisa de login."""
    try:
        from ..models.site_config import SiteConfig
        from .kit_service import (AVISO_KIT, EMAIL_CONTATO_KIT, ITENS_KIT, MAX_DOWNLOADS, TERMOS_ANCORA_KIT,
                                  link_whatsapp_kit)
        base_url = current_app.config["BASE_URL"].rstrip("/")
        mail_footer = SiteConfig.get("mail_footer") or "RD Soluções — rdsolucoes.eco.br"
        return send_email(
            to=user.email,
            subject=f"Seu kit de laudo de caixa d'água está liberado — pedido {order.numero_pedido}",
            template="emails/kit_laudo.html",
            user=user,
            order=order,
            link=link,
            max_downloads=MAX_DOWNLOADS,
            itens_kit=ITENS_KIT,
            aviso_kit=AVISO_KIT,
            base_url=base_url,
            termos_url=f"{base_url}/ferramentas/termos#{TERMOS_ANCORA_KIT}",
            suporte_email=EMAIL_CONTATO_KIT,       # contato do kit (não o site_email_contato do site)
            mail_footer=mail_footer,
            # 1ª linha da mensagem = origem do contato (regra dos links wa.me da RD)
            whatsapp_url=link_whatsapp_kit(f"Comprei o kit (pedido {order.numero_pedido}) e preciso de ajuda."),
        )
    except Exception as e:
        current_app.logger.error(f"Erro em enviar_kit_laudo para {user.email}: {e}")
        return False


def enviar_recuperacao_senha(user, token):
    from ..models.site_config import SiteConfig
    base_url = current_app.config["BASE_URL"]
    reset_url = f"{base_url}/auth/nova-senha/{token}"
    mail_footer = SiteConfig.get("mail_footer") or "RD Soluções — rdsolucoes.eco.br"
    return send_email(
        to=user.email,
        subject="Recuperação de senha — RD Soluções OS",
        template="emails/recuperar_senha.html",
        user=user,
        token=token,
        reset_url=reset_url,
        base_url=base_url,
        mail_footer=mail_footer,
    )
