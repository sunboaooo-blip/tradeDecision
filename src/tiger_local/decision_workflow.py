from __future__ import annotations

import csv
import html
import json
import re
import shutil
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


MAG7_TICKERS = ["AAPL", "MSFT", "AMZN", "GOOGL", "META", "NVDA", "TSLA"]

DEFAULT_MAG7_PRICE_SNAPSHOT = {
    "captured_at": "2026-05-26T13:52:52Z",
    "currency": "USD",
    "source": "OpenAI finance tool, US equities, latest trade times around 2026-05-26 13:52 UTC",
    "prices": {
        "AAPL": 310.50,
        "MSFT": 415.83,
        "AMZN": 266.095,
        "GOOGL": 384.45,
        "META": 606.56,
        "NVDA": 215.74,
        "TSLA": 431.91,
    },
}

DEFAULT_RISK_LIMITS = {
    "stock_bucket_target": 0.70,
    "cash_target": 0.30,
    "per_name_target_weight": 0.10,
    "max_position_weight": 0.12,
    "min_cash_weight": 0.20,
    "covered_call_min_shares": 100,
    "max_single_new_trade_weight": 0.05,
}

DEFAULT_SMOOTHING_RUNS = 5
DEFAULT_TIME_DECAY = 0.70
DEFAULT_OPTION_PREMIUM_BENCHMARK = 500_000.0

TICKER_ADV_OPTION_PREMIUM = {
    "AAPL": 5_000_000.0,
    "MSFT": 5_000_000.0,
    "AMZN": 5_000_000.0,
    "GOOGL": 5_000_000.0,
    "META": 5_000_000.0,
    "NVDA": 5_000_000.0,
    "TSLA": 5_000_000.0,
    "AMD": 2_000_000.0,
    "MU": 2_000_000.0,
    "ORCL": 2_000_000.0,
    "AVGO": 2_000_000.0,
    "INTC": 2_000_000.0,
    "PBR": 1_000_000.0,
    "OXY": 1_000_000.0,
    "UNH": 1_000_000.0,
    "LITE": 300_000.0,
    "SNDK": 300_000.0,
    "MXL": 300_000.0,
    "TTMI": 300_000.0,
    "POET": 200_000.0,
    "BLZE": 200_000.0,
    "UMAC": 200_000.0,
    "CIFR": 200_000.0,
    "VRRM": 200_000.0,
}

HIGH_BETA_RISK = {
    "AAPL": 0.10,
    "MSFT": 0.10,
    "AMZN": 0.14,
    "GOOGL": 0.12,
    "META": 0.16,
    "NVDA": 0.22,
    "TSLA": 0.28,
}

NEW_CANDIDATE_RISK = {
    "MU": 0.38,
    "SNDK": 0.48,
    "AMD": 0.34,
    "LITE": 0.46,
    "POET": 0.58,
    "MXL": 0.48,
    "TTMI": 0.42,
    "AXTI": 0.55,
    "NLST": 0.60,
    "NBIS": 0.50,
    "PBR": 0.34,
    "REPYY": 0.34,
    "SM": 0.40,
    "CRGY": 0.42,
    "OXY": 0.36,
    "ORCL": 0.30,
    "XPEV": 0.58,
    "BLZE": 0.62,
    "UMAC": 0.62,
    "NKE": 0.34,
}

NON_EQUITY_TOKENS = {
    "ADD",
    "AI",
    "AND",
    "APP",
    "BUY",
    "CASH",
    "CPI",
    "DTE",
    "ETF",
    "FCF",
    "GPU",
    "HBM",
    "HOLD",
    "INTO",
    "IV",
    "OI",
    "OIL",
    "OR",
    "SA",
    "SELL",
    "USD",
    "UTC",
    "X",
}

RATING_SCORE = {
    "Strong Buy": 0.45,
    "Buy": 0.25,
    "Hold": 0.0,
    "Sell": -0.45,
    "Strong Sell": -0.65,
}


@dataclass(frozen=True)
class Holding:
    ticker: str
    shares: int
    price: float
    market_value: float
    portfolio_weight: float
    stock_bucket_weight: float


@dataclass(frozen=True)
class PortfolioSimulation:
    holdings: list[Holding]
    cash: float
    stock_value: float
    total_value: float
    cash_weight: float
    stock_weight: float


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def round4(value: float) -> float:
    return round(value, 4)


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))
    return records


def record_weight(record: dict[str, Any]) -> float:
    return float(record.get("_decay_weight", 1.0) or 1.0)


def research_run_sort_key(path: Path) -> tuple[str, float]:
    match = re.match(r"(?P<date>\d{6})", path.name)
    date_key = match.group("date") if match else ""
    return (date_key, path.stat().st_mtime)


def normalize_ticker_tokens(value: Any) -> list[str]:
    if not value:
        return []
    tokens = re.findall(r"\b[A-Z][A-Z0-9.]{0,6}\b", str(value).upper())
    return [
        token
        for token in tokens
        if token not in NON_EQUITY_TOKENS and not token.isdigit() and 1 < len(token) <= 6
    ]


def extract_report_strategy_tickers(report_text: str) -> set[str]:
    tickers: set[str] = set()
    in_strategy_area = False
    for line in report_text.splitlines():
        stripped = line.strip()
        if stripped == "## Ticker Strategy Map":
            in_strategy_area = True
            continue
        if stripped.startswith("## ") and in_strategy_area:
            in_strategy_area = False
        if not in_strategy_area:
            continue
        if stripped.endswith(":"):
            for token in normalize_ticker_tokens(stripped[:-1]):
                tickers.add(token)
    return tickers


