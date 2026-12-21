from typing import Dict, List, Optional

from excel_parser import SOWData
from sow_types import get_sow_type
from currencies import convert_to_currency, DEFAULT_CURRENCY, DEFAULT_EXCHANGE_RATES


BS_CATEGORIES: Dict[str, List[str]] = {
    "current_assets": ["cash", "savings"],
    "operating_assets": ["income"],
    "investment_assets": ["investment", "retirement", "crypto"],
    "capital_assets": ["real_estate", "personal_property"],
    "current_liabilities": ["credit"],
}

BS_CATEGORY_LABELS: Dict[str, str] = {
    "current_assets": "Current Assets",
    "operating_assets": "Operating Assets",
    "investment_assets": "Investment Assets",
    "capital_assets": "Capital Assets",
    "current_liabilities": "Current Liabilities",
}


def _rates_or_default(rates: Optional[Dict[str, float]]) -> Dict[str, float]:
    return rates if rates else dict(DEFAULT_EXCHANGE_RATES)


def _get_sow_value_converted(
    sow: SOWData,
    month: str,
    extra_monthly: Optional[Dict[str, Dict[str, float]]],
    rates: Dict[str, float],
    display_currency: str,
    sow_name_to_type: Dict[str, str],
) -> float:
    val = sow.get_value(month)
    converted = convert_to_currency(val, sow.currency, display_currency, rates)
    if extra_monthly and sow.name in extra_monthly:
        addl_val = extra_monthly[sow.name].get(month, 0.0)
        if addl_val != 0:
            converted += convert_to_currency(addl_val, sow.currency, display_currency, rates)
    return converted


def _convert_sow_monthly(
    sow: SOWData,
    target_currency: str,
    rates: Dict[str, float],
    extra_monthly_vals: Optional[Dict[str, float]] = None,
) -> Dict[str, float]:
    converted = {}
    for month, value in sow.monthly_values.items():
        converted[month] = convert_to_currency(value, sow.currency, target_currency, rates)
    if extra_monthly_vals:
        extra_currency = getattr(extra_monthly_vals, '_currency', sow.currency)
        for month, value in extra_monthly_vals.items():
            converted[month] = converted.get(month, 0.0) + convert_to_currency(value, extra_currency, target_currency, rates)
    return converted


def compute_monthly_totals(
    sow_list: List[SOWData],
    extra_monthly: Dict[str, Dict[str, float]] = None,
    display_currency: str = DEFAULT_CURRENCY,
    currency_rates: Optional[Dict[str, float]] = None,
) -> Dict[str, float]:
    rates = _rates_or_default(currency_rates)
    totals: Dict[str, float] = {}

    for sow in sow_list:
        for month, value in sow.monthly_values.items():
            converted = convert_to_currency(value, sow.currency, display_currency, rates)
            totals[month] = totals.get(month, 0.0) + converted

    if extra_monthly:
        for sow_name, months_data in extra_monthly.items():
            sow_currency = DEFAULT_CURRENCY
            for sow in sow_list:
                if sow.name == sow_name:
                    sow_currency = sow.currency
                    break
            for month, value in months_data.items():
                converted = convert_to_currency(value, sow_currency, display_currency, rates)
                totals[month] = totals.get(month, 0.0) + converted

    return {m: round(v, 2) for m, v in totals.items()}


def compute_percentage_breakdown(
    sow_list: List[SOWData],
    target_months: List[str],
    extra_monthly: Dict[str, Dict[str, float]] = None,
    display_currency: str = DEFAULT_CURRENCY,
    currency_rates: Optional[Dict[str, float]] = None,
) -> Dict[str, Dict[str, float]]:
    rates = _rates_or_default(currency_rates)
    sow_values: Dict[str, Dict[str, float]] = {}

    for sow in sow_list:
        sow_values[sow.name] = {}
        for month, value in sow.monthly_values.items():
            sow_values[sow.name][month] = convert_to_currency(value, sow.currency, display_currency, rates)

    if extra_monthly:
        for sow_name, months_data in extra_monthly.items():
            sow_currency = DEFAULT_CURRENCY
            for sow in sow_list:
                if sow.name == sow_name:
                    sow_currency = sow.currency
                    break
            if sow_name not in sow_values:
                sow_values[sow_name] = {}
            for month, value in months_data.items():
                sow_values[sow_name][month] = sow_values[sow_name].get(month, 0.0) + convert_to_currency(value, sow_currency, display_currency, rates)

    month_totals: Dict[str, float] = {}
    for sow_name, months_data in sow_values.items():
        for month, value in months_data.items():
            month_totals[month] = month_totals.get(month, 0.0) + value

    percentage: Dict[str, Dict[str, float]] = {}

    for month in target_months:
        month_total = month_totals.get(month, 0.0)
        if month_total == 0:
            continue

        for sow_name, months_data in sow_values.items():
            if sow_name not in percentage:
                percentage[sow_name] = {}
            val = months_data.get(month, 0.0)
            percentage[sow_name][month] = round(
                (val / month_total) * 100, 2
            )

    return percentage


