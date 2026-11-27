"""Textos das páginas das ferramentas em português, espanhol e inglês.

Títulos, descrições e perguntas vêm da pesquisa de palavras-chave feita em
24/09/2026 (autocompletar do Google em cada país). O Pro só é vendido no
Brasil por enquanto (Mercado Pago em reais): em espanhol e inglês a página
oferece a versão grátis e uma lista de espera do Pro.
"""

IDIOMAS = ("pt", "es", "en")

# Códigos usados em <html lang>, hreflang e og:locale, e o caminho de cada versão.
META_IDIOMA = {
    "pt": {"html": "pt-BR", "hreflang": "pt-BR", "og": "pt_BR", "nome": "Português", "endpoint": "ferramentas.antes_depois_pt"},
    "es": {"html": "es", "hreflang": "es", "og": "es_LA", "nome": "Español", "endpoint": "ferramentas.antes_depois_es"},
    "en": {"html": "en", "hreflang": "en", "og": "en_US", "nome": "English", "endpoint": "ferramentas.antes_depois_en"},
}

def textos_para(idioma, preco_fmt):
    """Textos do idioma com o preço atual do Pro no lugar de {preco}
    (o preço fica no SiteConfig ``ferr_pro_preco`` e pode mudar pelo admin)."""
    def trocar(v):
        if isinstance(v, str):
            return v.replace("{preco}", preco_fmt)
        if isinstance(v, dict):
            return {k: trocar(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return type(v)(trocar(x) for x in v)
        return v
    return trocar(TEXTOS[idioma])


TEXTOS = {
    # ------------------------------------------------------------------ português
    "pt": {
        "title": "Montar Foto Antes e Depois Online Grátis | RD OS",
        "description": "Monte o antes e depois do serviço pelo celular, sem instalar app. Grátis. "
                       "Pro por {preco} (pagamento único): sua logomarca, sem marca d'água e com vídeo.",
        "eyebrow": "Ferramenta grátis · funciona no celular",
        "h1": "Monte o Antes e Depois do seu serviço em 1 minuto, direto no celular",
        "lead": "Escolha a foto de antes e a de depois, ajuste o enquadramento e baixe a arte pronta "
                "para o Instagram, o Status do WhatsApp ou para mandar ao cliente.",
        "nav_entrar": "Entrar",
        "nav_marca": "Minha marca",
        "nav_sair": "Sair",
        "nav_pro": "Pro",
        "nav_idioma": "Idioma",
        "nav_ferramenta": "Gerador",
        # ferramenta
        "passo_fotos": "Suas fotos",
        "foto_antes": "Foto do antes",
        "foto_depois": "Foto do depois",
        "trocar_foto": "Trocar",
        "zoom": "Zoom",
        "centralizar": "Centralizar",
        "horizontal": "Horizontal",
        "vertical": "Vertical",
        "inverter": "Inverter antes e depois",
        "passo_formato": "Formato",
        "formatos": [
            ("quadrado", "Quadrado", "Feed 1:1"),
            ("retrato", "Retrato", "Feed 4:5"),
            ("stories", "Stories", "Status 9:16"),
        ],
        "passo_textos": "Textos (opcional)",
        "titulo": "Título",
        "titulo_ph": "Ex.: Solda em contentor de lixo",
        "subtitulo": "Subtítulo",
        "subtitulo_ph": "Ex.: Condomínio em São Bernardo do Campo",
        "rotulo_antes": "Etiqueta do antes",
        "rotulo_depois": "Etiqueta do depois",
        "passo_marca": "Sua marca",
        "cor_primaria": "Cor das faixas",
        "cor_destaque": "Cor de destaque",
        "rodape_marca": "Mostrar minha marca no rodapé",
        "marca_editar": "Trocar logotipo, nome e contato",
        "marca_vazia": "Você ainda não enviou o seu logotipo.",
        "marca_vazia_cta": "Configurar minha marca",
        "baixar": "Baixar imagem",
        "compartilhar": "Compartilhar",
        "video": "Gerar vídeo",
        "video_pro": "Vídeo · Pro",
        "video_compartilhar": "Compartilhar vídeo",
        "video_baixar": "Baixar vídeo",
        "serie_titulo": "Vídeo com várias artes do mesmo cliente",
        "serie_guardar": "Guardar e montar o próximo",
        "serie_limpar": "Começar outro cliente",
        "serie_nota": "As artes guardadas ficam só neste aparelho, até você tirar ou começar outro cliente. "
                      "O vídeo sai no formato escolhido acima.",
        "dica": "Dica: arraste cada foto dentro do quadro para enquadrar melhor.",
        "nota_exemplo": "Isto é um exemplo com um serviço real. Toque em “Foto do antes” para montar a sua.",
        "privacidade": "Suas fotos não saem do seu aparelho: a montagem é feita no próprio navegador.",
        "canvas_label": "Prévia da arte de antes e depois",
        # venda do Pro dentro da ferramenta (plano grátis)
        "upsell_titulo": "Tire a marca d'água e coloque a SUA marca",
        "upsell_itens": [
            "Seu logotipo, nome e WhatsApp no rodapé",
            "Sem a marca d'água do RD OS",
            "As cores da sua empresa",
            "Vídeo para Reels e Status, de uma arte ou de várias do mesmo serviço",
            "Orçamento e ordem de serviço em PDF com a sua marca",
        ],
        "upsell_preco": "{preco}",
        "upsell_preco_nota": "pagamento único, sem mensalidade",
        "upsell_cta": "Quero o Pro",
        "upsell_ja_tenho": "Já comprei — entrar",
        # seções
        "como_titulo": "Como funciona",
        "como_passos": [
            ("Escolha as duas fotos", "Pegue da galeria ou tire na hora: primeiro a do antes, depois a do depois."),
            ("Ajuste e escolha o formato", "Arraste para enquadrar, use o zoom e escolha feed, retrato ou stories."),
            ("Baixe ou compartilhe", "A arte sai em JPG, pronta para o Instagram, o WhatsApp ou o cliente."),
        ],
        "planos_titulo": "Grátis ou Pro",
        "planos_col_recurso": "Recurso",
        "planos_col_gratis": "Grátis",
        "planos_col_pro": "Pro",
        "planos_linhas": [
            ("Montar antes e depois no celular", True, True),
            ("Formatos para feed, retrato e stories", True, True),
            ("Baixar e compartilhar a imagem", True, True),
            ("Título, subtítulo e etiquetas", True, True),
            ("Sem a marca d'água do RD OS", False, True),
            ("Seu logotipo, nome e contato", False, True),
            ("Cores da sua empresa", False, True),
            ("Vídeo para Reels e Status, com uma ou várias artes", False, True),
            ("Orçamento e OS em PDF com a sua logomarca", False, True),
        ],
        "planos_preco_gratis": "R$ 0",
        "planos_preco_pro": "{preco} · pagamento único",
        "planos_cta": "Liberar o Pro por {preco}",
        "planos_garantia": "7 dias para desistir e receber o valor de volta.",
        "profissoes_titulo": "Feito para quem mostra o serviço pronto",
        "profissoes_texto": "Soldadores, pedreiros, pintores, eletricistas, encanadores, higienização de estofados, "
                            "limpeza de caixa d'água, lavagem de telhado, jardinagem, marido de aluguel, "
                            "funilaria, estética automotiva e qualquer serviço em que o resultado aparece na foto.",
        "faq_titulo": "Perguntas frequentes",
        "faq": [
            ("É grátis mesmo?",
             "Sim. Você monta, baixa e compartilha quantas artes quiser sem pagar nada. A versão grátis leva o selo "
             "do RD OS sobre as fotos e uma faixa \"Feito grátis com RD OS\" no rodapé. Para trocar pela sua "
             "marca, existe o Pro."),
            ("Preciso instalar algum aplicativo?",
             "Não. Funciona no navegador do celular (Chrome ou Safari) e no computador. É só abrir esta página."),
            ("Quanto custa o Pro? É mensalidade?",
             "O Pro custa {preco}, pagamento único, sem mensalidade. Na compra você recebe um login e cria a sua senha "
             "para usar o Pro sempre que quiser."),
            ("Posso colocar minha logomarca e o meu WhatsApp?",
             "Pode, no Pro. Você envia o logotipo uma vez, escreve o nome da empresa e o contato, e eles entram no "
             "rodapé de todas as artes, com as cores que você escolher."),
            ("Serve para Instagram e WhatsApp?",
             "Sim. O formato quadrado e o retrato servem para o feed do Instagram e do Facebook; o stories serve para "
             "Stories, Reels e Status do WhatsApp. No celular, o botão Compartilhar abre o menu do aparelho para você escolher "
             "o WhatsApp, o Instagram ou outro app. Se ele não aparecer (por exemplo, dentro do navegador do Instagram), "
             "use Baixar imagem."),
            ("O “depois” é feito com inteligência artificial?",
             "Não. A ferramenta só junta as duas fotos reais que você tirou. Ela não inventa nem altera o resultado do serviço."),
            ("Minhas fotos ficam salvas no site?",
             "Não. A arte é montada no seu próprio aparelho e as fotos não são enviadas para o servidor. No Pro, só o "
             "logotipo que você envia fica guardado na sua conta. As artes que você guarda para montar um vídeo "
             "ficam só no seu aparelho."),
            ("Como tirar uma boa foto de antes e depois?",
             "Fotografe do mesmo lugar e na mesma distância nas duas fotos, com boa luz e o celular na mesma posição "
             "(em pé ou deitado). Mostre o defeito inteiro no antes e o mesmo ponto no depois."),
        ],
        "rodape_texto": "RD OS é um produto da RD Soluções, São Bernardo do Campo – SP.",
        "rodape_termos": "Termos",
        "rodape_privacidade": "Privacidade",
        "rodape_contato": "Contato",
        "wa_texto": "Vim das ferramentas do RD OS.\nOlá!",  # 1ª linha = origem, para o Rodrigo saber de onde veio
        # usados pelo JavaScript
        "js": {
            "antes": "ANTES",
            "depois": "DEPOIS",
            "exemplo": "EXEMPLO",
            "toqueFoto": "Toque para escolher a foto",
            "feitoCom": "Feito grátis com RD OS",
            "marca": "RD OS · rdos.rdsolucoes.eco.br/gratis",
            "site": "rdos.rdsolucoes.eco.br/gratis",
            "soImagem": "Escolha um arquivo de imagem (foto).",
            "erroFoto": "Não consegui abrir essa foto. Tente outra ou tire um print dela.",
            "arquivo": "antes-e-depois",
            "tituloCompartilhar": "Antes e depois",
            "semVideo": "Este navegador não grava vídeo. Tente pelo Chrome.",
            "gravando": "Gravando o vídeo…",
            "videoPronto": "Vídeo pronto! Toque em Compartilhar ou Baixar.",
            "videoInterrompido": "A gravação parou porque a página saiu da tela. Grave de novo com ela aberta.",
            "videoArteMudou": "A arte mudou durante a gravação. Grave o vídeo de novo.",
            "serieVazia": "Montou um antes e depois? Guarde e monte o próximo do mesmo serviço. No fim, o vídeo junta todos.",
            "serieUma": "1 arte guardada.",
            "serieVarias": "{n} artes guardadas.",
            "serieComTela": "O vídeo junta estas e a que está na tela, nesta ordem.",
            "serieSemTela": "O vídeo junta estas, nesta ordem.",
            "serieComTelaUma": "O vídeo junta esta e a que está na tela, nesta ordem.",
            "serieSemTelaUma": "O vídeo sai só com ela.",
            "serieCheia": "O vídeo junta até {max} artes.",
            "serieCheiaTela": "A arte da tela fica de fora: o vídeo junta até {max} artes.",
            "arteGuardadaUltima": "Arte {n} guardada. O vídeo chegou ao máximo de {max} artes: agora é só gerar.",
            "arteSoNaMemoria": "Arte {n} guardada só enquanto esta página estiver aberta (o aparelho não deixou salvar). Gere o vídeo antes de fechar ou recarregar a página.",
            "videoVarias": "Gerar vídeo com {n} artes",
            "arteGuardada": "Arte {n} guardada. Agora escolha as fotos do próximo antes e depois.",
            "arteN": "Arte {n}",
            "tirarArte": "Tirar a arte {n} do vídeo",
            "confirmaTirar": "Tirar a arte {n} do vídeo?",
            "confirmaLimpar": "Apagar as artes guardadas e começar outro cliente?",
            "erroGuardar": "Não consegui guardar esta arte. Tente de novo.",
            "erroVideo": "Não consegui montar o vídeo. Tente de novo.",
            "limiteVideo": "O vídeo junta até {max} artes. Tire alguma da lista.",
        },
    },

    # ------------------------------------------------------------------ español
    "es": {
        "title": "Collage Antes y Después Online Gratis | Para tus Trabajos",
        "description": "Une la foto del antes y del después de tu trabajo en una sola imagen para Instagram y "
                       "WhatsApp. Gratis, desde el celular, sin instalar apps.",
        "eyebrow": "Herramienta gratis · funciona en el celular",
        "h1": "Crea la foto de Antes y Después de tu trabajo desde el celular",
        "lead": "Elige la foto del antes y la del después, ajusta el encuadre y descarga la imagen lista para "
                "Instagram, los estados de WhatsApp o para enviarla a tu cliente.",
        "nav_entrar": "Entrar",
        "nav_marca": "Mi marca",
        "nav_sair": "Salir",
        "nav_pro": "Pro",
        "nav_idioma": "Idioma",
        "nav_ferramenta": "Herramienta",
        "passo_fotos": "Tus fotos",
        "foto_antes": "Foto del antes",
        "foto_depois": "Foto del después",
        "trocar_foto": "Cambiar",
        "zoom": "Zoom",
        "centralizar": "Centrar",
        "horizontal": "Horizontal",
        "vertical": "Vertical",
        "inverter": "Invertir antes y después",
        "passo_formato": "Formato",
        "formatos": [
            ("quadrado", "Cuadrado", "Feed 1:1"),
            ("retrato", "Vertical", "Feed 4:5"),
            ("stories", "Historias", "Estados 9:16"),
        ],
        "passo_textos": "Textos (opcional)",
        "titulo": "Título",
        "titulo_ph": "Ej.: Soldadura de contenedor de basura",
        "subtitulo": "Subtítulo",
        "subtitulo_ph": "Ej.: Trabajo en un condominio",
        "rotulo_antes": "Etiqueta del antes",
        "rotulo_depois": "Etiqueta del después",
        "passo_marca": "Tu marca",
        "cor_primaria": "Color de las franjas",
        "cor_destaque": "Color de acento",
        "rodape_marca": "Mostrar mi marca abajo",
        "marca_editar": "Cambiar logo, nombre y contacto",
        "marca_vazia": "Todavía no subiste tu logo.",
        "marca_vazia_cta": "Configurar mi marca",
        "baixar": "Descargar imagen",
        "compartilhar": "Compartir",
        "video": "Crear video",
        "video_pro": "Video · Pro",
        "video_compartilhar": "Compartir video",
        "video_baixar": "Descargar video",
        "serie_titulo": "Video con varias imágenes del mismo cliente",
        "serie_guardar": "Guardar y armar la siguiente",
        "serie_limpar": "Empezar otro cliente",
        "serie_nota": "Las imágenes guardadas quedan solo en este dispositivo, hasta que las quites o empieces "
                      "otro cliente. El video sale en el formato elegido arriba.",
        "dica": "Consejo: arrastra cada foto dentro de su cuadro para encuadrarla mejor.",
        "nota_exemplo": "Esto es un ejemplo con un trabajo real. Toca “Foto del antes” para crear la tuya.",
        "privacidade": "Tus fotos no salen de tu teléfono: la imagen se arma en el propio navegador.",
        "canvas_label": "Vista previa de la imagen de antes y después",
        "upsell_titulo": "Pro con TU marca (por ahora solo en Brasil)",
        "upsell_itens": [
            "Tu logo, nombre y WhatsApp en la imagen",
            "Sin la marca de agua",
            "Los colores de tu empresa",
            "Video para Reels y estados, de una imagen o de varias del mismo trabajo",
        ],
        "espera_texto": "Pro todavía no se vende en tu país. Deja tu e-mail y te avisamos si llega "
                        "(en Brasil es un pago único, sin suscripción).",
        "espera_email": "Tu e-mail",
        "espera_cta": "Avisarme",
        "espera_ok": "¡Listo! Te avisaremos por e-mail si Pro llega a tu país.",
        "espera_erro": "Escribe un e-mail válido.",
        "como_titulo": "Cómo funciona",
        "como_passos": [
            ("Elige las dos fotos", "Desde la galería o con la cámara: primero la del antes, luego la del después."),
            ("Ajusta y elige el formato", "Arrastra para encuadrar, usa el zoom y elige feed, vertical o historias."),
            ("Descarga o comparte", "La imagen sale en JPG, lista para Instagram, WhatsApp o tu cliente."),
        ],
        "planos_titulo": "Gratis o Pro",
        "planos_col_recurso": "Función",
        "planos_col_gratis": "Gratis",
        "planos_col_pro": "Pro (solo Brasil)",
        "planos_linhas": [
            ("Crear antes y después en el celular", True, True),
            ("Formatos para feed, vertical e historias", True, True),
            ("Descargar y compartir la imagen", True, True),
            ("Título, subtítulo y etiquetas", True, True),
            ("Sin sello ni franja de RD OS", False, True),
            ("Tu logo, nombre y contacto", False, True),
            ("Colores de tu empresa", False, True),
            ("Video para Reels y estados, con una o varias imágenes", False, True),
        ],
        "planos_preco_gratis": "Gratis",
        "planos_preco_pro": "Pago único",
        "profissoes_titulo": "Para quienes muestran su trabajo terminado",
        "profissoes_texto": "Soldadores, albañiles, pintores, electricistas, plomeros, limpieza de tapizados, "
                            "limpieza de tanques de agua, lavado a presión, jardinería, reparaciones del hogar, "
                            "chapa y pintura, detailing automotriz y cualquier oficio en el que el resultado se ve en la foto.",
        "faq_titulo": "Preguntas frecuentes",
        "faq": [
            ("¿Es gratis?",
             "Sí. Puedes crear, descargar y compartir todas las imágenes que quieras sin pagar. La versión gratis "
             "lleva un sello de RD OS sobre las fotos y una franja con la marca abajo."),
            ("¿Tengo que instalar una app?",
             "No. Funciona en el navegador del celular (Chrome o Safari) y en la computadora. Solo abre esta página."),
            ("¿Cuánto cuesta Pro?",
             "En Brasil, Pro es un pago único, sin suscripción. Por ahora no se vende en otros países; deja tu "
             "e-mail en esta página y te avisamos si llega al tuyo."),
            ("¿Qué incluye Pro?",
             "Tu logo, el nombre de tu empresa y tu contacto en todas las imágenes, sin marca de agua, con los "
             "colores de tu marca, y un video corto para Reels y estados de WhatsApp, con una o varias "
             "imágenes del mismo trabajo."),
            ("¿Para qué oficios sirve?",
             "Para cualquier trabajo en el que el resultado se ve en la foto: soldadura, albañilería, pintura, "
             "limpieza, lavado a presión, jardinería, plomería, electricidad, talleres y más."),
            ("¿La herramienta cambia mis fotos o usa IA para el después?",
             "No. Solo une las dos fotos reales que tomaste. No inventa ni modifica el resultado de tu trabajo."),
            ("¿Mis fotos se suben a internet?",
             "No. La imagen se arma en tu propio teléfono y las fotos no se envían a ningún servidor."),
        ],
        "rodape_texto": "RD OS es un producto de RD Soluções, São Bernardo do Campo – SP, Brasil.",
        "rodape_termos": "Términos",
        "rodape_privacidade": "Privacidad",
        "rodape_contato": "Contacto",
        "wa_texto": "Vim das ferramentas do RD OS (espanhol).\n¡Hola!",
        "js": {
            "antes": "ANTES",
            "depois": "DESPUÉS",
            "exemplo": "EJEMPLO",
            "toqueFoto": "Toca para elegir la foto",
            "feitoCom": "Hecho gratis con RD OS",
            "marca": "RD OS · rdos.rdsolucoes.eco.br/gratis",
            "site": "rdos.rdsolucoes.eco.br/gratis",
            "soImagem": "Elige un archivo de imagen (foto).",
            "erroFoto": "No pude abrir esa foto. Prueba con otra o haz una captura de pantalla.",
            "arquivo": "antes-y-despues",
            "tituloCompartilhar": "Antes y después",
            "semVideo": "Este navegador no graba video. Prueba con Chrome.",
            "gravando": "Grabando el video…",
            "videoPronto": "¡Video listo! Toca Compartir o Descargar.",
            "videoInterrompido": "La grabación se detuvo porque saliste de la página. Grábalo de nuevo con la página abierta.",
            "videoArteMudou": "La imagen cambió durante la grabación. Graba el video de nuevo.",
            "serieVazia": "¿Armaste un antes y después? Guárdalo y arma el siguiente del mismo trabajo. Al final, el video los une todos.",
            "serieUma": "1 imagen guardada.",
            "serieVarias": "{n} imágenes guardadas.",
            "serieComTela": "El video une estas y la que está en pantalla, en este orden.",
            "serieSemTela": "El video une estas, en este orden.",
            "serieComTelaUma": "El video une esta y la que está en pantalla, en este orden.",
            "serieSemTelaUma": "El video sale solo con ella.",
            "serieCheia": "El video une hasta {max} imágenes.",
            "serieCheiaTela": "La imagen en pantalla queda fuera: el video une hasta {max} imágenes.",
            "arteGuardadaUltima": "Imagen {n} guardada. El video llegó al máximo de {max} imágenes: ya puedes crearlo.",
            "arteSoNaMemoria": "Imagen {n} guardada solo mientras esta página esté abierta (el dispositivo no permitió guardarla). Crea el video antes de cerrar o recargar la página.",
            "videoVarias": "Crear video con {n} imágenes",
            "arteGuardada": "Imagen {n} guardada. Ahora elige las fotos del siguiente antes y después.",
            "arteN": "Imagen {n}",
            "tirarArte": "Quitar la imagen {n} del video",
            "confirmaTirar": "¿Quitar la imagen {n} del video?",
            "confirmaLimpar": "¿Borrar las imágenes guardadas y empezar otro cliente?",
            "erroGuardar": "No pude guardar esta imagen. Inténtalo de nuevo.",
            "erroVideo": "No pude armar el video. Inténtalo de nuevo.",
            "limiteVideo": "El video une hasta {max} imágenes. Quita alguna de la lista.",
        },
    },

    # ------------------------------------------------------------------ english
    "en": {
        "title": "Free Before & After Photo Maker for Contractors | RD OS",
        "description": "Put your before and after job photos side by side for Instagram and Facebook. Free, right "
                       "from your phone. Made for cleaners, pressure washers and contractors.",
        "eyebrow": "Free tool · works on your phone",
        "h1": "Before & After Photo Maker for Contractors and Home Service Pros",
        "lead": "Pick your before and after photos, adjust the framing and download a ready-to-post image for "
                "Instagram, Facebook, WhatsApp or your customer.",
        "nav_entrar": "Log in",
        "nav_marca": "My brand",
        "nav_sair": "Log out",
        "nav_pro": "Pro",
        "nav_idioma": "Language",
        "nav_ferramenta": "Photo maker",
        "passo_fotos": "Your photos",
        "foto_antes": "Before photo",
        "foto_depois": "After photo",
        "trocar_foto": "Change",
        "zoom": "Zoom",
        "centralizar": "Reset",
        "horizontal": "Left / right",
        "vertical": "Up / down",
        "inverter": "Swap before and after",
        "passo_formato": "Format",
        "formatos": [
            ("quadrado", "Square", "Post 1:1"),
            ("retrato", "Portrait", "Post 4:5"),
            ("stories", "Story", "Reels 9:16"),
        ],
        "passo_textos": "Text (optional)",
        "titulo": "Headline",
        "titulo_ph": "E.g.: Driveway pressure washing",
        "subtitulo": "Subheading",
        "subtitulo_ph": "E.g.: Residential job in Austin, TX",
        "rotulo_antes": "Before label",
        "rotulo_depois": "After label",
        "passo_marca": "Your brand",
        "cor_primaria": "Band color",
        "cor_destaque": "Accent color",
        "rodape_marca": "Show my brand at the bottom",
        "marca_editar": "Change logo, name and contact",
        "marca_vazia": "You haven't uploaded your logo yet.",
        "marca_vazia_cta": "Set up my brand",
        "baixar": "Download image",
        "compartilhar": "Share",
        "video": "Make video",
        "video_pro": "Video · Pro",
        "video_compartilhar": "Share video",
        "video_baixar": "Download video",
        "serie_titulo": "One video with several images for the same client",
        "serie_guardar": "Save and make the next one",
        "serie_limpar": "Start another client",
        "serie_nota": "Saved images stay only on this device until you remove them or start another client. "
                      "The video uses the format chosen above.",
        "dica": "Tip: drag each photo inside its frame to adjust the framing.",
        "nota_exemplo": "This is an example from a real job. Tap “Before photo” to make yours.",
        "privacidade": "Your photos never leave your device: the image is built right in your browser.",
        "canvas_label": "Before and after image preview",
        "upsell_titulo": "Pro with YOUR brand (Brazil only for now)",
        "upsell_itens": [
            "Your logo, business name and phone on every image",
            "No watermark",
            "Your brand colors",
            "Video for Reels, Stories and Shorts, from one image or several from the same job",
        ],
        "espera_texto": "Pro isn't available in your country yet. Leave your email and we'll let you know if it "
                        "becomes available (in Brazil it's a one-time payment, no subscription).",
        "espera_email": "Your email",
        "espera_cta": "Notify me",
        "espera_ok": "Done! We'll email you if Pro becomes available in your country.",
        "espera_erro": "Please enter a valid email.",
        "como_titulo": "How it works",
        "como_passos": [
            ("Pick your two photos", "From your camera roll or the camera: first the before, then the after."),
            ("Adjust and pick a format", "Drag to frame, zoom in, and choose square, portrait or story."),
            ("Download or share", "You get a JPG, ready for Instagram, Facebook, WhatsApp or your customer."),
        ],
        "planos_titulo": "Free or Pro",
        "planos_col_recurso": "Feature",
        "planos_col_gratis": "Free",
        "planos_col_pro": "Pro (Brazil only)",
        "planos_linhas": [
            ("Make before & after images on your phone", True, True),
            ("Square, portrait and story formats", True, True),
            ("Download and share the image", True, True),
            ("Headline, subheading and labels", True, True),
            ("No RD OS badge or strip", False, True),
            ("Your logo, business name and contact", False, True),
            ("Your brand colors", False, True),
            ("Video for Reels and Stories, with one or several images", False, True),
        ],
        "planos_preco_gratis": "Free",
        "planos_preco_pro": "One-time payment",
        "profissoes_titulo": "Made for pros who show finished work",
        "profissoes_texto": "Cleaning services, pressure washing, landscaping and lawn care, handymen, painters, "
                            "welders, plumbers, electricians, roofers, junk removal, auto detailing and any job "
                            "where the result shows in the photo.",
        "faq_titulo": "Frequently asked questions",
        "faq": [
            ("Is it really free?",
             "Yes. You can make, download and share as many before & after images as you want. Free images include "
             "an RD OS badge over the photos and a branded strip at the bottom."),
            ("Is Pro a monthly subscription?",
             "No. In Brazil, Pro is a one-time payment. It isn't sold in other countries yet; leave your email on "
             "this page and we'll let you know if it becomes available in yours."),
            ("Can I put my logo, colors and phone number on the image?",
             "With Pro (Brazil only for now): your logo, business name and contact go at the bottom of every image, "
             "in your brand colors, with no RD OS badge."),
            ("Can it make a video for Instagram Reels or Stories?",
             "Only with Pro, which is sold in Brazil only for now: it turns your before and after photos into a short "
             "video with a before-to-after reveal, from one image or several from the same job. Leave your email to hear if it becomes available in your country."),
            ("Do I need to download an app?",
             "No. It runs in your phone's browser (Safari or Chrome) and on a computer. Just open this page."),
            ("Does it create a fake 'after' photo with AI?",
             "No. It only uses the two real photos you took on the job. Customers trust real results."),
            ("Do I need my customer's permission to post photos of their home?",
             "It's good practice to ask first. Avoid showing house numbers, faces or license plates."),
        ],
        "rodape_texto": "RD OS is made by RD Soluções, São Bernardo do Campo, Brazil.",
        "rodape_termos": "Terms",
        "rodape_privacidade": "Privacy",
        "rodape_contato": "Contact",
        "wa_texto": "Vim das ferramentas do RD OS (inglês).\nHi!",
        "js": {
            "antes": "BEFORE",
            "depois": "AFTER",
            "exemplo": "EXAMPLE",
            "toqueFoto": "Tap to choose a photo",
            "feitoCom": "Made for free with RD OS",
            "marca": "RD OS · rdos.rdsolucoes.eco.br/free",
            "site": "rdos.rdsolucoes.eco.br/free",
            "soImagem": "Please choose an image file (photo).",
            "erroFoto": "Couldn't open that photo. Try another one or take a screenshot of it.",
            "arquivo": "before-and-after",
            "tituloCompartilhar": "Before & after",
            "semVideo": "This browser can't record video. Try Chrome.",
            "gravando": "Recording video…",
            "videoPronto": "Video ready! Tap Share or Download.",
            "videoInterrompido": "Recording stopped because you left the page. Record again with the page open.",
            "videoArteMudou": "The image changed while recording. Please record the video again.",
            "serieVazia": "Made a before & after? Save it and make the next one from the same job. At the end, the video puts them all together.",
            "serieUma": "1 image saved.",
            "serieVarias": "{n} images saved.",
            "serieComTela": "The video joins these and the one on screen, in this order.",
            "serieSemTela": "The video joins these, in this order.",
            "serieComTelaUma": "The video joins it and the one on screen, in this order.",
            "serieSemTelaUma": "The video uses just this one.",
            "serieCheia": "The video holds up to {max} images.",
            "serieCheiaTela": "The image on screen is left out: the video holds up to {max} images.",
            "arteGuardadaUltima": "Image {n} saved. The video has reached the maximum of {max} images: you can make it now.",
            "arteSoNaMemoria": "Image {n} is kept only while this page is open (your device didn't allow saving it). Make the video before closing or reloading the page.",
            "videoVarias": "Make video with {n} images",
            "arteGuardada": "Image {n} saved. Now pick the photos for the next before & after.",
            "arteN": "Image {n}",
            "tirarArte": "Remove image {n} from the video",
            "confirmaTirar": "Remove image {n} from the video?",
            "confirmaLimpar": "Delete the saved images and start another client?",
            "erroGuardar": "Couldn't save this image. Please try again.",
            "erroVideo": "Couldn't make the video. Please try again.",
            "limiteVideo": "The video holds up to {max} images. Remove one from the list.",
        },
    },
}


# ---------------------------------------------------------------------- orçamento, OS e página única (só pt)
PRIVACIDADE_DOC = ("O rascunho fica salvo só no seu aparelho. Os dados vão ao servidor apenas para montar o PDF "
                   "e não ficam guardados.")

DOCS = {
    "hub": {
        "title": "Ferramentas Grátis para Prestador de Serviço | RD OS",
        "description": "Antes e depois, orçamento e ordem de serviço em PDF, pelo celular e sem instalar app. "
                       "Grátis; no Pro, tudo com a sua logomarca por um pagamento único.",
        "eyebrow": "Grátis · funciona no celular · sem instalar app",
        "h1": "Ferramentas grátis para quem presta serviço",
        "lead": "Mostre o resultado do serviço, mande o orçamento e registre a ordem de serviço — tudo pelo celular, "
                "em poucos minutos.",
        "cartoes": [
            ("antes-e-depois", "Antes e depois", "Junte a foto do antes e a do depois numa arte pronta para o "
             "Instagram e o WhatsApp.", "Montar antes e depois"),
            ("orcamento", "Orçamento", "Itens, valores, desconto, validade e forma de pagamento. Sai em PDF para "
             "mandar ao cliente.", "Fazer orçamento"),
            ("ordem-de-servico", "Ordem de serviço", "Serviço executado, peças, horários e campos de assinatura. "
             "Sai em PDF para o cliente assinar.", "Fazer ordem de serviço"),
        ],
        "pro_titulo": "Pro: tudo com a SUA marca",
        "pro_itens": [
            "Sua logomarca, nome da empresa, CNPJ e contato no orçamento e na OS",
            "Antes e depois com a sua marca no lugar da marca d'água",
            "Cores da sua empresa e condições do orçamento já salvas",
            "Vídeo de antes e depois para Reels e Status",
        ],
        "pro_nota": "pagamento único, vale para as três ferramentas",
        "faq": [
            ("É grátis mesmo?", "Sim. As três ferramentas funcionam sem pagar e sem cadastro. No grátis, os "
             "documentos e as artes saem com a marca RD OS; no orçamento e na OS, você também pode pôr o seu "
             "nome e o seu WhatsApp."),
            ("Precisa instalar aplicativo?", "Não. Funciona no navegador do celular e do computador."),
            ("O que o Pro libera?", "No orçamento e na OS, a sua logomarca, o nome da empresa, o CNPJ, o contato e o "
             "endereço no cabeçalho, sem a marca RD OS. No antes e depois, a sua logomarca, o nome e o contato no lugar "
             "da marca d'água, e o vídeo para Reels e Status. Tudo nas cores da sua empresa. Pagamento único, sem "
             "mensalidade."),
        ],
    },
    "orcamento": {
        "nome": "Gerador de orçamento",
        "title": "Gerador de Orçamento Grátis em PDF pelo Celular | RD OS",
        "description": "Faça o orçamento do serviço pelo celular e mande em PDF no WhatsApp. Grátis, sem cadastro. "
                       "No Pro, com a sua logomarca e os dados da empresa.",
        "eyebrow": "Orçamento grátis em PDF",
        "h1": "Faça o orçamento do seu serviço em PDF, direto no celular",
        "lead": "Preencha o cliente e os itens, confira o total e gere o PDF para mandar no WhatsApp ou por e-mail.",
        "titulo_doc": "Orçamento",
        "faq": [
            ("É grátis mesmo?", "Sim. Você faz quantos orçamentos quiser, sem cadastro. No grátis, o PDF sai com o "
             "seu nome e o seu WhatsApp no cabeçalho (se você preencher) e com a marca RD OS."),
            ("Como mando o orçamento pelo WhatsApp?", "Toque em Gerar PDF e depois em Compartilhar: o celular abre a "
             "lista de apps e você escolhe o WhatsApp. No computador, baixe o PDF e anexe na conversa."),
            ("Dá para colocar desconto, validade e forma de pagamento?", "Sim. Tem campo para desconto em reais, "
             "validade em dias (a data sai calculada no PDF), prazo de execução, forma de pagamento e garantia."),
            ("O que muda no Pro?", "O PDF sai com a sua logomarca, o nome da empresa, CNPJ, telefone, e-mail e "
             "endereço no cabeçalho, nas cores da sua marca, sem a marca RD OS e com as suas condições padrão."),
            ("Meus orçamentos ficam salvos?", PRIVACIDADE_DOC + " Guarde o PDF no celular ou na conversa com o cliente."),
        ],
    },
    "ordem-de-servico": {
        "nome": "Ordem de serviço",
        "title": "Ordem de Serviço Online Grátis em PDF | RD OS",
        "description": "Preencha a ordem de serviço pelo celular e gere o PDF para o cliente assinar. Grátis, sem "
                       "cadastro. No Pro, com a sua logomarca e os dados da empresa.",
        "eyebrow": "Ordem de serviço grátis em PDF",
        "h1": "Ordem de serviço em PDF, pronta para o cliente assinar",
        "lead": "Registre o que foi pedido, o que foi feito, as peças usadas e os horários. O PDF sai com os campos "
                "de assinatura do técnico e do cliente.",
        "titulo_doc": "Ordem de serviço",
        "faq": [
            ("É grátis mesmo?", "Sim. Você faz quantas ordens de serviço quiser, sem cadastro. No grátis, o PDF sai "
             "com o seu nome e o seu WhatsApp no cabeçalho (se você preencher) e com a marca RD OS."),
            ("Serve para qualquer tipo de serviço?", "Serve para manutenção, instalação, reparo e assistência "
             "técnica: tem campos para equipamento ou local, defeito relatado, serviço executado, peças, mão de "
             "obra e garantia."),
            ("Como o cliente assina?", "O PDF tem linhas de assinatura do técnico e do cliente. Imprima e leve ao "
             "local, ou mande o PDF para o cliente conferir."),
            ("O que muda no Pro?", "O PDF sai com a sua logomarca, o nome da empresa, CNPJ e contato no cabeçalho, "
             "nas cores da sua marca e sem a marca RD OS."),
            ("Minhas ordens de serviço ficam salvas?", PRIVACIDADE_DOC),
        ],
    },
}