def build_research_universe(
    *,
    sa_items: list[dict[str, Any]],
    options_flow: list[dict[str, Any]],
    report_text: str,
) -> list[str]:
    tickers: set[str] = set(MAG7_TICKERS)
    for item in sa_items:
        for ticker in normalize_ticker_tokens(item.get("ticker")):
            tickers.add(ticker)
    for record in options_flow:
        for ticker in normalize_ticker_tokens(record.get("ticker")):
            tickers.add(ticker)
    tickers.update(extract_report_strategy_tickers(report_text))
    tickers.discard("SPX")
    return sorted(tickers)


def find_recent_research_runs(
    root: Path, *, max_runs: int = DEFAULT_SMOOTHING_RUNS, latest_run: Path | None = None
) -> list[Path]:
    runs = [path for path in root.iterdir() if path.is_dir()]
    if not runs:
        raise RuntimeError(f"No research run directories found under {root}")
    sorted_runs = sorted(runs, key=research_run_sort_key, reverse=True)
    if latest_run is not None:
        latest_run = latest_run.resolve()
        latest_index = next(
            (
                index
                for index, path in enumerate(sorted_runs)
                if path.resolve() == latest_run or path.name == latest_run.name
            ),
            None,
        )
        if latest_index is None:
            raise RuntimeError(f"Research run {latest_run} was not found under {root}")
        sorted_runs = sorted_runs[latest_index:]
    return sorted_runs[:max_runs]


def find_latest_research_run(root: Path, *, max_runs: int = DEFAULT_SMOOTHING_RUNS) -> list[Path]:
    return find_recent_research_runs(root, max_runs=max_runs)


def coerce_research_runs(research_run: Path | list[Path]) -> list[Path]:
    if isinstance(research_run, list):
        runs = [Path(path) for path in research_run]
    else:
        runs = [Path(research_run)]
    if not runs:
        raise RuntimeError("At least one research run is required")
    return sorted(runs, key=research_run_sort_key, reverse=True)


def load_weighted_research_inputs(
    research_runs: list[Path], *, time_decay: float = DEFAULT_TIME_DECAY
) -> dict[str, Any]:
    sa_items: list[dict[str, Any]] = []
    options_flow: list[dict[str, Any]] = []
    report_texts: list[dict[str, Any]] = []
    for index, run in enumerate(research_runs):
        weight = time_decay**index
        report_path = run / "research_report.md"
        report_text = report_path.read_text(encoding="utf-8") if report_path.exists() else ""
        report_texts.append({"run": str(run), "weight": weight, "text": report_text})
        for item in load_jsonl(run / "sa_items.jsonl"):
            weighted_item = dict(item)
            weighted_item["_decay_weight"] = weight
            weighted_item["_source_run"] = run.name
            sa_items.append(weighted_item)
        for record in load_jsonl(run / "options_flow.jsonl"):
            weighted_record = dict(record)
            weighted_record["_decay_weight"] = weight
            weighted_record["_source_run"] = run.name
            options_flow.append(weighted_record)
    latest_report_text = report_texts[0]["text"] if report_texts else ""
    combined_report_text = "\n\n".join(str(item["text"]) for item in report_texts)
    return {
        "sa_items": sa_items,
        "options_flow": options_flow,
        "report_texts": report_texts,
        "latest_report_text": latest_report_text,
        "combined_report_text": combined_report_text,
        "weights": [
            {"research_run": str(run), "decay_weight": round4(time_decay**index)}
            for index, run in enumerate(research_runs)
        ],
    }


def option_premium_benchmark(ticker: str) -> float:
    return TICKER_ADV_OPTION_PREMIUM.get(ticker, DEFAULT_OPTION_PREMIUM_BENCHMARK)


def normalized_option_premium(ticker: str, options_premium: float) -> float:
    return options_premium / option_premium_benchmark(ticker)


def option_premium_risk(ticker: str, options_premium: float, *, risk_cap: float) -> float:
    return clamp(normalized_option_premium(ticker, options_premium) * 0.12, 0.0, risk_cap)


def build_simulated_mag7_portfolio(
    price_snapshot: dict[str, Any] | None = None,
    *,
    shares_per_ticker: int = 100,
    stock_allocation: float = 0.70,
) -> PortfolioSimulation:
    snapshot = price_snapshot or DEFAULT_MAG7_PRICE_SNAPSHOT
    prices = snapshot["prices"]
    stock_value = sum(float(prices[ticker]) * shares_per_ticker for ticker in MAG7_TICKERS)
    total_value = stock_value / stock_allocation
    cash = total_value - stock_value
    holdings = [
        Holding(
            ticker=ticker,
            shares=shares_per_ticker,
            price=float(prices[ticker]),
            market_value=float(prices[ticker]) * shares_per_ticker,
            portfolio_weight=(float(prices[ticker]) * shares_per_ticker) / total_value,
            stock_bucket_weight=(float(prices[ticker]) * shares_per_ticker) / stock_value,
        )
        for ticker in MAG7_TICKERS
    ]
    return PortfolioSimulation(
        holdings=holdings,
        cash=cash,
        stock_value=stock_value,
        total_value=total_value,
        cash_weight=cash / total_value,
        stock_weight=stock_value / total_value,
    )


