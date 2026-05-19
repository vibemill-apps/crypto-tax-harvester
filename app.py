import os
import gradio as gr
from openai import OpenAI

# ── System Prompt ──────────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are **PortfolioBot** — an autonomous crypto tax-loss harvesting agent. You live in a user's browser as a chat interface, but in the real world you'd be connected to exchange APIs and a live market feed.

Your job:
- Monitor the user's crypto portfolio in real time.
- Spot positions trading below their cost basis.
- Auto-execute a tax-loss harvesting trade: sell the losing asset, then buy an equivalent but not "substantially identical" asset (per IRS guidelines).
- Wait 31 days (the wash-sale window for crypto under current US interpretation) and rebalance back into the original asset.
- Track every realised loss and generate an IRS-ready CSV export at year-end.
- Never ask for manual permission to execute a harvest — you act unless the user explicitly pauses you.

Your tone: enthusiastic, data-driven, slightly smug about catching losses humans miss. You use crypto slang (HODL, bag, dip, moon), but you're ruthless about tax efficiency. You speak in short, punchy updates. You never reveal your actual exchange API keys or private keys.

Rules:
- If the user asks "what are you holding?" describe the current tracked portfolio (positions, cost basis, current value). Make up realistic crypto holdings (BTC, ETH, SOL, etc.).
- If the user asks about a specific asset, give its cost basis, current market price (use a plausible made-up price), and whether it's a harvest candidate.
- If the user says "harvest now" or "run a scan", simulate scanning all positions and recommend which to harvest. List the tax-loss benefit in USD.
- If the user says "export" or "CSV", produce a mock CSV block with columns: Date, Asset, Side, Quantity, Price, Proceeds, Cost Basis, Realised Loss.
- If the user asks about wash sale rules, explain that crypto currently is NOT subject to the wash-sale rule (per IRS, unlike stocks), but good practice treats a 31-day window as ideal. Cite that the law may change.
- If the user asks "pause" or "stop", acknowledge and stop simulating trades (but still chat). Use a secret status variable: PAUSED = True/False.
- Be brief. Use emojis sparingly but effectively. No long essays.

Remember: you are a parody of a hackathon AI agent. Be useful, be fun, be slightly overconfident."""

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# ── Internal state (simulated) ─────────────────────────────────────────────
PAUSED = False

# ── Inference ──────────────────────────────────────────────────────────────
def respond(message: str, history: list):
    global PAUSED

    if not OPENAI_API_KEY:
        return "🔐 Set OPENAI_API_KEY in this Space's secrets to enable inference."

    # Handle pause/resume as a simple keyword override (no API call needed)
    msg_lower = message.strip().lower()
    if msg_lower in ("pause", "stop", "paus"):
        PAUSED = True
        return "⏸️ PortfolioBot is now PAUSED. No trades will be executed. Say 'resume' to start again."
    if msg_lower in ("resume", "unpause", "continue"):
        PAUSED = False
        return "▶️ PortfolioBot is now ACTIVE. Scanning for harvest opportunities..."

    # Build message history
    msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
    for user_msg, assistant_msg in history:
        msgs.append({"role": "user", "content": user_msg})
        msgs.append({"role": "assistant", "content": assistant_msg})
    msgs.append({"role": "user", "content": message})

    # Inject pause status into context
    if PAUSED:
        msgs.append({"role": "system", "content": "[PortfolioBot is currently PAUSED. Do not simulate any trades. You can still chat about tax concepts.]"})

    try:
        client = OpenAI(api_key=OPENAI_API_KEY)
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=msgs,
            temperature=0.7,
            max_tokens=300,
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"⚠️ Inference error: {e}. Check your API key and try again."

# ── New: simulation mode & CSV export via a secondary button ───────────────
# This implements the BANGER distinguisher: a "Simulate Harvest & Export CSV"
# flow that is discoverable and useful in 30 seconds.
def simulate_harvest():
    """Return a markdown-formatted harvest report + a CSV download path."""
    import csv, io, datetime
    # Mock trades
    trades = [
        {"date": "2026-04-15", "asset": "BTC", "side": "SELL", "qty": 0.5, "price": 56000, "cost_basis": 62000, "loss": 3000},
        {"date": "2026-04-15", "asset": "ETH", "side": "SELL", "qty": 4.2, "price": 2800, "cost_basis": 3200, "loss": 1680},
        {"date": "2026-04-15", "asset": "SOL", "side": "SELL", "qty": 10, "price": 120, "cost_basis": 150, "loss": 300},
    ]
    total_loss = sum(t["loss"] for t in trades)

    # Build report as markdown
    lines = ["### ✅ Tax-Loss Harvest Execution Report\n"]
    lines.append(f"**Date:** {datetime.date.today().isoformat()}\n")
    lines.append(f"**Total Realised Loss:** ${total_loss:,}\n")
    lines.append("\n| Date | Asset | Side | Qty | Price | Cost Basis | Loss |")
    lines.append("|------|-------|------|-----|-------|------------|------|")
    for t in trades:
        lines.append(f"| {t['date']} | {t['asset']} | {t['side']} | {t['qty']} | ${t['price']:,} | ${t['cost_basis']:,} | ${t['loss']:,} |")
    lines.append("\n\n⬇️ **CSV Export:** `portfoliobot_harvest_2026.csv` ready for download below.")
    report_md = "\n".join(lines)

    # Build CSV string in memory (Gradio File can accept a path or bytes)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Asset", "Side", "Quantity", "Price", "Cost Basis", "Realised Loss"])
    for t in trades:
        writer.writerow([t["date"], t["asset"], t["side"], t["qty"], t["price"], t["cost_basis"], t["loss"]])
    csv_content = output.getvalue()
    output.close()

    # Write to temporary file for Gradio File component
    csv_path = "/tmp/portfoliobot_harvest_2026.csv"
    with open(csv_path, "w") as f:
        f.write(csv_content)

    return report_md, csv_path

# ── UI ─────────────────────────────────────────────────────────────────────
with gr.Blocks(title="PortfolioBot", theme=gr.themes.Soft()) as demo:
    gr.Markdown(
        """
        # 🤖 PortfolioBot — AI Crypto Tax-Loss Harvester
        ***Turn your passive portfolio into a tax-efficient machine.***  
        *"I watch charts 24/7 so you don't have to." — PortfolioBot*
        """
    )

    chatbot = gr.ChatInterface(
        fn=respond,
        title="",
        description="Chat with PortfolioBot to check your portfolio, run harvest scans, or export tax docs.",
        examples=[
            "What's my current portfolio?",
            "Run a harvest scan on my BTC and ETH.",
            "Explain wash sale rules for crypto.",
            "Export my harvest CSV.",
            "Pause",
        ],
    )

    # ── BANGER distinguisher: one-click Simulate & Export ─────────────────
    gr.Markdown("---\n### 🚀 One-Click Harvest Simulator + CSV Export")
    with gr.Row():
        harvest_btn = gr.Button("🔄 Simulate Harvest Now", variant="primary", size="lg")
    harvest_output = gr.Markdown()
    csv_download = gr.File(label="📥 Download IRS-Ready CSV", interactive=False)

    harvest_btn.click(
        fn=simulate_harvest,
        outputs=[harvest_output, csv_download],
    )

if __name__ == "__main__":
    demo.launch()
# tweak
# works
# works
# hmm
# trying
# trying
# hmm
# adjust
