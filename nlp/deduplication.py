"""
Deduplicazione dei documenti e modello di embedding condiviso (paraphrase-multilingual-MiniLM-L12-v2).
"""

import os
import sys

import pandas as pd
from sentence_transformers import SentenceTransformer

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from utils.logger_config import setup_logger

logger = setup_logger(__name__)

MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"

_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        logger.info("Caricamento modello embedding: %s", MODEL_NAME)
        _model = SentenceTransformer(MODEL_NAME, device='cpu')
    return _model


def get_embedding_model() -> SentenceTransformer:
    """
    Istanza condivisa (lazy, cache singola) del sentence-transformer multilingue.
    Riusata dal rilevamento temi: una sola copia in memoria.
    """
    return _get_model()


def deduplica_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Tiene una riga per url: l'ultima versione raccolta, preferendo quella tradotta
    a una rimasta in lingua originale. Senza url si confronta il contenuto.

    Non si usa la somiglianza semantica: atti distinti con titoli e formule simili
    (determine AGCOM, decisioni in Gazzetta Ufficiale) finivano scartati.
    """
    url = df['url'].fillna('').astype(str)
    chiave = url.where(url != '', df['hash_contenuto'])
    tradotta = pd.Series(True, index=df.index)
    if 'titolo_originale' in df.columns:
        tradotta = df['titolo'] != df['titolo_originale']
    ordine = pd.DataFrame({'chiave': chiave, 'tradotta': tradotta}).sort_values('tradotta', kind='stable')
    tenute = ordine.drop_duplicates('chiave', keep='last').index
    return df.loc[sorted(tenute)].reset_index(drop=True)
