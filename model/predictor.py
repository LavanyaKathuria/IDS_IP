"""Raspberry-Pi inference — FLAT port-agnostic IDS (Path A).

Single-stage DecisionTree over 62 behavioural, port-agnostic flow features.
Every window is classified directly as 'BenignTraffic' or one of the 24 attack
classes. No benign anomaly gate, no on-site calibration.

Deploy: copy the model/ package (config, features/, this file, artifacts/) and
controller/ids_runner.py to the Pi. Your tcpdump -> extractor pipeline yields the
raw 46 CICIoT2023 columns.

    from model.predictor import FlatIDS
    ids = FlatIDS()
    labels = ids.predict(flow_df)          # 'BenignTraffic' or an attack name
    detail = ids.predict_detailed(flow_df) # is_anomaly / attack_type / label
"""
from __future__ import annotations

import json, os, sys
import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from model import config as C  # noqa: E402
from model.features.fast_transform import build_matrix  # noqa: E402


class FlatIDS:
    """Single-stage FLAT port-agnostic classifier (NO anomaly gate).

    Loads flat_dtree_portagnostic.joblib + label_encoder_flat.joblib +
    feature_list_behavioral.json. Every window is classified directly as
    'BenignTraffic' or one of the 24 attack classes. Use this when on-site benign
    calibration for the two-stage gate isn't available. `predict`/`predict_detailed`
    match IDSModel's signatures, so ids_runner.py and dashboard.py work unchanged.
    """
    def __init__(self, models_dir: str | None = None):
        models_dir = models_dir or C.ARTIFACTS_DIR
        self.model = joblib.load(os.path.join(models_dir, "flat_dtree_portagnostic.joblib"))
        self.le = joblib.load(os.path.join(models_dir, "label_encoder_flat.joblib"))
        with open(os.path.join(models_dir, "feature_list_behavioral.json")) as fh:
            self.features = json.load(fh)
        if hasattr(self.model, "feature_names_in_"):
            del self.model.feature_names_in_

    def predict(self, flow_df: pd.DataFrame) -> np.ndarray:
        return self.le.inverse_transform(self.model.predict(build_matrix(flow_df, self.features)))

    def predict_detailed(self, flow_df: pd.DataFrame) -> pd.DataFrame:
        labels = self.predict(flow_df)
        anom = labels != C.BENIGN_LABEL
        return pd.DataFrame({"is_anomaly": anom,
                             "attack_type": np.where(anom, labels, ""),
                             "label": labels})