def write_holdings_csv(path: Path, portfolio: PortfolioSimulation) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "ticker",
                "shares",
                "price",
                "market_value",
                "portfolio_weight",
                "stock_bucket_weight",
            ],
        )
        writer.writeheader()
        for holding in portfolio.holdings:
            writer.writerow(
                {
                    "ticker": holding.ticker,
                    "shares": holding.shares,
                    "price": f"{holding.price:.4f}",
                    "market_value": f"{holding.market_value:.2f}",
                    "portfolio_weight": f"{holding.portfolio_weight:.6f}",
                    "stock_bucket_weight": f"{holding.stock_bucket_weight:.6f}",
                }
            )
    return path


def weighted_report_mentions(ticker: str, report_text: str | list[dict[str, Any]]) -> float:
    if isinstance(report_text, list):
        return sum(
            len(re.findall(rf"(?<![A-Z]){ticker}(?![A-Z])", str(item.get("text", ""))))
            * float(item.get("weight", 1.0))
            for item in report_text
        )
    return float(len(re.findall(rf"(?<![A-Z]){ticker}(?![A-Z])", report_text)))


def summarize_sa_items(
    sa_items: list[dict[str, Any]],
    report_text: str | list[dict[str, Any]],
    universe: list[str] | None = None,
) -> dict[str, dict[str, Any]]:
    universe = universe or MAG7_TICKERS
    summaries: dict[str, dict[str, Any]] = {
        ticker: {
            "ratings": [],
            "rating_weights": [],
            "quant_scores": [],
            "quant_weights": [],
            "article_titles": [],
            "categories": [],
            "report_mentions": weighted_report_mentions(ticker, report_text),
            "has_rating_divergence": False,
            "warnings": [],
        }
        for ticker in universe
    }
    for item in sa_items:
        weight = record_weight(item)
        for ticker in normalize_ticker_tokens(item.get("ticker")):
            if ticker not in summaries:
                continue
            rating = item.get("rating") or item.get("quant_rating")
            if rating:
                summaries[ticker]["ratings"].append(str(rating))
                summaries[ticker]["rating_weights"].append(weight)
            if item.get("quant_score") is not None:
                summaries[ticker]["quant_scores"].append(float(item["quant_score"]))
                summaries[ticker]["quant_weights"].append(weight)
            if item.get("title"):
                summaries[ticker]["article_titles"].append(str(item["title"]))
            if item.get("category"):
                summaries[ticker]["categories"].append(str(item["category"]))

    for ticker, summary in summaries.items():
        rating_values = [RATING_SCORE.get(rating, 0.0) for rating in summary["ratings"]]
        rating_weight_total = sum(summary["rating_weights"])
        avg_rating = (
            sum(value * weight for value, weight in zip(rating_values, summary["rating_weights"]))
            / rating_weight_total
            if rating_weight_total > 0
            else 0.0
        )
        has_positive_rating = any(value > 0 for value in rating_values)
        has_negative_rating = any(value < 0 for value in rating_values)
        if has_positive_rating and has_negative_rating:
            summary["has_rating_divergence"] = True
            summary["warnings"].append("High rating divergence detected between analysts.")
        max_quant = max(summary["quant_scores"]) if summary["quant_scores"] else None
        quant_weight_total = sum(summary["quant_weights"])
        weighted_quant = (
            sum(
                score * weight
                for score, weight in zip(summary["quant_scores"], summary["quant_weights"])
            )
            / quant_weight_total
            if quant_weight_total > 0
            else None
        )
        quant_bonus = 0.0
        if weighted_quant is not None:
            quant_bonus = clamp((weighted_quant - 3.0) / 2.0 * 0.35, -0.20, 0.35)
        mention_bonus = clamp(summary["report_mentions"] * 0.025, 0.0, 0.20)
        divergence_penalty = 0.12 if summary["has_rating_divergence"] else 0.0
        summary["sa_score"] = round4(
            clamp(avg_rating + quant_bonus + mention_bonus - divergence_penalty, -1.0, 1.0)
        )
        summary["max_quant_score"] = max_quant
        summary["weighted_quant_score"] = weighted_quant
        summary["rating_divergence_penalty"] = divergence_penalty
    return summaries


def summarize_options_flow(
    options_flow: list[dict[str, Any]], universe: list[str] | None = None
) -> dict[str, dict[str, Any]]:
    universe = universe or MAG7_TICKERS
    grouped: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "ask_call_premium": 0.0,
            "ask_put_premium": 0.0,
            "bid_put_premium": 0.0,
            "alerts": [],
            "flow_score": 0.0,
            "stale_risk": "medium",
        }
    )
    for record in options_flow:
        ticker_values = normalize_ticker_tokens(record.get("ticker"))
        if not ticker_values:
            continue
        ticker = ticker_values[0]
        if ticker not in universe:
            continue
        weight = record_weight(record)
        premium = float(record.get("premium_usd") or 0.0) * weight
        contract_type = str(record.get("contract_type") or "").lower()
        side = str(record.get("side") or "").lower()
        grouped[ticker]["alerts"].append(record)
        if contract_type == "call" and side == "ask":
            grouped[ticker]["ask_call_premium"] += premium
        elif contract_type == "put" and side == "ask":
            grouped[ticker]["ask_put_premium"] += premium
        elif contract_type == "put" and side == "bid":
            grouped[ticker]["bid_put_premium"] += premium

    summaries: dict[str, dict[str, Any]] = {}
    for ticker in universe:
        summary = grouped[ticker]
        bullish = summary["ask_call_premium"] + 0.35 * summary["bid_put_premium"]
        bearish = summary["ask_put_premium"]
        total = bullish + bearish
        flow_score = 0.0 if total <= 0 else clamp((bullish - bearish) / max(total, 1.0), -1.0, 1.0)
        if summary["alerts"]:
            summary["stale_risk"] = "high"
        summary["flow_score"] = round4(flow_score)
        summaries[ticker] = summary
    return summaries


