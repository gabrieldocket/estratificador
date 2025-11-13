import json
import shutil
from pathlib import Path


def copiar_pdfs_recomendados():

    json_path = Path('output/amostra_recomendada.json')
    pasta_origem = Path('data')
    pasta_recomendados = Path('output/amostra_pdfs')
    pasta_descartados = Path('output/pdfs_descartados')

    pasta_recomendados.mkdir(parents=True, exist_ok=True)
    pasta_descartados.mkdir(parents=True, exist_ok=True)

    with open(json_path, 'r', encoding='utf-8') as f:
        amostra = json.load(f)

    pdfs_recomendados = {item['nome_arquivo'] for item in amostra}

    todos_pdfs = list(pasta_origem.glob('*.pdf'))

    print(f"{'='*60}")
    print(f"ANÁLISE DA AMOSTRA")
    print(f"{'='*60}")
    print(f"Total de PDFs na pasta data/: {len(todos_pdfs)}")
    print(f"Total de PDFs recomendados: {len(pdfs_recomendados)}")
    print(
        f"Total de PDFs descartados: {len(todos_pdfs) - len(pdfs_recomendados)}")
    print(f"{'='*60}\n")

    recomendados_copiados = 0
    recomendados_nao_encontrados = []
    descartados_copiados = 0

    print("COPIANDO PDFs RECOMENDADOS...")
    print(f"Destino: {pasta_recomendados}\n")

    for item in amostra:
        nome_arquivo = item['nome_arquivo']
        arquivo_origem = pasta_origem / nome_arquivo
        arquivo_destino = pasta_recomendados / nome_arquivo

        if arquivo_origem.exists():
            shutil.copy2(arquivo_origem, arquivo_destino)
            recomendados_copiados += 1
            print(f"Copiado (recomendado): {nome_arquivo}")
        else:
            recomendados_nao_encontrados.append(nome_arquivo)
            print(f"Não encontrado: {nome_arquivo}")

    print(f"\n{'='*60}")
    print("COPIANDO PDFs DESCARTADOS...")
    print(f"Destino: {pasta_descartados}\n")

    for arquivo_pdf in todos_pdfs:
        nome_arquivo = arquivo_pdf.name

        if nome_arquivo not in pdfs_recomendados:
            arquivo_destino = pasta_descartados / nome_arquivo
            shutil.copy2(arquivo_pdf, arquivo_destino)
            descartados_copiados += 1
            print(f"Copiado (descartado): {nome_arquivo}")

    print(f"\n{'='*60}")
    print(f"RESUMO FINAL")
    print(f"{'='*60}")
    print(f"\nPDFs RECOMENDADOS:")
    print(f"  - Copiados com sucesso: {recomendados_copiados}")
    print(f"  - Não encontrados: {len(recomendados_nao_encontrados)}")
    print(f"  - Pasta: {pasta_recomendados.absolute()}")

    print(f"\nPDFs DESCARTADOS:")
    print(f"  - Copiados: {descartados_copiados}")
    print(f"  - Pasta: {pasta_descartados.absolute()}")

    print(f"\nTOTAL:")
    print(
        f"  - Total de PDFs processados: {recomendados_copiados + descartados_copiados}")
    print(f"  - Total na pasta original: {len(todos_pdfs)}")

    if recomendados_nao_encontrados:
        print(f"\n{'='*60}")
        print(f"ATENÇÃO - Arquivos recomendados não encontrados:")
        for arquivo in recomendados_nao_encontrados:
            print(f"  - {arquivo}")

    print(f"{'='*60}")


if __name__ == '__main__':
    copiar_pdfs_recomendados()