def compute_type_breakdown(
    sow_list: List[SOWData],
    target_months: List[str],
    extra_monthly: Dict[str, Dict[str, float]] = None,
    display_currency: str = DEFAULT_CURRENCY,
    currency_rates: Optional[Dict[str, float]] = None,
) -> Dict[str, Dict[str, float]]:
    rates = _rates_or_default(currency_rates)
    sow_name_to_type = {s.name: s.sow_type for s in sow_list}

    type_totals: Dict[str, Dict[str, float]] = {}

    for sow in sow_list:
        stype = sow.sow_type
        if stype not in type_totals:
            type_totals[stype] = {}

        for month, value in sow.monthly_values.items():
            converted = convert_to_currency(value, sow.currency, display_currency, rates)
            type_totals[stype][month] = (
                type_totals[stype].get(month, 0.0) + converted
            )

    if extra_monthly:
        for sow_name, months_data in extra_monthly.items():
            stype = sow_name_to_type.get(sow_name, "other")
            sow_currency = DEFAULT_CURRENCY
            for sow in sow_list:
                if sow.name == sow_name:
                    sow_currency = sow.currency
                    break
            if stype not in type_totals:
                type_totals[stype] = {}
            for month, value in months_data.items():
                converted = convert_to_currency(value, sow_currency, display_currency, rates)
                type_totals[stype][month] = (
                    type_totals[stype].get(month, 0.0) + converted
                )

    grand_totals: Dict[str, float] = {}
    for stype, months_data in type_totals.items():
        for month, value in months_data.items():
            grand_totals[month] = grand_totals.get(month, 0.0) + value

    result: Dict[str, Dict[str, float]] = {}
    for stype, months_data in type_totals.items():
        result[stype] = {}
        for month in target_months:
            month_total = grand_totals.get(month, 0.0)
            if month_total > 0:
                result[stype][month] = round(
                    (months_data.get(month, 0.0) / month_total) * 100, 2
                )
            else:
                result[stype][month] = 0.0

    return result


def compute_asset_vs_liability(
    sow_list: List[SOWData],
    target_months: List[str],
    extra_monthly: Dict[str, Dict[str, float]] = None,
    display_currency: str = DEFAULT_CURRENCY,
    currency_rates: Optional[Dict[str, float]] = None,
) -> Dict[str, Dict[str, float]]:
    rates = _rates_or_default(currency_rates)
    sow_name_to_type = {s.name: s.sow_type for s in sow_list}

    result: Dict[str, Dict[str, float]] = {
        "assets": {},
        "liabilities": {},
        "net_worth": {},
    }

    for month in target_months:
        assets = 0.0
        liabilities = 0.0

        for sow in sow_list:
            val = sow.get_value(month)
            converted = convert_to_currency(val, sow.currency, display_currency, rates)
            is_asset = get_sow_type(sow.sow_type).is_asset
            if is_asset:
                assets += converted
            else:
                liabilities += abs(converted)

        if extra_monthly:
            for sow_name, months_data in extra_monthly.items():
                val = months_data.get(month, 0.0)
                if val == 0:
                    continue
                stype = sow_name_to_type.get(sow_name, "investment")
                sow_currency = DEFAULT_CURRENCY
                for sow in sow_list:
                    if sow.name == sow_name:
                        sow_currency = sow.currency
                        break
                converted = convert_to_currency(val, sow_currency, display_currency, rates)
                is_asset = get_sow_type(stype).is_asset
                if is_asset:
                    assets += converted
                else:
                    liabilities += abs(converted)

        result["assets"][month] = round(assets, 2)
        result["liabilities"][month] = round(liabilities, 2)
        result["net_worth"][month] = round(assets - liabilities, 2)

    return result


