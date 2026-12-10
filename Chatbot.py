"""
AI-Powered Supply Chain & Inventory Intelligence - Chatbot
----------------------------------------------------------
Features:
  1. Proper greeting (time-based) + help menu
  2. Question -> expected answer (inventory, reorder, EOQ, safety stock, risk)
  3. Future prediction (demand forecast + stockout date)
  4. Fallback reply for unknown questions

Run:  python chatbot.py
Plug into Flask:  from chatbot import get_reply  ->  get_reply("forecast laptop")
No external libraries needed.
"""

import math
import re
from datetime import datetime

# ---------------------------------------------------------------
# 1. DATA  (replace with your CSV / PostgreSQL data later)
# ---------------------------------------------------------------
# monthly_sales = last 12 months units sold
INVENTORY = {
    "laptop": {
        "stock": 120, "lead_time_days": 10, "unit_cost": 450.0,
        "order_cost": 80.0, "holding_rate": 0.20, "supplier_on_time": 0.92,
        "monthly_sales": [90, 95, 100, 98, 105, 110, 115, 120, 118, 125, 130, 138],
    },
    "mobile": {
        "stock": 600, "lead_time_days": 7, "unit_cost": 200.0,
        "order_cost": 50.0, "holding_rate": 0.18, "supplier_on_time": 0.97,
        "monthly_sales": [300, 310, 295, 320, 330, 340, 335, 350, 360, 355, 370, 380],
    },
    "headphones": {
        "stock": 900, "lead_time_days": 5, "unit_cost": 25.0,
        "order_cost": 30.0, "holding_rate": 0.15, "supplier_on_time": 0.85,
        "monthly_sales": [200, 190, 210, 180, 170, 160, 165, 150, 140, 145, 135, 130],
    },
    "tablet": {
        "stock": 40, "lead_time_days": 14, "unit_cost": 300.0,
        "order_cost": 70.0, "holding_rate": 0.20, "supplier_on_time": 0.78,
        "monthly_sales": [50, 55, 52, 60, 65, 70, 68, 75, 80, 85, 88, 95],
    },
}

SERVICE_Z = 1.65  # 95% service level


# ---------------------------------------------------------------
# 2. ANALYTICS
# ---------------------------------------------------------------
def forecast_demand(sales, months_ahead=3):
    """Linear trend + 3-month moving average blend. Returns list of units."""
    n = len(sales)
    xs = list(range(n))
    x_mean, y_mean = sum(xs) / n, sum(sales) / n
    slope = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, sales)) / \
            sum((x - x_mean) ** 2 for x in xs)
    intercept = y_mean - slope * x_mean
    ma = sum(sales[-3:]) / 3
    out = []
    for k in range(1, months_ahead + 1):
        trend = intercept + slope * (n - 1 + k)
        out.append(max(0, round(0.6 * trend + 0.4 * ma)))
    return out


def trend_label(sales):
    first, last = sum(sales[:3]) / 3, sum(sales[-3:]) / 3
    change = (last - first) / first * 100
    if change > 10:
        return "increasing", change
    if change < -10:
        return "decreasing", change
    return "stable", change


def daily_demand(sales):
    return (sum(sales[-3:]) / 3) / 30


def safety_stock(sales, lead_time_days):
    mean = sum(sales) / len(sales)
    std = math.sqrt(sum((s - mean) ** 2 for s in sales) / len(sales))
    daily_std = std / math.sqrt(30)
    return round(SERVICE_Z * daily_std * math.sqrt(lead_time_days))


def reorder_point(item):
    d = daily_demand(item["monthly_sales"])
    return round(d * item["lead_time_days"]) + safety_stock(
        item["monthly_sales"], item["lead_time_days"])


def eoq(item):
    annual = sum(item["monthly_sales"])
    holding = item["unit_cost"] * item["holding_rate"]
    return round(math.sqrt(2 * annual * item["order_cost"] / holding))


def days_of_stock(item):
    return item["stock"] / daily_demand(item["monthly_sales"])


def risk_level(item):
    days = days_of_stock(item)
    rop = reorder_point(item)
    if item["stock"] <= rop or days < item["lead_time_days"]:
        return "HIGH"
    if days < item["lead_time_days"] * 2.5 or item["supplier_on_time"] < 0.85:
        return "MEDIUM"
    return "LOW"


