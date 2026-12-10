from pathlib import Path
import sys
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from analytics import load_data, filter_data, calculate_kpis, supplier_summary, inventory_summary, monthly_demand_forecast
from ai_assistant import answer_question, generate_insights

st.set_page_config(page_title="Supply Chain Inventory Intelligence", page_icon="📦", layout="wide")
st.markdown("""<style>
.block-container{padding-top:1.5rem;padding-bottom:2rem}
[data-testid="stMetric"]{background:linear-gradient(135deg,#14243a,#1d3552);padding:16px;border-radius:12px;border:1px solid #35506d}
[data-testid="stMetricLabel"], [data-testid="stMetricValue"]{color:#f4f7fb}
</style>""", unsafe_allow_html=True)

@st.cache_data
def get_data():
    return load_data(str(ROOT / "supply_chain_inventory.xlsx"))

st.title("📦 Supply Chain & Inventory Intelligence")
st.caption("Interactive analytics • Inventory risk monitoring • Supplier insights • Optional Gemini GenAI copilot")
try:
    raw = get_data()
except Exception as exc:
    st.error(f"Could not load the Excel dataset: {exc}")
    st.stop()

with st.sidebar:
    st.header("Dashboard filters")
    min_date, max_date = raw.Order_Date.min().date(), raw.Order_Date.max().date()
    date_range = st.date_input("Order date range", value=(min_date, max_date), min_value=min_date, max_value=max_date)
    categories = st.multiselect("Category", sorted(raw.Category.dropna().unique()))
    suppliers = st.multiselect("Supplier", sorted(raw.Supplier_Name.dropna().unique()))
    warehouses = st.multiselect("Warehouse", sorted(raw.Warehouse_Location.dropna().unique()))
    st.divider()
    st.subheader("GenAI configuration")
    try:
        api_key = st.secrets.get("GEMINI_API_KEY", "")
    except Exception:
        api_key = ""
    if api_key:
        st.success("Gemini GenAI is configured.")
    else:
        st.info("Add GEMINI_API_KEY in Manage app → Settings → Secrets to enable free-form GenAI. Dataset-based answers work without a key.")

if isinstance(date_range, tuple) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date, end_date = min_date, max_date
filtered = filter_data(raw, start_date, end_date, categories, suppliers, warehouses)
if filtered.empty:
    st.warning("No records match these filters. Change the selections in the sidebar.")
    st.stop()
k = calculate_kpis(filtered)

m1,m2,m3,m4,m5 = st.columns(5)
m1.metric("Total Revenue", f"₹{k['revenue']/1e7:,.2f} Cr")
m2.metric("Total Profit", f"₹{k['profit']/1e7:,.2f} Cr")
m3.metric("Units Sold", f"{k['units_sold']:,}")
m4.metric("Delayed Deliveries", f"{k['delayed']:,}", f"{k['delay_rate']:.1f}%")
m5.metric("Avg. Shipping", f"{k['avg_shipping_days']:.2f} days")
st.caption(f"Showing {k['records']:,} records from {start_date} to {end_date}.")

tabs = st.tabs(["Overview", "Inventory Intelligence", "Supplier & Delivery", "Demand Outlook", "AI Supply Chain Copilot", "Data Preview"])
with tabs[0]:
    c1,c2 = st.columns(2)
    monthly = filtered.set_index("Order_Date").resample("MS").agg(Revenue=("Revenue","sum"), Profit=("Total_Profit","sum")).reset_index()
    with c1:
        st.subheader("Monthly revenue and profit")
        fig = px.line(monthly, x="Order_Date", y=["Revenue","Profit"], markers=True, labels={"value":"Amount (₹)","Order_Date":"Month","variable":"Metric"})
        st.plotly_chart(fig, use_container_width=True)
    with c2:
        st.subheader("Inventory status")
        inv = filtered.Inventory_Status.value_counts().rename_axis("Status").reset_index(name="Records")
        st.plotly_chart(px.pie(inv, names="Status", values="Records", hole=.48), use_container_width=True)
    c3,c4 = st.columns(2)
    with c3:
        st.subheader("Top products by units sold")
        top = filtered.groupby("Product_Name",as_index=False).Units_Sold.sum().nlargest(10,"Units_Sold")
        st.plotly_chart(px.bar(top.sort_values("Units_Sold"),x="Units_Sold",y="Product_Name",orientation="h"),use_container_width=True)
    with c4:
        st.subheader("Warehouse delivery status")
        wh = filtered.groupby(["Warehouse_Location","Delivery_Status"]).size().reset_index(name="Orders")
        st.plotly_chart(px.bar(wh,x="Warehouse_Location",y="Orders",color="Delivery_Status",barmode="group"),use_container_width=True)

