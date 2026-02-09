import re
import cv2
import numpy as np # type: ignore
from datetime import datetime
from pdf2image import convert_from_path
import pytesseract

from config import (
    TESSERACT_PATH,
    DPI
)

def configure_tesseract(path=None):
    """Define o caminho do executável do Tesseract OCR."""
    if path:
        pytesseract.pytesseract.tesseract_cmd = path

# 2. A função é chamada para configurar o Tesseract
configure_tesseract(TESSERACT_PATH)

def convert_pdf_to_images(pdf_path, poppler_path, dpi=DPI, grayscale=False):
    """Converte um PDF em uma lista de imagens (uma por página)."""
    try:
        return convert_from_path(
            pdf_path,
            dpi=dpi,
            poppler_path=poppler_path,
            grayscale=grayscale
        )
    except Exception as e:
        raise RuntimeError(f"Erro ao converter PDF para imagens: {e}")

def extract_text_from_image(pil_image):
    """
    Extrai texto de uma imagem usando pré-processamento com OpenCV para melhorar a qualidade.
    """
    try:
        open_cv_image = np.array(pil_image)
        
        if len(open_cv_image.shape) == 3:
            # Se for colorida, converte para tons de cinza
            gray_image = cv2.cvtColor(open_cv_image, cv2.COLOR_BGR2GRAY)
        else:
            # Se já for tons de cinza, apenas a utiliza diretamente
            gray_image = open_cv_image

        # --- NOVA ETAPA: Adicionar um leve desfoque para remover ruído ---
        blurred_image = cv2.GaussianBlur(gray_image, (3, 3), 0)
        
        # Aplicar Binarização de Otsu na imagem suavizada
        _, threshold_image = cv2.threshold(blurred_image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        # Extrair texto da imagem pré-processada
        return pytesseract.image_to_string(threshold_image, lang="por")
        
    except Exception as e:
        raise RuntimeError(f"Erro ao extrair texto da imagem: {e}")

def extract_process_data(text):
    """
    Extrai o número do processo e o ano, garantindo que o número do
    processo tenha 7 dígitos com preenchimento de zero à esquerda.
    """
    print(" -> Tentando extrair Processo/Ano...")
    try:
        # Lista de padrões, do mais "tolerante" para o mais "exigente".
        padroes = [
            # Procura "Proc", "Origem" e o número, ignorando qualquer "lixo" no meio.
            ("Principal", r"Pr[oe]c\.?,?\s*Ori[ií]gem\s*([\d-]+)[.,](\d{4})"),
            ("Origem", r"Ori[ií]gem\s*([\d-]+)[.,](\d{4})"),
            ("Foro", r"(\d+)\s*-\s*\d+[.,](\d{4})[\s\S]*?Foro De São Bernardo Do Campo")
        ]
        
        for nome, padrao in padroes:
            match = re.search(padrao, text, re.IGNORECASE)
            if match:
                process_number = match.group(1).split('-')[0].strip()
                year = match.group(2).strip()
                
                # Uma verificação de segurança para garantir que os dados são válidos
                if process_number.isdigit() and year.isdigit() and len(year) == 4:
                    if len(process_number) < 7:
                        process_number = process_number.zfill(7)

                    print(f"    -> Processo/Ano encontrados com padrão '{nome}': {process_number}/{year}")
                    return process_number, year
            
    except Exception as e:
        print(f" !! Erro durante a extração do número do processo: {e}")
        
    raise ValueError("Número do processo ou ano não encontrados com nenhuma das estratégias.")

def extract_dare_number(text):
    """
    Extrai o número da DARE do texto usando uma estratégia de duas tentativas.
    1. Tenta encontrar usando âncoras de texto comuns.
    2. Se falhar, procura por um padrão numérico que se pareça com uma DARE.
    """
    try:
        # --- TENTATIVA 1: Busca por âncoras de texto explícitas (Método mais seguro) ---
        # Adicione outras variações que você encontrar aqui
        ancoras = [
            r"Número do DARE\s*[:\- ]*\s*(\d+)",
            r"Nº do Documento\s*[:\- ]*\s*(\d[\d-]+)",
            r"Numero de Controle DARE:\s*(\d+)"
        ]

        for i, pattern in enumerate(ancoras):
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                dare_bruta = match.group(1).replace('-', '') # Limpa os hífens
                print(f" -> DARE encontrada por âncora #{i+1}: {dare_bruta}")

                if len(dare_bruta) >= 15:
                    return dare_bruta[:15] # Retorna os 15 primeiros dígitos
        
        # --- TENTATIVA 2: Fallback por padrão numérico (Se nenhuma âncora funcionar) ---
        # Procura por um número de 15 a 18 dígitos que comece com '250'
        pattern_fallback = r"\b(250\d{12,15})\b"
        match_fallback = re.search(pattern_fallback, text)
        if match_fallback:
            dare_fallback = match_fallback.group(1)
            print(f" -> DARE encontrada por padrão numérico (fallback): {dare_fallback}")
            return dare_fallback
    except Exception as e:
        print(f" !! ERRO durante a extração da DARE: {e}")

    raise ValueError("Número da DARE não encontrado com nenhuma das estratégias.")
    

def extract_payment_value(text):
    """
    Extrai o valor do pagamento, aceitando vírgula, ponto ou espaço como separador decimal,
    e normaliza o resultado para o formato com vírgula.
    """
    # O separador [.,\s] aceita ponto, vírgula ou espaço entre a parte inteira e os centavos.
    # Capturamos a parte inteira e a decimal em grupos separados.
    pattern = r"R\$\s*(\d{1,3}(?:\.\d{3})*)[.,\s]\s*(\d{2})"
    
    match = re.search(pattern, text)
    
    if match:
        # Grupo 1: parte inteira (ex: "1.234" ou "251")
        parte_inteira = match.group(1).replace(".", "") # Remove pontos de milhar
        
        # Grupo 2: parte decimal (ex: "26")
        parte_decimal = match.group(2)
        
        # Junta as duas partes, garantindo que o formato de saída seja sempre "1234,56"
        return f"{parte_inteira},{parte_decimal}"
            
    raise ValueError("Valor do pagamento não encontrado.")

# def extract_payment_date(text, dare_number):
#     """
#     Extrai a data do pagamento a partir do texto, testando múltiplos formatos e retornando um objeto de data padronizado.
#     """
#     # Garante que temos uma âncora para procurar
#     if not dare_number:
#         raise ValueError("Número da DARE não fornecido para ancorar a busca da data.")
    
#     try:
#         # 1. Encontra a posição do número da DARE no texto.
#         start_index = text.find(dare_number)
#         if start_index == -1:
#             raise ValueError(f"Âncora Número da DARE '{dare_number}' não encontrada no texto.")
        
#         # 2. Cria uma "zona de busca" de 300 caracteres após a âncora
#         search_zone = text[start_index : start_index + 300]
#         print(" -> Zona de busca para a data foi criada com sucesso.")

#         # 3. Encontra TODAS as datas no formato dd/mm/yyyy DENTRO da zona de busca.
#         todas_as_datas_encontradas = set(re.findall(r"(\d{2}/\d{2}/\d{4})", search_zone))

#         # 4. Se encontrou alguma data...
#         if todas_as_datas_encontradas:
#             # ... Pega a ÚLTIMA da lista
#             data_pagamento_str = todas_as_datas_encontradas[-1]
        
#             print(f" -> Data de pagamento encontrada (última da lista na zona de busca): {data_pagamento_str}")
#             return datetime.strftime(data_pagamento_str, "%d/%m/%Y").date()

#     except Exception as e:
#         print(f"    -> Falha na lógica de extração por âncora: {e}")

#     # Se todas as tentativas falharem, levanta o erro.
#     # raise ValueError("Nenhuma data encontrada na zona de busca do comprovante.")

#     # --- TENTATIVA 2: PLANO B (LISTA DE PADRÕES) ---
#     print("    -> Lógica do detetive falhou. Tentando lista de padrões de backup...")
    
#     patterns_and_formats = [
#         (r"Venc(?:!t|imento)\s*\d{2}/\d{2}/\d{4}\s*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"(\d{2}/\d{2}/\d{4})-\d{2}:\d{2}:\d{2}", "%d/%m/%Y"),
#         (r"Data da Transação\s*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"Comprovante de Pagamento\s*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"[A-Z]{4}\sDO\sP[GE]TO:\s*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"[D3]ATA DO P[GE]TO:.*?(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"), 
#         (r"Data do pagamento\s*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"(\d{2} [A-Z]{3} \d{4}) - \d{2}:\d{2}:\d{2}", "%d %b %Y"),
#         (r"R\$ \d{1,3}(?:\.\d{3})*,\d{2}\s+(\d{2}/\d{2}/\d{2})", "%d/%m/%Y"),
#         (r"Data de débito\s*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"Data Pagamento\s*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"DATA DO PAGTO:\S*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"PAGAMENTO EFETUADO EM (\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"Data da transação\n\s*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y")
#     ]

#     # Dicionário para traduzir meses em português (caso o OCR leia assim)
#     month_map = {
#         'JAN': 'Jan', 'FEV': 'Feb', 'MAR': 'Mar', 'ABR': 'Apr', 'MAI': 'May', 'JUN': 'Jun',
#         'JUL': 'Jul', 'AGO': 'Aug', 'SET': 'Sep', 'OUT': 'Oct', 'NOV': 'Nov', 'DEZ': 'Dec'
#     }

#     for pattern, date_format in patterns_and_formats:
#         match = re.search(pattern, text, re.IGNORECASE)
#         if match:
#             date_str = match.group(1)

#             # Tenta traduzir o mês se for um formato com texto (ex: AGO)
#             for pt_month, en_month in month_map.items():
#                 if pt_month in date_str.upper():
#                     date_str = date_str.upper().replace(pt_month, en_month)
#                     break

#             try:
#                 # Tenta converter a string extraída para um objeto de data
#                 return datetime.strptime(date_str, date_format).date()
#             except ValueError:
#                 # Se a conversão falhar, apenas continua para o próximo padrão.
#                 continue

#     raise ValueError("Data do pagamento não encontrada ou em formato não reconhecido.")

# def extract_payment_date(text, dare_number):
#     """
#     Tenta extrair a data de pagamento com a lógica de âncora (para comprovantes
#     como o do Santander) e, se falhar, tenta uma lista de padrões de backup.
#     """
    
#     # --- TENTATIVA 1: LÓGICA DA ÂNCORA (SUA IDEIA) ---
#     if dare_number: # Só tenta esta lógica se um número de DARE foi encontrado
#         try:
#             start_index = text.find(dare_number)
#             if start_index != -1:
#                 search_zone = text[start_index : start_index + 300]
                
#                 todas_as_datas_encontradas = re.findall(r"(\d{2}/\d{2}/\d{4})", search_zone)
                
#                 if todas_as_datas_encontradas:
#                     # Correção 1: 'set' não suporta indexação [-1], convertemos para lista
#                     data_pagamento_str = list(todas_as_datas_encontradas)[-1] 
                    
#                     print(f"    -> Data encontrada por ÂNCORA: {data_pagamento_str}")
                    
#                     # Correção 2: A chamada correta é datetime.strptime()
#                     return datetime.strptime(data_pagamento_str, "%d/%m/%Y").date()

#         except Exception as e:
#             print(f"    -> Falha na lógica de âncora: {e}")
    
#     # --- TENTATIVA 2: PLANO B (LISTA DE PADRÕES) ---
#     print("    -> Lógica da âncora falhou ou não aplicável. Tentando padrões de backup...")
    
#     patterns_and_formats = [
#         (r"Venc(?:!t|imento)\s*\d{2}/\d{2}/\d{4}\s*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"(\d{2}/\d{2}/\d{4})-\d{2}:\d{2}:\d{2}", "%d/%m/%Y"),
#         (r"Data da Transação\s*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"Comprovante de Pagamento\s*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"[A-Z]{4}\sDO\sP[GE]TO:\s*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"[D3]ATA DO P[GE]TO:.*?(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"), 
#         (r"Data do pagamento\s*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"(\d{2} [A-Z]{3} \d{4}) - \d{2}:\d{2}:\d{2}", "%d %b %Y"),
#         (r"R\$ \d{1,3}(?:\.\d{3})*,\d{2}\s+(\d{2}/\d{2}/\d{2})", "%d/%m/%Y"),
#         (r"Data de débito\s*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"Data Pagamento\s*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"DATA DO PAGTO:\S*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"PAGAMENTO EFETUADO EM (\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
#         (r"Data da transação\n\s*(\d{2}/\d{2}/\d{4})", "%d/%m/%Y")
#     ]
    
#     month_map = {
#         'JAN': 'Jan', 'FEV': 'Feb', 'MAR': 'Mar', 'ABR': 'Apr', 'MAI': 'May', 'JUN': 'Jun',
#         'JUL': 'Jul', 'AGO': 'Aug', 'SET': 'Sep', 'OUT': 'Oct', 'NOV': 'Nov', 'DEZ': 'Dec'
#     }

#     for pattern, date_format in patterns_and_formats:
#         match = re.search(pattern, text, re.IGNORECASE)
#         if match:
#             date_str = match.group(1)
#             for pt_month, en_month in month_map.items():
#                 if pt_month in date_str.upper():
#                     date_str = date_str.upper().replace(pt_month, en_month)
#                     break
#             try:
#                 print(f"    -> Data encontrada por PADRÃO DE BACKUP: '{pattern}'")
#                 return datetime.strptime(date_str, date_format).date()
#             except ValueError:
#                 continue
                
#     raise ValueError("Data do pagamento não encontrada com nenhuma das estratégias.")

# --- FUNÇÕES ESPECIALISTAS (uma para cada tipo de comprovante) ---

def _extract_date_banco_brasil(textos_por_pagina):
    """
    Especialista em extrair a data de pagamento de comprovantes do Banco do Brasil,
    focando a busca na segunda página do documento.
    """
    print(" -> Usando especialista BANCO DO BRASIL...")
    
    # ### MUDANÇA 2: Lógica para focar a busca na segunda página ###
    if len(textos_por_pagina) < 2:
        # Se for um doc de página única, busca no texto todo como fallback
        print("    -> Documento de página única. Buscando em todo o texto.")
        texto_alvo = "\n".join(textos_por_pagina)
    else:
        # Foco principal na segunda página (índice 1)
        texto_alvo = textos_por_pagina[1]

    try:
        # 1. Lista de padrões de busca (regex)
        padroes_regex = [
            ("BB Pix", r"Notificação enviada em:\s*(\d{2}/\d{2}/\d{4})S?"),
            ("BB Pagamento Boleto", r"Data do pagamento\s*\.?\s*(\d{2}/\d{2}/\d{4})"),
            ("BB Transação", r"DATA DA TRANSAÇÃO:\s*(\d{2}/\d{2}/\d{4})"),
            ("BB Comum", r"Data/Hora\s*(\d{2}/\d{2}/\d{4})"),
            ("BB Autenticação", r"Autenticação SISBB:[\s\S]*?(\d{2}/\d{2}/\d{4})")
        ]
        
        # 2. Loop através dos padrões, buscando no 'texto_alvo'
        for nome, padrao in padroes_regex:
            match = re.search(padrao, texto_alvo, re.IGNORECASE)
            if match:
                date_str = match.group(1)
                print(f" -> Data encontrada (2ª pág) por padrão '{nome}': {date_str}")
                return datetime.strptime(date_str, "%d/%m/%Y").date()
        
        # 3. Fallback com âncora no recebedor, buscando no 'texto_alvo'
        print(" -> Nenhum padrão de regex funcionou. Tentando com âncora no recebedor...")
        start_index = texto_alvo.upper().find("DIRETORIA GERAL DE FINANCAS")
        if start_index != -1:
            search_zone = texto_alvo[start_index : start_index + 500]
            all_dates = re.findall(r"(\d{2}/\d{2}/\d{4})", search_zone)
            if all_dates:
                date_str = all_dates[-1]
                print(f" -> Data encontrada (2ª pág) por âncora no recebedor: {date_str}")
                return datetime.strptime(date_str, "%d/%m/%Y").date()

    except Exception as e:
        print(f" !! Erro inesperado no especialista Banco do Brasil: {e}")
            
    raise ValueError("Especialista Banco do Brasil não encontrou a data.")

def _extract_date_itau(textos_por_pagina):
    """
    Especialista em extrair a data de comprovantes do Itaú (versão final).
    Usa padrões de texto e um fallback inteligente de âncora "CAT".
    """
    print(" -> Usando especialista ITAÚ...")
    
    if len(textos_por_pagina) < 2:
        texto_alvo = "\n".join(textos_por_pagina)
    else:
        texto_alvo = textos_por_pagina[1]

    try:
        # --- TENTATIVA 1: Padrões de Texto Conhecidos ---
        padroes = [
            ("Itaú Sispag", r".{0,10}efetuada em\s*(\d{2}/\d{2}/\d{4})"),
            ("Itaú Pix Robusto", r"alizado em\s*(\d{2}/\d{2}/\d{4})"),
            ("Itaú Comum", r"Pagamento efetuado\s*em\s*(\d{2}/\d{2}/\d{4})")
        ]
        
        for nome, padrao in padroes:
            match = re.search(padrao, texto_alvo, re.IGNORECASE)
            if match:
                date_str = match.groups()[-1]
                print(f" -> Data encontrada (2ª pág) por padrão '{nome}': {date_str}")
                return datetime.strptime(date_str, "%d/%m/%Y").date()

        # --- TENTATIVA 2: Fallback com Âncora "CAT" (Sua Sugestão) ---
        print(" -> Nenhum padrão de texto funcionou. Tentando com âncora 'CAT'...")
        
        ancora = "Portaria CAT 126"
        ancora_index = texto_alvo.upper().find(ancora.upper())
        
        if ancora_index != -1:
            # Cria uma "zona de busca" com tudo o que vem DEPOIS da âncora
            search_zone = texto_alvo[ancora_index:]
            
            # Encontra TODAS as datas (DD/MM/AAAA) nessa zona
            all_dates = re.findall(r"(\d{2}/\d{2}/\d{4})", search_zone)
            
            # Se encontrarmos 2 ou mais datas, a primeira é da Portaria (errada),
            # a segunda é a que queremos (correta).
            if len(all_dates) >= 2:
                date_str = all_dates[1] # Pega a SEGUNDA data
                print(f" -> Data encontrada (2ª pág) por âncora 'CAT': {date_str}")
                return datetime.strptime(date_str, "%d/%m/%Y").date()

    except Exception as e:
        print(f" -> Especialista Itaú falhou: {e}")
        
    raise ValueError("Especialista Itaú não encontrou a data em nenhum dos layouts conhecidos.")
        
def _extract_date_santander(textos_por_pagina, dare_number=None):
    """
    Especialista em extrair a data de comprovantes do Santander,
    focando a busca na segunda página do documento.
    """
    print(" -> Usando especialista SANTANDER...")

    # ### MUDANÇA 2: Lógica para focar a busca na segunda página ###
    if len(textos_por_pagina) < 2:
        print("    -> Documento de página única. Buscando em todo o texto.")
        texto_alvo = "\n".join(textos_por_pagina)
    else:
        texto_alvo = textos_por_pagina[1]

    try:
        # Tentativa 1: Busca no 'texto_alvo' pelo padrão principal
        pattern_principal = r"Data da Transação:\s*(\d{2}/\d{2}/\d{4})"
        match = re.search(pattern_principal, texto_alvo, re.IGNORECASE)
        if match:
            date_str = match.group(1)
            print(f" -> Data encontrada (2ª pág) por padrão principal (Santander): {date_str}")
            return datetime.strptime(date_str, "%d/%m/%Y").date()
        
        # Tentativa 2: Fallback com âncora no DARE, buscando no 'texto_alvo'
        if dare_number:
            dare_pattern = re.escape(str(dare_number))
            pattern_fallback = rf"{dare_pattern}[\s\S]*?(\d{{2}}/\d{{2}}/\d{{4}})"
            match_fallback = re.search(pattern_fallback, texto_alvo)
            if match_fallback:
                date_str = match_fallback.group(1)
                print(f" -> Data encontrada (2ª pág) por âncora DARE (Santander): {date_str}")
                return datetime.strptime(date_str, "%d/%m/%Y").date()
            
    except Exception as e:
        print(f" -> Especialista Santander falhou: {e}")

    raise ValueError("Especialista Santander não encontrou a data.")

def _extract_date_caixa(textos_por_pagina):
    """
    Especialista em extrair a data de comprovantes da Caixa (Lotéricas e Pix),
    usando múltiplos padrões de busca.
    """
    print(" -> Usando especialista CAIXA...")

    if len(textos_por_pagina) < 2:
        raise ValueError("Documento da Caixa não tem uma segunda página.")
    texto_alvo = textos_por_pagina[1]

    try:
        # Lista de padrões, começando com a sua lógica otimizada para Lotéricas.
        padroes = [
            # Sua lógica inteligente como padrão principal para Lotéricas:
            ("Caixa Lotérica", r"[D3]ATA DO P[GE]TO:.*?(\d{2}/\d{2}/\d{4})"),
            # Padrão para comprovantes de Pix da Caixa
            ("Caixa Pix", r"Data/Hora\s*(\d{2}/\d{2}/\d{4})"),
            # Novo padrão para ano com dois dígitos
            ("Caixa Ano Curto", r"(\d{2}/\d{2}/\d{2})")
        ]

        # Loop que testa cada padrão da lista.
        for nome, padrao in padroes:
            match = re.search(padrao, texto_alvo, re.IGNORECASE)
            if match:
                # Pega o último grupo capturado no padrão
                date_str = match.groups()[-1]
                # Define o formato correto para o ano com 2 ou 4 dígitos
                formato_data = "%d/%m/%Y" if len(date_str) == 10 else "%d/%m/%y"
                print(f" -> Data encontrada por padrão '{nome}': {date_str}")
                return datetime.strptime(date_str, formato_data).date()

    except Exception as e:
        print(f" -> Especialista Caixa falhou: {e}")
        
    raise ValueError("Especialista Caixa não encontrou a data em nenhum dos layouts conhecidos.")

def _extract_date_bradesco(textos_por_pagina): # <-- PARÂMETRO CORRIGIDO
    """
    Especialista em extrair a data de comprovantes do Bradesco.
    """
    print(" -> Usando especialista BRADESCO...")
    
    # Foca a busca na segunda página, que é o comprovante
    if len(textos_por_pagina) < 2:
        raise ValueError("Documento do Bradesco não tem uma segunda página.")
    texto_alvo = textos_por_pagina[1]

    try:
        padroes = [
            ("Bradesco Pix", r"Data e Hora:\s*(\d{2}/\d{2}/\d{4})"),
            ("Bradesco Mobile", r"Mobile Banking\s*(\d{2}/\d{2}/\d{4})"),
            ("Bradesco Âncora 237", r"237[\s\S]{0,150}?(\d{2}/\d{2}/\d{4})") 
        ]
        
        for nome, padrao in padroes:
            # Busca é feita no texto_alvo (segunda página)
            match = re.search(padrao, texto_alvo, re.IGNORECASE)
            if match:
                date_str = match.groups()[-1]
                print(f" -> Data encontrada por padrão '{nome}': {date_str}")
                return datetime.strptime(date_str, "%d/%m/%Y").date()
    except Exception as e:
        print(f" -> Especialista Bradesco falhou: {e}")
        
    raise ValueError("Especialista Bradesco não encontrou a data em nenhum dos layouts conhecidos.")

def _extract_date_cora(textos_por_pagina):
    """
    Especialista em extrair a data de pagamento de comprovantes do Cora,
    focando a busca na segunda página do documento.
    """
    print(" -> Usando o especialista CORA...")

    # ### MUDANÇA 2: Lógica para focar a busca na segunda página ###
    if len(textos_por_pagina) < 2:
        print("    -> Documento de página única. Buscando em todo o texto.")
        texto_alvo = "\n".join(textos_por_pagina)
    else:
        texto_alvo = textos_por_pagina[1]

    try:
        # Tentativa 1: Busca no 'texto_alvo' pelo padrão principal
        print("    -> Tentativa 1: Buscando por 'P...mento realizado'...")
        pattern_principal = r"P\w+mento realizado\s*(\d{2}/\d{2}/\d{4})"
        match = re.search(pattern_principal, texto_alvo, re.IGNORECASE)
        
        if match:
            date_str = match.group(1)
            print(f"    -> Data encontrada (2ª pág) pelo padrão principal: {date_str}")
            return datetime.strptime(date_str, "%d/%m/%Y").date()

        # Tentativa 2: Fallback buscando por data seguida de hora no 'texto_alvo'
        print("    -> Tentativa 1 falhou. Tentando fallback (data + hora)...")
        pattern_fallback = r"(\d{2}/\d{2}/\d{4})\s+\d{2}:\d{2}:\d{2}"
        match = re.search(pattern_fallback, texto_alvo)

        if match:
            date_str = match.group(1)
            print(f"    -> Data encontrada (2ª pág) pelo padrão de fallback: {date_str}")
            return datetime.strptime(date_str, "%d/%m/%Y").date()

    except Exception as e:
        print(f" -> Especialista Cora falhou: {e}")

    raise ValueError("Especialista Cora não encontrou a data em nenhum dos padrões.")

def _extract_date_c6(textos_por_pagina):
    """
    Especialista em extrair a data de comprovantes do C6 Bank,
    focando a busca na segunda página do documento.
    """
    print(" -> Usando o especialista C6 BANK...")

    # ### MUDANÇA 2: Lógica para focar a busca na segunda página ###
    if len(textos_por_pagina) < 2:
        print("    -> Documento de página única. Buscando em todo o texto.")
        texto_alvo = "\n".join(textos_por_pagina)
    else:
        texto_alvo = textos_por_pagina[1]

    try:
        # Mapeia o nome do mês para número
        meses = {
            "janeiro": "01", "fevereiro": "02", "marco": "03", "abril": "04", "maio": "05", "junho": "06",
            "julho": "07", "agosto": "08", "setembro": "09", "outubro": "10", "novembro": "11", "dezembro": "12"
        }

        # Lista de padrões
        padroes = [
            ("C6 Data Extenso", r"[a-zç]+-feira,?\s*(\d{1,2})\s*de\s*([a-zç]+)\s*de\s*(\d{4})"),
            ("C6 Data Simples", r"(\d{2}/\d{2}/\d{4})")
        ]
        
        # Loop que testa os padrões no 'texto_alvo'
        for nome, padrao in padroes:
            match = re.search(padrao, texto_alvo, re.IGNORECASE)
            if match:
                # Se for o padrão da data por extenso, montamos a data
                if nome == "C6 Data Extenso":
                    dia = match.group(1).zfill(2)
                    mes_texto = match.group(2).lower().replace('ç', 'c')
                    ano = match.group(3)
                    if mes_texto in meses:
                        mes_num = meses[mes_texto]
                        date_str = f"{dia}/{mes_num}/{ano}"
                        print(f" -> Data encontrada (2ª pág) por padrão '{nome}': {date_str}")
                        return datetime.strptime(date_str, "%d/%m/%Y").date()
                
                # ### MUDANÇA 3: Adicionado 'else' para o Plano B funcionar ###
                else: # Se for qualquer outro padrão (como o "C6 Data Simples")
                    date_str = match.group(1)
                    print(f" -> Data encontrada (2ª pág) por padrão '{nome}': {date_str}")
                    return datetime.strptime(date_str, "%d/%m/%Y").date()
    
    except Exception as e:
        print(f" -> Especialista C6 Bank falhou: {e}")

    raise ValueError("Especialista C6 Bank não encontrou a data.")

def _extract_date_mercadopago(textos_por_pagina):
    """
    Especialista em extrair a data de pagamento de comprovantes do Mercado Pago,
    focando a busca na segunda página do documento.
    """
    print(" -> Usando especialista MERCADO PAGO...")

    # ### MUDANÇA 2: Lógica para focar a busca na segunda página ###
    if len(textos_por_pagina) < 2:
        print("    -> Documento de página única. Buscando em todo o texto.")
        texto_alvo = "\n".join(textos_por_pagina)
    else:
        texto_alvo = textos_por_pagina[1]

    try:
        # Lista de padrões para o Mercado Pago
        padroes = [
            ("Mercado Pago Padrão", r"Data do pagamento\s*(\d{2}/\d{2}/\d{4})")
        ]
        
        # Loop que testa cada padrão no 'texto_alvo'
        for nome, padrao in padroes:
            match = re.search(padrao, texto_alvo, re.IGNORECASE)
            if match:
                date_str = match.group(1)
                print(f" -> Data encontrada (2ª pág) por padrão '{nome}': {date_str}")
                return datetime.strptime(date_str, "%d/%m/%Y").date()

    except Exception as e:
        print(f" -> Especialista Mercado Pago falhou: {e}")

    raise ValueError("Especialista Mercado Pago não encontrou a data.")

def _extract_date_nubank(textos_por_pagina):
    """
    Especialista em extrair a data de pagamento de comprovantes do Nubank,
    com múltiplos layouts e o fallback da âncora 'CAT'.
    """
    print(" -> Usando especialista NUBANK...")
    
    if len(textos_por_pagina) < 2:
        texto_alvo = "\n".join(textos_por_pagina)
    else:
        texto_alvo = textos_por_pagina[1] # Foca na página 2

    try:
        padroes = [
            # Padrão 1: Data por extenso (ex: 18 SET 2025)
            ("Nubank Extenso", r"(\d{1,2})\s+([A-Z]{3})\s+(\d{4})"),
            
            # Padrão 2: Data simples (ex: Data do pagamento 23/09/2025)
            ("Nubank Simples", r"Data do pagamento\s*(\d{2}/\d{2}/\d{4})"),
            
            # --- CORREÇÃO DEFINITIVA AQUI ---
            # Padrão 3: Data no ID da Transação (Aceita "ID" ou "10")
            # Força pular 'E' + 8 dígitos (ex: E18296120) para pegar a data real (ex: 20251001)
            ("Nubank ID Transação", r"(?:ID|10) da transação\s*E\d{8}(\d{4})(\d{2})(\d{2})"),

            # Padrão 4 (Fallback): Âncora na Portaria CAT (Layout ...4_2024.pdf)
            ("Nubank CAT Fallback", r"Portaria CAT 126[\s\S]*?(\d{2}/\d{2}/\d{4})")
        ]
        
        meses = {
            "JAN": "01", "FEV": "02", "MAR": "03", "ABR": "04", "MAI": "05", "JUN": "06",
            "JUL": "07", "AGO": "08", "SET": "09", "OUT": "10", "NOV": "11", "DEZ": "12"
        }

        for nome, padrao in padroes:
            match = re.search(padrao, texto_alvo, re.IGNORECASE)
            
            if match:
                if nome == "Nubank Extenso":
                    dia = match.group(1).zfill(2)
                    mes_abrev = match.group(2).upper()
                    ano = match.group(3)
                    if mes_abrev in meses:
                        mes_num = meses[mes_abrev]
                        date_str = f"{dia}/{mes_num}/{ano}"
                        print(f" -> Data encontrada (2ª pág) por padrão '{nome}': {date_str}")
                        return datetime.strptime(date_str, "%d/%m/%Y").date()
                
                elif nome == "Nubank ID Transação":
                    ano = match.group(1)
                    mes = match.group(2)
                    dia = match.group(3)
                    # A data capturada é 2025 (ano), 10 (mês), 01 (dia)
                    date_str = f"{dia}/{mes}/{ano}"
                    print(f" -> Data encontrada (2ª pág) por padrão '{nome}': {date_str}")
                    return datetime.strptime(date_str, "%d/%m/%Y").date()

                else: # Padrão "Nubank Simples" e "Nubank CAT Fallback"
                    date_str = match.group(1)
                    if date_str == "16/09/2011":
                        continue
                    print(f" -> Data encontrada (2ª pág) por padrão '{nome}': {date_str}")
                    return datetime.strptime(date_str, "%d/%m/%Y").date()
                    
    except Exception as e:
        print(f" -> Especialista Nubank falhou: {e}")
        
    raise ValueError("Especialista Nubank não encontrou a data.")

def _extract_date_sicredi(textos_por_pagina):
    """
    Especialista em extrair a data de pagamento de comprovantes do Sicredi.
    """
    print(" -> Usando especialista SICREDI...")
    
    if len(textos_por_pagina) < 2:
        texto_alvo = "\n".join(textos_por_pagina)
    else:
        texto_alvo = textos_por_pagina[1]

    try:
        padroes = [
            ("Sicredi Padrão", r"Data do Pagamento:\s*(\d{2}/\d{2}/\d{4})")
        ]
        
        for nome, padrao in padroes:
            match = re.search(padrao, texto_alvo, re.IGNORECASE)
            if match:
                date_str = match.groups()[-1]
                print(f" -> Data encontrada por padrão '{nome}': {date_str}")
                return datetime.strptime(date_str, "%d/%m/%Y").date()

    except Exception as e:
        print(f" -> Especialista Sicredi falhou: {e}")
        
    raise ValueError("Especialista Sicredi não encontrou a data.")

def _extract_date_picpay(textos_por_pagina):
    """
    Especialista em extrair a data de pagamento de comprovantes do PicPay.
    """
    print(" -> Usando especialista PICPAY...")

    if len(textos_por_pagina) < 2:
        texto_alvo = "\n".join(textos_por_pagina)
    else:
        texto_alvo = textos_por_pagina[1]

    try:
        # Padrão: Data no formato DD/MêsAbreviado/AAAA, como "19/set/2025"
        padrao_extenso = r"(\d{1,2})/([A-Z]{3})/(\d{4})"
        match = re.search(padrao_extenso, texto_alvo, re.IGNORECASE)
        if match:
            meses = {
                "JAN": "01", "FEV": "02", "MAR": "03", "ABR": "04", "MAI": "05", "JUN": "06",
                "JUL": "07", "AGO": "08", "SET": "09", "OUT": "10", "NOV": "11", "DEZ": "12"
            }
            dia = match.group(1).zfill(2)
            mes_abrev = match.group(2).upper()
            ano = match.group(3)
            if mes_abrev in meses:
                mes_num = meses[mes_abrev]
                date_str = f"{dia}/{mes_num}/{ano}"
                print(f" -> Data encontrada por padrão 'PicPay Extenso': {date_str}")
                return datetime.strptime(date_str, "%d/%m/%Y").date()
    
    except Exception as e:
        print(f" -> Especialista PicPay falhou: {e}")

    raise ValueError("Especialista PicPay não encontrou a data.")

def _extract_date_neon(textos_por_pagina):
    """
    Especialista em extrair a data de pagamento de comprovantes do Neon.
    """
    print(" -> Usando especialista NEON...")
    
    if len(textos_por_pagina) < 2:
        texto_alvo = "\n".join(textos_por_pagina)
    else:
        texto_alvo = textos_por_pagina[1]

    try:
        padroes = [
            ("Neon Padrão", r"Pago em\s*(\d{2}/\d{2}/\d{4})")
        ]
        
        for nome, padrao in padroes:
            match = re.search(padrao, texto_alvo, re.IGNORECASE)
            if match:
                date_str = match.groups()[-1]
                print(f" -> Data encontrada por padrão '{nome}': {date_str}")
                return datetime.strptime(date_str, "%d/%m/%Y").date()

    except Exception as e:
        print(f" -> Especialista Neon falhou: {e}")
        
    raise ValueError("Especialista Neon não encontrou a data.")

def _extract_date_inter(textos_por_pagina):
    """
    Especialista em extrair a data de pagamento de comprovantes do Banco Inter.
    """
    print(" -> Usando especialista INTER...")
    
    if len(textos_por_pagina) < 2:
        texto_alvo = "\n".join(textos_por_pagina)
    else:
        texto_alvo = textos_por_pagina[1]

    try:
        # Padrão: Procura pela palavra "Data" isolada, seguida da data
        pattern = r"\nData\s*(\d{2}/\d{2}/\d{4})"
        match = re.search(pattern, texto_alvo, re.IGNORECASE)
        if match:
            date_str = match.groups()[-1]
            print(f" -> Data encontrada por padrão 'Inter': {date_str}")
            
            # ### CORREÇÃO AQUI: Corrigido o erro de digitação ###
            return datetime.strptime(date_str, "%d/%m/%Y").date()

    except Exception as e:
        print(f" -> Especialista Inter falhou: {e}")
        
    raise ValueError("Especialista Inter não encontrou a data.")

# --- FUNÇÃO PRINCIPAL (O IDENTIFICADOR / GERENTE) ---

def extract_payment_date(texto_completo, textos_por_pagina, dare_number=None):
    """
    Identifica o tipo de comprovante no texto completo e chama o especialista
    correto, passando a lista de páginas para a extração da data.
    """
    if not texto_completo or not isinstance(texto_completo, str):
        raise ValueError("Texto de entrada inválido ou vazio.")

    # A identificação sempre usa o texto completo
    text_upper = texto_completo.upper() 

    # --- TENTATIVA 1: Busca por CÓDIGO DO BANCO com CONTEXTO ---
    padrao_codigo = r"(?:BANCO|AGENCIA)[\s\S]{0,15}(\d{3})"
    match_codigo = re.search(padrao_codigo, text_upper)

    if match_codigo:
        codigo_banco = match_codigo.group(1)

        if codigo_banco == "536":
            print(f" -> Comprovante do tipo NEON identificado (pelo código {codigo_banco}).")
            return _extract_date_neon(textos_por_pagina)
        elif codigo_banco == "748":
            print(f" -> Comprovante do tipo SICREDI identificado (pelo código {codigo_banco}).")
            return _extract_date_sicredi(textos_por_pagina)
        elif codigo_banco == "336":
            print(f" -> Comprovante do tipo C6 BANK identificado (pelo código {codigo_banco}).")
            return _extract_date_c6(textos_por_pagina)
        elif codigo_banco == "104":
            print(f" -> Comprovante do tipo CAIXA identificado (pelo código {codigo_banco}).")
            return _extract_date_caixa(textos_por_pagina)
        elif codigo_banco == "237":
            print(f" -> Comprovante do tipo BRADESCO identificado (pelo código {codigo_banco}).")
            return _extract_date_bradesco(textos_por_pagina)
        elif codigo_banco == "341":
            print(f" -> Comprovante do tipo ITAÚ identificado (pelo código {codigo_banco}).")
            return _extract_date_itau(textos_por_pagina)
        elif codigo_banco == "033":
            print(f" -> Comprovante do tipo SANTANDER identificado (pelo código {codigo_banco}).")
            return _extract_date_santander(textos_por_pagina, dare_number) 

    # --- TENTATIVA 2: Fallback por NOME DO BANCO ---
    print(" -> Nenhum código de banco com contexto encontrado. Tentando por nome...")

    if "CTRL" in text_upper and "ITAÚ" in text_upper:
        print(" -> Comprovante do tipo INTER identificado (pelo layout).")
        return _extract_date_inter(textos_por_pagina)
    elif "NEON PAGAMENTOS" in text_upper or "CELCOIN" in text_upper:
        print(" -> Comprovante do tipo NEON/CELCOIN identificado (pelo nome).")
        return _extract_date_neon(textos_por_pagina)
    elif "SICREDI" in text_upper:
        print(" -> Comprovante do tipo SICREDI identificado (pelo nome).")
        return _extract_date_sicredi(textos_por_pagina)
    elif "PICPAY" in text_upper:
        print(" -> Comprovante do tipo PICPAY identificado.")
        return _extract_date_picpay(textos_por_pagina)   
    # --- 2. A CORREÇÃO ESTÁ AQUI ---
    # Substituímos a verificação simples por um Regex que aceita 'PAGAMENTOS' ou 'PAGEMENTOS'
    elif re.search(r"NU\s*PAG[AE]MENTOS", text_upper) or re.search(r"18\D*236\D*120\D*0001\D*58", text_upper):
        print(" -> Comprovante do tipo NUBANK identificado (pelo nome ou CNPJ).")
        return _extract_date_nubank(textos_por_pagina)   
    elif "MERCADO PAGO" in text_upper:
        print(" -> Comprovante do tipo MERCADO PAGO identificado.")
        return _extract_date_mercadopago(textos_por_pagina)
    elif "BANCOC6SA" in text_upper.replace(" ", ""):
        print(" -> Comprovante do tipo C6 BANK identificado.")
        return _extract_date_c6(textos_por_pagina)
    elif "ITAÚ" in text_upper:
        print(" -> Comprovante do tipo ITAÚ identificado.")
        return _extract_date_itau(textos_por_pagina)
    elif "SANTANDER" in text_upper:
        print(" -> Comprovante do tipo SANTANDER identificado.")
        return _extract_date_santander(textos_por_pagina, dare_number)
    elif any(keyword in text_upper for keyword in ["CAIXA", "CATXA", "ECONOMICA"]):
        print(" -> Comprovante do tipo CAIXA (Lotérica/Pix) identificado.")
        return _extract_date_caixa(textos_por_pagina)
    elif any(keyword in text_upper for keyword in ["BRADESCO", "DRADESCO"]):
        print(" -> Comprovante do tipo BRADESCO identificado.")
        return _extract_date_bradesco(textos_por_pagina)
    elif "CORA SCFI" in text_upper or "AUTENTICAÇÃO CORA" in text_upper:
        print(" -> Comprovante do tipo CORA identificado.")
        return _extract_date_cora(textos_por_pagina)
    elif "BANCO DO BRASIL" in text_upper or "PIX" in text_upper:
        print(" -> Comprovante do tipo BANCO DO BRASIL identificado.")
        return _extract_date_banco_brasil(textos_por_pagina)
    else:
        raise ValueError("Tipo de comprovante de pagamento não reconhecido.")