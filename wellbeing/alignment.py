"""Descriptive SA3 alignment. Never apportion benefits or fees to component SA2s."""
import math

import pandas as pd


def combine(group):
    valid = group.distress_status.isin(["available", "caution"])
    result = {"region": group.region.iloc[0], "sa2_total": len(group), "sa2_usable": int(valid.sum()),
              "status": "incomplete"}
    if not valid.all():
        return result
    count = group.distress_count.sum()
    base = group.distress_base.sum()
    if not count or not base:
        return result
    pct = 100 * count / base
    half = 1.96 * math.sqrt(((group.distress_count * group.distress_rrmse_pct)**2).sum()) / base
    result.update(status="caution" if group.distress_status.eq("caution").any() else "available",
                  distress_pct=pct, distress_count=int(count), adults_in_scope=int(base),
                  lower95=max(0, pct-half), upper95=min(100, pct+half))
    return result


def regional(frame, money):
    rows = pd.DataFrame([dict(sa3=k, **combine(g)) for k, g in frame.groupby("sa3")]).set_index("sa3")
    rows = rows.join(money)
    rows["benefits_per_capita"] = rows.mbs + rows.pbs
    rows["matched_regions"] = 0
    # Leave the focal region out. Compare places within two percentage points of adult distress.
    for code, r in rows.dropna(subset=["distress_pct", "benefits_per_capita"]).iterrows():
        mask = ((rows.index != code) & rows.distress_pct.sub(r.distress_pct).abs().le(2)
                & rows.benefits_per_capita.notna())
        matches = rows.loc[mask, "benefits_per_capita"]
        rows.loc[code, "matched_regions"] = len(matches)
        if len(matches) >= 5:
            rows.loc[code, "median_benefits"] = matches.median()
            rows.loc[code, "difference_aud"] = r.benefits_per_capita - matches.median()
    return rows.reset_index()
