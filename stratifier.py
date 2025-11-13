from typing import List, Dict, Tuple
from collections import Counter
import pandas as pd


class MatriculaStratifier:

    def __init__(self,
                 max_per_cluster: int = None,
                 min_utility_score: float = 4.0):
        self.max_per_cluster = max_per_cluster
        self.min_utility_score = min_utility_score

    def _select_from_cluster(self,
                             cluster_docs: List[Dict],
                             max_docs: int = None) -> List[Dict]:

        sorted_docs = sorted(cluster_docs,
                             key=lambda x: x.get('utility_score', 0),
                             reverse=True)

        if max_docs is None:
            return sorted_docs

        selected = []

        if sorted_docs:
            selected.append(sorted_docs[0])

        remaining = sorted_docs[1:]

        while len(selected) < max_docs and remaining:

            selected_types = {d.get('tipo_imovel') for d in selected}
            selected_fontes = {d.get('fonte_origem') for d in selected}
            selected_cartorios = {d.get('cartorio_identificado')
                                  for d in selected}

            best_idx = 0
            best_diversity_score = 0

            for idx, doc in enumerate(remaining):
                diversity_score = 0

                if doc.get('tipo_imovel') not in selected_types:
                    diversity_score += 2
                if doc.get('fonte_origem') not in selected_fontes:
                    diversity_score += 1
                if doc.get('cartorio_identificado') not in selected_cartorios:
                    diversity_score += 1

                if doc.get('possui_gravames') == 'SIM':
                    diversity_score += 1
                if doc.get('multiplos_proprietarios') == 'SIM':
                    diversity_score += 1

                diversity_score += doc.get('utility_score', 0) * 0.1

                if diversity_score > best_diversity_score:
                    best_diversity_score = diversity_score
                    best_idx = idx

            selected.append(remaining[best_idx])
            remaining.pop(best_idx)

        return selected

    def stratify(self, enriched_metadata: List[Dict]) -> Tuple[List[Dict], Dict]:
        print("\nIniciando estratificação...")

        useful_docs = [
            d for d in enriched_metadata if not d.get('is_useless', False)]
        useless_docs = [
            d for d in enriched_metadata if d.get('is_useless', False)]

        print(f"Documentos úteis: {len(useful_docs)}")
        print(f"Documentos inúteis (excluídos): {len(useless_docs)}")

        if not useful_docs:
            print("Nenhum documento útil encontrado.")
            return [], {'error': 'Nenhum documento útil'}

        candidates = [d for d in useful_docs
                      if d.get('utility_score', 0) >= self.min_utility_score]

        print(
            f"Documentos acima do score mínimo ({self.min_utility_score}): {len(candidates)}")

        if not candidates:
            print("Filtro muito rigoroso, usando todos os documentos úteis.")
            candidates = useful_docs

        clusters = {}
        for doc in candidates:
            cluster_id = doc.get('cluster', 0)
            if cluster_id not in clusters:
                clusters[cluster_id] = []
            clusters[cluster_id].append(doc)

        print(f"Número de clusters: {len(clusters)}")

        selected_sample = []
        cluster_stats = {}

        for cluster_id, cluster_docs in sorted(clusters.items()):
            print(f"\nCluster {cluster_id}: {len(cluster_docs)} documentos")

            if self.max_per_cluster:
                max_from_cluster = self.max_per_cluster
            else:

                max_from_cluster = max(1, len(cluster_docs))

            selected_from_cluster = self._select_from_cluster(
                cluster_docs,
                max_docs=max_from_cluster
            )

            print(f"  >> Selecionados: {len(selected_from_cluster)}")

            selected_sample.extend(selected_from_cluster)

            cluster_stats[f"cluster_{cluster_id}"] = {
                'total_docs': len(cluster_docs),
                'selected_docs': len(selected_from_cluster),
                'avg_utility': sum(d.get('utility_score', 0) for d in selected_from_cluster) / len(selected_from_cluster),
                'selected_files': [d['nome_arquivo'] for d in selected_from_cluster]
            }

        stats = {
            'total_original': len(enriched_metadata),
            'total_useless': len(useless_docs),
            'total_useful': len(useful_docs),
            'total_candidates': len(candidates),
            'total_selected': len(selected_sample),
            'selection_rate': len(selected_sample) / len(enriched_metadata) if enriched_metadata else 0,
            'cluster_stats': cluster_stats,
            'useless_files': [d['nome_arquivo'] for d in useless_docs]
        }

        print(f"\nResultado da Estratificação:")
        print(f"Total original: {stats['total_original']}")
        print(f"Excluídos: {stats['total_useless']}")
        print(f"Selecionados: {stats['total_selected']}")
        print(f"Taxa de seleção: {stats['selection_rate']:.1%}")

        return selected_sample, stats

    def analyze_diversity(self, selected_sample: List[Dict]) -> Dict:
        if not selected_sample:
            return {}

        df = pd.DataFrame(selected_sample)

        diversity_metrics = {
            'tipos_imovel': Counter(df['tipo_imovel'].tolist()),
            'fontes_origem': Counter(df['fonte_origem'].tolist()),
            'qualidade_documento': Counter(df['qualidade_documento'].tolist()),
            'densidade_texto': Counter(df['densidade_texto'].tolist()),
            'possui_gravames': Counter(df['possui_gravames'].tolist()),
            'multiplos_proprietarios': Counter(df['multiplos_proprietarios'].tolist()),

            'paginas': {
                'min': int(df['num_paginas'].min()),
                'max': int(df['num_paginas'].max()),
                'media': float(df['num_paginas'].mean()),
                'mediana': float(df['num_paginas'].median())
            },
            'utility_scores': {
                'min': float(df['utility_score'].min()),
                'max': float(df['utility_score'].max()),
                'media': float(df['utility_score'].mean()),
                'mediana': float(df['utility_score'].median())
            },
            'riqueza_conteudo': {
                'min': int(df['riqueza_conteudo'].min()),
                'max': int(df['riqueza_conteudo'].max()),
                'media': float(df['riqueza_conteudo'].mean())
            },

            'num_cartorios_unicos': df['cartorio_identificado'].nunique(),
            'num_comarcas_unicas': df['comarca_identificado'].nunique(),

            'top_cartorios': Counter(df['cartorio_identificado'].dropna().tolist()).most_common(5),
            'top_comarcas': Counter(df['comarca_identificado'].dropna().tolist()).most_common(5),
        }

        return diversity_metrics

    def generate_recommendations(self,
                                 enriched_metadata: List[Dict],
                                 selected_sample: List[Dict],
                                 stats: Dict) -> Dict:
        recommendations = {
            'summary': [],
            'quality_alerts': [],
            'diversity_suggestions': [],
            'manual_review': []
        }

        recommendations['summary'].append(
            f"Selecionados {len(selected_sample)} de {len(enriched_metadata)} documentos ({stats['selection_rate']:.1%})"
        )

        low_utility_count = sum(
            1 for d in selected_sample if d.get('utility_score', 0) < 5.0)
        if low_utility_count > 0:
            recommendations['quality_alerts'].append(
                f"AVISO: {low_utility_count} documentos selecionados tem score de utilidade < 5.0"
            )

        scanned_illegible = sum(1 for d in selected_sample
                                if d.get('qualidade_documento') == 'ESCANEADO_ILEGIVEL')
        if scanned_illegible > 0:
            recommendations['quality_alerts'].append(
                f"AVISO: {scanned_illegible} documentos escaneados ilegíveis na amostra"
            )

        diversity = self.analyze_diversity(selected_sample)

        if len(diversity.get('tipos_imovel', {})) < 2:
            recommendations['diversity_suggestions'].append(
                "SUGESTÃO: Amostra tem apenas um tipo de imóvel (urbano/rural)"
            )

        if diversity.get('num_cartorios_unicos', 0) < 3:
            recommendations['diversity_suggestions'].append(
                f"SUGESTÃO: Poucos cartórios representados ({diversity.get('num_cartorios_unicos', 0)})"
            )

        edge_cases = [d for d in selected_sample
                      if d.get('tipo_imovel') == 'INDETERMINADO'
                      or d.get('qualidade_documento') == 'ESCANEADO_ILEGIVEL']

        if edge_cases:
            recommendations['manual_review'].append(
                f"REVISÃO: {len(edge_cases)} documentos requerem revisão manual:"
            )
            for doc in edge_cases[:5]:
                recommendations['manual_review'].append(
                    f"   - {doc['nome_arquivo']}: {doc.get('tipo_imovel')}, {doc.get('qualidade_documento')}"
                )

        return recommendations