# ---------------------------------------------------------------
# 3. KNOWLEDGE BASE  (question -> expected answer)
# ---------------------------------------------------------------
KNOWLEDGE = [
    (["what is reorder point", "reorder point meaning", "rop"],
     "Reorder Point (ROP) = (Daily demand x Lead time) + Safety stock. "
     "Stock ee level ki padipothe, kotha order pettali."),
    (["what is eoq", "economic order quantity", "eoq meaning"],
     "EOQ = sqrt(2 x Annual demand x Order cost / Holding cost per unit). "
     "Ordering cost + holding cost kalipi takkuva ayye order quantity idi."),
    (["what is safety stock", "safety stock meaning"],
     "Safety Stock = buffer inventory. Demand ledha supplier delay ekkuva "
     "aynappudu stockout avvakunda kapadutundi."),
    (["what is stockout", "stockout meaning", "stock out"],
     "Stockout ante customer adigina product stock lo lekapovadam. "
     "Dani valla sales and customer trust rendu pothayi."),
    (["what is overstock", "overstock meaning"],
     "Overstock ante avasaram kante ekkuva stock. Holding cost perugutundi, "
     "money block avutundi. Discount ledha order taggincham solution."),
    (["what is lead time", "lead time meaning"],
     "Lead Time = order pettina nundi stock mee warehouse ki vache varaku "
     "padey time."),
    (["what is demand forecasting", "demand forecast meaning"],
     "Demand Forecasting ante past sales data tho future lo entha demand "
     "untundo predict cheyyadam. Idi mee inventory planning ki base."),
    (["what is supplier risk", "supplier reliability"],
     "Supplier risk ante supplier delay, quality issues ledha supply fail "
     "avvadam chance. On-time delivery % tho measure chestam."),
    (["what can you do", "help", "features", "emi chestav"],
     None),  # handled by help_text()
]


# ---------------------------------------------------------------
# 4. CHATBOT LOGIC
# ---------------------------------------------------------------
def greeting():
    h = datetime.now().hour
    part = "Good morning" if h < 12 else "Good afternoon" if h < 17 else "Good evening"
    return (f"{part}! 👋 Nenu mee Supply Chain & Inventory Assistant ni.\n"
            "Stock status, demand forecast, reorder, stockout risk gurinchi "
            "nannu adagandi.\n" + help_text())


def help_text():
    return ("\nIvi try cheyyandi:\n"
            "  • stock of laptop\n"
            "  • forecast mobile\n"
            "  • will tablet stockout?\n"
            "  • reorder point of laptop\n"
            "  • eoq of headphones\n"
            "  • supplier risk\n"
            "  • overall status\n"
            "  • what is safety stock?")


def find_product(text):
    for name in INVENTORY:
        if name in text:
            return name
    return None


def answer_stock(p):
    it = INVENTORY[p]
    return (f"📦 {p.title()}: current stock {it['stock']} units "
            f"(~{days_of_stock(it):.0f} days ki saripothayi). "
            f"Risk level: {risk_level(it)}.")


def answer_forecast(p):
    it = INVENTORY[p]
    f = forecast_demand(it["monthly_sales"])
    label, pct = trend_label(it["monthly_sales"])
    return (f"🔮 {p.title()} demand forecast (next 3 months): "
            f"{f[0]}, {f[1]}, {f[2]} units.\n"
            f"Trend: {label} ({pct:+.1f}% vs 9 months back).")


def answer_stockout(p):
    it = INVENTORY[p]
    f = forecast_demand(it["monthly_sales"], 6)
    remaining, month = it["stock"], 0
    while month < 6 and remaining > 0:
        remaining -= f[month]
        month += 1
    d = days_of_stock(it)
    if remaining > 0:
        return (f"✅ {p.title()}: next 6 months lo stockout avvadu "
                f"(current stock tho ~{d:.0f}+ days).")
    msg = (f"⚠️ {p.title()}: current stock ~{d:.0f} days lo aipotundi, "
           f"approx month {month} lo stockout. Lead time {it['lead_time_days']} days.")
    if d < it["lead_time_days"]:
        msg += "\n🚨 Lead time kante takkuva stock undi, ippude urgent order pettandi!"
    else:
        msg += f"\n👉 {max(0, round(d - it['lead_time_days']))} days lopu order pettandi."
    return msg