def compute_net_worth_growth(
    sow_list: List[SOWData],
    target_months: List[str],
    extra_monthly: Dict[str, Dict[str, float]] = None,
    display_currency: str = DEFAULT_CURRENCY,
    currency_rates: Optional[Dict[str, float]] = None,
) -> Dict[str, float]:
    result = compute_asset_vs_liability(
        sow_list, target_months, extra_monthly,
        display_currency=display_currency,
        currency_rates=currency_rates,
    )

    net_worth_series = result["net_worth"]
    sorted_months = sorted(net_worth_series.keys())

    if len(sorted_months) < 2:
        return {}

    start_month = sorted_months[0]
    end_month = sorted_months[-1]
    start_val = net_worth_series[start_month]
    end_val = net_worth_series[end_month]

    if start_val == 0:
        total_growth_pct = 0.0
    else:
        total_growth_pct = round(
            ((end_val - start_val) / abs(start_val)) * 100, 2
        )

    months_count = len(sorted_months) - 1
    if months_count > 0 and start_val != 0:
        cagr = round(
            ((end_val / abs(start_val)) ** (1 / months_count) - 1) * 100, 2
        )
    else:
        cagr = 0.0

    return {
        "start_month": start_month,
        "end_month": end_month,
        "start_net_worth": start_val,
        "end_net_worth": end_val,
        "total_growth_pct": total_growth_pct,
        "monthly_cagr_pct": cagr,
    }