if __name__ == "__main__":

    print("Teste do stratifier...")

    mock_enriched = [
        {
            'nome_arquivo': 'doc1.pdf',
            'num_paginas': 10,
            'fonte_origem': 'BNCINT',
            'tipo_imovel': 'URBANO',
            'qualidade_documento': 'NATIVO',
            'densidade_texto': 'ALTA',
            'possui_gravames': 'SIM',
            'multiplos_proprietarios': 'NAO',
            'riqueza_conteudo': 8,
            'utility_score': 8.5,
            'is_useless': False,
            'cluster': 0,
            'cartorio_identificado': 'Cartório A',
            'comarca_identificado': 'Comarca X'
        },
        {
            'nome_arquivo': 'doc2.pdf',
            'num_paginas': 1,
            'fonte_origem': 'CLA',
            'tipo_imovel': 'RURAL',
            'qualidade_documento': 'ESCANEADO_ILEGIVEL',
            'densidade_texto': 'BAIXA',
            'possui_gravames': 'NAO',
            'multiplos_proprietarios': 'NAO',
            'riqueza_conteudo': 2,
            'utility_score': 2.5,
            'is_useless': True,
            'cluster': -1,
            'cartorio_identificado': None,
            'comarca_identificado': None
        },
        {
            'nome_arquivo': 'doc3.pdf',
            'num_paginas': 8,
            'fonte_origem': 'ALFA',
            'tipo_imovel': 'URBANO',
            'qualidade_documento': 'NATIVO',
            'densidade_texto': 'MEDIA',
            'possui_gravames': 'NAO',
            'multiplos_proprietarios': 'SIM',
            'riqueza_conteudo': 7,
            'utility_score': 7.2,
            'is_useless': False,
            'cluster': 0,
            'cartorio_identificado': 'Cartório B',
            'comarca_identificado': 'Comarca Y'
        }
    ]

    stratifier = MatriculaStratifier(max_per_cluster=5)
    sample, stats = stratifier.stratify(mock_enriched)

    print(f"\nAmostra selecionada: {len(sample)} documentos")
    for doc in sample:
        print(f"  - {doc['nome_arquivo']}")

    diversity = stratifier.analyze_diversity(sample)
    print(f"\nDiversidade:")
    print(f"  Tipos: {dict(diversity['tipos_imovel'])}")
    print(f"  Fontes: {dict(diversity['fontes_origem'])}")

    recommendations = stratifier.generate_recommendations(
        mock_enriched, sample, stats)
    print(f"\nRecomendações:")
    for rec in recommendations['summary']:
        print(f"  {rec}")
