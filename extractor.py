import os
import re
import json
import time
from pathlib import Path
from typing import Dict, Optional, List
import google.generativeai as genai
from PyPDF2 import PdfReader
from dotenv import load_dotenv

load_dotenv()

genai.configure(api_key=os.getenv('GEMINI_API_KEY'))

MATRICULA_ANALYSIS_PROMPT = """Analise esta matrícula de imóvel brasileira e retorne APENAS um objeto JSON válido com os seguintes campos:

{
  "tipo_imovel": "URBANO|RURAL|INDETERMINADO",
  "qualidade_documento": "NATIVO|ESCANEADO_LEGIVEL|ESCANEADO_ILEGIVEL",
  "cartorio_identificado": "string ou null",
  "comarca_identificado": "string ou null",
  "estimativa_registros": "number (quantidade aproximada de registros R-X encontrados)",
  "estimativa_averbacoes": "number (quantidade aproximada de averbações AV-X encontradas)",
  "possui_gravames": "SIM|NAO|INDETERMINADO",
  "multiplos_proprietarios": "SIM|NAO|INDETERMINADO",
  "densidade_texto": "BAIXA|MEDIA|ALTA",
  "layout_visual": "string (breve descrição do padrão visual, ex: 'tabular moderno', 'texto corrido tradicional', 'scan manuscrito')",
  "riqueza_conteudo": "number 1-10 (score subjetivo de complexidade/riqueza da matrícula)"
}

Retorne APENAS o JSON, sem markdown, sem explicações."""

