# AI-Powered Supply Chain & Inventory Intelligence

An interactive analytics project for understanding inventory movement, sales performance, supplier reliability, and delivery operations. It combines a structured dataset, a Power BI report, and a Python dashboard with an optional AI business assistant.

## Project Overview
The dashboard helps explore which products and categories contribute most to revenue and profit, where inventory levels are running low, which suppliers or regions need attention, how often deliveries are delayed, and what actions could improve stock availability.

## Features
- Interactive dashboard for sales, profit, inventory, and delivery metrics.
- Dataset-based Q&A that answers questions using calculated results from the project data.
- Optional Gemini-powered business summaries and recommendations.
- Inventory insights, including low-stock indicators and reorder-related analysis.
- Power BI report for further exploration.
- SQL examples for common supply chain analysis tasks.

## Project Structure
- app.py — Streamlit dashboard
- data/ — Excel dataset
- docs/ — Project brief
- reports/ — Power BI report
- sql/ — Analysis queries
- src/ — Analytics and AI assistant modules
- tests/ — Analytics tests
- requirements.txt — Python dependencies

## Run Locally
1. Clone this repository.
2. Install dependencies with: `pip install -r requirements.txt`
3. Start the dashboard with: `streamlit run app.py`

## Enable the AI Assistant
The analytics dashboard can be used without an API key. To enable AI-generated business summaries, create a Gemini API key in Google AI Studio and add it to your environment as `GEMINI_API_KEY`. On Streamlit Community Cloud, add it under App settings → Secrets using:

`GEMINI_API_KEY = "your_api_key"`

Keep API keys private. Do not commit secrets or paste them into source files.

## Tools & Technologies
Python · Pandas · Streamlit · SQL · Power BI · Google Gemini API (optional)

## Notes
Numerical analysis is based on the included Excel dataset. AI-generated explanations are optional and should be reviewed alongside the underlying figures before operational use.

## Author
Manasa Kannemoni