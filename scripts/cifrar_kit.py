"""Cifra o .zip do Kit de laudo para app/private/kit_laudo/kit.bin.

O repositório no GitHub é PÚBLICO: o .zip nunca vai para o git, só o kit.bin
(cifrado). O servidor decifra o kit.bin com o mesmo segredo, que fica nas
variáveis de ambiente da Render (KIT_LAUDO_CHAVE ou, sem ela, BLOG_API_TOKEN).

    python scripts/cifrar_kit.py <zip> [--env <arquivo .env>]
    python scripts/cifrar_kit.py <zip> --verificar      (decifra o kit.bin e compara com o zip)

O segredo vem do .env (padrão: D:\\Projetos\\RD Soldas\\rd-soldas-blog\\.env): só a
linha que começa exatamente com "KIT_LAUDO_CHAVE=" ou "BLOG_API_TOKEN="
(KIT_LAUDO_CHAVE tem prioridade, como no servidor). O segredo nunca é impresso.
Só biblioteca padrão: roda com qualquer Python 3.
"""
import argparse
import hashlib
import importlib.util
import os
import sys
import zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PADRAO = r"D:\Projetos\RD Soldas\rd-soldas-blog\.env"
SAIDA_PADRAO = os.path.join(RAIZ, "app", "private", "kit_laudo", "kit.bin")
NOMES = ("KIT_LAUDO_CHAVE", "BLOG_API_TOKEN")          # ordem de prioridade (igual ao servidor)


def carregar_cofre():
    """Carrega app/services/kit_cofre.py direto do arquivo (sem importar o app Flask)."""
    caminho = os.path.join(RAIZ, "app", "services", "kit_cofre.py")
    spec = importlib.util.spec_from_file_location("kit_cofre", caminho)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _limpar_valor(valor):
    valor = valor.strip()
    if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
        return valor[1:-1]
    if " #" in valor:                      # comentário no fim da linha (como o python-dotenv)
        valor = valor.split(" #", 1)[0].strip()
    return valor


def ler_segredo(caminho_env):
    """(nome da variável, segredo) a partir do .env. Só lê as linhas que começam
    exatamente com NOME= (comentários que citam o nome são ignorados)."""
    achados = {}
    with open(caminho_env, encoding="utf-8-sig") as f:
        for linha in f:
            linha = linha.rstrip("\r\n")
            for nome in NOMES:
                if linha.startswith(nome + "="):
                    valor = _limpar_valor(linha[len(nome) + 1:])
                    if valor:
                        achados[nome] = valor          # a última linha vale (como o python-dotenv)
    for nome in NOMES:
        if achados.get(nome):
            return nome, achados[nome]
    return None, None


def obter_segredo(caminho_env, env_informado):
    if os.path.isfile(caminho_env):
        nome, segredo = ler_segredo(caminho_env)
        if segredo:
            return nome, segredo, caminho_env
        sys.exit(f"ERRO: {caminho_env} não tem linha KIT_LAUDO_CHAVE= nem BLOG_API_TOKEN= com valor.")
    if env_informado:
        sys.exit(f"ERRO: arquivo .env não encontrado: {caminho_env}")
    for nome in NOMES:                                     # sem o .env padrão: variáveis de ambiente
        if (os.environ.get(nome) or "").strip():
            return nome, os.environ[nome].strip(), "variável de ambiente"
    sys.exit(f"ERRO: .env padrão não encontrado ({caminho_env}) e sem KIT_LAUDO_CHAVE/BLOG_API_TOKEN no ambiente.")


def descrever_zip(caminho_zip):
    if not os.path.isfile(caminho_zip):
        sys.exit(f"ERRO: zip não encontrado: {caminho_zip}")
    if not zipfile.is_zipfile(caminho_zip):
        sys.exit(f"ERRO: não é um arquivo .zip válido: {caminho_zip}")
    with zipfile.ZipFile(caminho_zip) as z:
        ruim = z.testzip()
        if ruim:
            sys.exit(f"ERRO: zip corrompido (primeiro arquivo com erro: {ruim})")
        n_arquivos = len([i for i in z.infolist() if not i.is_dir()])
    with open(caminho_zip, "rb") as f:
        dados = f.read()
    print(f"zip:     {caminho_zip}")
    print(f"         {len(dados):,} bytes ({len(dados) / 1e6:.2f} MB), {n_arquivos} arquivos")
    print(f"         sha256 {hashlib.sha256(dados).hexdigest()}")
    return dados


def main(argv=None):
    p = argparse.ArgumentParser(description="Cifra o .zip do Kit de laudo para app/private/kit_laudo/kit.bin.")
    p.add_argument("zip", help="caminho do .zip do kit")
    p.add_argument("--env", default=None, help=f"arquivo .env com BLOG_API_TOKEN ou KIT_LAUDO_CHAVE "
                                               f"(padrão: {ENV_PADRAO})")
    p.add_argument("--verificar", action="store_true", help="não grava: decifra o kit.bin e compara com o zip")
    p.add_argument("--saida", default=SAIDA_PADRAO, help="caminho do kit.bin (padrão: app/private/kit_laudo/kit.bin)")
    a = p.parse_args(argv)

    cofre = carregar_cofre()
    dados = descrever_zip(a.zip)
    nome, segredo, origem = obter_segredo(a.env or ENV_PADRAO, a.env is not None)
    print(f"segredo: {nome} ({origem}); o valor não é mostrado")

    if a.verificar:
        if not os.path.isfile(a.saida):
            sys.exit(f"ERRO: kit.bin não encontrado: {a.saida}")
        with open(a.saida, "rb") as f:
            blob = f.read()
        try:
            decifrado = cofre.decifrar(blob, segredo)
        except ValueError as e:
            print(f"FALHOU: o kit.bin não decifrou com este segredo ({e}).")
            return 2
        if decifrado == dados:
            print(f"OK: {a.saida} decifra exatamente para este zip "
                  f"(sha256 {hashlib.sha256(decifrado).hexdigest()[:12]}...).")
            return 0
        print(f"DIFERENTE: o kit.bin decifra para outro arquivo ({len(decifrado):,} bytes, "
              f"sha256 {hashlib.sha256(decifrado).hexdigest()[:12]}...). Rode sem --verificar para atualizar.")
        return 1

    blob = cofre.cifrar(dados, segredo)
    if cofre.decifrar(blob, segredo) != dados:            # conferência antes de gravar
        sys.exit("ERRO: a conferência do arquivo cifrado falhou; nada foi gravado.")
    os.makedirs(os.path.dirname(os.path.abspath(a.saida)), exist_ok=True)
    temporario = a.saida + ".tmp"
    with open(temporario, "wb") as f:
        f.write(blob)
    os.replace(temporario, a.saida)
    print(f"kit.bin: {a.saida}")
    print(f"         {len(blob):,} bytes, sha256 {hashlib.sha256(blob).hexdigest()}")
    print(f"Na Render, {nome} tem que ter este mesmo valor"
          + (" (e KIT_LAUDO_CHAVE não pode estar definida com outro valor)." if nome == "BLOG_API_TOKEN" else "."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