class MatriculaExtractor:

    def __init__(self, model_name: str = "gemini-2.5-flash", cache_dir: str = "cache"):
        self.model = genai.GenerativeModel(model_name)
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(exist_ok=True)

    def _extract_structural_metadata(self, pdf_path: Path) -> Dict:
        try:
            reader = PdfReader(str(pdf_path))
            num_pages = len(reader.pages)
            file_size_kb = pdf_path.stat().st_size / 1024

            return {
                "nome_arquivo": pdf_path.name,
                "num_paginas": num_pages,
                "tamanho_kb": round(file_size_kb, 2),
                "sucesso": True,
                "erro": None
            }
        except Exception as e:
            return {
                "nome_arquivo": pdf_path.name,
                "num_paginas": 0,
                "tamanho_kb": 0,
                "sucesso": False,
                "erro": str(e)
            }

    def _extract_fonte_origem(self, filename: str) -> str:

        patterns = {
            r'^BNCINT': 'BNCINT',
            r'^CLA': 'CLA',
            r'^ALFA': 'ALFA',
            r'^AGF': 'AGF',
            r'^ITA': 'ITA',
            r'^CRZ': 'CRZ',
            r'^IFC': 'IFC',
            r'^RAI': 'RAI',
            r'^VVO': 'VVO',
            r'^[0-9a-f]{8}-[0-9a-f]{4}': 'UUID',
            r'^[0-9]+_': 'NUMERICO',
            r'MATRICULA': 'GENERICO_MATRICULA',
            r'documento_': 'GENERICO_DOCUMENTO',
            r'Certidão.*Matrícula': 'CERTIDAO_FORMAL',
        }

        for pattern, fonte in patterns.items():
            if re.search(pattern, filename, re.IGNORECASE):
                return fonte

        return 'OUTROS'

    def _get_cache_path(self, pdf_path: Path) -> Path:
        cache_filename = f"{pdf_path.stem}_gemini.json"
        return self.cache_dir / cache_filename

    def _load_from_cache(self, pdf_path: Path) -> Optional[Dict]:
        cache_path = self._get_cache_path(pdf_path)
        if cache_path.exists():
            try:
                with open(cache_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return None
        return None

    def _save_to_cache(self, pdf_path: Path, data: Dict):
        cache_path = self._get_cache_path(pdf_path)
        try:
            with open(cache_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Aviso: Não foi possível salvar cache para {pdf_path.name}: {e}")

    def _analyze_with_gemini(self, pdf_path: Path, max_retries: int = 3) -> Dict:

        cached = self._load_from_cache(pdf_path)
        if cached:
            return cached

        for attempt in range(max_retries):
            try:

                uploaded_file = genai.upload_file(str(pdf_path))

                while uploaded_file.state.name == "PROCESSING":
                    time.sleep(1)
                    uploaded_file = genai.get_file(uploaded_file.name)

                if uploaded_file.state.name == "FAILED":
                    raise Exception("Falha no processamento do arquivo pelo Gemini")

                response = self.model.generate_content(
                    [uploaded_file, MATRICULA_ANALYSIS_PROMPT],
                    generation_config=genai.GenerationConfig(
                        temperature=0.1,
                    )
                )

                text = response.text.strip()

                if text.startswith('```'):
                    text = re.sub(r'```json\s*', '', text)
                    text = re.sub(r'```\s*$', '', text)
                    text = text.strip()

                result = json.loads(text)

                self._save_to_cache(pdf_path, result)

                try:
                    genai.delete_file(uploaded_file.name)
                except:
                    pass

                return result

            except json.JSONDecodeError as e:
                print(f"Erro ao parsear JSON para {pdf_path.name}: {e}")
                if attempt == max_retries - 1:
                    return self._get_default_gemini_response()
                time.sleep(2 ** attempt)

            except Exception as e:
                print(f"Erro na tentativa {attempt + 1} para {pdf_path.name}: {e}")
                if attempt == max_retries - 1:
                    return self._get_default_gemini_response()
                time.sleep(2 ** attempt)

        return self._get_default_gemini_response()

    def _get_default_gemini_response(self) -> Dict:
        return {
            "tipo_imovel": "INDETERMINADO",
            "qualidade_documento": "INDETERMINADO",
            "cartorio_identificado": None,
            "comarca_identificado": None,
            "estimativa_registros": 0,
            "estimativa_averbacoes": 0,
            "possui_gravames": "INDETERMINADO",
            "multiplos_proprietarios": "INDETERMINADO",
            "densidade_texto": "MEDIA",
            "layout_visual": "Não analisado",
            "riqueza_conteudo": 5
        }

    def extract_metadata(self, pdf_path: Path) -> Dict:
        print(f"Processando: {pdf_path.name}")

        structural = self._extract_structural_metadata(pdf_path)

        fonte_origem = self._extract_fonte_origem(pdf_path.name)

        if structural["sucesso"]:
            gemini_analysis = self._analyze_with_gemini(pdf_path)
        else:
            gemini_analysis = self._get_default_gemini_response()

        metadata = {
            **structural,
            "fonte_origem": fonte_origem,
            **gemini_analysis
        }

        return metadata

    def extract_batch(self, pdf_files: List[Path], rate_limit_delay: float = 1.0) -> List[Dict]:
        results = []

        for i, pdf_path in enumerate(pdf_files):
            try:
                metadata = self.extract_metadata(pdf_path)
                results.append(metadata)

                if i < len(pdf_files) - 1:
                    time.sleep(rate_limit_delay)

            except Exception as e:
                print(f"Erro fatal ao processar {pdf_path.name}: {e}")

                results.append({
                    "nome_arquivo": pdf_path.name,
                    "sucesso": False,
                    "erro": str(e),
                    **self._get_default_gemini_response()
                })

        return results

if __name__ == "__main__":

    extractor = MatriculaExtractor()
    data_dir = Path("data")
    pdf_files = list(data_dir.glob("*.pdf"))[:3]

    print(f"Testando com {len(pdf_files)} arquivos...")
    results = extractor.extract_batch(pdf_files)

    print("\nResultados:")
    for result in results:
        print(f"\n{result['nome_arquivo']}:")
        print(f"  Páginas: {result.get('num_paginas', 'N/A')}")
        print(f"  Fonte: {result.get('fonte_origem', 'N/A')}")
        print(f"  Tipo: {result.get('tipo_imovel', 'N/A')}")
        print(f"  Riqueza: {result.get('riqueza_conteudo', 'N/A')}")
