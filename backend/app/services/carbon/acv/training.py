# backend/app/services/carbon/acv/training.py
"""Nœud « Entrainement » — calcul d'impact via le modèle ACV.

L'impact est dérivé du temps d'entraînement sur un GPU serveur documenté (ACV).
La charge est imposée côté backend (100% pour l'entraînement) : hypothèse de
modélisation du moteur (un entraînement sature la carte), et non un taux
d'utilisation tiré du rapport ACV ADEME.

Paramètres attendus (envoyés par le front) :
  - server_id : identifiant du serveur (ex: "lig1")
  - gpu_type  : type de GPU disponible sur le serveur (ex: "GTX 1080 Ti")
  - nb_gpu    : nombre de GPUs utilisés en parallèle
  - heures    : nombre d'heures d'utilisation (par GPU)
"""

import logging

from ..common import get_level_from_indicators
from .gpu_models import compute_acv, available_gpus, gpu_exists_on_server
from .moma_adapter import moma_operator_to_acv

logger = logging.getLogger(__name__)

# Charge imposée pour l'entraînement (fraction).
TRAINING_CHARGE = 1.0


def compute(params: dict) -> dict:
    # Traduction des paramètres MoMa (`eco:*`) vers les clés ACV attendues.
    acv_params = moma_operator_to_acv(params)

    # Sans matériel renseigné (ni serveur, ni GPU, ni durée), l'entraînement
    # ne tourne nulle part : impact nul (cohérent avec operator.compute).
    server_id = acv_params.get('server_id')
    gpu_type = acv_params.get('gpu_type')
    heures = acv_params.get('heures')
    if not server_id or not gpu_type or heures in (None, '', 0, '0'):
        return {
            'impact_kg': 0.0,
            'indicators': {},
        'method': 'acv',
        'confidence': 'high',
            'level': 'low',
    }

    heures = float(heures)
    nb_gpu = int(acv_params.get('nb_gpu') or 1)

    if not gpu_exists_on_server(server_id, gpu_type):
        raise ValueError(
            f"Le GPU '{gpu_type}' n'est pas disponible sur le serveur '{server_id}' "
            f"(disponibles : {available_gpus(server_id)})"
        )

    acv = compute_acv(gpu_type, hours=heures, charge=TRAINING_CHARGE, nb_gpu=nb_gpu)
    indicators = acv['indicators']
    # GWP comme clé technique pour l'agrégat du front (transition en cours).
    gwp = indicators['PEF-GWP']

    return {
        'impact_kg': round(gwp, 6),
        'indicators': indicators,
        'method': 'acv',
        'confidence': 'high',
        'level': get_level_from_indicators(indicators),
    }

