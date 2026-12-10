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
    """Exploratory linear trend projection from monthly historical unit sales."""
    monthly = (df.set_index("Order_Date").resample("MS")["Units_Sold"].sum().reset_index())
    if len(monthly) < 3:
        return pd.DataFrame(columns=["Month", "Forecast_Units"])
    x = pd.Series(range(len(monthly)), dtype=float)
    slope, intercept = __import__("numpy").polyfit(x, monthly["Units_Sold"].astype(float), 1)
    future_x = range(len(monthly), len(monthly) + periods)
    future_dates = pd.date_range(monthly["Order_Date"].max() + pd.offsets.MonthBegin(1), periods=periods, freq="MS")
    values = [max(0, float(intercept + slope * i)) for i in future_x]
    return pd.DataFrame({"Month": future_dates, "Forecast_Units": values})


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
