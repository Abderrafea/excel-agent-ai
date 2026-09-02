import numpy as np
import pandas as pd
import pytest

from forecasting import forecast


def sales(values):
    return pd.DataFrame({
        "Date": pd.date_range("2022-01-01", periods=len(values), freq="MS"),
        "Chiffre_Affaires": values,
    })


def test_constant_sales_choose_naive_and_report_empirical_bounds():
    result = forecast(sales([25] * 24))
    assert result["model"] == "naive"
    assert result["metrics"]["naive"]["mae"] == 0
    assert [(p["amount"], p["lower"], p["upper"]) for p in result["forecast"]] == [(25, 25, 25)] * 3


def test_simple_trend_predicts_three_future_months():
    result = forecast(sales(np.arange(12) * 10 + 50))
    assert result["model"] == "holt_winters"
    assert result["forecast"][0]["month"] == "2023-01"
    assert result["forecast"][0]["amount"] == pytest.approx(170, abs=.05)
    assert result["forecast"][0]["lower"] is None


def test_seasonality_and_gaps():
    result = forecast(sales(list(range(10, 22)) * 3))
    assert result["model"] == "holt_winters"
    assert result["seasonal"]
    with pytest.raises(ValueError, match="douze"):
        forecast(sales([3] * 11))
    with pytest.raises(ValueError, match="incomplet"):
        forecast(sales([3] * 15).drop(index=3))