with tabs[1]:
    st.subheader("Inventory risk and replenishment")
    st.write("Records below are flagged from the dataset's existing inventory status and stock/reorder fields.")
    inv = inventory_summary(filtered)
    risk = filtered[filtered.Inventory_Status.isin(["Out of Stock","Understock"])].copy()
    risk["Suggested_Reorder_Units"] = (risk.Reorder_Level - risk.Stock_Quantity).clip(lower=0)
    a,b,c = st.columns(3)
    a.metric("Out of stock", f"{k['out_of_stock']:,}")
    b.metric("Understock", f"{k['understock']:,}")
    c.metric("Overstock", f"{k['overstock']:,}")
    st.markdown("**Reorder priority list**")
    st.dataframe(risk[["Product_ID","Product_Name","Category","Supplier_Name","Warehouse_Location","Stock_Quantity","Reorder_Level","Suggested_Reorder_Units","Inventory_Status"]].sort_values(["Inventory_Status","Suggested_Reorder_Units"],ascending=[True,False]),use_container_width=True,hide_index=True)
    st.download_button("Download filtered reorder list",risk.to_csv(index=False).encode("utf-8"),"inventory_reorder_priority.csv","text/csv")

with tabs[2]:
    st.subheader("Supplier performance")
    ss = supplier_summary(filtered)
    c1,c2 = st.columns(2)
    with c1:
        delay_fig = px.bar(
            ss.sort_values("Delay_Rate"),
            x="Delay_Rate", y="Supplier_Name", orientation="h",
            text="Delay_Rate",
            labels={"Delay_Rate":"Delayed orders (%)","Supplier_Name":"Supplier"}
        )
        delay_fig.update_traces(
            texttemplate="%{x:.1f}%", textposition="outside",
            cliponaxis=False, marker_color="#2878C8"
        )
        delay_fig.update_layout(
            xaxis_title="Delayed orders (%)", yaxis_title="",
            margin=dict(l=10,r=45,t=20,b=10)
        )
        st.plotly_chart(delay_fig,use_container_width=True)

    with c2:
        shipping_fig = px.bar(
            ss.sort_values("Average_Shipping_Days"),
            x="Average_Shipping_Days", y="Supplier_Name", orientation="h",
            text="Average_Shipping_Days",
            labels={"Average_Shipping_Days":"Average shipping time (days)","Supplier_Name":"Supplier"}
        )
        shipping_fig.update_traces(
            texttemplate="%{x:.2f} days", textposition="outside",
            cliponaxis=False, marker_color="#18A999"
        )
        shipping_fig.update_layout(
            xaxis_title="Average shipping time (days)", yaxis_title="",
            margin=dict(l=10,r=55,t=20,b=10)
        )
        st.plotly_chart(shipping_fig,use_container_width=True)
    st.dataframe(ss.round(2),use_container_width=True,hide_index=True)
    st.info("The source dataset supplies a Delayed/On Time label and shipping duration. It does not include a promised delivery date, so this dashboard does not calculate lateness against a contractual due date.")

