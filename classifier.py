from typing import List, Dict, Tuple
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from collections import Counter

class MatriculaClassifier:

    def __init__(self,
                 weight_pages: float = 0.2,
                 weight_richness: float = 0.3,
                 weight_density: float = 0.2,
                 weight_gravames: float = 0.15,
                 weight_multiprop: float = 0.15):
        self.weight_pages = weight_pages
        self.weight_richness = weight_richness
        self.weight_density = weight_density
        self.weight_gravames = weight_gravames
        self.weight_multiprop = weight_multiprop

    def _normalize_pages(self, num_pages: int, max_pages: int = 50) -> float:
        if num_pages <= 0:
            return 0.0
        return min(10.0, (num_pages / max_pages) * 10)

    def _densidade_to_score(self, densidade: str) -> float:
        mapping = {
            "BAIXA": 3.0,
            "MEDIA": 6.5,
            "ALTA": 10.0,
            "INDETERMINADO": 5.0
        }
        return mapping.get(densidade, 5.0)

    def _gravames_to_score(self, possui_gravames: str) -> float:
        mapping = {
            "SIM": 10.0,
            "NAO": 5.0,
            "INDETERMINADO": 5.0
        }
        return mapping.get(possui_gravames, 5.0)

    def _multiprop_to_score(self, multiplos_proprietarios: str) -> float:
        mapping = {
            "SIM": 10.0,
            "NAO": 5.0,
            "INDETERMINADO": 5.0
        }
        return mapping.get(multiplos_proprietarios, 5.0)

    def calculate_utility_score(self, metadata: Dict) -> float:

        pages_score = self._normalize_pages(metadata.get('num_paginas', 0))
        richness_score = float(metadata.get('riqueza_conteudo', 5))
        density_score = self._densidade_to_score(metadata.get('densidade_texto', 'MEDIA'))
        gravames_score = self._gravames_to_score(metadata.get('possui_gravames', 'INDETERMINADO'))
        multiprop_score = self._multiprop_to_score(metadata.get('multiplos_proprietarios', 'INDETERMINADO'))

        utility = (
            pages_score * self.weight_pages +
            richness_score * self.weight_richness +
            density_score * self.weight_density +
            gravames_score * self.weight_gravames +
            multiprop_score * self.weight_multiprop
        )

        return round(utility, 2)

    def is_useless(self, metadata: Dict,
                   min_pages: int = 2,
                   min_richness: int = 3,
                   min_density: str = "BAIXA") -> bool:
        num_pages = metadata.get('num_paginas', 0)
        richness = metadata.get('riqueza_conteudo', 5)
        density = metadata.get('densidade_texto', 'MEDIA')

        if num_pages < min_pages:
            return True

        if richness < min_richness and density == "BAIXA":
            return True

        if not metadata.get('sucesso', True):
            return True

        return False

    def create_feature_matrix(self, metadata_list: List[Dict]) -> Tuple[np.ndarray, pd.DataFrame]:
        features = []

        for metadata in metadata_list:

            feature_vector = {
                'num_paginas': metadata.get('num_paginas', 0),
                'tamanho_kb': metadata.get('tamanho_kb', 0),
                'riqueza_conteudo': metadata.get('riqueza_conteudo', 5),
                'estimativa_registros': metadata.get('estimativa_registros', 0),
                'estimativa_averbacoes': metadata.get('estimativa_averbacoes', 0),

                'tipo_urbano': 1 if metadata.get('tipo_imovel') == 'URBANO' else 0,
                'tipo_rural': 1 if metadata.get('tipo_imovel') == 'RURAL' else 0,
                'qualidade_nativo': 1 if metadata.get('qualidade_documento') == 'NATIVO' else 0,
                'densidade_baixa': 1 if metadata.get('densidade_texto') == 'BAIXA' else 0,
                'densidade_alta': 1 if metadata.get('densidade_texto') == 'ALTA' else 0,
                'tem_gravames': 1 if metadata.get('possui_gravames') == 'SIM' else 0,
                'multiplos_prop': 1 if metadata.get('multiplos_proprietarios') == 'SIM' else 0,
            }

            features.append(feature_vector)

        df_features = pd.DataFrame(features)

        scaler = StandardScaler()
        features_scaled = scaler.fit_transform(df_features)

        return features_scaled, df_features

    def cluster_documents(self, metadata_list: List[Dict],
                         n_clusters: int = None,
                         min_cluster_size: int = 3) -> List[int]:
        if len(metadata_list) < 2:
            return [0] * len(metadata_list)

        features_scaled, _ = self.create_feature_matrix(metadata_list)

        if n_clusters is None:

            n_clusters = max(5, min(15, len(metadata_list) // min_cluster_size))

        n_clusters = min(n_clusters, len(metadata_list))

        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        labels = kmeans.fit_predict(features_scaled)

        return labels.tolist()

    def analyze_clusters(self, metadata_list: List[Dict],
                        cluster_labels: List[int]) -> Dict:
        df = pd.DataFrame(metadata_list)
        df['cluster'] = cluster_labels

        cluster_analysis = {}

        for cluster_id in sorted(set(cluster_labels)):
            cluster_docs = df[df['cluster'] == cluster_id]

            analysis = {
                'tamanho': len(cluster_docs),
                'fontes_origem': Counter(cluster_docs['fonte_origem'].tolist()).most_common(),
                'tipos_imovel': Counter(cluster_docs['tipo_imovel'].tolist()).most_common(),
                'cartorios': Counter(cluster_docs['cartorio_identificado'].dropna().tolist()).most_common(3),
                'comarcas': Counter(cluster_docs['comarca_identificado'].dropna().tolist()).most_common(3),
                'media_paginas': cluster_docs['num_paginas'].mean(),
                'media_riqueza': cluster_docs['riqueza_conteudo'].mean(),
                'qualidade_documento': Counter(cluster_docs['qualidade_documento'].tolist()).most_common(),
            }

            cluster_analysis[f"cluster_{cluster_id}"] = analysis

        return cluster_analysis

    def classify_all(self, metadata_list: List[Dict]) -> Tuple[List[Dict], Dict]:
        print("Calculando scores de utilidade...")

        enriched_metadata = []
        for metadata in metadata_list:
            utility_score = self.calculate_utility_score(metadata)
            is_useless = self.is_useless(metadata)

            enriched = {
                **metadata,
                'utility_score': utility_score,
                'is_useless': is_useless
            }
            enriched_metadata.append(enriched)

        print(f"Documentos inúteis identificados: {sum(1 for m in enriched_metadata if m['is_useless'])}")

        useful_metadata = [m for m in enriched_metadata if not m['is_useless']]

        if len(useful_metadata) > 1:
            print(f"Agrupando {len(useful_metadata)} documentos úteis...")
            cluster_labels = self.cluster_documents(useful_metadata)

            useful_idx = 0
            for metadata in enriched_metadata:
                if not metadata['is_useless']:
                    metadata['cluster'] = cluster_labels[useful_idx]
                    useful_idx += 1
                else:
                    metadata['cluster'] = -1

            cluster_analysis = self.analyze_clusters(useful_metadata, cluster_labels)
        else:
            print("Poucos documentos úteis para clustering")
            for metadata in enriched_metadata:
                metadata['cluster'] = 0 if not metadata['is_useless'] else -1
            cluster_analysis = {}

        return enriched_metadata, cluster_analysis

if __name__ == "__main__":

    print("Teste do classifier...")

    mock_metadata = [
        {
            'nome_arquivo': 'test1.pdf',
            'num_paginas': 10,
            'tamanho_kb': 500,
            'fonte_origem': 'BNCINT',
            'tipo_imovel': 'URBANO',
            'qualidade_documento': 'NATIVO',
            'densidade_texto': 'ALTA',
            'possui_gravames': 'SIM',
            'multiplos_proprietarios': 'NAO',
            'riqueza_conteudo': 8,
            'estimativa_registros': 5,
            'estimativa_averbacoes': 3,
            'sucesso': True
        },
        {
            'nome_arquivo': 'test2.pdf',
            'num_paginas': 1,
            'tamanho_kb': 50,
            'fonte_origem': 'CLA',
            'tipo_imovel': 'RURAL',
            'qualidade_documento': 'ESCANEADO_ILEGIVEL',
            'densidade_texto': 'BAIXA',
            'possui_gravames': 'NAO',
            'multiplos_proprietarios': 'NAO',
            'riqueza_conteudo': 2,
            'estimativa_registros': 1,
            'estimativa_averbacoes': 0,
            'sucesso': True
        }
    ]

    classifier = MatriculaClassifier()
    enriched, analysis = classifier.classify_all(mock_metadata)

    print("\nResultados:")
    for doc in enriched:
        print(f"{doc['nome_arquivo']}: Score={doc['utility_score']}, Inútil={doc['is_useless']}, Cluster={doc['cluster']}")
