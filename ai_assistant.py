from __future__ import annotations
import json, os
from .analytics import build_business_context


def local_answer(question: str, context: dict) -> str:
    """Transparent no-key fallback using calculated dataset metrics, not generated AI."""
    q = question.lower()
    k = context["kpis"]
    if any(w in q for w in ["revenue", "sales"]):
        return f"For the selected data, total revenue is ₹{k['revenue']:,.0f} and units sold are {k['units_sold']:,}."
    if "profit" in q:
        tops = context["top_profit_products"]
        lead = tops[0] if tops else None
        answer = f"Total profit is ₹{k['profit']:,.0f}."
        if lead:
            answer += f" The highest-profit product is {lead['Product_Name']} with ₹{lead['Profit']:,.0f} profit."
        return answer
    if any(w in q for w in ["supplier", "vendor", "delay"]):
        s = context["highest_delay_supplier"]
        if s:
            return (f"{s['Supplier_Name']} has the highest delay rate in the selected data: "
                    f"{s['Delay_Rate']:.1f}% ({int(s['Delayed_Orders'])} delayed orders out of {int(s['Orders'])}).")
        return "There are no supplier records in the current filter selection."
    if any(w in q for w in ["stock", "inventory", "reorder", "out of stock"]):
        return (f"Current selection: {k['out_of_stock']:,} out-of-stock records, "
                f"{k['understock']:,} understock records and {k['overstock']:,} overstock records. "
                "Prioritize products marked Out of Stock or Understock and compare their stock quantity with reorder level.")
    if "shipping" in q or "delivery" in q:
        return (f"Average shipping time is {k['avg_shipping_days']:.2f} days. "
                f"{k['delayed']:,} records are marked delayed ({k['delay_rate']:.1f}% of the selected records).")
    return ("I can answer questions about revenue, profit, inventory status, reorder priorities, "
            "supplier delays, shipping time and top-profit products. Add a Gemini API key to enable free-form GenAI responses.")


def answer_question(question: str, df, api_key: str | None = None, model: str = "gemini-2.5-flash") -> tuple[str, str]:
    context = build_business_context(df)
    key = api_key or os.getenv("GEMINI_API_KEY")
    if not key:
        return local_answer(question, context), "Dataset assistant (GenAI key not configured)"
    try:
        from google import genai
        client = genai.Client(api_key=key)
        prompt = f"""You are a careful supply-chain data analyst. Answer the user's question using ONLY the supplied dataset context. Do not invent facts or claim causal relationships that are not proven. If the context is insufficient, say so. Use Indian number formatting where useful. Give concise actionable insights and mention that results reflect the current dashboard filters.\n\nDATA CONTEXT:\n{json.dumps(context, default=str, ensure_ascii=False)}\n\nUSER QUESTION: {question}"""
        response = client.models.generate_content(model=model, contents=prompt)
        return (response.text or "I couldn't generate a response. Please try again."), "Gemini GenAI"
    except Exception as exc:
        return f"GenAI request failed ({type(exc).__name__}). Check your Gemini API key and try again. Dataset metrics remain available in the dashboard.", "Dataset assistant fallback"


def generate_insights(df, api_key: str | None = None) -> tuple[str, str]:
    context = build_business_context(df)
    key = api_key or os.getenv("GEMINI_API_KEY")
    if not key:
        k = context["kpis"]
        return (f"- Delayed deliveries: {k['delayed']:,} ({k['delay_rate']:.1f}%).\n"
                f"- Inventory exceptions: {k['out_of_stock'] + k['understock']:,} out-of-stock/understock records.\n"
                f"- Average shipping time: {k['avg_shipping_days']:.2f} days.\n"
                "These are descriptive findings, not causal conclusions."), "Calculated insights (GenAI key not configured)"
    try:
        from google import genai
        client = genai.Client(api_key=key)
        prompt = "Create 4 concise evidence-based supply-chain insights and 3 practical actions using only this JSON. Never infer causation. State data limitations.\n" + json.dumps(context, default=str)
        response = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        return response.text or "No insight returned.", "Gemini GenAI"
    except Exception as exc:
        return f"GenAI unavailable ({type(exc).__name__}). Please verify GEMINI_API_KEY.", "Calculated insights fallback"
