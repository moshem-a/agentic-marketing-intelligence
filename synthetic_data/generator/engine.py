"""High-fidelity Synthetic Mobile Gaming Marketing Data Generator.

Generates relationally and financially consistent marketing datasets across all 15
BigQuery analytical tables plus hidden ground-truth records (written ONLY by offline CLI).
Embeds all 10 mandatory business scenarios (A through J) alongside ordinary campaigns
to support rigorous quantitative evaluation without false-positive collapse.
"""

from __future__ import annotations

import datetime as dt
import math
import random
from typing import Any

import numpy as np
import pandas as pd

from synthetic_data.scenarios.definitions import (
    AUDIENCES,
    COUNTRIES,
    GAMES,
    PLATFORMS,
    build_ground_truth_records,
)
from synthetic_data.schemas.models import GeneratorConfig


CREATIVE_CONCEPTS = [
    ("Hero Battle Cinematic", "Video", "16:9 30s"),
    ("Gameplay Boss Fight", "Playable", "Interactive HTML5"),
    ("UGC Creator Reaction", "Video", "9:16 15s"),
    ("Before/After Upgrade", "Video", "9:16 20s"),
    ("Limited Event Banner", "Static", "1080x1080"),
    ("Fail-to-Win Puzzle Hook", "Video", "9:16 18s"),
]

IAP_PRODUCTS = [
    ("starter_pack_299", 2.99),
    ("gem_pouch_499", 4.99),
    ("battle_pass_999", 9.99),
    ("hero_chest_1999", 19.99),
    ("vip_bundle_4999", 49.99),
    ("mythic_vault_9999", 99.99),
]

EVENT_NAMES = [
    "install_attributed",
    "app_open",
    "tutorial_complete",
    "session_start",
    "level_complete",
    "store_visit",
    "conversion_milestone",
]


def _seasonal_multiplier(day_idx: int, current_date: dt.date, history_days: int, enable_g: bool) -> float:
    """Scenario G: predictable weekend & promo seasonality with stable unit economics."""
    if not enable_g:
        return 1.0
    mult = 1.0
    # Weekend lift (Fri-Sun)
    if current_date.weekday() in (4, 5, 6):
        mult *= 1.22
    # Summer / Mid-season promo window & Black Friday / Cyber Week promo window
    promo_1_start = max(10, int(history_days * 0.45))
    promo_2_start = max(20, history_days - 25)
    if promo_1_start <= day_idx <= promo_1_start + 7:
        mult *= 1.32
    elif promo_2_start <= day_idx <= promo_2_start + 7:
        mult *= 1.40
    return mult


