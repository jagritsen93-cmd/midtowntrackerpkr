"""Turns what the scraper read from a MidTown seat map into counts and revenue.

MidTown draws every seat as an HTML element with a status class, so we simply COUNT them
(no image analysis). Revenue = sold seats x the price printed on that seat map."""

SOLD, RESERVED, AVAILABLE = "ta-sold", "ta-booked", "ta-available"   # 'booked' = orange 'Reserved' (someone is checking out)


def count_tiers(page):
    """page = scraper.capture() result: {"seats": [{"state", "type"}], "legend": [{"name", "price"}]}"""
    legend = page["legend"]
    type_ids = sorted({s["type"] for s in page["seats"]})
    warnings = []
    if len(legend) > 1:
        warnings.append("multi_tier_mapping_is_a_guess")
    tiers = []
    for i, tid in enumerate(type_ids):
        leg = legend[i] if i < len(legend) else (legend[0] if legend else {"name": "Seat", "price": 0})
        mine = [s for s in page["seats"] if s["type"] == tid]
        row = {"name": leg["name"], "price": leg["price"],
               "sold": sum(s["state"] == SOLD for s in mine),
               "available": sum(s["state"] == AVAILABLE for s in mine),
               "reserved": sum(s["state"] == RESERVED for s in mine),
               "total": len(mine)}
        other = row["total"] - row["sold"] - row["available"] - row["reserved"]
        if other:
            warnings.append("unknown_seat_state")
        row["revenue"] = row["sold"] * row["price"]
        tiers.append(row)
    res = {"tiers": tiers}
    for k in ("sold", "available", "reserved", "total", "revenue"):
        res[k] = sum(t[k] for t in tiers)
    if res["total"] == 0:
        warnings.append("no_seats_detected")
    if any(t["price"] == 0 for t in tiers):
        warnings.append("price_not_found")
    res["quality"] = {"status": "warning" if warnings else "unverified", "warnings": sorted(set(warnings)),
                      "tier_count": len(tiers)}
    return res