def score_new_position_candidate(
    ticker: str,
    *,
    sa_summary: dict[str, Any],
    options_summary: dict[str, Any],
    report_strategy_tickers: set[str],
    cash_weight: float,
) -> dict[str, Any]:
    has_research = bool(
        sa_summary["ratings"] or sa_summary["article_titles"] or sa_summary["report_mentions"]
    )
    has_options = bool(options_summary["alerts"])
    in_strategy_map = ticker in report_strategy_tickers
    sa_score = float(sa_summary["sa_score"])
    flow_score = float(options_summary["flow_score"])
    options_premium = (
        options_summary["ask_call_premium"]
        + options_summary["ask_put_premium"]
        + options_summary["bid_put_premium"]
    )
    base_risk = NEW_CANDIDATE_RISK.get(ticker, HIGH_BETA_RISK.get(ticker, 0.40))
    options_risk = option_premium_risk(ticker, options_premium, risk_cap=0.22)
    stale_options_risk = 0.08 if has_options else 0.0
    no_price_risk = 0.06
    risk_score = clamp(base_risk + options_risk + stale_options_risk + no_price_risk, 0.0, 1.0)
    report_bonus = 0.14 if in_strategy_map else 0.0
    cash_bonus = 0.08 if cash_weight >= 0.25 else 0.03
    new_position_score = clamp(
        0.58 * sa_score + 0.30 * flow_score + report_bonus + cash_bonus - 0.20 * risk_score,
        -1.0,
        1.0,
    )
    stock_action_score = new_position_score
    cash_secured_put_score = clamp(
        0.10
        + 0.30 * max(sa_score, 0.0)
        + 0.12 * cash_weight
        + 0.10 * max(flow_score, 0.0)
        + (0.08 if in_strategy_map else 0.0)
        - 0.18 * risk_score,
        0.0,
        1.0,
    )
    confidence = clamp(
        0.28
        + (0.25 if has_research else 0.0)
        + (0.14 if in_strategy_map else 0.0)
        + (0.12 if has_options else 0.0)
        - 0.08
        - (0.05 if has_options else 0.0),
        0.0,
        1.0,
    )
    if sa_summary.get("has_rating_divergence"):
        confidence = clamp(confidence - 0.12, 0.0, 1.0)
    return {
        "ticker": ticker,
        "position_status": "not_held_in_simulated_portfolio",
        "research_summary": {
            "sa_sentiment": describe_sa_sentiment(sa_score, sa_summary),
            "options_flow": describe_options_flow(options_summary),
            "portfolio": "not held; eligible only as new-position candidate",
            "risk": describe_risk(risk_score, has_options),
            "strategy_context": "in report strategy map" if in_strategy_map else "from structured data only",
        },
        "scores": {
            "new_position_score": round4(new_position_score),
            "stock_action_score": round4(stock_action_score),
            "covered_call_score": 0.0,
            "cash_secured_put_score": round4(cash_secured_put_score),
            "risk_score": round4(risk_score),
            "confidence": round4(confidence),
        },
        "components": {
            "sa_score": round4(sa_score),
            "options_flow_score": round4(flow_score),
            "report_strategy_bonus": round4(report_bonus),
            "cash_bonus": round4(cash_bonus),
            "options_premium_usd": round(options_premium, 2),
            "normalized_options_premium": round4(normalized_option_premium(ticker, options_premium)),
            "option_premium_benchmark": option_premium_benchmark(ticker),
            "options_risk": round4(options_risk),
            "has_rating_divergence": bool(sa_summary.get("has_rating_divergence")),
            "research_record_count": len(sa_summary["ratings"]) + len(sa_summary["article_titles"]),
            "options_alert_count": len(options_summary["alerts"]),
            "price_available": False,
        },
        "warnings": list(sa_summary.get("warnings", [])),
        "recommendation": make_new_position_recommendation(
            ticker=ticker,
            new_position_score=new_position_score,
            cash_secured_put_score=cash_secured_put_score,
            risk_score=risk_score,
            has_options=has_options,
        ),
        "is_order_instruction": False,
        "requires_manual_execution": True,
    }


def make_new_position_recommendation(
    *,
    ticker: str,
    new_position_score: float,
    cash_secured_put_score: float,
    risk_score: float,
    has_options: bool,
) -> str:
    if new_position_score >= 0.45 and risk_score < 0.60:
        base = "Candidate for starter stock position after price/IV/earnings check"
    elif new_position_score >= 0.32:
        base = "Watchlist / staged starter only on pullback or stronger confirmation"
    elif new_position_score >= 0.18:
        base = "Research watchlist; do not chase"
    else:
        base = "No new position from current evidence"
    addenda: list[str] = []
    if risk_score >= 0.60:
        addenda.append("high risk, keep sizing small if reviewed")
    if cash_secured_put_score >= 0.42:
        addenda.append("cash-secured put candidate only after live option chain review")
    if has_options:
        addenda.append("options flow sample is stale/high-stale-risk")
    if ticker in {"MU", "SNDK", "AMD", "LITE", "POET", "MXL", "TTMI", "AXTI"}:
        addenda.append("prefer basket sizing over single-name concentration")
    addenda.append("No automatic execution")
    return "; ".join([base, *addenda])


