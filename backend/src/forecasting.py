import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from data_quality import sales_warnings
from sales_diagnosis import sales_months


HORIZON = 3


def train(values, model, seasonal):
    if model == "naive":
        return np.repeat(values[-1], HORIZON)
    if np.ptp(values) == 0:
        return np.repeat(values[-1], HORIZON)
    fitted = ExponentialSmoothing(
        values,
        trend="add",
        seasonal="add" if seasonal else None,
        seasonal_periods=12 if seasonal else None,
        initialization_method="estimated",
    ).fit()
    predictions = np.asarray(fitted.forecast(HORIZON))
    if not np.isfinite(predictions).all():
        raise ValueError("Le lissage exponentiel a produit une prévision invalide.")
    return predictions


def forecast(frame):
    monthly = sales_months(frame).groupby("month")["Chiffre_Affaires"].sum()
    if len(monthly) < 12:
        raise ValueError("La prévision nécessite au moins douze mois consécutifs de ventes.")
    periods = pd.PeriodIndex(monthly.index, freq="M")
    expected = pd.period_range(periods[0], periods[-1], freq="M")
    if len(expected) != len(periods):
        raise ValueError("L’historique est incomplet. Mois manquants : " + ", ".join(map(str, expected.difference(periods))))
    values = monthly.to_numpy(dtype=float)
    seasonal = len(values) >= 32
    earliest = 24 if seasonal else 8
    first_origin = max(earliest, len(values) - 24)
    metrics, residuals, predictions = {}, {}, {}
    warnings = sales_warnings(frame, ["Date", "Chiffre_Affaires"])
    for model in ("naive", "holt_winters"):
        errors = [[] for _ in range(HORIZON)]
        try:
            for origin in range(first_origin, len(values)):
                estimate = train(values[:origin], model, seasonal)
                for step, actual in enumerate(values[origin:origin + HORIZON]):
                    errors[step].append(float(actual - estimate[step]))
            predictions[model] = train(values, model, seasonal)
        except (ValueError, FloatingPointError, RuntimeError, np.linalg.LinAlgError):
            if model == "naive":
                raise
            warnings.append("Le lissage exponentiel n’a pas pu être ajusté. La prévision naïve reste disponible.")
            continue
        flat = np.concatenate(errors)
        metrics[model] = {
            "mae": float(np.mean(np.abs(flat))),
            "rmse": float(np.sqrt(np.mean(flat ** 2))),
            "count": len(flat),
        }
        residuals[model] = errors

    selected = min(metrics, key=lambda model: (metrics[model]["mae"], model != "naive"))
    projected = []
    for step, value in enumerate(predictions[selected]):
        errors = residuals[selected][step]
        lower, upper = None, None
        if len(errors) >= 10:
            low_error, high_error = np.quantile(errors, [.05, .95])
            lower, upper = round(float(value + low_error), 2), round(float(value + high_error), 2)
        projected.append({
            "month": str(periods[-1] + step + 1), "amount": round(float(value), 2),
            "lower": lower, "upper": upper, "residual_count": len(errors),
        })
    return {
        "model": selected, "seasonal": seasonal and selected == "holt_winters", "metrics": metrics,
        "history": [{"month": str(month), "amount": round(float(value), 2)} for month, value in monthly.items()],
        "forecast": projected, "confidence": .90, "warnings": warnings,
    }
