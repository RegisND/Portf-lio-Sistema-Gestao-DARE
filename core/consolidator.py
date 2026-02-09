import os
import shutil
from datetime import date
import time
import config

# Importa nossas ferramentas prontas do file_utils
from core.utils.file_utils import get_sorted_pdf_list, merge_pdfs

def main():
    """
    Script para consolidar PDFs validados em um único arquivo,
    se o dia da execução for uma quinta-feira.
    """
    print("--- Iniciando Script de Consolidação de PDFs ---")

    hoje = date.today()
    # Sexta-feira = 4. Lembre-se de mudar para 3 (Quinta) para produção.
    if hoje.weekday() != 3:
        print(f" -> Hoje é {hoje.strftime('%A')}. A consolidação só roda às quintas-feiras. Encerrando.")
        return

    print(f" -> Hoje é {hoje.strftime('%A')}! Iniciando o processo de consolidação.")
    
    os.makedirs(config.CONSOLIDATED_FOLDER, exist_ok=True)
    os.makedirs(config.ARCHIVED_FOLDER, exist_ok=True)

    try:
        sorted_pdf_paths = get_sorted_pdf_list(config.PROCESSED_FOLDER)
        
        if not sorted_pdf_paths:
            print(" -> Nenhum arquivo PDF encontrado na pasta de processados. Nada a fazer.")
            return
            
        timestamp = hoje.strftime("%Y-%m-%d")
        output_filename = f"DAREs_Consolidadas_{timestamp}.pdf"
        output_path = os.path.join(config.CONSOLIDATED_FOLDER, output_filename)
        
        merge_pdfs(sorted_pdf_paths, output_path)

        # ### MUDANÇA PRINCIPAL AQUI ###
        print(" -> Arquivando e renomeando os PDFs individuais...")
        # Usamos enumerate para obter um contador (i) para cada arquivo
        for i, pdf_path in enumerate(sorted_pdf_paths, start=1):
            original_filename = os.path.basename(pdf_path)
            
            # Cria o novo nome com o prefixo numérico (ex: "01_DARE_1501097_2022.pdf")
            new_filename = f"{str(i).zfill(2)}_{original_filename}"
            
            destination_path = os.path.join(config.ARCHIVED_FOLDER, new_filename)
            
            # Lógica de retry para mover e renomear
            for attempt in range(5):
                try:
                    shutil.move(pdf_path, destination_path)
                    print(f"    -> Arquivado como: {new_filename}")
                    break 
                except PermissionError:
                    print(f"    -> Aviso: O arquivo {original_filename} está em uso. Tentando novamente ({attempt + 2}/5)...")
                    time.sleep(2)
                except Exception as e:
                    print(f"    -> ERRO ao mover o arquivo {original_filename}: {e}")
                    break
        
        print(" -> Processo de consolidação e arquivamento concluído com sucesso.")

    except Exception as e:
        print(f" !! ERRO INESPERADO durante a consolidação: {e}")


if __name__ == "__main__":
    main()