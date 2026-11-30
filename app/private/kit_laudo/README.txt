Kit Laudo e Certificado de Caixa d'Agua - arquivo vendido
=========================================================

O repositorio no GitHub (wrodrigow/rdsolucoes-os-platform) e PUBLICO. Por isso
o .zip do kit NUNCA vai para o git em claro: vai so o kit.bin, que e o .zip
CIFRADO. O servidor (Render) decifra o kit.bin na hora do download, com o
segredo que fica nas variaveis de ambiente.

Arquivos desta pasta
--------------------
  kit.bin     .zip cifrado. VAI no git (o .gitignore ignora so *.zip aqui).
  *.zip       ignorado pelo git. Pode ficar aqui so na maquina local.
  README.txt  este arquivo.

Esta pasta fica FORA de app/static/ de proposito: o Flask nao serve nada
daqui diretamente. O arquivo so sai pelo link de download com token
(/kit-laudo-caixa-dagua/baixar/<token>), liberado quando o pagamento do
Mercado Pago e aprovado (ate 50 downloads por pedido).

Como gerar ou atualizar o kit.bin
---------------------------------
Na raiz do projeto (D:\Monitoramento de redes IA\RDSolucoes-OS-Platform):

  venv\Scripts\python.exe scripts\cifrar_kit.py "D:\Projetos\RD Soldas\Marketing\kit-laudo-caixa-dagua\saida\Kit-Laudo-e-Certificado-de-Caixa-dAgua.zip"

  - O segredo vem de D:\Projetos\RD Soldas\rd-soldas-blog\.env (linha que
    comeca com BLOG_API_TOKEN= ou KIT_LAUDO_CHAVE=). Outro .env: --env <caminho>.
  - O script grava app/private/kit_laudo/kit.bin e mostra o tamanho e o
    sha256 do zip. O segredo nunca e mostrado.
  - Para conferir depois: o mesmo comando com --verificar (decifra o kit.bin
    e compara com o zip; nao grava nada).
  - Depois e so fazer o commit do kit.bin junto com o resto.

Formato (app/services/kit_cofre.py, so biblioteca padrao do Python):
  "RDKIT1" + nonce (16 bytes) + tag HMAC-SHA256 (32 bytes) + texto cifrado
  (XOR com SHAKE-256). A tag e conferida antes de decifrar: kit.bin alterado
  ou segredo errado nao decifra.

Segredo no servidor
-------------------
  KIT_LAUDO_CHAVE, se estiver definida; senao, BLOG_API_TOKEN (ja definida na
  Render, com o mesmo valor do .env do blog). Se um dia trocar o
  BLOG_API_TOKEN, gere o kit.bin de novo com o valor novo (ou defina
  KIT_LAUDO_CHAVE na Render com o valor antigo).

Na primeira vez que alguem baixa, o servidor decifra o kit.bin para a pasta
temporaria do sistema (rd-kit-laudo-<12 primeiros hex do sha256 do kit.bin>.zip)
e reaproveita esse arquivo nos downloads seguintes.

Ordem que o servidor usa para achar o arquivo
---------------------------------------------
  1. KIT_LAUDO_ARQUIVO (variavel de ambiente com o caminho de um .zip comum),
     se estiver definida e o arquivo existir;
  2. senao, o kit.bin desta pasta, decifrado com o segredo;
  3. sem arquivo, sem segredo ou com segredo errado: o link mostra a pagina
     "estamos preparando o arquivo" (HTTP 503), nao gasta download e registra
     "kit_decifrar_falhou" no log (sem o segredo).