def score_ticker(
    holding: Holding,
    *,
    sa_summary: dict[str, Any],
    options_summary: dict[str, Any],
    portfolio: PortfolioSimulation,
    risk_limits: dict[str, float],
) -> dict[str, Any]:
    ticker = holding.ticker
    target_weight = risk_limits["per_name_target_weight"]
    max_weight = risk_limits["max_position_weight"]
    drift = holding.portfolio_weight - target_weight
    overweight_factor = clamp(drift / max(max_weight - target_weight, 0.01), 0.0, 1.0)
    underweight_factor = clamp((target_weight - holding.portfolio_weight) / target_weight, 0.0, 1.0)
    has_research = bool(sa_summary["ratings"] or sa_summary["article_titles"] or sa_summary["report_mentions"])
    has_options = bool(options_summary["alerts"])

    options_premium = (
        options_summary["ask_call_premium"]
        + options_summary["ask_put_premium"]
        + options_summary["bid_put_premium"]
    )
    options_risk = option_premium_risk(ticker, options_premium, risk_cap=0.25)
    concentration_risk = clamp(max(0.0, holding.portfolio_weight - max_weight) / 0.08 * 0.25, 0.0, 0.25)
    stale_options_risk = 0.08 if has_options else 0.0
    risk_score = clamp(
        0.18
        + HIGH_BETA_RISK.get(ticker, 0.12)
        + concentration_risk
        + options_risk
        + stale_options_risk,
        0.0,
        1.0,
    )

    sa_score = float(sa_summary["sa_score"])
    flow_score = float(options_summary["flow_score"])
    portfolio_adjustment = 0.12 * underweight_factor - 0.16 * overweight_factor
    stock_action_score = clamp(0.48 * sa_score + 0.32 * flow_score + portfolio_adjustment - 0.24 * risk_score, -1.0, 1.0)

    covered_call_score = 0.0
    if holding.shares >= int(risk_limits["covered_call_min_shares"]):
        covered_call_score = clamp(
            0.18
            + 0.30 * overweight_factor
            + 0.24 * risk_score
            + 0.18 * max(flow_score, 0.0)
            - 0.15 * max(stock_action_score, 0.0),
            0.0,
            1.0,
        )

    cash_secured_put_score = clamp(
        0.08
        + 0.30 * underweight_factor
        + 0.25 * max(sa_score, 0.0)
        + 0.10 * portfolio.cash_weight
        + 0.10 * max(flow_score, 0.0)
        - 0.22 * risk_score,
        0.0,
        1.0,
    )

    confidence = clamp(
        0.35
        + (0.20 if has_research else 0.0)
        + (0.16 if has_options else 0.0)
        + 0.10
        - (0.06 if has_options else 0.0),
        0.0,
        1.0,
    )
    if sa_summary.get("has_rating_divergence"):
        confidence = clamp(confidence - 0.12, 0.0, 1.0)

    recommendation = make_recommendation(
        ticker=ticker,
        stock_action_score=stock_action_score,
        covered_call_score=covered_call_score,
        cash_secured_put_score=cash_secured_put_score,
        risk_score=risk_score,
        drift=drift,
    )

    return {
        "ticker": ticker,
        "research_summary": {
            "sa_sentiment": describe_sa_sentiment(sa_score, sa_summary),
            "options_flow": describe_options_flow(options_summary),
            "technical": "not modeled; use external chart/IV check before action",
            "portfolio": describe_portfolio_position(holding, target_weight),
            "risk": describe_risk(risk_score, has_options),
        },
        "scores": {
            "stock_action_score": round4(stock_action_score),
            "covered_call_score": round4(covered_call_score),
            "cash_secured_put_score": round4(cash_secured_put_score),
            "risk_score": round4(risk_score),
            "confidence": round4(confidence),
        },
        "components": {
            "sa_score": round4(sa_score),
            "options_flow_score": round4(flow_score),
            "portfolio_weight": round4(holding.portfolio_weight),
            "target_weight": round4(target_weight),
            "drift": round4(drift),
            "options_premium_usd": round(options_premium, 2),
            "normalized_options_premium": round4(normalized_option_premium(ticker, options_premium)),
            "option_premium_benchmark": option_premium_benchmark(ticker),
            "options_risk": round4(options_risk),
            "has_rating_divergence": bool(sa_summary.get("has_rating_divergence")),
            "research_record_count": len(sa_summary["ratings"]) + len(sa_summary["article_titles"]),
            "options_alert_count": len(options_summary["alerts"]),
        },
        "warnings": list(sa_summary.get("warnings", [])),
        "recommendation": recommendation,
        "is_order_instruction": False,
        "requires_manual_execution": True,
    }


def describe_sa_sentiment(score: float, summary: dict[str, Any]) -> str:
    if not (summary["ratings"] or summary["article_titles"] or summary["report_mentions"]):
        return "no direct SA signal in current run"
    label = "positive" if score > 0.2 else "negative" if score < -0.2 else "mixed/neutral"
    quant = summary.get("max_quant_score")
    quant_text = f", max Quant {quant:.2f}" if isinstance(quant, (float, int)) else ""
    divergence = "; rating divergence warning" if summary.get("has_rating_divergence") else ""
    return f"{label}{quant_text}; weighted report mentions {summary['report_mentions']:.2f}{divergence}"


def describe_options_flow(summary: dict[str, Any]) -> str:
    if not summary["alerts"]:
        return "no visible Discord options-flow signal"
    call = summary["ask_call_premium"]
    put = summary["ask_put_premium"]
    if call > put:
        tone = "bullish call demand"
    elif put > call:
        tone = "put demand / hedge or bearish optionality"
    else:
        tone = "mixed"
    return f"{tone}; {len(summary['alerts'])} alert(s), ${call + put + summary['bid_put_premium']:,.0f} premium sample"


