"""Independent SHAP TreeExplainer module for global and local lead conversion explanations."""

import argparse
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from app.ml.config import ml_config

logger = logging.getLogger(__name__)


def _import_shap():
    try:
        import shap  # type: ignore

        return shap
    except ImportError as exc:
        raise RuntimeError(
            "SHAP library is not installed. Install with `pip install shap` to run explanations."
        ) from exc


class LeadConversionExplainer:
    """
    SHAP TreeExplainer wrapper operating strictly on saved model artifacts.

    Note: SHAP attributions explain how input features shift the model's log-odds output
    relative to the background expectation; they represent statistical associations,
    not causal effects.
    """

    def __init__(
        self,
        model: Any,
        preprocessing_pipeline: Any,
        feature_names: List[str],
        calibrator: Any = None,
    ) -> None:
        shap = _import_shap()
        if model is None or preprocessing_pipeline is None:
            raise ValueError("Both model and preprocessing_pipeline must be provided to LeadConversionExplainer.")

        self.shap = shap
        self.model = model
        self.preprocessing_pipeline = preprocessing_pipeline
        self.feature_names = list(feature_names)
        self.calibrator = calibrator
        try:
            self.explainer = shap.TreeExplainer(self.model)
        except Exception as exc:
            raise RuntimeError(f"Failed to initialize SHAP TreeExplainer: {exc}") from exc

    @classmethod
    def from_saved_model(
        cls,
        version: Optional[str] = None,
        models_dir: Optional[Union[str, Path]] = None,
    ) -> "LeadConversionExplainer":
        """Instantiate explainer directly from persisted artifacts under models/lead_scoring/."""
        from app.ml.model_manager import load_model_artifacts

        artifacts = load_model_artifacts(version=version, models_dir=models_dir)
        feature_names = artifacts["feature_schema"].get("transformed_feature_names", [])
        return cls(
            model=artifacts["model"],
            preprocessing_pipeline=artifacts["preprocessing_pipeline"],
            feature_names=feature_names,
            calibrator=artifacts.get("calibrator"),
        )

    def _extract_shap_matrix(self, X_transformed: np.ndarray) -> Tuple[np.ndarray, float]:
        values = self.explainer.shap_values(X_transformed)
        if isinstance(values, list):
            # Binary classifier list output -> class 1
            shap_arr = np.asarray(values[-1], dtype=float)
        else:
            shap_arr = np.asarray(values, dtype=float)
            if shap_arr.ndim == 3:
                shap_arr = shap_arr[:, :, -1]

        expected_val = self.explainer.expected_value
        if isinstance(expected_val, (list, np.ndarray)):
            base_val = float(np.asarray(expected_val).ravel()[-1])
        else:
            base_val = float(expected_val)
        return shap_arr, base_val

    def compute_global_importance(
        self,
        X_transformed: np.ndarray,
        max_samples: int = 2000,
        random_seed: int = ml_config.random_seed,
    ) -> List[Dict[str, Any]]:
        """Compute global mean(|SHAP|) across a reproducible sample of transformed rows."""
        sample_X = self._sample_matrix(X_transformed, max_samples=max_samples, random_seed=random_seed)
        shap_vals, _ = self._extract_shap_matrix(sample_X)
        mean_abs = np.mean(np.abs(shap_vals), axis=0)

        rows = [
            {"feature": fname, "mean_abs_shap": round(float(val), 6)}
            for fname, val in zip(self.feature_names, mean_abs)
        ]
        rows.sort(key=lambda r: r["mean_abs_shap"], reverse=True)
        return rows

    def save_shap_summary_plots(
        self,
        X_transformed: np.ndarray,
        output_dir: Optional[Union[str, Path]] = None,
        max_samples: int = 2000,
        random_seed: int = ml_config.random_seed,
    ) -> Dict[str, Path]:
        """Save SHAP summary beeswarm and bar importance plots."""
        out_dir = Path(output_dir) if output_dir else ml_config.reports_dir
        out_dir.mkdir(parents=True, exist_ok=True)

        sample_X = self._sample_matrix(X_transformed, max_samples=max_samples, random_seed=random_seed)
        shap_vals, _ = self._extract_shap_matrix(sample_X)

        summary_path = out_dir / "shap_summary.png"
        bar_path = out_dir / "shap_bar_importance.png"

        plt.figure()
        self.shap.summary_plot(
            shap_vals,
            sample_X,
            feature_names=self.feature_names,
            max_display=20,
            show=False,
        )
        plt.tight_layout()
        plt.savefig(summary_path, dpi=150, bbox_inches="tight")
        plt.close()

        plt.figure()
        self.shap.summary_plot(
            shap_vals,
            sample_X,
            feature_names=self.feature_names,
            plot_type="bar",
            max_display=20,
            show=False,
        )
        plt.tight_layout()
        plt.savefig(bar_path, dpi=150, bbox_inches="tight")
        plt.close()

        return {"shap_summary": summary_path, "shap_bar": bar_path}

    def explain_instance(
        self,
        record: Union[Dict[str, Any], pd.DataFrame],
        top_k: int = 8,
    ) -> Dict[str, Any]:
        """
        Generate a structured local SHAP explanation for a single lead record.
        """
        df = record.copy() if isinstance(record, pd.DataFrame) else pd.DataFrame([record])
        if len(df) != 1:
            raise ValueError(f"explain_instance expects exactly 1 row, received {len(df)}.")

        X_trans = self.preprocessing_pipeline.transform(df)
        raw_prob = float(self.model.predict_proba(X_trans)[0, 1])
        final_prob = (
            float(self.calibrator.predict_proba([raw_prob])[0])
            if self.calibrator is not None
            else raw_prob
        )

        shap_vals, base_val = self._extract_shap_matrix(X_trans)
        row_shap = shap_vals[0]
        row_vals = X_trans[0]

        contributions = []
        for fname, sval, fval in zip(self.feature_names, row_shap, row_vals):
            contributions.append(
                {
                    "feature": fname,
                    "feature_value": round(float(fval), 4),
                    "shap_value": round(float(sval), 6),
                    "direction": "positive" if sval >= 0 else "negative",
                }
            )

        positives = sorted(
            [c for c in contributions if c["shap_value"] > 0],
            key=lambda c: c["shap_value"],
            reverse=True,
        )[:top_k]
        negatives = sorted(
            [c for c in contributions if c["shap_value"] < 0],
            key=lambda c: c["shap_value"],
        )[:top_k]
        top_overall = sorted(contributions, key=lambda c: abs(c["shap_value"]), reverse=True)[:top_k]

        return {
            "predicted_probability": round(final_prob, 6),
            "uncalibrated_probability": round(raw_prob, 6),
            "base_value_log_odds": round(base_val, 6),
            "top_contributing_features": top_overall,
            "positive_contributors": positives,
            "negative_contributors": negatives,
            "causal_disclaimer": "SHAP attributions reflect statistical model associations, not causal effects.",
        }

    @staticmethod
    def _sample_matrix(X: np.ndarray, max_samples: int, random_seed: int) -> np.ndarray:
        if len(X) <= max_samples:
            return X
        rng = np.random.default_rng(random_seed)
        idx = rng.choice(len(X), size=max_samples, replace=False)
        return X[idx]


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    parser = argparse.ArgumentParser(description="Generate SHAP explanation for a sample lead.")
    parser.add_argument("--version", type=str, default=None, help="Saved model version")
    parser.add_argument("--dataset-path", type=str, default=None, help="Optional Lead.parquet path")
    parser.add_argument("--row-index", type=int, default=0, help="Row index from test split to explain")
    args = parser.parse_args()

    from app.ml.data_loader import load_lead_dataset
    from app.ml.train import chronological_split

    explainer = LeadConversionExplainer.from_saved_model(version=args.version)
    df = load_lead_dataset(args.dataset_path)
    test_df = chronological_split(df)["test"]
    sample = test_df.iloc[[args.row_index]]
    explanation = explainer.explain_instance(sample, top_k=6)
    print(json.dumps(explanation, indent=2))


if __name__ == "__main__":
    main()
