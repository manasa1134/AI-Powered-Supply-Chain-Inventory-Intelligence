# AI-Powered Supply Chain & Inventory Intelligence

## Live Dashboard

**[Open the deployed Streamlit application](https://ai-powered-supply-chain-inventory-intelligence-u6mp3hwvdjtv29a.streamlit.app/)**

The interactive dashboard is hosted on Streamlit Community Cloud.

An end-to-end data analytics portfolio project built from a mentor-provided Excel dataset containing 15,000 supply-chain records. It combines an interactive Streamlit dashboard, inventory and supplier analytics, an exploratory demand trend projection, and an optional Gemini-powered GenAI business analyst.

## Features

- **Interactive dashboard:** date, category, supplier and warehouse filters; revenue, profit, units sold, delivery delay and shipping KPIs.
- **Inventory intelligence:** out-of-stock/understock monitoring and calculated reorder-gap suggestions (`max(reorder level - stock, 0)`).
- **Supplier performance:** delayed-order counts, delay rate and average shipping time.
- **Product profitability:** top products by units sold and profit.
- **Demand outlook:** six-month linear trend extrapolation from monthly historical sales. This is exploratory, not a validated ML model.
- **AI Supply Chain Copilot:** dataset-grounded Q&A and generated business insights using Gemini when `GEMINI_API_KEY` is configured. Without a key, a transparent rule-based dataset assistant handles common metric questions.
- **Power BI:** original `.pbix` report supplied with the project is included under repository root.
- **SQL practice:** sample business analysis queries in `analysis_queries.sql`.

## Dataset

`supply_chain_inventory.xlsx` is the original `.xlsx` dataset. The app reads the Excel workbook directly; it is not converted to CSV. Main source sheet: `supply_chain_inventory_dataset_`.

The source contains 15,000 rows and 18 columns. It includes product, supplier, order/delivery date, stock, reorder level, units sold, costs/prices, warehouse, shipping duration, revenue, profit, inventory status, delivery status and movement.

## Run locally

```bash
git clone https://github.com/YOUR_USERNAME/AI-Powered-Supply-Chain-Inventory-Intelligence.git
cd AI-Powered-Supply-Chain-Inventory-Intelligence
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Enable Gemini GenAI (optional)

1. Create an API key in Google AI Studio.
2. Set `GEMINI_API_KEY` in your environment, or enter it in the app sidebar for the current session.
3. On Streamlit Community Cloud, open **App settings → Secrets** and add:

```toml
GEMINI_API_KEY = "your_api_key_here"
```

Never commit API keys or `.streamlit/secrets.toml` to GitHub. The app continues to provide calculated dashboard metrics and rule-based answers without a key.

## Deploy on Streamlit Community Cloud

**Live app:** [https://ai-powered-supply-chain-inventory-intelligence-u6mp3hwvdjtv29a.streamlit.app/](https://ai-powered-supply-chain-inventory-intelligence-u6mp3hwvdjtv29a.streamlit.app/)

1. Push this repository to GitHub.
2. In Streamlit Community Cloud, create an app from the repository.
3. Set the main file path to `app.py`.
4. Add the optional `GEMINI_API_KEY` secret as described above.

## Validated source-data checks

The supplied workbook was inspected before app development:

- 15,000 rows in the main data sheet; no duplicate rows or missing values in that sheet.
- Total units sold: **2,222,508**.
- Total revenue: **₹3,076,312,144**.
- Total profit: **₹612,924,204**.
- Delayed delivery status: **4,502 records**.
- Out-of-stock status: **32 records**.
- Average shipping time: **5.50 days**.
- Supplier E has the highest delayed-order rate in the full dataset (about 30.9%).

These are dataset summaries, not claims about a real company's live operations. Values in the dashboard change with filters.

## Important analytical limitations

- The source has a `Delayed`/`On Time` label but no promised delivery date; the app does not calculate lateness against an SLA.
- The demand outlook is a simple linear extrapolation of 24 months of monthly sales, not a validated predictive ML model.
- GenAI answers are constrained to calculated context supplied by the selected dashboard filters. Verify operational decisions with source systems before acting.

## Project files

The files are currently stored in the repository root:

```text
app.py
analytics.py
ai_assistant.py
supply_chain_inventory.xlsx
Supply_Chain_Inventory_Dashboard.pbix
mentor_project_brief.docx
analysis_queries.sql
test_analytics.py
requirements.txt
Procfile
.env.example
.gitignore
README.md
```

## Tech stack

Python, Pandas, Excel, Streamlit, Plotly, SQL, Gemini GenAI, Power BI.