def compute_balance_sheet(
    sow_list: List[SOWData],
    target_months: List[str],
    extra_monthly: Dict[str, Dict[str, float]] = None,
    display_currency: str = DEFAULT_CURRENCY,
    currency_rates: Optional[Dict[str, float]] = None,
) -> dict:
    rates = _rates_or_default(currency_rates)
    sow_name_to_type = {s.name: s.sow_type for s in sow_list}

    if not target_months:
        return {"error": "No periods to report"}

    start_month = target_months[0]
    end_month = target_months[-1]

    used_sow_types = set(s.sow_type for s in sow_list)

    periods_values: Dict[str, Dict[str, float]] = {}
    for month in (start_month, end_month):
        periods_values[month] = {}
        for sow in sow_list:
            periods_values[month][sow.name] = _get_sow_value_converted(
                sow, month, extra_monthly, rates, display_currency, sow_name_to_type,
            )
        if extra_monthly:
            for sow_name, months_data in extra_monthly.items():
                raw = months_data.get(month, 0.0)
                if raw == 0 or sow_name in {s.name for s in sow_list}:
                    continue
                sow_currency = DEFAULT_CURRENCY
                converted = convert_to_currency(raw, sow_currency, display_currency, rates)
                periods_values[month][sow_name] = converted

    category_totals: Dict[str, Dict[str, float]] = {}
    for cat_key, sow_type_list in BS_CATEGORIES.items():
        category_totals[cat_key] = {start_month: 0.0, end_month: 0.0}

    for sow in sow_list:
        stype = sow.sow_type
        val_start = periods_values[start_month].get(sow.name, 0.0)
        val_end = periods_values[end_month].get(sow.name, 0.0)
        for cat_key, sow_type_list in BS_CATEGORIES.items():
            if stype in sow_type_list:
                if get_sow_type(stype).is_asset:
                    category_totals[cat_key][start_month] += val_start
                    category_totals[cat_key][end_month] += val_end
                else:
                    category_totals[cat_key][start_month] += abs(val_start)
                    category_totals[cat_key][end_month] += abs(val_end)

    for sow_name, months_data in (extra_monthly or {}).items():
        stype = sow_name_to_type.get(sow_name, "investment")
        is_asset = get_sow_type(stype).is_asset
        for cat_key, sow_type_list in BS_CATEGORIES.items():
            if stype in sow_type_list:
                raw_s = months_data.get(start_month, 0.0)
                raw_e = months_data.get(end_month, 0.0)
                val_s = convert_to_currency(raw_s, DEFAULT_CURRENCY, display_currency, rates)
                val_e = convert_to_currency(raw_e, DEFAULT_CURRENCY, display_currency, rates)
                if not is_asset:
                    val_s = abs(val_s)
                    val_e = abs(val_e)
                category_totals[cat_key][start_month] += val_s
                category_totals[cat_key][end_month] += val_e

    assets_sections = {}
    asset_categories = ["current_assets", "operating_assets", "investment_assets", "capital_assets"]
    grand_assets_start = 0.0
    grand_assets_end = 0.0

    for cat_key in asset_categories:
        items = {}
        cat_sow_types = BS_CATEGORIES[cat_key]
        for stype in cat_sow_types:
            if stype not in used_sow_types:
                continue
            section_start = 0.0
            section_end = 0.0
            for sow in sow_list:
                if sow.sow_type != stype:
                    continue
                section_start += periods_values[start_month].get(sow.name, 0.0)
                section_end += periods_values[end_month].get(sow.name, 0.0)
            if extra_monthly:
                for sow_name, months_data in extra_monthly.items():
                    if sow_name_to_type.get(sow_name) != stype:
                        continue
                    section_start += convert_to_currency(months_data.get(start_month, 0.0), DEFAULT_CURRENCY, display_currency, rates)
                    section_end += convert_to_currency(months_data.get(end_month, 0.0), DEFAULT_CURRENCY, display_currency, rates)
            if section_start == 0 and section_end == 0:
                continue
            label = get_sow_type(stype).label
            change = section_end - section_start
            change_pct = round((change / abs(section_start)) * 100, 2) if section_start != 0 else 0.0
            items[stype] = {
                "label": label,
                "historical": round(section_start, 2),
                "forecast": round(section_end, 2),
                "change": round(change, 2),
                "change_pct": change_pct,
            }
        subtotal_start = category_totals[cat_key][start_month]
        subtotal_end = category_totals[cat_key][end_month]
        assets_sections[cat_key] = {
            "label": BS_CATEGORY_LABELS[cat_key],
            "items": items,
            "subtotal_historical": round(subtotal_start, 2),
            "subtotal_forecast": round(subtotal_end, 2),
        }
        grand_assets_start += subtotal_start
        grand_assets_end += subtotal_end

    liab_sections = {}
    liab_start = 0.0
    liab_end = 0.0
    liab_categories = ["current_liabilities"]

    for cat_key in liab_categories:
        items = {}
        cat_sow_types = BS_CATEGORIES[cat_key]
        for stype in cat_sow_types:
            if stype not in used_sow_types:
                continue
            section_start = 0.0
            section_end = 0.0
            for sow in sow_list:
                if sow.sow_type != stype:
                    continue
                raw_s = periods_values[start_month].get(sow.name, 0.0)
                raw_e = periods_values[end_month].get(sow.name, 0.0)
                section_start += abs(raw_s)
                section_end += abs(raw_e)
            if extra_monthly:
                for sow_name, months_data in extra_monthly.items():
                    if sow_name_to_type.get(sow_name) != stype:
                        continue
                    raw_s = months_data.get(start_month, 0.0)
                    raw_e = months_data.get(end_month, 0.0)
                    section_start += abs(convert_to_currency(raw_s, DEFAULT_CURRENCY, display_currency, rates))
                    section_end += abs(convert_to_currency(raw_e, DEFAULT_CURRENCY, display_currency, rates))
            if section_start == 0 and section_end == 0:
                continue
            label = get_sow_type(stype).label
            change = section_end - section_start
            change_pct = round((change / abs(section_start)) * 100, 2) if section_start != 0 else 0.0
            items[stype] = {
                "label": label,
                "historical": round(section_start, 2),
                "forecast": round(section_end, 2),
                "change": round(change, 2),
                "change_pct": change_pct,
            }
        subtotal_start = category_totals[cat_key][start_month]
        subtotal_end = category_totals[cat_key][end_month]
        liab_sections[cat_key] = {
            "label": BS_CATEGORY_LABELS[cat_key],
            "items": items,
            "subtotal_historical": round(subtotal_start, 2),
            "subtotal_forecast": round(subtotal_end, 2),
        }
        liab_start += subtotal_start
        liab_end += subtotal_end

    grand_assets_start = round(grand_assets_start, 2)
    grand_assets_end = round(grand_assets_end, 2)
    liab_start = round(liab_start, 2)
    liab_end = round(liab_end, 2)

    nw_start = grand_assets_start - liab_start
    nw_end = grand_assets_end - liab_end
    nw_change = nw_end - nw_start
    nw_change_pct = round((nw_change / abs(nw_start)) * 100, 2) if nw_start != 0 else 0.0

    return {
        "display_currency": display_currency,
        "historical_month": start_month,
        "forecast_month": end_month,
        "assets": {
            "sections": assets_sections,
            "total_historical": grand_assets_start,
            "total_forecast": grand_assets_end,
            "total_change": round(grand_assets_end - grand_assets_start, 2),
            "total_change_pct": round(
                ((grand_assets_end - grand_assets_start) / abs(grand_assets_start) * 100)
                if grand_assets_start != 0 else 0.0, 2
            ),
        },
        "liabilities": {
            "sections": liab_sections,
            "total_historical": liab_start,
            "total_forecast": liab_end,
            "total_change": round(liab_end - liab_start, 2),
            "total_change_pct": round(
                ((liab_end - liab_start) / abs(liab_start) * 100)
                if liab_start != 0 else 0.0, 2
            ),
        },
        "net_worth": {
            "historical": round(nw_start, 2),
            "forecast": round(nw_end, 2),
            "change": round(nw_change, 2),
            "change_pct": nw_change_pct,
        },
        "accounting_identity_check": round(grand_assets_start - (liab_start + nw_start), 2) == 0.0
                                      and round(grand_assets_end - (liab_end + nw_end), 2) == 0.0,
        "total_balance_historical": grand_assets_start,
        "total_balance_forecast": grand_assets_end,
    }