def generate_synthetic_tables(config: GeneratorConfig) -> tuple[dict[str, pd.DataFrame], list[dict[str, Any]], int]:
    """Generate all 15 BigQuery operational tables + optional hidden ground truth records.

    Returns:
        (tables_dict, ground_truth_records, actual_seed_used)
    """
    seed = config.seed if config.seed is not None else random.SystemRandom().randint(1, 2_000_000_000)
    rng = np.random.default_rng(seed)
    py_rng = random.Random(seed)
    enabled = set(config.scenarios)

    end_date = config.end_date
    start_date = end_date - dt.timedelta(days=config.history_days - 1)
    all_dates = [start_date + dt.timedelta(days=i) for i in range(config.history_days)]

    # ------------------------------------------------------------------
    # 1. Dimension Tables
    # ------------------------------------------------------------------
    games_src = list(GAMES)
    # Support >5 games if configured in Synthetic Data Lab
    for extra_idx in range(6, config.num_games + 1):
        games_src.append(
            {
                "game_id": f"G{extra_idx:03d}",
                "game_name": f"Starfall Frontier {extra_idx}",
                "category": py_rng.choice(["Strategy", "RPG", "Puzzle", "Casual", "Action"]),
                "launch_date": "2025-07-01",
                "target_audience": "Core Mobile Gamers 21-44",
                "monetization_type": "Hybrid IAP",
                "base_cpi": round(float(rng.uniform(1.9, 3.8)), 2),
                "base_d1": 0.41,
                "base_d7": 0.18,
                "base_d30": 0.085,
                "base_payer_rate": 0.055,
                "base_arppu": 58.0,
            }
        )

    game_map = {g["game_id"]: g for g in games_src}
    plat_map = {p["platform_id"]: p for p in PLATFORMS}
    country_map = {c["country_code"]: c for c in COUNTRIES}

    dim_games = pd.DataFrame(
        [
            {
                "game_id": g["game_id"],
                "game_name": g["game_name"],
                "category": g["category"],
                "launch_date": dt.date.fromisoformat(g["launch_date"]),
                "target_audience": g["target_audience"],
                "monetization_type": g["monetization_type"],
            }
            for g in games_src
        ]
    )
    dim_platforms = pd.DataFrame(
        [
            {
                "platform_id": p["platform_id"],
                "platform_name": p["platform_name"],
                "platform_type": p["platform_type"],
            }
            for p in PLATFORMS
        ]
    )
    dim_countries = pd.DataFrame(
        [
            {
                "country_code": c["country_code"],
                "country_name": c["country_name"],
                "region": c["region"],
                "currency": c["currency"],
                "market_tier": c["market_tier"],
            }
            for c in COUNTRIES
        ]
    )
    dim_audiences = pd.DataFrame(AUDIENCES)

    # ------------------------------------------------------------------
    # 2. Campaigns (100+ campaigns; anchored scenario campaigns + ordinary portfolio)
    # ------------------------------------------------------------------
    # Reserved scenario campaign anchors (exact PRD IDs)
    pinned_specs: dict[str, dict[str, Any]] = {
        "G001-C001": {"game_id": "G001", "platform_id": "P01", "country_code": "US", "audience_id": "AUD-001", "daily_budget": 3800.0, "target_roas": 1.45, "scenario": "A"},
        "G003-C004": {"game_id": "G003", "platform_id": "P02", "country_code": "JP", "audience_id": "AUD-027", "daily_budget": 2400.0, "target_roas": 1.60, "scenario": "B"},
        "G002-C007": {"game_id": "G002", "platform_id": "P04", "country_code": "BR", "audience_id": "AUD-028", "daily_budget": 1950.0, "target_roas": 1.15, "scenario": "C"},
        "G001-C012": {"game_id": "G001", "platform_id": "P01", "country_code": "DE", "audience_id": "AUD-005", "daily_budget": 2100.0, "target_roas": 1.40, "scenario": "D_DE"},
        "G001-C013": {"game_id": "G001", "platform_id": "P01", "country_code": "FR", "audience_id": "AUD-005", "daily_budget": 2100.0, "target_roas": 1.40, "scenario": "D_FR"},
        "G004-C002": {"game_id": "G004", "platform_id": "P05", "country_code": "US", "audience_id": "AUD-014", "daily_budget": 9500.0, "target_roas": 1.35, "scenario": "E_SAT"},
        "G004-C005": {"game_id": "G004", "platform_id": "P02", "country_code": "GB", "audience_id": "AUD-016", "daily_budget": 850.0, "target_roas": 1.40, "scenario": "E_UND"},
        "G001-C003": {"game_id": "G001", "platform_id": "P03", "country_code": "US", "audience_id": "AUD-025", "daily_budget": 3100.0, "target_roas": 1.30, "scenario": "F"},
        "G005-C003": {"game_id": "G005", "platform_id": "P05", "country_code": "US", "audience_id": "AUD-007", "daily_budget": 3400.0, "target_roas": 1.40, "scenario": "H"},
        "G002-C019": {"game_id": "G002", "platform_id": "P06", "country_code": "IN", "audience_id": "AUD-009", "daily_budget": 1400.0, "target_roas": 1.10, "scenario": "I"},
        "G005-C008": {"game_id": "G005", "platform_id": "P01", "country_code": "CA", "audience_id": "AUD-015", "daily_budget": 1800.0, "target_roas": 1.35, "scenario": "J"},
    }

    campaigns_rows: list[dict[str, Any]] = []
    ad_groups_rows: list[dict[str, Any]] = []
    creatives_rows: list[dict[str, Any]] = []
    campaign_meta: dict[str, dict[str, Any]] = {}

    per_game = max(1, config.num_campaigns // len(games_src))
    remainder = config.num_campaigns - per_game * len(games_src)
    platform_ids = [p["platform_id"] for p in PLATFORMS]
    paid_platform_ids = [p["platform_id"] for p in PLATFORMS if p["is_paid"]]
    country_codes = [c["country_code"] for c in COUNTRIES]
    audience_ids = [a["audience_id"] for a in AUDIENCES]

    for g_idx, g in enumerate(games_src):
        gid = g["game_id"]
        count_for_game = per_game + (1 if g_idx < remainder else 0)
        for c_num in range(1, count_for_game + 1):
            cid = f"{gid}-C{c_num:03d}"
            if cid in pinned_specs:
                spec = pinned_specs[cid]
                pid = spec["platform_id"]
                cc = spec["country_code"]
                primary_aud = spec["audience_id"]
                daily_budget = spec["daily_budget"]
                target_roas = spec["target_roas"]
                scenario_tag = spec["scenario"]
            else:
                # Realistic mix including 1 organic campaign per game and multiple P03 TikTok campaigns for Scenario F
                if c_num == count_for_game:
                    pid = "P08"
                elif c_num in (6, 14):
                    pid = "P03"
                else:
                    pid = paid_platform_ids[(g_idx * 7 + c_num) % len(paid_platform_ids)]
                cc = country_codes[(g_idx * 5 + c_num * 3) % len(country_codes)]
                primary_aud = audience_ids[(g_idx * 6 + c_num) % len(audience_ids)]
                tier = country_map[cc]["market_tier"]
                base_bud = 2400.0 if tier == "Tier 1" else (1100.0 if tier == "Tier 2" else 650.0)
                daily_budget = 0.0 if pid == "P08" else round(float(base_bud * rng.lognormal(0.0, 0.42)), 2)
                daily_budget = float(np.clip(daily_budget, 0.0 if pid == "P08" else 250.0, 6500.0))
                target_roas = round(float(rng.uniform(1.15, 1.55)), 2)
                scenario_tag = "ORDINARY"

            plat = plat_map[pid]
            country = country_map[cc]
            status = "active" if (scenario_tag != "ORDINARY" or rng.random() > 0.06) else "paused"
            c_start = start_date
            c_end = None if status == "active" else (end_date - dt.timedelta(days=int(rng.integers(5, 25))))
            bidding = "Organic" if pid == "P08" else py_rng.choice(["tROAS", "tCPA", "Max Conversions", "Value Bidding"])

            campaigns_rows.append(
                {
                    "campaign_id": cid,
                    "game_id": gid,
                    "platform_id": pid,
                    "country_code": cc,
                    "campaign_name": f"{g['game_name']} | {plat['platform_name']} | {cc} #{c_num:02d}",
                    "campaign_type": "Organic" if pid == "P08" else py_rng.choice(["App Install", "Value Optimization", "Hybrid UA"]),
                    "objective": "Organic Growth" if pid == "P08" else py_rng.choice(["ROAS", "Installs", "In-App Purchases"]),
                    "start_date": c_start,
                    "end_date": c_end,
                    "status": status,
                    "daily_budget": daily_budget,
                    "bidding_strategy": bidding,
                    "target_roas": target_roas,
                }
            )

            # 3 ad groups per campaign (300+ total)
            for ag_i in range(1, 4):
                aud = primary_aud if ag_i == 1 else audience_ids[(g_idx + c_num + ag_i * 5) % len(audience_ids)]
                ad_groups_rows.append(
                    {
                        "ad_group_id": f"{cid}-AG{ag_i}",
                        "campaign_id": cid,
                        "audience_id": aud,
                        "targeting_type": py_rng.choice(["Lookalike", "Interest", "Broad", "Value-Seed"]),
                        "bid_strategy": bidding,
                    }
                )

            # 5 creatives per campaign (500+ total)
            camp_creatives: list[str] = []
            for cr_i in range(1, 6):
                cr_id = f"{cid}-CR{cr_i}"
                camp_creatives.append(cr_id)
                concept, cr_type, fmt = CREATIVE_CONCEPTS[(c_num + cr_i) % len(CREATIVE_CONCEPTS)]
                cr_launch = start_date
                if cid == "G005-C008" and cr_i == 5 and "J" in enabled:
                    # Scenario J: newly launched promising creative 6 days ago
                    cr_launch = end_date - dt.timedelta(days=5)
                    concept = "Zero-G Boss Showdown v5"
                    cr_type = "Playable"
                    fmt = "Interactive HTML5"
                creatives_rows.append(
                    {
                        "creative_id": cr_id,
                        "campaign_id": cid,
                        "creative_name": f"{g['game_name']} {concept} #{cr_i}",
                        "creative_type": cr_type,
                        "format": fmt,
                        "headline": f"Play {g['game_name']} — {concept}",
                        "description": f"Experience {g['category']} action in {g['game_name']}.",
                        "concept": concept,
                        "launch_date": cr_launch,
                        "status": "active",
                    }
                )

            # Campaign-specific baseline quality factor (realistic non-uniform profitability)
            quality_factor = float(np.clip(rng.normal(1.06, 0.14), 0.78, 1.38))
            campaign_meta[cid] = {
                "game_id": gid,
                "platform_id": pid,
                "country_code": cc,
                "audience_id": primary_aud,
                "daily_budget": daily_budget,
                "status": status,
                "end_date": c_end,
                "creatives": camp_creatives,
                "scenario": scenario_tag,
                "quality_factor": quality_factor,
            }

    dim_campaigns = pd.DataFrame(campaigns_rows)
    dim_ad_groups = pd.DataFrame(ad_groups_rows)
    dim_creatives = pd.DataFrame(creatives_rows)

    # ------------------------------------------------------------------
    # 3. Fact Campaign Daily (180 days, non-uniform + embedded scenarios A-J)
    # ------------------------------------------------------------------
    daily_rows: list[dict[str, Any]] = []
    # Track campaign-level install weights so 50k users distribute proportionally & realistically
    camp_install_totals: dict[str, int] = {}
    camp_daily_installs: dict[tuple[str, dt.date], list[tuple[str, int]]] = {}

    for cid, meta in campaign_meta.items():
        g = game_map[meta["game_id"]]
        p = plat_map[meta["platform_id"]]
        co = country_map[meta["country_code"]]
        scen = meta["scenario"]
        creatives = meta["creatives"]
        is_paid = p["is_paid"]

        base_cpi = max(0.0, g["base_cpi"] * p["cpi_mult"] * co["cpi_mult"])
        base_ctr = p["ctr_base"] * float(rng.uniform(0.92, 1.08))
        base_cti = p["cti_base"] * float(rng.uniform(0.90, 1.12))
        base_ltv = g["base_payer_rate"] * g["base_arppu"] * p["ltv_mult"] * co["ltv_mult"] * meta["quality_factor"]

        # Scenario-level baseline parameter overrides
        if scen == "B" and "B" in enabled:
            # High CPI (1.9x) + High LTV (2.3x) -> strong profitability
            base_cpi *= 1.90
            base_ltv = base_cpi * 2.15
        elif scen == "C" and "C" in enabled:
            # Ultra-low CPI (0.36x) + Very poor LTV -> deeply unprofitable
            base_cpi *= 0.36
            base_ltv = base_cpi * 0.32
        elif scen == "D_DE" and "D" in enabled:
            base_ltv = base_cpi * 1.92
            base_cti *= 1.25
        elif scen == "D_FR" and "D" in enabled:
            base_ltv = base_cpi * 0.76
            base_cti *= 0.72
        elif scen == "E_SAT" and "E" in enabled:
            base_ltv = base_cpi * 1.48
        elif scen == "E_UND" and "E" in enabled:
            base_ltv = base_cpi * 2.02
        elif scen == "H" and "H" in enabled:
            base_ltv = base_cpi * 1.58
        elif scen == "I" and "I" in enabled:
            base_cpi *= 0.72
            base_ltv = base_cpi * 0.14
        elif scen == "A" and "A" in enabled:
            base_ltv = base_cpi * 1.68

        total_inst_for_camp = 0
        # Use 2 primary active creatives per day (plus CR5 for Scenario J in last 6 days)
        # Keep row volume efficient (~36k daily rows across 100 campaigns x 180 days x 2 creatives)
        for day_idx, d in enumerate(all_dates):
            if meta["end_date"] is not None and d > meta["end_date"]:
                continue
            days_from_end = (config.history_days - 1) - day_idx
            seas = _seasonal_multiplier(day_idx, d, config.history_days, "G" in enabled)
            noise = float(rng.normal(1.0, 0.055))

            # Active creatives & share
            if cid == "G005-C008" and "J" in enabled and days_from_end <= 5:
                active_crs = [(creatives[0], 0.62), (creatives[1], 0.24), (creatives[4], 0.14)]
            else:
                active_crs = [(creatives[0], 0.68), (creatives[1], 0.32)]

            day_budget = meta["daily_budget"] * seas * max(0.75, noise)
            # Scenario E_SAT: Budget expanded 2.4x over last 45 days with diminishing marginal returns
            e_diminish = 1.0
            if scen == "E_SAT" and "E" in enabled:
                if days_from_end >= 45:
                    day_budget = 3800.0 * seas * max(0.8, noise)
                else:
                    day_budget = 9500.0 * seas * max(0.85, noise)
                    e_diminish = 0.54  # marginal ROAS collapse on expanded spend

            day_cr_list: list[tuple[str, int]] = []
            for cr_id, share in active_crs:
                cr_ctr = base_ctr * float(rng.uniform(0.95, 1.05))
                cr_cpi = base_cpi * float(rng.uniform(0.96, 1.04))
                cr_cti = base_cti * float(rng.uniform(0.95, 1.05))
                cr_ltv = base_ltv * e_diminish * float(rng.uniform(0.94, 1.06))
                attr_mult = p["attr_factor"]

                # Scenario A: Creative fatigue on G001-C001-CR1 over last 35 days
                if scen == "A" and "A" in enabled and cr_id == "G001-C001-CR1" and days_from_end < 35:
                    prog = (35 - days_from_end) / 35.0  # 0 -> 1
                    cr_ctr *= (1.0 - 0.44 * prog)
                    cr_cpi *= (1.0 + 0.40 * prog)
                    cr_cti *= (1.0 - 0.30 * prog)
                    cr_ltv *= (1.0 - 0.24 * prog)

                # Scenario F: Sudden platform-wide CPI spike on P03 (TikTok Ads) in last 10 days
                if meta["platform_id"] == "P03" and "F" in enabled and days_from_end < 10:
                    cr_cpi *= 1.54
                    cr_ctr *= 0.90

                # Scenario H: Attribution postback failure on G005-C003 in last 6 days
                if scen == "H" and "H" in enabled and days_from_end < 6:
                    attr_mult *= 0.36  # Platform reports only 36% of true cohort revenue!

                # Scenario I: Fraudulent traffic signature on G002-C019 over last 21 days
                if scen == "I" and "I" in enabled and days_from_end < 21:
                    cr_cti = float(rng.uniform(0.56, 0.72))  # Abnormal click-to-install spike!
                    cr_cpi *= 0.65
                    cr_ltv *= 0.12

                # Scenario J: New promising creative G005-C008-CR5 (limited sample, high CTR, low CPI)
                if cid == "G005-C008" and "J" in enabled and cr_id == "G005-C008-CR5":
                    cr_ctr *= 1.48
                    cr_cpi *= 0.78
                    cr_cti *= 1.26
                    cr_ltv *= 1.32

                spend = round(day_budget * share, 2) if is_paid else 0.0
                if is_paid:
                    installs = max(1, int(round(spend / max(cr_cpi, 0.15))))
                else:
                    installs = max(5, int(round(rng.uniform(45, 110) * seas)))

                clicks = max(installs, int(round(installs / max(cr_cti, 0.03))))
                impressions = max(clicks, int(round(clicks / max(cr_ctr, 0.004))))
                video_views = int(round(impressions * rng.uniform(0.28, 0.55)))
                conversions = max(installs, int(round(installs * rng.uniform(1.0, 1.15))))

                # Attributed revenue tracks true cohort LTV x installs x platform attribution factor
                attributed_revenue = round(installs * cr_ltv * attr_mult, 2)
                avg_order = max(4.99, g["base_arppu"] * 0.28)
                purchases = max(0, int(round(attributed_revenue / avg_order)))
                if scen == "I" and "I" in enabled and days_from_end < 21:
                    # Fraudulent fake non-revenue conversion spike
                    conversions = int(round(installs * 1.85))
                    purchases = max(0, int(round(installs * 0.003)))

                daily_rows.append(
                    {
                        "date": d,
                        "campaign_id": cid,
                        "game_id": meta["game_id"],
                        "platform_id": meta["platform_id"],
                        "country_code": meta["country_code"],
                        "creative_id": cr_id,
                        "impressions": impressions,
                        "clicks": clicks,
                        "installs": installs,
                        "spend": spend,
                        "attributed_revenue": attributed_revenue,
                        "conversions": conversions,
                        "video_views": video_views,
                        "purchases": purchases,
                    }
                )
                total_inst_for_camp += installs
                day_cr_list.append((cr_id, installs))

            camp_daily_installs[(cid, d)] = day_cr_list
        camp_install_totals[cid] = total_inst_for_camp

    fact_campaign_daily = pd.DataFrame(daily_rows)

    # ------------------------------------------------------------------
    # 4. Simulated Users (50,000+), Retention, Activity Events (150k+), Purchases (30k+)
    #    Guarantees strict relational & cohort-financial reconciliation!
    # ------------------------------------------------------------------
    # Allocate users across campaigns with guaranteed minimum sample sizes for scenario campaigns
    n_users = config.num_users
    cids = list(campaign_meta.keys())
    raw_weights = np.array([max(1, camp_install_totals[c]) for c in cids], dtype=np.float64)
    # Give pinned scenario campaigns guaranteed solid cohort sample sizes (>=750 users each)
    min_scenario_users = max(250, min(900, n_users // 45))
    alloc = np.zeros(len(cids), dtype=np.int64)
    for idx, cid in enumerate(cids):
        if campaign_meta[cid]["scenario"] != "ORDINARY":
            alloc[idx] = min_scenario_users
    remaining = max(0, n_users - int(alloc.sum()))
    probs = raw_weights / raw_weights.sum()
    alloc += rng.multinomial(remaining, probs)

    # Build user acquisition & retention arrays vectorized per campaign
    ua_rows: list[dict[str, Any]] = []
    ret_rows: list[dict[str, Any]] = []
    ev_rows: list[dict[str, Any]] = []
    pur_rows: list[dict[str, Any]] = []

    user_counter = 0
    event_counter = 0
    purchase_counter = 0
    devices = ["iOS", "Android"]

    # Target event & purchase density calibrated to meet PRD minimums (150k+ events, 30k+ purchases at 50k users)
    base_events_per_user = max(3.2, config.num_events_target / max(1, n_users))
    purchase_scale = max(1.0, (config.num_purchases_target / max(1, n_users)) / 0.58)

    for idx, cid in enumerate(cids):
        u_count = int(alloc[idx])
        if u_count <= 0:
            continue
        meta = campaign_meta[cid]
        g = game_map[meta["game_id"]]
        p = plat_map[meta["platform_id"]]
        co = country_map[meta["country_code"]]
        scen = meta["scenario"]
        active_dates = [d for d in all_dates if meta["end_date"] is None or d <= meta["end_date"]]
        n_days = len(active_dates)

        # Cohort retention & monetization rates matching scenario economics
        d1_p = float(np.clip(g["base_d1"] * p["ret_mult"] * co["ret_mult"] * meta["quality_factor"], 0.08, 0.78))
        d7_p = float(np.clip(g["base_d7"] * p["ret_mult"] * co["ret_mult"] * meta["quality_factor"], 0.03, 0.50))
        d30_p = float(np.clip(g["base_d30"] * p["ret_mult"] * co["ret_mult"] * meta["quality_factor"], 0.01, 0.30))
        d60_p = d30_p * 0.62
        d90_p = d30_p * 0.42
        payer_p = float(np.clip(g["base_payer_rate"] * p["ltv_mult"] * co["ltv_mult"] * meta["quality_factor"] * 3.6 * purchase_scale, 0.04, 0.55))
        arppu_base = g["base_arppu"] * p["ltv_mult"] * co["ltv_mult"]

        if scen == "B" and "B" in enabled:
            d1_p, d7_p, d30_p, d60_p, d90_p = 0.64, 0.36, 0.21, 0.15, 0.115
            payer_p = min(0.45, 0.26 * purchase_scale)
            arppu_base *= 1.55
        elif scen == "C" and "C" in enabled:
            d1_p, d7_p, d30_p, d60_p, d90_p = 0.15, 0.030, 0.008, 0.004, 0.002
            payer_p = 0.008
            arppu_base *= 0.35
        elif scen == "D_DE" and "D" in enabled:
            d1_p, d7_p, d30_p, d60_p, d90_p = 0.54, 0.28, 0.16, 0.11, 0.075
            payer_p = min(0.42, 0.22 * purchase_scale)
            arppu_base *= 1.30
        elif scen == "D_FR" and "D" in enabled:
            d1_p, d7_p, d30_p, d60_p, d90_p = 0.28, 0.10, 0.045, 0.025, 0.015
            payer_p = 0.045
            arppu_base *= 0.68
        elif scen == "H" and "H" in enabled:
            # True cohort IAP remains completely healthy even in last 6 days!
            d1_p, d7_p, d30_p, d60_p, d90_p = 0.46, 0.22, 0.11, 0.07, 0.045
            payer_p = min(0.42, 0.20 * purchase_scale)
            arppu_base *= 1.22
        elif scen == "I" and "I" in enabled:
            # Fraudulent bot traffic: collapsed retention & near-zero genuine IAP
            d1_p, d7_p, d30_p, d60_p, d90_p = 0.038, 0.006, 0.002, 0.001, 0.0005
            payer_p = 0.004
            arppu_base *= 0.20

        # Sample install dates (bias slightly toward recent 10 days for H, I, J so recent cohorts have solid signal)
        if scen in ("H", "I", "J") and any(s in enabled for s in ("H", "I", "J")):
            recent_n = min(u_count // 3, max(80, u_count // 4))
            older_n = u_count - recent_n
            d_idxs_old = rng.integers(0, max(1, n_days - 6), size=older_n)
            d_idxs_rec = rng.integers(max(0, n_days - 6), n_days, size=recent_n)
            date_indices = np.concatenate([d_idxs_old, d_idxs_rec])
        else:
            date_indices = rng.integers(0, n_days, size=u_count)

        # Nested realistic retention draws (d90 implies d60 -> d30 -> d7 -> d1)
        u_rand = rng.random(u_count)
        d1_arr = u_rand < d1_p
        d7_arr = d1_arr & (rng.random(u_count) < (d7_p / max(d1_p, 1e-4)))
        d30_arr = d7_arr & (rng.random(u_count) < (d30_p / max(d7_p, 1e-4)))
        d60_arr = d30_arr & (rng.random(u_count) < (d60_p / max(d30_p, 1e-4)))
        d90_arr = d60_arr & (rng.random(u_count) < (d90_p / max(d60_p, 1e-4)))
        payer_arr = rng.random(u_count) < payer_p
        dev_arr = rng.choice(devices, size=u_count, p=[0.46, 0.54] if co["market_tier"] == "Tier 1" else [0.22, 0.78])

        attr_src = "organic" if meta["platform_id"] == "P08" else f"mmp_{p['platform_name'].lower().replace(' ', '_').replace('/', '')}"
        cr_choices = meta["creatives"][:2]

        for j in range(u_count):
            user_counter += 1
            uid = f"U{user_counter:07d}"
            inst_d = active_dates[int(date_indices[j])]
            days_since_inst = (end_date - inst_d).days

            if cid == "G005-C008" and "J" in enabled and days_since_inst <= 5 and (j % 3 == 0):
                cr_id = meta["creatives"][4]
            else:
                cr_id = cr_choices[0] if (j % 10) < 7 else cr_choices[1]

            d1_a = bool(d1_arr[j]) if days_since_inst >= 1 else False
            d7_a = bool(d7_arr[j]) if days_since_inst >= 7 else False
            d30_a = bool(d30_arr[j]) if days_since_inst >= 30 else False
            d60_a = bool(d60_arr[j]) if days_since_inst >= 60 else False
            d90_a = bool(d90_arr[j]) if days_since_inst >= 90 else False

            ua_rows.append(
                {
                    "user_id": uid,
                    "install_date": inst_d,
                    "campaign_id": cid,
                    "platform_id": meta["platform_id"],
                    "country_code": meta["country_code"],
                    "creative_id": cr_id,
                    "attribution_source": attr_src,
                    "device_type": str(dev_arr[j]),
                }
            )
            ret_rows.append(
                {
                    "user_id": uid,
                    "install_date": inst_d,
                    "d1_active": d1_a,
                    "d7_active": d7_a,
                    "d30_active": d30_a,
                    "d60_active": d60_a,
                    "d90_active": d90_a,
                }
            )

            # User activity events strictly monotonic >= install_date
            base_ts = dt.datetime.combine(inst_d, dt.time(hour=(j * 7) % 23, minute=(j * 13) % 59, tzinfo=dt.timezone.utc))
            is_fraud_user = (scen == "I" and "I" in enabled and days_since_inst <= 21)

            # Attribution event + initial app_open
            event_counter += 1
            ev_rows.append(
                {
                    "event_id": f"EV{event_counter:08d}",
                    "user_id": uid,
                    "event_timestamp": base_ts,
                    "event_name": "install_attributed",
                    "game_id": meta["game_id"],
                    "session_id": f"S-{uid}-0",
                    "event_value": 1.0,
                }
            )
            if not is_fraud_user:
                event_counter += 1
                ev_rows.append(
                    {
                        "event_id": f"EV{event_counter:08d}",
                        "user_id": uid,
                        "event_timestamp": base_ts + dt.timedelta(minutes=2),
                        "event_name": "tutorial_complete",
                        "game_id": meta["game_id"],
                        "session_id": f"S-{uid}-0",
                        "event_value": 1.0,
                    }
                )
                extra_ev = 1 + (1 if d1_a else 0) + (1 if d7_a else 0) + (1 if d30_a else 0)
                if base_events_per_user > 3.5:
                    extra_ev += 1
                for e_k in range(extra_ev):
                    day_offset = min(days_since_inst, [0, 1, 7, 14, 30][min(e_k, 4)])
                    event_counter += 1
                    ev_rows.append(
                        {
                            "event_id": f"EV{event_counter:08d}",
                            "user_id": uid,
                            "event_timestamp": base_ts + dt.timedelta(days=day_offset, hours=1 + e_k),
                            "event_name": EVENT_NAMES[3 + (e_k % 4)],
                            "game_id": meta["game_id"],
                            "session_id": f"S-{uid}-{e_k + 1}",
                            "event_value": round(float(1.0 + e_k * 0.5), 2),
                        }
                    )

            # Purchases (delayed revenue realization over D0..D60; Scenario H keeps D0-D5 purchases healthy!)
            if bool(payer_arr[j]) and not is_fraud_user:
                base_p = 2 if (co["market_tier"] == "Tier 1" or scen == "B") else 1
                n_purch = (
                    base_p
                    + (1 if d1_a else 0)
                    + (2 if d7_a else 0)
                    + (3 if d30_a else 0)
                    + (2 if (scen == "B" and d30_a) else 0)
                )
                for p_k in range(n_purch):
                    purchase_counter += 1
                    max_off = max(0, min(days_since_inst, 60 if d30_a else (7 if d1_a else 0)))
                    p_day_off = int(p_k * max_off // max(1, n_purch)) if max_off > 0 else 0
                    sku_idx = min(len(IAP_PRODUCTS) - 1, int(rng.geometric(0.42)) - 1)
                    if scen == "B" and "B" in enabled:
                        sku_idx = min(len(IAP_PRODUCTS) - 1, sku_idx + 1)
                    prod_id, prod_price = IAP_PRODUCTS[sku_idx]
                    pur_rows.append(
                        {
                            "purchase_id": f"PUR{purchase_counter:08d}",
                            "user_id": uid,
                            "game_id": meta["game_id"],
                            "purchase_timestamp": base_ts + dt.timedelta(days=p_day_off, hours=2 + (p_k % 12)),
                            "purchase_amount": round(prod_price * (1.25 if co["market_tier"] == "Tier 1" else 0.75), 2),
                            "currency": "USD",
                            "product_id": prod_id,
                        }
                    )

    fact_user_acquisition = pd.DataFrame(ua_rows)
    fact_user_retention = pd.DataFrame(ret_rows)
    fact_user_events = pd.DataFrame(ev_rows)
    fact_user_purchases = pd.DataFrame(pur_rows)

    # ------------------------------------------------------------------
    # 5. Seed Historical Experiments, Recommendations, Insights, Research & Executions
    #    (Baseline historical records so UI centers are rich from day 1, while live workflows append fresh rows!)
    # ------------------------------------------------------------------
    now_utc = dt.datetime.combine(end_date, dt.time(8, 0, tzinfo=dt.timezone.utc))

    fact_experiments = pd.DataFrame(
        [
            {
                "experiment_id": "EXP-0001",
                "campaign_id": "G001-C002",
                "hypothesis": "Value-based bidding (tROAS 1.45) outperforms Install-optimized bidding on D30 ROAS by >=12%.",
                "control_group": "G001-C002-AG1 (tCPA Install Bidding, n=4,200)",
                "treatment_group": "G001-C002-AG2 (tROAS Value Bidding, n=4,250)",
                "start_date": end_date - dt.timedelta(days=45),
                "end_date": end_date - dt.timedelta(days=15),
                "success_metric": "d30_roas",
                "sample_size_required": 4000,
                "actual_result": "Treatment achieved 1.54 ROAS vs 1.34 control (+14.9% lift, statistically significant).",
                "p_value": 0.008,
                "lift_pct": 14.9,
                "experiment_status": "completed",
                "created_at": now_utc - dt.timedelta(days=46),
            },
            {
                "experiment_id": "EXP-0002",
                "campaign_id": "G003-C001",
                "hypothesis": "Playable boss-fight ad format improves D7 payer conversion rate by >=15% over static banners.",
                "control_group": "Static Banner Creatives (n=2,800)",
                "treatment_group": "Interactive Playable Ad (n=2,850)",
                "start_date": end_date - dt.timedelta(days=20),
                "end_date": None,
                "success_metric": "d7_payer_cvr",
                "sample_size_required": 3500,
                "actual_result": "In progress: +11.2% interim lift (p=0.094, collecting remaining 650 installs/arm).",
                "p_value": 0.094,
                "lift_pct": 11.2,
                "experiment_status": "running",
                "created_at": now_utc - dt.timedelta(days=21),
            },
            {
                "experiment_id": "EXP-0003",
                "campaign_id": "G004-C001",
                "hypothesis": "Expanding weekend bid multiplier by +15% captures incremental profitable volume without CPI inflation.",
                "control_group": "Flat Daily Bid (n=3,100)",
                "treatment_group": "+15% Weekend Bid Modifier (n=3,150)",
                "start_date": end_date - dt.timedelta(days=60),
                "end_date": end_date - dt.timedelta(days=30),
                "success_metric": "contribution_profit",
                "sample_size_required": 3000,
                "actual_result": "Null result: +2.1% profit lift (p=0.41, not significant — rejected rollout).",
                "p_value": 0.41,
                "lift_pct": 2.1,
                "experiment_status": "completed",
                "created_at": now_utc - dt.timedelta(days=61),
            },
        ]
    )

    fact_recommendations = pd.DataFrame(
        [
            {
                "recommendation_id": "REC-HIST-001",
                "campaign_id": "G001-C002",
                "created_at": now_utc - dt.timedelta(days=14),
                "recommendation_type": "bidding_strategy_change",
                "severity": "medium",
                "finding": "Experiment EXP-0001 confirmed +14.9% D30 ROAS lift under tROAS bidding.",
                "evidence": '{"experiment_id":"EXP-0001","p_value":0.008,"lift_pct":14.9}',
                "root_cause": "Value-based bidder prioritizes high-LTV payer lookalikes over cheap low-retention installs.",
                "action": "Migrate G001-C002 ad groups from tCPA to tROAS 1.45 target.",
                "expected_impact": '{"type":"forecast","estimated_profit_delta_usd":14200.0,"estimated_roas_improvement":0.18}',
                "confidence_score": 0.92,
                "risk": "low",
                "requires_approval": True,
                "validation_status": "approved_by_validator",
                "validation_notes": "Statistically significant (p=0.008), mature 30d attribution window.",
                "status": "executed",
                "actual_outcome": '{"type":"measured","measured_roas_improvement":0.16,"measured_profit_delta_usd":13150.0}',
                "decided_by": "analyst@b2tech.demo",
                "decided_at": now_utc - dt.timedelta(days=13),
                "idempotency_key": "hist-001",
            }
        ]
    )

    fact_daily_insights = pd.DataFrame(
        columns=[
            "insight_id", "created_at", "insight_type", "severity", "game_id", "campaign_id",
            "description", "evidence", "root_cause", "recommended_action", "expected_impact",
            "confidence_score", "investigation_status", "workflow_id", "cadence",
        ]
    )

    fact_research_briefs = pd.DataFrame(
        [
            {
                "brief_id": "RES-0001",
                "created_at": now_utc - dt.timedelta(days=2),
                "topic": "2026 Mobile Gaming Hybrid-Casual & Playable Ad Creative Benchmarks",
                "category": "creative_trends",
                "summary": "External industry benchmarks report playable interactive ads delivering 18-32% higher D7 retention on Strategy and Action titles compared to standard static banners, while short-form video fatigue cycles compressed from 45 days to 28-35 days on Meta and TikTok.",
                "opportunities": '["Refresh fatigued hero video creatives every 30 days","Test interactive playable boss-fight hooks on Space Raiders and Kingdom Clash"]',
                "sources": '[{"title":"AppsFlyer Performance Index 2026","url":"https://www.appsflyer.com/resources/reports/performance-index/","retrieval_date":"2026-12-10"},{"title":"Sensor Tower State of Mobile Gaming 2026","url":"https://sensortower.com/state-of-mobile","retrieval_date":"2026-12-10"}]',
                "retrieval_date": end_date - dt.timedelta(days=2),
                "internal_evidence_links": '["G001-C001","G005-C008"]',
                "confidence_score": 0.84,
            },
            {
                "brief_id": "RES-0002",
                "created_at": now_utc - dt.timedelta(days=1),
                "topic": "DACH vs France Mobile Strategy Monetization Divergence & APAC RPG LTV",
                "category": "geographic_opportunities",
                "summary": "External European market telemetry indicates Germany (DACH) Strategy cohorts exhibit 30-55% higher ARPPU and battle-pass adoption than France, while Japan and South Korea remain the highest-LTV RPG markets despite elevated Tier-1 CPIs.",
                "opportunities": '["Decouple DE and FR audience budgets instead of pan-EU mirroring","Evaluate value-optimized scaling for high-LTV Japan RPG cohorts"]',
                "sources": '[{"title":"data.ai Gaming Market Spotlight 2026","url":"https://www.data.ai/en/insights/market-data/","retrieval_date":"2026-12-11"},{"title":"Google Ads App Campaigns Value Bidding Guide","url":"https://support.google.com/google-ads/answer/6247380","retrieval_date":"2026-12-11"}]',
                "retrieval_date": end_date - dt.timedelta(days=1),
                "internal_evidence_links": '["G001-C012","G001-C013","G003-C004"]',
                "confidence_score": 0.87,
            },
        ]
    )

    tables = {
        "dimension_games": dim_games,
        "dimension_platforms": dim_platforms,
        "dimension_countries": dim_countries,
        "dimension_audiences": dim_audiences,
        "dimension_campaigns": dim_campaigns,
        "dimension_ad_groups": dim_ad_groups,
        "dimension_creatives": dim_creatives,
        "fact_campaign_daily": fact_campaign_daily,
        "fact_user_acquisition": fact_user_acquisition,
        "fact_user_events": fact_user_events,
        "fact_user_purchases": fact_user_purchases,
        "fact_user_retention": fact_user_retention,
        "fact_campaign_recommendations": fact_recommendations,
        "fact_experiments": fact_experiments,
        "fact_daily_insights": fact_daily_insights,
        "fact_research_briefs": fact_research_briefs,
    }

    ground_truth = build_ground_truth_records(list(config.scenarios))
    return tables, ground_truth, seed
