# LPC Lifelines Monitor

Automated situational-awareness monitoring for La Plata County OEM. The first
module watches La Plata Electric Association's public outage feed, filters
records to La Plata County, applies temperature-dependent persistence
thresholds, and sends concise state-change notifications to a dedicated
GroupMe.

The monitor is intentionally deterministic. Runtime checks do not call an AI
model and do not consume ChatGPT credits.

## Current module: LPEA power outages

Every 10 minutes the workflow:

1. Reads LPEA's current summary, outage, and polygon JSON feeds.
2. Rejects stale source data rather than interpreting it as restoration.
3. Retrieves the official La Plata County boundary from Census TIGERweb.
4. Spatially filters outage points to La Plata County.
5. Retrieves NWS hourly temperature guidance near the largest outage areas.
6. Applies the configured meter-count and persistence thresholds.
7. Sends only a new alert, material escalation, or sustained recovery message.
8. Stores state only when the alert state changes.

Exact single-customer addresses and coordinates are never included in GroupMe
messages.

## Default thresholds

| Temperature exposure | Meter threshold | Persistence |
|---|---:|---:|
| Severe cold, <= 15 F | 25 | 15 minutes |
| Cold, 15-32 F | 50 | 30 minutes |
| Mild, 32-90 F | 100 | 60 minutes |
| High heat, >= 90 F | 50 | 30 minutes |
| Any temperature | 500 | Immediate |

The temperature exposure is based on NWS hourly guidance for the next six
hours. If NWS temperature data are unavailable, the monitor uses the cold tier
instead of assuming mild conditions.

These are initial operational defaults, not adopted OEM policy. Edit
`config.json` after local review.

## Delivery setup

Delivery is disabled by default so a new deployment cannot message an existing
group accidentally.

1. Create the dedicated GroupMe group.
2. Create a GroupMe bot for that group.
3. Add its bot ID as the repository secret `GROUPME_BOT_ID`.
4. Set repository variable `DELIVERY_ENABLED` to `true`.
5. Run the `LPC Lifelines Monitor` workflow manually with `dry_run=true` first.
6. Run it again with `dry_run=false` to verify delivery.

When delivery is enabled and an alert is due, a missing or rejected GroupMe
credential causes the workflow to fail explicitly. The monitor never claims a
message was delivered without a successful GroupMe response.

## Local use

Python 3.11 or newer is recommended. The runtime has no third-party Python
dependencies.

```bash
python lifelines.py --dry-run --now 2026-12-01T21:30:00-07:00
python -m unittest discover -s tests -v
```

## Planned modules

- CDOT/COtrip highway, pass, closure, and access monitoring
- Public-warning issuance/update/cancellation and delivery verification
- Wildfire, fire-weather, smoke, and AQI monitoring
- Communications and other critical-infrastructure disruptions
- Reservoir, river, and water-system operational status

Each module should use the same principles: official sources first, geographic
filtering, explicit data freshness, state-change alerts, protected details,
and no inference that missing data mean normal conditions.