def compute_kpis(
    sow_list: List[SOWData],
    target_months: List[str],
    extra_monthly: Dict[str, Dict[str, float]] = None,
    display_currency: str = DEFAULT_CURRENCY,
    currency_rates: Optional[Dict[str, float]] = None,
    stochastic_summary: Optional[dict] = None,
    sow_contribution_overrides: Optional[Dict[str, float]] = None,
    contribution_overrides: Optional[Dict[str, float]] = None,
) -> dict:
    rates = _rates_or_default(currency_rates)
    sow_name_to_type = {s.name: s.sow_type for s in sow_list}
    sow_contribution_overrides = sow_contribution_overrides or {}
    contribution_overrides = contribution_overrides or {}

    if not target_months:
        return {"error": "No periods"}

    start_month = target_months[0]
    end_month = target_months[-1]
    n_months = max(len(target_months) - 1, 1)

    asset_liability = compute_asset_vs_liability(
        sow_list, target_months, extra_monthly,
        display_currency=display_currency, currency_rates=rates,
    )

    assets_start = asset_liability["assets"][start_month]
    assets_end = asset_liability["assets"][end_month]
    liab_start = asset_liability["liabilities"][start_month]
    liab_end = asset_liability["liabilities"][end_month]
    nw_start = asset_liability["net_worth"][start_month]
    nw_end = asset_liability["net_worth"][end_month]

    asset_growth_pct = round(((assets_end - assets_start) / abs(assets_start)) * 100, 2) if assets_start != 0 else 0.0
    liab_growth_pct = round(((liab_end - liab_start) / abs(liab_start)) * 100, 2) if liab_start != 0 else 0.0
    nw_growth_pct = round(((nw_end - nw_start) / abs(nw_start)) * 100, 2) if nw_start != 0 else 0.0

    if assets_start > 0:
        debt_to_asset_start = round(liab_start / assets_start, 4)
        debt_to_asset_end = round(liab_end / assets_end, 4) if assets_end > 0 else 0.0
    else:
        debt_to_asset_start = 0.0
        debt_to_asset_end = 0.0

    if nw_start != 0:
        debt_to_nw_start = round(liab_start / abs(nw_start), 4)
        debt_to_nw_end = round(liab_end / abs(nw_end), 4) if nw_end != 0 else 0.0
    else:
        debt_to_nw_start = 0.0
        debt_to_nw_end = 0.0

    coverage_start = round(assets_start / liab_start, 2) if liab_start > 0 else None
    coverage_end = round(assets_end / liab_end, 2) if liab_end > 0 else None

    total_contributions = 0.0
    for sow in sow_list:
        if sow.name in sow_contribution_overrides:
            monthly_contrib = sow_contribution_overrides[sow.name]
        else:
            stype = sow.sow_type
            monthly_contrib = contribution_overrides.get(stype, get_sow_type(stype).default_monthly_contribution)
        total_contributions += monthly_contrib
    total_contributions *= n_months

    nw_delta = nw_end - nw_start
    compound_growth = nw_delta - total_contributions

    contribution_pct_of_growth = round(
        (total_contributions / nw_delta * 100), 2
    ) if nw_delta != 0 else 0.0
    compound_pct_of_growth = round(
        (compound_growth / nw_delta * 100), 2
    ) if nw_delta != 0 else 0.0

    concentration_start = {}
    concentration_end = {}
    total_assets_for_conc_start = assets_start
    total_assets_for_conc_end = assets_end
    if total_assets_for_conc_start <= 0:
        total_assets_for_conc_start = 1.0
    if total_assets_for_conc_end <= 0:
        total_assets_for_conc_end = 1.0

    for sow in sow_list:
        val_s = _get_sow_value_converted(sow, start_month, extra_monthly, rates, display_currency, sow_name_to_type)
        val_e = _get_sow_value_converted(sow, end_month, extra_monthly, rates, display_currency, sow_name_to_type)
        if get_sow_type(sow.sow_type).is_asset:
            concentration_start[sow.name] = val_s / total_assets_for_conc_start
            concentration_end[sow.name] = val_e / total_assets_for_conc_end

    if concentration_end:
        sorted_conc = sorted(concentration_end.values(), reverse=True)
        top3 = sum(sorted_conc[:3]) * 100 if len(sorted_conc) >= 3 else sum(sorted_conc) * 100
        top3 = round(top3, 2)
        hhi = round(sum((v ** 2) * 10000 for v in concentration_end.values()), 2)
    else:
        top3 = 0.0
        hhi = 0.0

    kpis = {
        "leverage": {
            "debt_to_asset_ratio": {
                "historical": debt_to_asset_start,
                "forecast": debt_to_asset_end,
                "interpretation": "Lower is healthier — < 0.5 means assets are at least twice liabilities",
            },
            "debt_to_net_worth_ratio": {
                "historical": debt_to_nw_start,
                "forecast": debt_to_nw_end,
                "interpretation": "< 1.0 is healthy, > 1.5 means significant leverage",
            },
            "asset_coverage_ratio": {
                "historical": coverage_start,
                "forecast": coverage_end,
                "interpretation": "How many times assets cover liabilities — > 2.0 is robust",
            },
        },
        "growth_quality": {
            "asset_growth_pct": asset_growth_pct,
            "liability_growth_pct": liab_growth_pct,
            "net_worth_growth_pct": nw_growth_pct,
            "asset_vs_liability_growth_pct": round(asset_growth_pct - liab_growth_pct, 2),
        },
        "contribution_efficiency": {
            "total_contributions": round(total_contributions, 2),
            "compound_growth_component": round(compound_growth, 2),
            "contribution_pct_of_growth": contribution_pct_of_growth,
            "compound_pct_of_growth": compound_pct_of_growth,
        },
        "diversification": {
            "top3_asset_concentration_pct": top3,
            "hhi_index": hhi,
            "hhi_interpretation": (
                "Concentrated" if hhi > 2500
                else "Moderately concentrated" if hhi > 1500
                else "Well diversified" if hhi > 800
                else "Highly diversified"
            ),
        },
    }

    if stochastic_summary:
        portfolio_mc = stochastic_summary.get("portfolio", {}).get("monte_carlo", {})
        if portfolio_mc:
            p5 = portfolio_mc.get("p5", 0)
            p50 = portfolio_mc.get("p50", 0)
            p95 = portfolio_mc.get("p95", 0)
            nw_end_val = nw_end if nw_end != 0 else 1.0
            kpis["scenario_resilience"] = {
                "p5_p50_spread_pct": round((p50 - p5) / nw_end_val * 100, 2),
                "p50_p95_spread_pct": round((p95 - p50) / nw_end_val * 100, 2),
                "confidence_range_width": round((p95 - p5) / nw_end_val * 100, 2),
            }
        portfolio_scenarios = stochastic_summary.get("portfolio", {}).get("scenarios_end", {})
        if portfolio_scenarios:
            conservative = portfolio_scenarios.get("conservative", 0)
            aggressive = portfolio_scenarios.get("aggressive", 0)
            nw_end_val = nw_end if nw_end != 0 else 1.0
            kpis["scenario_range"] = {
                "conservative_end": round(conservative, 2),
                "moderate_end": round(portfolio_scenarios.get("moderate", 0), 2),
                "aggressive_end": round(aggressive, 2),
                "upside_downside_spread_pct": round((aggressive - conservative) / nw_end_val * 100, 2),
            }

    return kpis


