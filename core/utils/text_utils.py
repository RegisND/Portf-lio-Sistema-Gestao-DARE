def gerar_texto_tarefa_lote(lista_processos, pag_inicio, pag_fim):
    """
    Gera o texto da tarefa agrupando processos por ano.
    Formato:
    PROC/ORIGEM:
    - 506876/2004
    - 503239/2005 521761/2005
    """
    
    # 1. Agrupar processos por ano
    # Ex.: {'2004': ['506876'], '2005': ['503239', '521761']}
    grupos = {}
    
    for item  in lista_processos:
        try:
            proc = str(item['processo'])
        except KeyError:
            proc = str(item['Processo'])
            
        try:
            ano = str(item['ano'])
        except KeyError:
            ano = str(item['Ano'])
        #-----------------------------------------------------------------
        
        if ano not in grupos:
            grupos[ano] = []
            
        # Adiciona apenas o número (ou numero/ano se preferir)
        # O seu exemplo mostrava "506876/2004", então vamos formatar assim:
        grupos[ano].append(f"{proc}/{ano}")
    
    # 2. Montar o Cabeçalho
    texto = (
        "Digitalizamos e encaminhamos as seguintes DAREs recepcionadas no "
        "Poupatempo Atende Bem, como exposto abaixo e anexas nas "
        f"páginas {pag_inicio}-{pag_fim} deste processo.\n\n"
        "PROC/ORIGEM -\n"
    )
    
    # 3. Iterar pelos anos em ordem crescente
    anos_ordenados = sorted(grupos.keys())
    
    for ano in anos_ordenados:
        lista_do_ano = grupos[ano]
        
        # Junta todos os processos do mesmo ano com espaço
        linha_ano = " ".join(lista_do_ano)
        
        # Adiciona a linha: "- proc/ano proc/ano"
        texto += f"- {linha_ano}\n"

    return texto

