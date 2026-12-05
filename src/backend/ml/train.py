
from __future__ import annotations

import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.base import clone

from ..uncertainty.conformal import SplitConformalRegressor


NUM = [
    "face_value",
    "coupon_rate",
    "time_to_maturity_years",
    "benchmark_yield",
    "credit_spread",
    "days_since_last_trade",
    "frequency",
]

CAT = [
    "rating",
    "sector",
    "liquidity_group",
    "currency",
    "seniority",
]


def _basic_metrics(y_true, pred):
    y = np.asarray(y_true, dtype=float)
    p = np.asarray(pred, dtype=float)

    return {
        "count": int(len(y)),
        "mae": float(mean_absolute_error(y, p)),
        "rmse": float(np.sqrt(mean_squared_error(y, p))),
        "r2": (
            float(r2_score(y, p))
            if len(y) > 1 and np.var(y) > 0
            else None
        ),
    }


def _chronological_split(frame):
    """
    Sort observations by date and split chronologically.

    65% training
    17% calibration
    18% testing

    Later observations are never placed in earlier partitions.
    """
    ordered = (
        frame.sort_values("as_of_date", kind="mergesort")
        .reset_index(drop=True)
    )

    n = len(ordered)

    i1 = int(n * 0.65)
    i2 = int(n * 0.82)

    train = ordered.iloc[:i1].copy()
    calibration = ordered.iloc[i1:i2].copy()
    test = ordered.iloc[i2:].copy()

    if min(len(train), len(calibration), len(test)) == 0:
        raise ValueError(
            "Chronological train/calibration/test split is empty"
        )

    return train, calibration, test


