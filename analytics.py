from __future__ import annotations
import pandas as pd

DATA_FILE = "data/supply_chain_inventory.xlsx"
SHEET_NAME = "supply_chain_inventory_dataset_"


def load_data(path: str = DATA_FILE) -> pd.DataFrame:
    df = pd.read_excel(path, sheet_name=SHEET_NAME)
    df.columns = [str(c).strip() for c in df.columns]
    # Preserve the source spelling but provide a consistent internal alias.
    if "Delivary_Status" in df.columns and "Delivery_Status" not in df.columns:
        df = df.rename(columns={"Delivary_Status": "Delivery_Status"})
    for col in ["Order_Date", "Delivery_Date"]:
        df[col] = pd.to_datetime(df[col], errors="coerce")
    numeric = ["Stock_Quantity", "Reorder_Level", "Units_Sold", "Purchase_Cost", "Selling_Price", "Shipping_Time_Days", "Revenue", "Total_Profit"]
    for col in numeric:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def filter_data(df: pd.DataFrame, start_date=None, end_date=None, categories=None, suppliers=None, warehouses=None) -> pd.DataFrame:
    out = df.copy()
    if start_date is not None:
        out = out[out["Order_Date"].dt.date >= pd.Timestamp(start_date).date()]
    if end_date is not None:
        out = out[out["Order_Date"].dt.date <= pd.Timestamp(end_date).date()]
    if categories:
        out = out[out["Category"].isin(categories)]
    if suppliers:
        out = out[out["Supplier_Name"].isin(suppliers)]
    if warehouses:
        out = out[out["Warehouse_Location"].isin(warehouses)]
    return out


def calculate_kpis(df: pd.DataFrame) -> dict:
    return {
        "records": int(len(df)),
        "units_sold": int(df["Units_Sold"].sum()),
        "revenue": float(df["Revenue"].sum()),
        "profit": float(df["Total_Profit"].sum()),
        "avg_shipping_days": float(df["Shipping_Time_Days"].mean()) if len(df) else 0.0,
        "out_of_stock": int((df["Inventory_Status"] == "Out of Stock").sum()),
        "understock": int((df["Inventory_Status"] == "Understock").sum()),
        "overstock": int((df["Inventory_Status"] == "Overstock").sum()),
        "delayed": int((df["Delivery_Status"] == "Delayed").sum()),
        "delay_rate": float((df["Delivery_Status"] == "Delayed").mean() * 100) if len(df) else 0.0,
    }


def supplier_summary(df: pd.DataFrame) -> pd.DataFrame:
    return (df.groupby("Supplier_Name", as_index=False)
            .agg(Orders=("Product_ID", "count"), Average_Shipping_Days=("Shipping_Time_Days", "mean"),
                 Delayed_Orders=("Delivery_Status", lambda s: (s == "Delayed").sum()),
                 Revenue=("Revenue", "sum"), Profit=("Total_Profit", "sum"))
            .assign(Delay_Rate=lambda x: x["Delayed_Orders"] / x["Orders"] * 100)
            .sort_values("Delay_Rate", ascending=False))


def inventory_summary(df: pd.DataFrame) -> pd.DataFrame:
    return (df.groupby(["Product_Name", "Category"], as_index=False)
            .agg(Avg_Stock=("Stock_Quantity", "mean"), Avg_Reorder_Level=("Reorder_Level", "mean"),
                 Units_Sold=("Units_Sold", "sum"), Revenue=("Revenue", "sum"), Profit=("Total_Profit", "sum"),
                 Out_Of_Stock_Records=("Inventory_Status", lambda s: (s == "Out of Stock").sum()),
                 Understock_Records=("Inventory_Status", lambda s: (s == "Understock").sum())))