def answer_reorder(p):
    it = INVENTORY[p]
    rop, now = reorder_point(it), it["stock"]
    status = "Ippude order pettali ⚠️" if now <= rop else "Inka order avasaram ledu ✅"
    return (f"🔁 {p.title()}: Reorder point = {rop} units, current stock = {now}. "
            f"{status}\nSafety stock = {safety_stock(it['monthly_sales'], it['lead_time_days'])} units.")


def answer_eoq(p):
    it = INVENTORY[p]
    return (f"📐 {p.title()}: Economic Order Quantity = {eoq(it)} units per order.")


def answer_supplier():
    rows = sorted(INVENTORY.items(), key=lambda kv: kv[1]["supplier_on_time"])
    lines = ["🤝 Supplier on-time delivery:"]
    for name, it in rows:
        pct = it["supplier_on_time"] * 100
        flag = "⚠️ risky" if pct < 85 else "OK"
        lines.append(f"  • {name.title()}: {pct:.0f}% ({flag})")
    return "\n".join(lines)


def answer_overall():
    lines = ["📊 Overall inventory status:"]
    for name, it in INVENTORY.items():
        icon = {"HIGH": "🔴", "MEDIUM": "🟡", "LOW": "🟢"}[risk_level(it)]
        lines.append(f"  {icon} {name.title()}: stock {it['stock']}, "
                     f"{days_of_stock(it):.0f} days, risk {risk_level(it)}")
    high = [n.title() for n, i in INVENTORY.items() if risk_level(i) == "HIGH"]
    if high:
        lines.append(f"\n👉 Urgent attention: {', '.join(high)}")
    return "\n".join(lines)


def get_reply(message):
    text = message.lower().strip()
    if not text:
        return "Emi adagalani anukuntunnaru? Type chesi pampandi 🙂"

    # greetings / goodbye / thanks
    if re.search(r"\b(hi|hello|hey|namaste|namaskaram|good (morning|evening|afternoon))\b", text):
        return greeting()
    if re.search(r"\b(bye|goodbye|exit|quit)\b", text):
        return "Bye! 👋 Malli kaladham. Inventory ni jagratta ga chusukondi!"
    if re.search(r"\b(thanks|thank you|dhanyavadalu)\b", text):
        return "Welcome! 😊 Inka emaina kavala?"

    # knowledge Q&A
    for keys, ans in KNOWLEDGE:
        if any(k in text for k in keys):
            return ans if ans else help_text().strip()

    p = find_product(text)

    if "overall" in text or "summary" in text or "all products" in text:
        return answer_overall()
    if "supplier" in text:
        return answer_supplier()

    if p:
        if any(w in text for w in ["stockout", "stock out", "run out", "finish", "aipo"]):
            return answer_stockout(p)
        if any(w in text for w in ["forecast", "predict", "future", "next month", "demand"]):
            return answer_forecast(p)
        if any(w in text for w in ["reorder", "re-order", "order point", "safety"]):
            return answer_reorder(p)
        if "eoq" in text or "order quantity" in text:
            return answer_eoq(p)
        if any(w in text for w in ["stock", "inventory", "available", "entha"]):
            return answer_stock(p)
        return answer_stock(p) + "\n" + answer_forecast(p)

    if any(w in text for w in ["forecast", "predict", "stockout", "stock", "reorder"]):
        names = ", ".join(n.title() for n in INVENTORY)
        return f"Ye product gurinchi? Available: {names}. Udaharana: 'forecast laptop'"

    return ("Sorry, naaku ardham kaaledu 🙏\n"
            "Inventory, forecast, reorder, EOQ, supplier risk gurinchi adagandi."
            + help_text())


# ---------------------------------------------------------------
# 5. CLI
# ---------------------------------------------------------------
if __name__ == "__main__":
    print("Bot:", greeting())
    while True:
        try:
            msg = input("\nYou: ")
        except (EOFError, KeyboardInterrupt):
            break
        reply = get_reply(msg)
        print("\nBot:", reply)
        if re.search(r"\b(bye|goodbye|exit|quit)\b", msg.lower()):
            break
