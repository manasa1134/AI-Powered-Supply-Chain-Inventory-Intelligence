from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from analytics import load_data, calculate_kpis, supplier_summary, monthly_demand_forecast


def test_dataset_and_kpis():
    df = load_data(str(Path(__file__).resolve().parent / "supply_chain_inventory.xlsx"))
    assert len(df) == 15000
    assert calculate_kpis(df)["units_sold"] == 2222508
    assert round(calculate_kpis(df)["revenue"]) == 3076312144
    assert round(calculate_kpis(df)["profit"]) == 612924204


def test_supplier_summary():
    df = load_data(str(Path(__file__).resolve().parent / "supply_chain_inventory.xlsx"))
    summary = supplier_summary(df)
    assert len(summary) == 5
    assert summary.iloc[0]["Supplier_Name"] == "Supplier E"


def test_forecast():
    df = load_data(str(Path(__file__).resolve().parents[1] / "data" / "supply_chain_inventory.xlsx"))
    forecast = monthly_demand_forecast(df, 6)
    assert len(forecast) == 6
    assert (forecast["Forecast_Units"] >= 0).all()
    assert "Forecast_Method" in forecast.columns
    assert forecast["Forecast_Method"].notna().all()