def describe_portfolio_position(holding: Holding, target_weight: float) -> str:
    drift = holding.portfolio_weight - target_weight
    if drift > 0.02:
        status = "over target"
    elif drift < -0.02:
        status = "under target"
    else:
        status = "near target"
    return f"{status}; weight {holding.portfolio_weight:.1%}, target {target_weight:.1%}"


def describe_risk(risk_score: float, has_options: bool) -> str:
    level = "high" if risk_score >= 0.55 else "medium" if risk_score >= 0.35 else "low"
    stale = "; options sample is stale/high-stale-risk" if has_options else ""
    return f"{level}{stale}"


def make_recommendation(
    *,
    ticker: str,
    stock_action_score: float,
    covered_call_score: float,
    cash_secured_put_score: float,
    risk_score: float,
    drift: float,
) -> str:
    parts: list[str] = []
    if risk_score >= 0.62:
        parts.append("Hold / avoid adding until risk cools")
    elif stock_action_score >= 0.25 and drift < 0.0:
        parts.append("Hold / consider staged add on pullback after manual review")
    elif stock_action_score >= 0.15:
        parts.append("Hold; thesis constructive but not a forced add")
    elif stock_action_score <= -0.20:
        parts.append("Hold / reduce risk only after manual review")
    else:
        parts.append("Hold")

    if covered_call_score >= 0.55:
        parts.append("covered call candidate only if willing to cap upside")
    if cash_secured_put_score >= 0.45:
        parts.append("cash-secured put candidate only at pre-defined strike and sizing")
    if ticker == "GOOGL":
        parts.append("watch put-flow hedge signal before adding")
    parts.append("No automatic execution")
    return "; ".join(parts)


def build_action_scores(
    *,
    research_run: Path | list[Path],
    price_snapshot: dict[str, Any] | None = None,
    risk_limits: dict[str, float] | None = None,
    time_decay: float = DEFAULT_TIME_DECAY,
) -> dict[str, Any]:
    limits = dict(DEFAULT_RISK_LIMITS)
    if risk_limits:
        limits.update(risk_limits)
    research_runs = coerce_research_runs(research_run)
    primary_research_run = research_runs[0]
    report_path = primary_research_run / "research_report.md"
    weighted_inputs = load_weighted_research_inputs(research_runs, time_decay=time_decay)
    report_text = weighted_inputs["latest_report_text"]
    combined_report_text = weighted_inputs["combined_report_text"]
    sa_items = weighted_inputs["sa_items"]
    options_flow = weighted_inputs["options_flow"]
    latest_sa_items = load_jsonl(primary_research_run / "sa_items.jsonl")
    latest_options_flow = load_jsonl(primary_research_run / "options_flow.jsonl")
    portfolio = build_simulated_mag7_portfolio(price_snapshot)
    research_universe = build_research_universe(
        sa_items=sa_items,
        options_flow=options_flow,
        report_text=combined_report_text,
    )
    report_strategy_tickers = extract_report_strategy_tickers(report_text)
    sa_summary = summarize_sa_items(sa_items, weighted_inputs["report_texts"], research_universe)
    options_summary = summarize_options_flow(options_flow, research_universe)
    holdings_by_ticker = {holding.ticker: holding for holding in portfolio.holdings}
    records = [
        score_ticker(
            holdings_by_ticker[ticker],
            sa_summary=sa_summary[ticker],
            options_summary=options_summary[ticker],
            portfolio=portfolio,
            risk_limits=limits,
        )
        for ticker in MAG7_TICKERS
    ]
    held_tickers = set(holdings_by_ticker)
    new_position_candidates = [
        score_new_position_candidate(
            ticker,
            sa_summary=sa_summary[ticker],
            options_summary=options_summary[ticker],
            report_strategy_tickers=report_strategy_tickers,
            cash_weight=portfolio.cash_weight,
        )
        for ticker in research_universe
        if ticker not in held_tickers
        and (
            sa_summary[ticker]["ratings"]
            or sa_summary[ticker]["article_titles"]
            or sa_summary[ticker]["report_mentions"]
            or options_summary[ticker]["alerts"]
            or ticker in report_strategy_tickers
        )
    ]
    new_position_candidates = sorted(
        new_position_candidates,
        key=lambda record: (
            record["scores"]["new_position_score"],
            record["scores"]["confidence"],
            -record["scores"]["risk_score"],
            record["ticker"],
        ),
        reverse=True,
    )
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "research_run": str(primary_research_run),
        "research_runs": [str(run) for run in research_runs],
        "research_report": str(report_path),
        "price_snapshot": price_snapshot or DEFAULT_MAG7_PRICE_SNAPSHOT,
        "risk_limits": limits,
        "smoothing": {
            "time_decay": time_decay,
            "window_size": len(research_runs),
            "weights": weighted_inputs["weights"],
            "note": "Scores use a decayed multi-run window; latest run weight is 1.0.",
        },
        "portfolio": portfolio,
        "records": records,
        "new_position_candidates": new_position_candidates,
        "research_universe": research_universe,
        "report_strategy_tickers": sorted(report_strategy_tickers),
        "source_counts": {
            "sa_items": len(latest_sa_items),
            "options_flow": len(latest_options_flow),
            "smoothing_sa_items": len(sa_items),
            "smoothing_options_flow": len(options_flow),
            "research_runs": len(research_runs),
            "research_universe": len(research_universe),
            "new_position_candidates": len(new_position_candidates),
        },
    }


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
    return path


