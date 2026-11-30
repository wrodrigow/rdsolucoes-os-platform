"""Cofre do arquivo do Kit de laudo: cifra e decifra o .zip só com a biblioteca padrão.

O repositório no GitHub é PÚBLICO. O .zip do kit vai para o repositório cifrado
(app/private/kit_laudo/kit.bin) e só é decifrado no servidor, com o segredo que
fica nas variáveis de ambiente (KIT_LAUDO_CHAVE ou, sem ela, BLOG_API_TOKEN).

Formato do arquivo cifrado:
    b"RDKIT1" + nonce (16 bytes aleatórios) + tag (32 bytes) + texto cifrado

Chaves (derivadas do segredo):
    base  = sha256(b"rd-kit-laudo|v1|" + segredo)
    k_enc = hmac_sha256(base, b"enc")
    k_mac = hmac_sha256(base, b"mac")

Cifra: XOR com o fluxo shake_256(k_enc + nonce). Autenticação: tag =
hmac_sha256(k_mac, nonce + texto cifrado), conferida com compare_digest ANTES
de decifrar. Formato ou tag errados (arquivo mexido, segredo errado) -> ValueError.

Este módulo não importa nada do app (o scripts/cifrar_kit.py carrega o arquivo
direto) e nunca registra o segredo em log.
"""
import hashlib
import hmac
import os

MAGIA = b"RDKIT1"
TAM_NONCE = 16
TAM_TAG = 32
TAM_CABECALHO = len(MAGIA) + TAM_NONCE + TAM_TAG       # 54 bytes antes do texto cifrado
_PREFIXO_CHAVE = b"rd-kit-laudo|v1|"


def _chaves(segredo: str):
    if not isinstance(segredo, str) or not segredo:
        raise ValueError("segredo vazio")
    base = hashlib.sha256(_PREFIXO_CHAVE + segredo.encode("utf-8")).digest()
    k_enc = hmac.new(base, b"enc", hashlib.sha256).digest()
    k_mac = hmac.new(base, b"mac", hashlib.sha256).digest()
    return k_enc, k_mac


def _xor_fluxo(dados: bytes, k_enc: bytes, nonce: bytes) -> bytes:
    """XOR de ``dados`` com shake_256(k_enc + nonce), via inteiros grandes (rápido em Python)."""
    n = len(dados)
    if n == 0:
        return b""
    fluxo = hashlib.shake_256(k_enc + nonce).digest(n)
    return (int.from_bytes(dados, "big") ^ int.from_bytes(fluxo, "big")).to_bytes(n, "big")


def cifrar(dados: bytes, segredo: str) -> bytes:
    """Cifra ``dados`` e devolve o blob no formato RDKIT1."""
    dados = bytes(dados)
    k_enc, k_mac = _chaves(segredo)
    nonce = os.urandom(TAM_NONCE)
    cifrado = _xor_fluxo(dados, k_enc, nonce)
    tag = hmac.new(k_mac, nonce + cifrado, hashlib.sha256).digest()
    return MAGIA + nonce + tag + cifrado


def tamanho_decifrado(blob_ou_tamanho) -> int:
    """Tamanho do .zip original a partir do blob (ou do tamanho do blob, em bytes)."""
    total = blob_ou_tamanho if isinstance(blob_ou_tamanho, int) else len(blob_ou_tamanho)
    return max(0, total - TAM_CABECALHO)


def decifrar(blob: bytes, segredo: str) -> bytes:
    """Confere a tag e devolve os bytes originais. ValueError se o formato, o
    segredo ou o conteúdo não baterem (nada é decifrado sem a tag certa)."""
    blob = bytes(blob)
    if len(blob) < TAM_CABECALHO or blob[:len(MAGIA)] != MAGIA:
        raise ValueError("arquivo do kit em formato desconhecido")
    k_enc, k_mac = _chaves(segredo)
    nonce = blob[len(MAGIA):len(MAGIA) + TAM_NONCE]
    tag = blob[len(MAGIA) + TAM_NONCE:TAM_CABECALHO]
    cifrado = blob[TAM_CABECALHO:]
    esperado = hmac.new(k_mac, nonce + cifrado, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, esperado):
        raise ValueError("tag do arquivo do kit não confere (segredo errado ou arquivo alterado)")
    return _xor_fluxo(cifrado, k_enc, nonce)
