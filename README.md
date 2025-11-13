# Estratificador de Matriculas

Pipeline para analisar matriculas de imoveis em PDF, extrair metadados estruturais e qualitativos com Gemini Vision API e selecionar automaticamente uma amostra diversificada para rotulagem.

## Visao geral

- `extractor.py`: coleta metadados via PyPDF2 e Gemini Vision.
- `classifier.py`: calcula score de utilidade e agrupa documentos.
- `stratifier.py`: escolhe a melhor amostra maximizando diversidade.
- `main.py`: orquestra o fluxo completo (entrada em `data/`, saida em `output/`).

## Pre-requisitos

- Python 3.8+
- Conta Google AI Studio e chave da Gemini Vision API

## Instalacao

1. Clone o repositorio e acesse a pasta:
   ```bash
   git clone <repo-url>
   cd estratificador
   ```
2. (Opcional) Crie um ambiente virtual:
   ```bash
   python -m venv venv
   venv\Scripts\activate  # Windows
   source venv/bin/activate  # Linux/macOS
   ```
3. Instale as dependencias:
   ```bash
   pip install -r requirements.txt
   ```

## Configuracao

1. Crie o arquivo `.env` na raiz.
2. Inclua a chave da API:
   ```
   GEMINI_API_KEY=sua_chave_aqui
   ```
3. Coloque os PDFs a serem analisados em `data/`.

## Estrutura de diretorios

```
data/          PDFs de entrada
output/        Resultados do pipeline
cache/         Cache das respostas do Gemini
extractor.py   Extracao de metadados
classifier.py  Calculo de scores e clustering
stratifier.py  Selecao da amostra
main.py        Execucao ponta a ponta
copiar_amostra.py  Utilitario para copiar PDFs recomendados
```

## Como usar

### 1. Executar o pipeline completo

```bash
python main.py
```

O script le todos os PDFs em `data/`, chama o Gemini Vision para metadados qualitativos, pontua cada documento, agrupa por similaridade e grava os resultados consolidados em `output/`. O cache em `cache/` evita chamadas repetidas a API.

### 2. Reprocessar documentos

- Apague `cache/` para recalcular tudo.
- Remova apenas os arquivos de cache relacionados aos PDFs desejados para reprocessar casos especificos.

### 3. Copiar a amostra recomendada (opcional)

Depois de gerar `output/amostra_recomendada.json`, execute:

```bash
python copiar_amostra.py
```

Esse utilitario copia os PDFs recomendados para `output/amostra_pdfs/` e os descartados para `output/pdfs_descartados/`, facilitando auditorias.

## Saidas principais (`output/`)

- `analise_completa.json`: metadados e scores de todos os PDFs.
- `estratificacao.json`: clusters e estatisticas agregadas.
- `amostra_recomendada.json`: lista final dos arquivos selecionados.
- `relatorio.md`: resumo executivo e insights para revisao manual.

## Ajustes rapidos

- **Pesos do score** (`classifier.py`): altere `weight_pages`, `weight_richness`, `weight_density`, `weight_gravames` e `weight_multiprop` ao instanciar `MatriculaClassifier`.
- **Limite por cluster** (`main.py`): ajuste `max_per_cluster` na criacao do `MatriculaStratifier`.
- **Rate limit da API** (`main.py`): mude `rate_limit_delay` em `pipeline.run(...)` para controlar o intervalo entre chamadas ao Gemini.

## Solucao de problemas

- **API key invalida**: confirme se `.env` existe e contem `GEMINI_API_KEY`.
- **Rate limit excedido**: aumente `rate_limit_delay` ou aguarde alguns minutos.
- **PDFs corrompidos**: o pipeline registra o erro, mas segue com os demais arquivos.