with tabs[3]:
    st.subheader("Exploratory demand outlook")
    forecast = monthly_demand_forecast(filtered,6)
    hist = filtered.set_index("Order_Date").resample("MS").Units_Sold.sum().reset_index()
    if not forecast.empty:
        hist = hist.rename(columns={"Order_Date":"Month","Units_Sold":"Units"})
        hist["Type"]="Historical"
        fc = forecast.rename(columns={"Forecast_Units":"Units"})
        fc["Type"]="Trend projection"
        # Keep actual history and the exploratory projection visually distinct.
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=hist["Month"], y=hist["Units"], name="Historical actuals",
            mode="lines+markers",
            line=dict(color="#2563EB", width=3),
            marker=dict(size=6, color="#2563EB"),
            hovertemplate="%{x|%b %Y}<br>Actual units: %{y:,.0f}<extra></extra>"
        ))
        fig.add_trace(go.Scatter(
            x=fc["Month"], y=fc["Units"], name="Trend projection (not actual)",
            mode="lines",
            line=dict(color="#D97706", width=3, dash="dash"),
            hovertemplate="%{x|%b %Y}<br>Projected units: %{y:,.0f}<extra></extra>"
        ))
        fig.add_vline(
            x=fc["Month"].min(), line_width=1.5, line_dash="dot",
            line_color="#9CA3AF",
            annotation_text="Projection starts",
            annotation_position="top"
        )
        fig.update_layout(
            title="Monthly units sold: actual history vs. exploratory projection",
            xaxis_title="Month", yaxis_title="Units sold",
            legend_title="Series", hovermode="x unified",
            margin=dict(l=15, r=20, t=65, b=15)
        )
        fig.update_yaxes(rangemode="tozero", tickformat=",")
        st.plotly_chart(fig, use_container_width=True)
        st.caption("Blue solid line = recorded sales. Amber dashed line = simple trend estimate for future months; it is not observed sales or a validated ML forecast.")
        st.dataframe(fc[["Month","Units"]].rename(columns={"Units":"Projected Units"}).round(0),use_container_width=True,hide_index=True)
        st.warning("Planning note: this is a simple linear trend extrapolation from historical monthly sales, not a validated machine-learning forecast. Treat it as an indicative scenario, not a committed demand plan.")
    else:
        st.info("Not enough monthly history for a trend projection.")

with tabs[4]:
    st.subheader("Ask your Supply Chain Data Analyst")
    st.write("Ask questions about stock, reorder levels, supplier delays, revenue, profit, product movement or delivery performance.")
    if "chat_history" not in st.session_state: st.session_state.chat_history=[]
    for item in st.session_state.chat_history:
        with st.chat_message(item["role"]): st.markdown(item["content"])
    prompt = st.chat_input("Example: Which supplier has the highest delay rate?")
    if prompt:
        st.session_state.chat_history.append({"role":"user","content":prompt})
        answer, mode = answer_question(prompt,filtered,api_key=api_key or None)
        st.session_state.chat_history.append({"role":"assistant","content":f"{answer}\n\n_Source: {mode}_"})
        st.rerun()
    st.divider()
    st.subheader("AI-generated business insights")
    if st.button("Generate supply chain insights", type="primary"):
        with st.spinner("Analyzing the selected data..."):
            insight, mode = generate_insights(filtered,api_key=api_key or None)
        st.session_state["latest_insight"]=(insight,mode)
    if "latest_insight" in st.session_state:
        insight,mode=st.session_state["latest_insight"]
        st.markdown(insight)
        st.caption(f"{mode} • Based on current filters")

with tabs[5]:
    st.subheader("Filtered source data")
    st.dataframe(filtered,use_container_width=True,hide_index=True)
    st.download_button("Download filtered Excel data as CSV",filtered.to_csv(index=False).encode("utf-8"),"filtered_supply_chain_data.csv","text/csv")

st.divider()
st.caption("Portfolio project • Excel dataset (15,000 source records) • Power BI report included in repository • GenAI requires a Gemini API key")