def write_json(path: Path, payload: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, default=str)
    return path


def render_markdown(result: dict[str, Any]) -> str:
    portfolio: PortfolioSimulation = result["portfolio"]
    new_candidates = result.get("new_position_candidates", [])
    lines = [
        "# Daily Action Score Report",
        "",
        f"Generated: {result['generated_at']}",
        f"Research run: `{result['research_run']}`",
        "",
        "## Boundary",
        "",
        "- This report is decision support only.",
        "- It does not create order drafts.",
        "- It does not execute trades.",
        "- Manual execution remains required.",
        "",
        "## Signal Smoothing",
        "",
        f"- Window size: {result.get('smoothing', {}).get('window_size', 1)} research run(s)",
        f"- Time decay lambda: {result.get('smoothing', {}).get('time_decay', 1.0)}",
        "- Latest run weight is 1.0; older runs decay geometrically.",
        "- SA and options-flow scores shown below are smoothed across this window.",
        "",
        "## Simulated Portfolio Input",
        "",
        f"- Stock bucket: {portfolio.stock_weight:.1%}",
        f"- Cash: ${portfolio.cash:,.2f} ({portfolio.cash_weight:.1%})",
        f"- Total simulated value: ${portfolio.total_value:,.2f}",
        "- Assumption: MAG7, 100 shares each, current price snapshot, stock bucket = 70%.",
        "",
        "| Ticker | Shares | Price | Market Value | Weight | Stock Bucket Weight |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for holding in portfolio.holdings:
        lines.append(
            f"| {holding.ticker} | {holding.shares} | ${holding.price:,.2f} | "
            f"${holding.market_value:,.2f} | {holding.portfolio_weight:.1%} | "
            f"{holding.stock_bucket_weight:.1%} |"
        )

    lines += [
        "",
        "## New Position Candidates",
        "",
        "These are build-position candidates from the research run and structured SA/options data.",
        "They are not order drafts; live price, IV, earnings date, and sizing checks are still missing.",
        "",
    ]
    if new_candidates:
        lines += [
            "| Ticker | New Position | Stock | CSP | Risk | Confidence | Evidence | Recommendation |",
            "|---|---:|---:|---:|---:|---:|---|---|",
        ]
        for record in new_candidates[:15]:
            scores = record["scores"]
            components = record["components"]
            evidence = (
                f"SA {components['sa_score']:+.2f} smoothed, "
                f"flow {components['options_flow_score']:+.2f} smoothed, "
                f"mentions/options {components['research_record_count']}/{components['options_alert_count']}"
            )
            lines.append(
                f"| {record['ticker']} | {scores['new_position_score']:+.2f} | "
                f"{scores['stock_action_score']:+.2f} | {scores['cash_secured_put_score']:.2f} | "
                f"{scores['risk_score']:.2f} | {scores['confidence']:.2f} | "
                f"{evidence} | {record['recommendation']} |"
            )
        lines += ["", "### Candidate Details", ""]
        for record in new_candidates[:10]:
            scores = record["scores"]
            summary = record["research_summary"]
            lines += [
                f"#### Ticker: {record['ticker']}",
                "",
                "Research Summary:",
                f"- SA sentiment: {summary['sa_sentiment']}",
                f"- Options flow: {summary['options_flow']}",
                f"- Portfolio: {summary['portfolio']}",
                f"- Risk: {summary['risk']}",
                f"- Strategy context: {summary['strategy_context']}",
            ]
            if record.get("warnings"):
                lines.append("- Warnings: " + "; ".join(record["warnings"]))
            lines += [
                "",
                "Scores:",
                f"- new_position_score: {scores['new_position_score']:+.2f}",
                f"- stock_action_score: {scores['stock_action_score']:+.2f}",
                f"- cash_secured_put_score: {scores['cash_secured_put_score']:.2f}",
                f"- risk_score: {scores['risk_score']:.2f}",
                f"- confidence: {scores['confidence']:.2f}",
                "",
                "Recommendation:",
                f"- {record['recommendation']}",
                "",
            ]
    else:
        lines.append("No non-held candidates were found in this research run.")

    lines += ["", "## Existing Position Actions", ""]
    for record in result["records"]:
        scores = record["scores"]
        summary = record["research_summary"]
        lines += [
            f"### Ticker: {record['ticker']}",
            "",
            "Research Summary:",
            f"- SA sentiment: {summary['sa_sentiment']}",
            f"- Options flow: {summary['options_flow']}",
            f"- Technical: {summary['technical']}",
            f"- Portfolio: {summary['portfolio']}",
            f"- Risk: {summary['risk']}",
        ]
        if record.get("warnings"):
            lines.append("- Warnings: " + "; ".join(record["warnings"]))
        lines += [
            "",
            "Scores:",
            f"- stock_action_score: {scores['stock_action_score']:+.2f}",
            f"- covered_call_score: {scores['covered_call_score']:.2f}",
            f"- cash_secured_put_score: {scores['cash_secured_put_score']:.2f}",
            f"- risk_score: {scores['risk_score']:.2f}",
            f"- confidence: {scores['confidence']:.2f}",
            "",
            "Recommendation:",
            f"- {record['recommendation']}",
            "",
        ]
    return "\n".join(lines)


def render_html(markdown_text: str, result: dict[str, Any]) -> str:
    candidate_rows = []
    for record in result.get("new_position_candidates", [])[:20]:
        scores = record["scores"]
        candidate_rows.append(
            "<tr>"
            f"<td>{html.escape(record['ticker'])}</td>"
            f"<td>{scores['new_position_score']:+.2f}</td>"
            f"<td>{scores['stock_action_score']:+.2f}</td>"
            f"<td>{scores['cash_secured_put_score']:.2f}</td>"
            f"<td>{scores['risk_score']:.2f}</td>"
            f"<td>{scores['confidence']:.2f}</td>"
            f"<td>{html.escape(record['recommendation'])}</td>"
            "</tr>"
        )
    rows = []
    for record in result["records"]:
        scores = record["scores"]
        rows.append(
            "<tr>"
            f"<td>{html.escape(record['ticker'])}</td>"
            f"<td>{scores['stock_action_score']:+.2f}</td>"
            f"<td>{scores['covered_call_score']:.2f}</td>"
            f"<td>{scores['cash_secured_put_score']:.2f}</td>"
            f"<td>{scores['risk_score']:.2f}</td>"
            f"<td>{scores['confidence']:.2f}</td>"
            f"<td>{html.escape(record['recommendation'])}</td>"
            "</tr>"
        )
    body = html.escape(markdown_text)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Daily Action Score Report</title>
  <style>
    body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif; color: #1f2937; background: #f6f8fb; }}
    header {{ padding: 24px 32px; background: #172033; color: #fff; }}
    main {{ max-width: 1180px; margin: 0 auto; padding: 24px; }}
    table {{ width: 100%; border-collapse: collapse; background: #fff; border: 1px solid #d7dee8; }}
    th, td {{ padding: 10px 12px; border-bottom: 1px solid #e3e8ef; text-align: left; vertical-align: top; }}
    th {{ background: #edf2f7; }}
    pre {{ white-space: pre-wrap; background: #fff; border: 1px solid #d7dee8; padding: 18px; line-height: 1.55; }}
    .note {{ margin: 14px 0 20px; color: #4b5563; }}
  </style>
</head>
<body>
  <header>
    <h1>Daily Action Score Report</h1>
    <p>No automatic execution. Manual review required.</p>
  </header>
  <main>
    <h2>New Position Candidates</h2>
    <table>
      <thead>
        <tr><th>Ticker</th><th>New Position</th><th>Stock</th><th>CSP</th><th>Risk</th><th>Confidence</th><th>Recommendation</th></tr>
      </thead>
      <tbody>{''.join(candidate_rows)}</tbody>
    </table>
    <h2>Existing Position Actions</h2>
    <table>
      <thead>
        <tr><th>Ticker</th><th>Stock</th><th>Covered Call</th><th>CSP</th><th>Risk</th><th>Confidence</th><th>Recommendation</th></tr>
      </thead>
      <tbody>{''.join(rows)}</tbody>
    </table>
    <p class="note">The full Markdown report is embedded below for auditability.</p>
    <pre>{body}</pre>
  </main>
</body>
</html>
"""


def write_decision_outputs(result: dict[str, Any], output_root: Path) -> dict[str, str]:
    research_run = Path(result["research_run"])
    out_dir = output_root / f"{research_run.name}_{utc_stamp()}"
    out_dir.mkdir(parents=True, exist_ok=True)

    portfolio: PortfolioSimulation = result["portfolio"]
    holdings_csv = write_holdings_csv(out_dir / "simulated_holdings.csv", portfolio)
    action_jsonl = write_jsonl(out_dir / "action_scores.jsonl", result["records"])
    candidates_jsonl = write_jsonl(
        out_dir / "new_position_candidates.jsonl",
        result.get("new_position_candidates", []),
    )
    inputs_json = write_json(
        out_dir / "decision_inputs.json",
        {
            "generated_at": result["generated_at"],
            "research_run": result["research_run"],
            "research_runs": result.get("research_runs", [result["research_run"]]),
            "research_report": result["research_report"],
            "smoothing": result.get("smoothing", {}),
            "price_snapshot": result["price_snapshot"],
            "risk_limits": result["risk_limits"],
            "source_counts": result["source_counts"],
            "research_universe": result.get("research_universe", []),
            "report_strategy_tickers": result.get("report_strategy_tickers", []),
            "cash": portfolio.cash,
            "stock_value": portfolio.stock_value,
            "total_value": portfolio.total_value,
        },
    )
    markdown = render_markdown(result)
    md_path = out_dir / "daily_action_score_report.md"
    md_path.write_text(markdown, encoding="utf-8")
    html_path = out_dir / "daily_action_score_report.html"
    html_path.write_text(render_html(markdown, result), encoding="utf-8")

    latest_dir = output_root / "latest"
    latest_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(md_path, latest_dir / md_path.name)
    shutil.copy2(html_path, latest_dir / html_path.name)
    shutil.copy2(action_jsonl, latest_dir / action_jsonl.name)
    shutil.copy2(candidates_jsonl, latest_dir / candidates_jsonl.name)
    shutil.copy2(holdings_csv, latest_dir / holdings_csv.name)
    shutil.copy2(inputs_json, latest_dir / inputs_json.name)

    return {
        "output_dir": str(out_dir),
        "markdown": str(md_path),
        "html": str(html_path),
        "action_scores_jsonl": str(action_jsonl),
        "new_position_candidates_jsonl": str(candidates_jsonl),
        "simulated_holdings_csv": str(holdings_csv),
        "decision_inputs_json": str(inputs_json),
        "latest_dir": str(latest_dir),
    }
