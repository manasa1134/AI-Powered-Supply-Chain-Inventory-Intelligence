from __future__ import annotations
import json, os
from analytics import build_business_context


def local_answer(question: str, context: dict) -> str:
    """Transparent dataset-grounded fallback using calculated source-data metrics."""
    q = question.lower()
    k = context["kpis"]
    parts = []

    # Multi-part questions return all relevant metrics instead of stopping at the first keyword.
    if any(w in q for w in ["revenue", "sales", "turnover"]):
        parts.append(f"Total revenue: ₹{k['revenue']:,.0f}; units sold: {k['units_sold']:,}.")
        if context.get("top_sales_products"):
            products = context["top_sales_products"]
            parts.append("Top products by sales: " + "; ".join(
                f"{p['Product_Name']} (₹{p['Revenue']:,.0f})" for p in products[:5]
            ) + ".")
    if any(w in q for w in ["profit", "margin"]):
        tops = context["top_profit_products"]
        lead = tops[0] if tops else None
        answer = f"Total profit: ₹{k['profit']:,.0f}."
        if lead:
            answer += f" Highest-profit product: {lead['Product_Name']} (₹{lead['Profit']:,.0f})."
        parts.append(answer)
    if any(w in q for w in ["supplier", "vendor", "delay", "delayed"]):
        suppliers = context.get("top_delay_suppliers", [])
        if suppliers:
            parts.append("Suppliers with the highest delay rates: " + "; ".join(
                f"{s['Supplier_Name']} ({s['Delay_Rate']:.1f}%, {int(s['Delayed_Orders'])} delayed orders)"
                for s in suppliers[:5]
            ) + ".")
        else:
            s = context.get("highest_delay_supplier", {})
            if s:
                parts.append(f"{s['Supplier_Name']} has the highest delay rate: {s['Delay_Rate']:.1f}%.")
        parts.append(f"Total delayed deliveries: {k['delayed']:,} ({k['delay_rate']:.1f}% of selected records).")
    if any(w in q for w in ["stock", "inventory", "reorder", "out of stock"]):
        parts.append(
            f"Inventory status: {k['out_of_stock']:,} out-of-stock, "
            f"{k['understock']:,} understock and {k['overstock']:,} overstock records. "
            "Prioritize out-of-stock and understock items; validate reorder quantities against current demand and supplier lead times."
        )
    if any(w in q for w in ["shipping", "delivery", "deliveries"]):
        sentence = f"Average shipping time: {k['avg_shipping_days']:.2f} days."
        if not any("Total delayed deliveries:" in p for p in parts):
            sentence += f" Delayed deliveries: {k['delayed']:,} ({k['delay_rate']:.1f}%)."
        parts.append(sentence)
    if any(w in q for w in ["reduce cost", "costs", "improve", "recommend", "suggest", "action"]):
        parts.append(
            "Suggested actions: review reorder points for understock items, reduce excess stock on slow-moving products, "
            "and work with high-delay suppliers on root-cause reviews and delivery commitments. These are recommendations, not proven causal findings."
        )
    if parts:
        return "\\n\\n".join(parts) + "\\n\\nThese figures reflect the current dashboard filters and are calculated from the uploaded dataset. This is the dataset fallback, not a Gemini-generated response."
    return (
        "I can answer questions about revenue, profit, top products by sales, inventory status, reorder priorities, "
        "supplier delays and shipping time. Gemini GenAI is unavailable, so this response uses calculated dataset metrics."
    )


def _safe_error(exc: Exception, key: str) -> str:
    """Show actionable API diagnostics without ever echoing the secret."""
    detail = str(exc).replace(key, "[REDACTED]") if key else str(exc)
    detail = " ".join(detail.split())[:450]
    return f"{type(exc).__name__}: {detail or 'No additional error details returned.'}"


def answer_question(question: str, df, api_key: str | None = None, model: str = "gemini-2.5-flash") -> tuple[str, str]:
    context = build_business_context(df)
    key = (api_key or os.getenv("GEMINI_API_KEY") or "").strip()
    if not key:
        return local_answer(question, context), "Dataset assistant (GenAI key not configured)"
    try:
        from google import genai
        client = genai.Client(api_key=key)
        prompt = f"""You are a careful supply-chain data analyst. Answer the user's question using ONLY the supplied dataset context. Do not invent facts or claim causal relationships that are not proven. If the context is insufficient, say so. Use Indian number formatting where useful. Give concise actionable insights and mention that results reflect the current dashboard filters.\n\nDATA CONTEXT:\n{json.dumps(context, default=str, ensure_ascii=False)}\n\nUSER QUESTION: {question}"""
        response = client.models.generate_content(model=model, contents=prompt)
        if not response.text:
            return local_answer(question, context), "Dataset assistant fallback (Gemini returned an empty response)"
        return response.text, "Gemini GenAI"
    except Exception as exc:
        return (
            f"Gemini connection failed: {_safe_error(exc, key)}\\n\\n"
            f"{local_answer(question, context)}",
            "Dataset assistant fallback (Gemini error shown above)"
        )


def generate_insights(df, api_key: str | None = None) -> tuple[str, str]:
    context = build_business_context(df)
    key = (api_key or os.getenv("GEMINI_API_KEY") or "").strip()
    if not key:
        k = context["kpis"]
        return (f"- Delayed deliveries: {k['delayed']:,} ({k['delay_rate']:.1f}%).\\n"
                f"- Inventory exceptions: {k['out_of_stock'] + k['understock']:,} out-of-stock/understock records.\\n"
                f"- Average shipping time: {k['avg_shipping_days']:.2f} days.\\n"
                "These are descriptive findings, not causal conclusions."), "Calculated insights (GenAI key not configured)"
    try:
        from google import genai
        client = genai.Client(api_key=key)
        prompt = "Create 4 concise evidence-based supply-chain insights and 3 practical actions using only this JSON. Never infer causation. State data limitations.\\n" + json.dumps(context, default=str)
        response = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        return response.text or "No insight returned.", "Gemini GenAI"
    except Exception as exc:
        return f"GenAI unavailable: {_safe_error(exc, key)}\\nCalculated insights remain available.", "Calculated insights fallback"