def compute_forecast_summary(
    sow_list: List[SOWData],
    target_months: List[str],
    extra_monthly: Dict[str, Dict[str, float]] = None,
    display_currency: str = DEFAULT_CURRENCY,
    currency_rates: Optional[Dict[str, float]] = None,
    stochastic_summary: Optional[dict] = None,
) -> dict:
    rates = _rates_or_default(currency_rates)
    sow_name_to_type = {s.name: s.sow_type for s in sow_list}

    if not target_months:
        return {"error": "No periods"}

    start_month = target_months[0]
    end_month = target_months[-1]
    n_months = len(target_months) - 1

    asset_liability = compute_asset_vs_liability(
        sow_list, target_months, extra_monthly,
        display_currency=display_currency, currency_rates=rates,
    )
    nw_start = asset_liability["net_worth"][start_month]
    nw_end = asset_liability["net_worth"][end_month]
    assets_start = asset_liability["assets"][start_month]
    assets_end = asset_liability["assets"][end_month]
    liab_start = asset_liability["liabilities"][start_month]
    liab_end = asset_liability["liabilities"][end_month]

    nw_growth_pct = round(((nw_end - nw_start) / abs(nw_start)) * 100, 2) if nw_start != 0 else 0.0

    type_start_totals: Dict[str, float] = {}
    type_end_totals: Dict[str, float] = {}
    for sow in sow_list:
        stype = sow.sow_type
        val_s = _get_sow_value_converted(sow, start_month, extra_monthly, rates, display_currency, sow_name_to_type)
        val_e = _get_sow_value_converted(sow, end_month, extra_monthly, rates, display_currency, sow_name_to_type)
        is_asset = get_sow_type(stype).is_asset
        if not is_asset:
            val_s = abs(val_s)
            val_e = abs(val_e)
        type_start_totals[stype] = type_start_totals.get(stype, 0.0) + val_s
        type_end_totals[stype] = type_end_totals.get(stype, 0.0) + val_e
    if extra_monthly:
        for sow_name, months_data in extra_monthly.items():
            if sow_name in {s.name for s in sow_list}:
                continue
            stype = sow_name_to_type.get(sow_name, "investment")
            val_s = convert_to_currency(months_data.get(start_month, 0.0), DEFAULT_CURRENCY, display_currency, rates)
            val_e = convert_to_currency(months_data.get(end_month, 0.0), DEFAULT_CURRENCY, display_currency, rates)
            is_asset = get_sow_type(stype).is_asset
            if not is_asset:
                val_s = abs(val_s)
                val_e = abs(val_e)
            type_start_totals[stype] = type_start_totals.get(stype, 0.0) + val_s
            type_end_totals[stype] = type_end_totals.get(stype, 0.0) + val_e

    type_contributions = {}
    for stype in set(list(type_start_totals.keys()) + list(type_end_totals.keys())):
        start_val = type_start_totals.get(stype, 0.0)
        end_val = type_end_totals.get(stype, 0.0)
        growth = end_val - start_val
        growth_pct = round((growth / abs(start_val)) * 100, 2) if start_val != 0 else 0.0
        label = get_sow_type(stype).label
        type_contributions[stype] = {
            "label": label,
            "historical": round(start_val, 2),
            "forecast": round(end_val, 2),
            "growth_abs": round(growth, 2),
            "growth_pct": growth_pct,
        }

    nw_delta = nw_end - nw_start
    top_drivers = []
    for stype, info in type_contributions.items():
        if info["growth_abs"] > 0:
            contrib_pct = round((info["growth_abs"] / nw_delta) * 100, 2) if nw_delta != 0 else 0.0
            top_drivers.append({
                "sow_type": stype,
                "label": info["label"],
                "growth_abs": info["growth_abs"],
                "growth_pct": info["growth_pct"],
                "contribution_pct_of_total": contrib_pct,
            })
    top_drivers.sort(key=lambda x: x["contribution_pct_of_total"], reverse=True)

    risk_factors = []
    for stype, info in type_contributions.items():
        stype_info = get_sow_type(stype)
        if not stype_info.is_asset and info["growth_pct"] > 0:
            risk_factors.append({
                "sow_type": stype,
                "label": info["label"],
                "warning": f"{info['label']} growing +{info['growth_pct']}% — debt is expanding",
                "severity": "high" if info["growth_pct"] > 10 else "medium",
            })
        elif stype_info.is_asset and info["growth_pct"] < 0:
            risk_factors.append({
                "sow_type": stype,
                "label": info["label"],
                "warning": f"{info['label']} declining {info['growth_pct']}% — asset erosion",
                "severity": "medium",
            })

    if liab_start > 0 and assets_start > 0:
        if liab_end > liab_start and assets_end > assets_start:
            if (liab_end / liab_start) > (assets_end / assets_start):
                risk_factors.append({
                    "sow_type": "credit",
                    "label": "Debt vs Asset Growth",
                    "warning": "Liabilities growing faster than assets — leverage increasing",
                    "severity": "high",
                })

    if not top_drivers and nw_delta > 0:
        top_drivers.append({
            "sow_type": "general",
            "label": "Net Contributions",
            "growth_abs": round(nw_delta, 2),
            "growth_pct": nw_growth_pct,
            "contribution_pct_of_total": 100.0,
        })

    if nw_growth_pct >= 30:
        bs_sentiment = "Exceptional: Strong compounding across multiple asset classes"
    elif nw_growth_pct >= 10:
        bs_sentiment = "Solid: Healthy net worth trajectory driven by asset growth"
    elif nw_growth_pct >= 0:
        bs_sentiment = "Modest: Positive but slow growth — consider optimizing contributions"
    else:
        bs_sentiment = "Warning: Net worth declining — rebalance assets or reduce debt"

    headline = f"Net worth {'grows' if nw_growth_pct >= 0 else 'declines'} {'+' if nw_growth_pct >= 0 else ''}{nw_growth_pct}% over {n_months} months"

    result = {
        "period": {
            "start": start_month,
            "end": end_month,
            "months": n_months,
            "forecast_horizon_label": f"{n_months} months ahead",
        },
        "headline": headline,
        "balance_sheet_sentiment": bs_sentiment,
        "position": {
            "display_currency": display_currency,
            "start_net_worth": round(nw_start, 2),
            "end_net_worth": round(nw_end, 2),
            "start_assets": round(assets_start, 2),
            "end_assets": round(assets_end, 2),
            "start_liabilities": round(liab_start, 2),
            "end_liabilities": round(liab_end, 2),
            "net_worth_delta": round(nw_delta, 2),
            "net_worth_growth_pct": nw_growth_pct,
        },
        "asset_breakdown": type_contributions,
        "top_growth_drivers": top_drivers[:5],
        "risk_factors": risk_factors[:5],
    }

    if stochastic_summary:
        portfolio_scenarios = stochastic_summary.get("portfolio", {}).get("scenarios_end", {})
        portfolio_mc = stochastic_summary.get("portfolio", {}).get("monte_carlo", {})
        scenario_range = {}
        for sname in ("conservative", "moderate", "aggressive"):
            if sname in portfolio_scenarios:
                scenario_range[sname] = round(portfolio_scenarios[sname], 2)
        mc_confidence = {}
        if portfolio_mc:
            mc_confidence["p5"] = round(portfolio_mc.get("p5", 0), 2)
            mc_confidence["p50"] = round(portfolio_mc.get("p50", 0), 2)
            mc_confidence["p95"] = round(portfolio_mc.get("p95", 0), 2)
        if scenario_range:
            result["scenario_range"] = scenario_range
        if mc_confidence:
            result["monte_carlo_confidence"] = mc_confidence

    return result