def monthly_demand_forecast(df: pd.DataFrame, periods: int = 6) -> pd.DataFrame:
    """
    Seasonal demand estimate.
    With at least 12 months, reuse the matching months from the previous year
    and adjust them by the recent six-month level change (capped to +/- 30%).
    Shorter histories fall back to a simple linear trend and are labelled clearly.
    """
    monthly = (df.dropna(subset=["Order_Date"])
                 .set_index("Order_Date")["Units_Sold"]
                 .resample("MS").sum()
                 .asfreq("MS", fill_value=0)
                 .astype(float))
    if len(monthly) < 3 or periods < 1:
        return pd.DataFrame(columns=["Month", "Forecast_Units", "Forecast_Method"])

    future_dates = pd.date_range(
        monthly.index.max() + pd.offsets.MonthBegin(1),
        periods=periods, freq="MS"
    )

    if len(monthly) >= 12 and periods <= 12:
        recent = monthly.iloc[-6:]
        previous = monthly.iloc[-12:-6]
        recent_mean = float(recent.mean())
        previous_mean = float(previous.mean())
        growth = recent_mean / previous_mean if previous_mean > 0 else 1.0
        growth = min(1.30, max(0.70, growth))
        seasonal_base = monthly.iloc[-12:].to_numpy(dtype=float)
        values = [max(0.0, float(seasonal_base[i % 12] * growth)) for i in range(periods)]
        method = "Seasonal baseline + recent trend adjustment"
    else:
        import numpy as np
        x = np.arange(len(monthly), dtype=float)
        slope, intercept = np.polyfit(x, monthly.to_numpy(dtype=float), 1)
        future_x = range(len(monthly), len(monthly) + periods)
        values = [max(0.0, float(intercept + slope * i)) for i in future_x]
        method = "Linear trend fallback (limited history)"

    return pd.DataFrame({
        "Month": future_dates,
        "Forecast_Units": values,
        "Forecast_Method": method
    })


def improvement_recommendations(df: pd.DataFrame) -> pd.DataFrame:
    """Create transparent, rule-based actions from the currently filtered data."""
    k = calculate_kpis(df)
    actions = []

    if k["out_of_stock"] > 0:
        actions.append({
            "Priority": "High",
            "Area": "Stock availability",
            "Finding": f'{k["out_of_stock"]:,} out-of-stock records in the selected data.',
            "Recommended action": "Review affected SKUs first; confirm replenishment quantities and supplier lead times before placing orders."
        })
    if k["understock"] > 0:
        actions.append({
            "Priority": "High",
            "Area": "Reorder planning",
            "Finding": f'{k["understock"]:,} understock records in the selected data.',
            "Recommended action": "Review reorder points for understocked items and prioritize products with the largest gap to their reorder level."
        })
    if k["overstock"] > 0:
        actions.append({
            "Priority": "Medium",
            "Area": "Excess inventory",
            "Finding": f'{k["overstock"]:,} overstock records in the selected data.',
            "Recommended action": "Review slow-moving and excess-stock items before replenishing; consider stock transfers where warehouse demand supports them."
        })

    suppliers = supplier_summary(df)
    if not suppliers.empty:
        worst = suppliers.iloc[0]
        priority = "High" if float(worst["Delay_Rate"]) >= 20 else "Medium"
        actions.append({
            "Priority": priority,
            "Area": "Supplier reliability",
            "Finding": f'{worst["Supplier_Name"]} has the highest delay rate ({worst["Delay_Rate"]:.1f}%) across {int(worst["Orders"]):,} orders.',
            "Recommended action": "Review the supplier's delayed orders, discuss root causes and agree measurable delivery follow-up actions."
        })

    if k["delay_rate"] > 0:
        actions.append({
            "Priority": "Medium",
            "Area": "Delivery performance",
            "Finding": f'{k["delayed"]:,} delayed records ({k["delay_rate"]:.1f}% of selected records).',
            "Recommended action": "Track delay rate by supplier and warehouse each month; investigate recurring patterns before changing supplier allocation."
        })

    if not actions:
        actions.append({
            "Priority": "Low",
            "Area": "Continuous monitoring",
            "Finding": "No stockout, understock, overstock or delayed-delivery records were found in the current selection.",
            "Recommended action": "Continue monitoring inventory status, demand trends and supplier delivery performance as new data becomes available."
        })

    return pd.DataFrame(actions)


def build_business_context(df: pd.DataFrame) -> dict:
    k = calculate_kpis(df)
    supplier = supplier_summary(df)
    product = inventory_summary(df).sort_values("Profit", ascending=False)
    return {
        "kpis": k,
        "highest_delay_supplier": supplier.iloc[0].to_dict() if len(supplier) else {},
        "top_profit_products": product[["Product_Name", "Profit", "Units_Sold"]].head(5).to_dict("records"),
        "top_sales_products": (df.groupby("Product_Name", as_index=False)
                               .agg(Revenue=("Revenue", "sum"), Units_Sold=("Units_Sold", "sum"))
                               .sort_values("Revenue", ascending=False)
                               .head(5).to_dict("records")),
        "top_delay_suppliers": supplier.head(5)[["Supplier_Name", "Delay_Rate", "Delayed_Orders", "Orders"]].to_dict("records"),
        "inventory_status_counts": df["Inventory_Status"].value_counts().to_dict(),
        "movement_counts": df["Movement"].value_counts().to_dict(),
        "warehouse_delay_counts": df.groupby("Warehouse_Location")["Delivery_Status"].apply(lambda s: int((s == "Delayed").sum())).to_dict(),
    }
