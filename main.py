import os
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List
from collections import Counter
from tqdm import tqdm

from extractor import MatriculaExtractor
from classifier import MatriculaClassifier
from stratifier import MatriculaStratifier


class MatriculaPipeline:

    def __init__(self,
                 data_dir: str = "data",
                 output_dir: str = "output",
                 cache_dir: str = "cache"):
        self.data_dir = Path(data_dir)
        self.output_dir = Path(output_dir)
        self.cache_dir = Path(cache_dir)

        self.output_dir.mkdir(exist_ok=True)
        self.cache_dir.mkdir(exist_ok=True)

        self.extractor = MatriculaExtractor(cache_dir=str(cache_dir))
        self.classifier = MatriculaClassifier()
        self.stratifier = MatriculaStratifier(max_per_cluster=None)

    def run(self, rate_limit_delay: float = 1.5) -> Dict:
        print("=" * 70)
        print("PIPELINE DE ESTRATIFICAÇÃO DE MATRÍCULAS")
        print("=" * 70)

        pdf_files = sorted(list(self.data_dir.glob("*.pdf")))
        print(
            f"\n[INFO] Encontrados {len(pdf_files)} arquivos PDF em {self.data_dir}")

        if not pdf_files:
            raise ValueError(f"Nenhum PDF encontrado em {self.data_dir}")

        print(f"\n{'=' * 70}")
        print("ETAPA 1: EXTRAÇÃO DE METADADOS")
        print(f"{'=' * 70}")

        metadata_list = []

        with tqdm(total=len(pdf_files), desc="Extraindo metadados") as pbar:
            for pdf_path in pdf_files:
                try:
                    metadata = self.extractor.extract_metadata(pdf_path)
                    metadata_list.append(metadata)
                except Exception as e:
                    print(f"\n[ERRO] Erro ao processar {pdf_path.name}: {e}")

                    metadata_list.append({
                        'nome_arquivo': pdf_path.name,
                        'sucesso': False,
                        'erro': str(e)
                    })
                finally:
                    pbar.update(1)

                    if pdf_path != pdf_files[-1]:
                        import time
                        time.sleep(rate_limit_delay)

        print(f"\n[OK] Metadados extraídos: {len(metadata_list)} documentos")

        analise_completa_path = self.output_dir / "analise_completa.json"
        with open(analise_completa_path, 'w', encoding='utf-8') as f:
            json.dump(metadata_list, f, ensure_ascii=False, indent=2)
        print(f"[SALVO] Análise completa salva em: {analise_completa_path}")

        print(f"\n{'=' * 70}")
        print("ETAPA 2: CLASSIFICAÇÃO E CLUSTERING")
        print(f"{'=' * 70}")

        enriched_metadata, cluster_analysis = self.classifier.classify_all(
            metadata_list)

        print(f"\n{'=' * 70}")
        print("ETAPA 3: ESTRATIFICAÇÃO DA AMOSTRA")
        print(f"{'=' * 70}")

        selected_sample, selection_stats = self.stratifier.stratify(
            enriched_metadata)

        diversity_metrics = self.stratifier.analyze_diversity(selected_sample)

        recommendations = self.stratifier.generate_recommendations(
            enriched_metadata,
            selected_sample,
            selection_stats
        )

        print(f"\n{'=' * 70}")
        print("ETAPA 4: GERANDO OUTPUTS")
        print(f"{'=' * 70}")

        estratificacao_data = {
            'metadata': {
                'data_execucao': datetime.now().isoformat(),
                'total_documentos': len(metadata_list),
                'total_selecionados': len(selected_sample)
            },
            'cluster_analysis': cluster_analysis,
            'selection_stats': selection_stats,
            'diversity_metrics': self._serialize_metrics(diversity_metrics),
            'recommendations': recommendations
        }

        estratificacao_path = self.output_dir / "estratificacao.json"
        with open(estratificacao_path, 'w', encoding='utf-8') as f:
            json.dump(estratificacao_data, f, ensure_ascii=False, indent=2)
        print(f"[SALVO] Estratificacao salva em: {estratificacao_path}")

        amostra_path = self.output_dir / "amostra_recomendada.json"
        with open(amostra_path, 'w', encoding='utf-8') as f:
            json.dump(selected_sample, f, ensure_ascii=False, indent=2)
        print(f"[SALVO] Amostra recomendada salva em: {amostra_path}")

        relatorio = self._generate_report(
            metadata_list,
            enriched_metadata,
            cluster_analysis,
            selected_sample,
            selection_stats,
            diversity_metrics,
            recommendations
        )

        relatorio_path = self.output_dir / "relatorio.md"
        with open(relatorio_path, 'w', encoding='utf-8') as f:
            f.write(relatorio)
        print(f"[SALVO] Relatorio salvo em: {relatorio_path}")

        print(f"\n{'=' * 70}")
        print("RESUMO FINAL")
        print(f"{'=' * 70}")
        print(f"[OK] Total de documentos analisados: {len(metadata_list)}")
        print(
            f"[EXCLUIDOS] Documentos inuteis excluidos: {selection_stats['total_useless']}")
        print(
            f"[SELECIONADOS] Documentos selecionados: {len(selected_sample)}")
        print(
            f"[TAXA] Taxa de selecao: {selection_stats['selection_rate']:.1%}")
        print(f"\nAmostra final maximizada e diversificada pronta.")
        print(f"Outputs salvos em: {self.output_dir.absolute()}")

        return {
            'metadata_list': metadata_list,
            'enriched_metadata': enriched_metadata,
            'selected_sample': selected_sample,
            'stats': selection_stats,
            'diversity': diversity_metrics,
            'recommendations': recommendations
        }

    def _serialize_metrics(self, metrics: Dict) -> Dict:
        serialized = {}
        for key, value in metrics.items():
            if isinstance(value, Counter):
                serialized[key] = dict(value)
            elif isinstance(value, dict):
                serialized[key] = self._serialize_metrics(value)
            elif isinstance(value, (list, tuple)):
                serialized[key] = [
                    dict(item) if isinstance(item, Counter) else item
                    for item in value
                ]
            else:
                serialized[key] = value
        return serialized

    def _generate_report(self,
                         metadata_list: List[Dict],
                         enriched_metadata: List[Dict],
                         cluster_analysis: Dict,
                         selected_sample: List[Dict],
                         selection_stats: Dict,
                         diversity_metrics: Dict,
                         recommendations: Dict) -> str:

        lines = []
        lines.append("# Relatório de Estratificação de Matrículas de Imóveis")
        lines.append("")
        lines.append(
            f"**Data de execução:** {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
        lines.append("")
        lines.append("---")
        lines.append("")

        lines.append("## Sumário Executivo")
        lines.append("")
        lines.append(
            f"- **Total de documentos analisados:** {len(metadata_list)}")
        lines.append(
            f"- **Documentos úteis:** {selection_stats['total_useful']}")
        lines.append(
            f"- **Documentos inúteis excluídos:** {selection_stats['total_useless']}")
        lines.append(
            f"- **Documentos selecionados na amostra final:** {len(selected_sample)}")
        lines.append(
            f"- **Taxa de seleção:** {selection_stats['selection_rate']:.1%}")
        lines.append("")

        lines.append("## Recomendações")
        lines.append("")

        if recommendations.get('summary'):
            lines.append("### Sumário")
            for rec in recommendations['summary']:
                lines.append(f"- {rec}")
            lines.append("")

        if recommendations.get('quality_alerts'):
            lines.append("### Alertas de Qualidade")
            for alert in recommendations['quality_alerts']:
                lines.append(f"- {alert}")
            lines.append("")

        if recommendations.get('diversity_suggestions'):
            lines.append("### Sugestões de Diversidade")
            for sug in recommendations['diversity_suggestions']:
                lines.append(f"- {sug}")
            lines.append("")

        if recommendations.get('manual_review'):
            lines.append("### Revisão Manual Recomendada")
            for rev in recommendations['manual_review']:
                lines.append(f"{rev}")
            lines.append("")

        lines.append("## Análise de Diversidade da Amostra")
        lines.append("")

        lines.append("### Distribuição por Tipo de Imóvel")
        for tipo, count in diversity_metrics.get('tipos_imovel', {}).items():
            lines.append(f"- **{tipo}:** {count} documentos")
        lines.append("")

        lines.append("### Distribuição por Fonte/Origem")
        for fonte, count in sorted(diversity_metrics.get('fontes_origem', {}).items(),
                                   key=lambda x: x[1], reverse=True):
            lines.append(f"- **{fonte}:** {count} documentos")
        lines.append("")

        lines.append("### Qualidade dos Documentos")
        for qual, count in diversity_metrics.get('qualidade_documento', {}).items():
            lines.append(f"- **{qual}:** {count} documentos")
        lines.append("")

        lines.append("### Características do Conteúdo")
        lines.append("")
        lines.append("#### Densidade de Texto")
        for dens, count in diversity_metrics.get('densidade_texto', {}).items():
            lines.append(f"- **{dens}:** {count} documentos")
        lines.append("")

        lines.append("#### Gravames")
        for grav, count in diversity_metrics.get('possui_gravames', {}).items():
            lines.append(f"- **{grav}:** {count} documentos")
        lines.append("")

        lines.append("#### Múltiplos Proprietários")
        for mult, count in diversity_metrics.get('multiplos_proprietarios', {}).items():
            lines.append(f"- **{mult}:** {count} documentos")
        lines.append("")

        lines.append("### Estatísticas Numéricas")
        lines.append("")

        paginas = diversity_metrics.get('paginas', {})
        lines.append("#### Número de Páginas")
        lines.append(f"- **Mínimo:** {paginas.get('min', 'N/A')}")
        lines.append(f"- **Máximo:** {paginas.get('max', 'N/A')}")
        lines.append(f"- **Média:** {paginas.get('media', 0):.1f}")
        lines.append(f"- **Mediana:** {paginas.get('mediana', 0):.1f}")
        lines.append("")

        utility = diversity_metrics.get('utility_scores', {})
        lines.append("#### Scores de Utilidade")
        lines.append(f"- **Mínimo:** {utility.get('min', 0):.2f}")
        lines.append(f"- **Máximo:** {utility.get('max', 0):.2f}")
        lines.append(f"- **Média:** {utility.get('media', 0):.2f}")
        lines.append(f"- **Mediana:** {utility.get('mediana', 0):.2f}")
        lines.append("")

        riqueza = diversity_metrics.get('riqueza_conteudo', {})
        lines.append("#### Riqueza de Conteúdo")
        lines.append(f"- **Mínimo:** {riqueza.get('min', 0)}")
        lines.append(f"- **Máximo:** {riqueza.get('max', 0)}")
        lines.append(f"- **Média:** {riqueza.get('media', 0):.1f}")
        lines.append("")

        lines.append("### Diversidade Geográfica")
        lines.append("")
        lines.append(
            f"- **Cartórios únicos:** {diversity_metrics.get('num_cartorios_unicos', 0)}")
        lines.append(
            f"- **Comarcas únicas:** {diversity_metrics.get('num_comarcas_unicas', 0)}")
        lines.append("")

        if diversity_metrics.get('top_cartorios'):
            lines.append("#### Top 5 Cartórios")
            for cartorio, count in diversity_metrics['top_cartorios']:
                if cartorio:
                    lines.append(f"- **{cartorio}:** {count} documentos")
            lines.append("")

        if diversity_metrics.get('top_comarcas'):
            lines.append("#### Top 5 Comarcas")
            for comarca, count in diversity_metrics['top_comarcas']:
                if comarca:
                    lines.append(f"- **{comarca}:** {count} documentos")
            lines.append("")

        lines.append("## Análise de Clusters")
        lines.append("")

        cluster_stats = selection_stats.get('cluster_stats', {})
        for cluster_id, stats in sorted(cluster_stats.items()):
            lines.append(f"### {cluster_id.replace('_', ' ').title()}")
            lines.append(f"- **Total de documentos:** {stats['total_docs']}")
            lines.append(
                f"- **Documentos selecionados:** {stats['selected_docs']}")
            lines.append(f"- **Utilidade média:** {stats['avg_utility']:.2f}")
            lines.append("")

        lines.append("## Amostra Selecionada (Lista Completa)")
        lines.append("")
        lines.append(f"Total: {len(selected_sample)} documentos")
        lines.append("")

        sorted_sample = sorted(selected_sample,
                               key=lambda x: x.get('utility_score', 0),
                               reverse=True)

        lines.append(
            "| # | Arquivo | Páginas | Score | Tipo | Origem | Gravames |")
        lines.append(
            "|---|---------|---------|-------|------|--------|----------|")

        for i, doc in enumerate(sorted_sample, 1):
            arquivo = doc['nome_arquivo'][:50] + \
                "..." if len(doc['nome_arquivo']) > 50 else doc['nome_arquivo']
            paginas = doc.get('num_paginas', 'N/A')
            score = f"{doc.get('utility_score', 0):.2f}"
            tipo = doc.get('tipo_imovel', 'N/A')
            origem = doc.get('fonte_origem', 'N/A')
            gravames = doc.get('possui_gravames', 'N/A')

            lines.append(
                f"| {i} | {arquivo} | {paginas} | {score} | {tipo} | {origem} | {gravames} |")

        lines.append("")

        lines.append("## Documentos Excluídos (Inúteis)")
        lines.append("")
        useless_files = selection_stats.get('useless_files', [])
        lines.append(f"Total: {len(useless_files)} documentos")
        lines.append("")

        if useless_files:
            for i, filename in enumerate(useless_files, 1):
                lines.append(f"{i}. {filename}")
            lines.append("")

        lines.append("---")
        lines.append("")
        lines.append(
            "*Relatório gerado automaticamente pelo sistema de estratificação de matrículas.*")

        return "\n".join(lines)


def main():
    try:

        pipeline = MatriculaPipeline(
            data_dir="data",
            output_dir="output",
            cache_dir="cache"
        )

        results = pipeline.run(rate_limit_delay=1.5)

        print("\nPipeline executado com sucesso.")

    except Exception as e:
        print(f"\n[ERRO] Erro fatal no pipeline: {e}")
        import traceback
        traceback.print_exc()
        return 1

    return 0


if __name__ == "__main__":
    exit(main())