class ValuationModel:

    def __init__(self):
        self.pipeline = None
        self.num_features = list(NUM)
        self.cat_features = list(CAT)
        self.calibrator = SplitConformalRegressor()
        self.model_name = "untrained"
        self.metrics = {}
        self.use_dcf = False

    def fit(self, df, source_type=None):

        frame = df.copy()

        if source_type is not None:
            frame = frame[
                frame.get(
                    "source_type",
                    pd.Series("UNKNOWN", index=frame.index),
                ).astype(str).str.upper()
                == str(source_type).upper()
            ].copy()

        frame["as_of_date"] = pd.to_datetime(
            frame["as_of_date"],
            errors="coerce",
        )

        frame = frame.dropna(
            subset=["as_of_date", "price", "face_value"]
        )

        frame = frame.sort_values(
            "as_of_date",
            kind="mergesort",
        ).reset_index(drop=True)

        has_dcf_inputs = (
            "benchmark_yield" in frame.columns
            and "credit_spread" in frame.columns
            and frame[
                ["benchmark_yield", "credit_spread"]
            ].notna().all().all()
        )

        for col in NUM:
            if col not in frame:
                frame[col] = np.nan

        for col in CAT:
            if col not in frame:
                frame[col] = "UNKNOWN"

            frame[col] = (
                frame[col]
                .fillna("UNKNOWN")
                .astype(str)
            )

        # Exclude numeric features that are entirely missing.
        self.num_features = [
            col for col in NUM
            if frame[col].notna().any()
        ]

        self.cat_features = list(CAT)

        feature_columns = (
            self.num_features + self.cat_features
        )

        n = len(frame)

        if n < 60:
            label = (
                f" for source_type={source_type}"
                if source_type else ""
            )

            raise ValueError(
                f"At least 60 valid observations are required"
                f"{label}; received {n}"
            )

        train, cal, test = _chronological_split(frame)

        # Preprocessing is fitted only on training data.
        pre = ColumnTransformer([
            (
                "num",
                Pipeline([
                    ("imp", SimpleImputer(strategy="median")),
                    ("scale", StandardScaler()),
                ]),
                self.num_features,
            ),
            (
                "cat",
                Pipeline([
                    (
                        "imp",
                        SimpleImputer(strategy="most_frequent"),
                    ),
                    (
                        "ohe",
                        OneHotEncoder(handle_unknown="ignore"),
                    ),
                ]),
                self.cat_features,
            ),
        ])

        candidates = {
            "Linear Regression": LinearRegression(),

            "Random Forest": RandomForestRegressor(
                n_estimators=120,
                min_samples_leaf=2,
                max_features=0.9,
                random_state=42,
                n_jobs=-1,
            ),

            "Gradient Boosting": GradientBoostingRegressor(
                n_estimators=100,
                max_depth=2,
                learning_rate=0.04,
                loss="huber",
                random_state=42,
            ),
        }

        Xtr = train[feature_columns]
        ytr = train.price.astype(float)

        Xcal = cal[feature_columns]
        ycal = cal.price.astype(float)

        Xtest = test[feature_columns]
        ytest = test.price.astype(float)

        fitted = {}
        reports = {}

        best_pipe = None
        best_mae = float("inf")
        best_name = None

        # Train candidate models and evaluate on calibration data.
        for name, estimator in candidates.items():

            pipe = Pipeline([
                ("pre", clone(pre)),
                ("model", estimator),
            ])

            pipe.fit(Xtr, ytr)

            fitted[name] = pipe

            start = time.perf_counter()

            cal_pred = pipe.predict(Xcal)

            cal_latency_ms = (
                (time.perf_counter() - start)
                * 1000
                / max(1, len(Xcal))
            )

            mae = mean_absolute_error(ycal, cal_pred)

            reports[name] = {
                "calibration_mae": float(mae),
                "calibration_rmse": float(
                    np.sqrt(mean_squared_error(ycal, cal_pred))
                ),
                "calibration_inference_latency_ms_per_row": float(
                    cal_latency_ms
                ),
            }

            if mae < best_mae:
                best_pipe = pipe
                best_mae = float(mae)
                best_name = name

        # Evaluate DCF baseline on calibration data.
        dcf_cal = self._dcf_frame(cal)

        dcf_available = (
            has_dcf_inputs
            and np.isfinite(dcf_cal).all()
        )

        dcf_mae = (
            mean_absolute_error(ycal, dcf_cal)
            if dcf_available
            else None
        )

        reports["DCF baseline"] = {
            "calibration_mae": (
                float(dcf_mae)
                if dcf_available
                else None
            ),
            "eligible": bool(dcf_available),
        }

        # Select model using calibration MAE only.
        # Test data is not used for model selection.
        if dcf_available and dcf_mae < best_mae:

            self.pipeline = best_pipe
            self.use_dcf = True
            self.model_name = "DCF baseline"
            selected_cal = dcf_cal

        else:

            self.pipeline = best_pipe
            self.use_dcf = False
            self.model_name = best_name
            selected_cal = best_pipe.predict(Xcal)

        # Calibrate normalized residuals using face value.
        cal_scale = cal.face_value.to_numpy(dtype=float)

        self.calibrator.calibrate(
            ycal.to_numpy(dtype=float) / cal_scale,
            np.asarray(selected_cal, dtype=float) / cal_scale,
        )

        # Independent test evaluation.
        test_scale = test.face_value.to_numpy(dtype=float)

        test_predictions = {}

        for name, pipe in fitted.items():

            pred = pipe.predict(Xtest)

            test_predictions[name] = pred

            reports[name]["test_metrics"] = _basic_metrics(
                ytest,
                pred,
            )

        if dcf_available:

            dcf_test = self._dcf_frame(test)

            if np.isfinite(dcf_test).all():

                test_predictions["DCF baseline"] = dcf_test

                reports["DCF baseline"]["test_metrics"] = (
                    _basic_metrics(ytest, dcf_test)
                )

        selected_pred = (
            self._dcf_frame(test)
            if self.use_dcf
            else self.pipeline.predict(Xtest)
        )

        if not np.isfinite(selected_pred).all():
            raise ValueError(
                "Selected model produced non-finite test predictions"
            )

        # Evaluate uncertainty coverage.
        coverage = {}

        for alpha in (0.2, 0.1, 0.05):

            q = self.calibrator.quantile(alpha) * test_scale

            widths = 2 * q

            coverage[str(int((1 - alpha) * 100))] = {
                "nominal": 1 - alpha,

                "empirical": float(np.mean(
                    (ytest.to_numpy() >= selected_pred - q)
                    & (ytest.to_numpy() <= selected_pred + q)
                )),

                "mean_width": float(np.mean(widths)),
                "median_width": float(np.median(widths)),
            }

        group_metrics = self._group_metrics(
            test,
            ytest.to_numpy(),
            selected_pred,
        )

        self.metrics = {
            "selected_model": self.model_name,
            "model_comparison": reports,

            "test_mae": float(
                mean_absolute_error(ytest, selected_pred)
            ),

            "test_rmse": float(
                np.sqrt(mean_squared_error(ytest, selected_pred))
            ),

            "test_r2": (
                float(r2_score(ytest, selected_pred))
                if len(test) > 1 and np.var(ytest) > 0
                else None
            ),

            "test_coverage": coverage,
            "group_metrics": group_metrics,

            "train_records": int(len(train)),
            "calibration_records": int(len(cal)),
            "test_records": int(len(test)),

            "test_period_start": str(
                test.as_of_date.min().date()
            ),

            "test_period_end": str(
                test.as_of_date.max().date()
            ),

            "selection_metric": (
                "calibration MAE; test set is held out"
            ),

            "dataset_source_counts": {
                str(k): int(v)
                for k, v in frame.get(
                    "source_type",
                    pd.Series("UNKNOWN", index=frame.index),
                ).value_counts().items()
            },

            "trained_source_type": (
                str(source_type)
                if source_type
                else "ALL"
            ),

            "calibration_method": (
                "Normalized split conformal absolute residuals "
                "(scaled by face value)"
            ),
        }

        return self

    def save(self, path):

        path = Path(path)

        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        joblib.dump(self, path)

    @staticmethod
    def load(path):
        return joblib.load(path)

    def _group_metrics(
        self,
        test,
        y_true,
        predictions,
    ):

        result = {}

        dimensions = {
            "credit_rating": (
                test["rating"]
                .fillna("UNKNOWN")
                .astype(str)
            ),

            "liquidity_group": (
                test.get(
                    "liquidity_group",
                    pd.Series("UNKNOWN", index=test.index),
                )
                .fillna("UNKNOWN")
                .astype(str)
            ),

            "maturity_group": (
                test.get(
                    "maturity_group",
                    pd.Series("UNKNOWN", index=test.index),
                )
                .fillna("UNKNOWN")
                .astype(str)
            ),

            "time_period": (
                pd.to_datetime(
                    test["as_of_date"],
                    errors="coerce",
                )
                .dt.to_period("Y")
                .astype(str)
            ),
        }

        scale = test.face_value.to_numpy(dtype=float)

        for dimension, labels in dimensions.items():

            result[dimension] = {}

            for label in sorted(labels.unique()):

                mask = labels.to_numpy() == label

                y = np.asarray(y_true)[mask]
                p = np.asarray(predictions)[mask]
                s = scale[mask]

                entry = _basic_metrics(y, p)

                entry["status"] = (
                    "ok"
                    if len(y) >= 10
                    else "small_sample"
                )

                entry["coverage"] = {}

                for alpha in (0.2, 0.1, 0.05):

                    q = self.calibrator.quantile(alpha) * s

                    entry["coverage"][
                        str(int((1 - alpha) * 100))
                    ] = {
                        "nominal": 1 - alpha,

                        "empirical": float(np.mean(
                            (y >= p - q)
                            & (y <= p + q)
                        )),

                        "mean_width": float(np.mean(2 * q)),
                        "median_width": float(np.median(2 * q)),
                    }

                result[dimension][str(label)] = entry

        result["interpretation"] = (
            "Group metrics evaluate the global conformal interval "
            "within each test subgroup; they are not group-conditional "
            "conformal guarantees. Small groups are flagged."
        )

        return result

    def _dcf_frame(self, frame):

        from ..valuation.dcf import dcf_price

        out = []

        for row in frame.to_dict("records"):

            maturity = pd.to_datetime(
                row["maturity_date"]
            ).date()

            asof = pd.to_datetime(
                row["as_of_date"]
            ).date()

            benchmark = row.get("benchmark_yield")
            spread = row.get("credit_spread")

            if (
                benchmark is None
                or spread is None
                or pd.isna(benchmark)
                or pd.isna(spread)
            ):

                out.append(float("nan"))
                continue

            out.append(
                dcf_price(
                    float(row["face_value"]),
                    float(row["coupon_rate"]),
                    maturity,
                    asof,
                    float(benchmark),
                    float(spread),
                    int(row.get("frequency", 2)),
                )
            )

        return np.asarray(out, dtype=float)

    def predict(self, row):

        if self.model_name == "untrained":
            raise RuntimeError("Train model first")

        if self.use_dcf:
            return float(
                self._dcf_frame(pd.DataFrame([row]))[0]
            )

        x = pd.DataFrame([row])

        for col in self.num_features + self.cat_features:

            if col not in x:

                x[col] = (
                    np.nan
                    if col in self.num_features
                    else "UNKNOWN"
                )

        return float(
            self.pipeline.predict(
                x[self.num_features + self.cat_features]
            )[0]
        )

    def predict_ml(self, row):

        if self.pipeline is None:
            raise RuntimeError("ML model is not trained")

        x = pd.DataFrame([row])

        for col in self.num_features + self.cat_features:

            if col not in x:

                x[col] = (
                    np.nan
                    if col in self.num_features
                    else "UNKNOWN"
                )

        return float(
            self.pipeline.predict(
                x[self.num_features + self.cat_features]
            )[0]
        )

    def intervals(self, prediction, scale=1.0):

        if scale <= 0:
            raise ValueError("scale must be positive")

        return {
            str(int((1 - alpha) * 100)): tuple(
                value * scale
                for value in self.calibrator.interval(
                    prediction / scale,
                    alpha,
                )
            )
            for alpha in (0.2, 0.1, 0.05)
        }
