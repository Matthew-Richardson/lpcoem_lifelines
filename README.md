# LPC Lifelines Monitor

Read-only public-data aggregation for La Plata County OEM, organized by the
eight FEMA Community Lifelines. It is a situational-awareness feed, not a
definitive declaration that a lifeline is stable or unstable.

The monitor is deterministic. Runtime checks do not call an AI model or use
ChatGPT credits.

## Message policy

The workflow checks sources every 10 minutes.

- Outside the daily rollup, GroupMe receives only a new **Tracking** or
  **Monitor** item or a material worsening of an already-notified item.
- Recoveries, expirations, and routine changes are stored silently.
- At approximately **6:30 PM America/Denver**, one combined message reports the
  current data successfully retrieved from all eight lifeline categories.
- GroupMe contains only data retrieved in the current check.
- The tool has no operator input or manual-status feed.

Tracking and Monitor are notification thresholds for individual observations;
they are not classifications of the entire FEMA lifeline.

## Automated sources

| FEMA lifeline | Current public data |
|---|---|
| Safety & Security | NWS/CAP high-consequence products; active ReadyLaPlata evacuation/access zones |
| Food, Hydration & Shelter | Shelter, check-in, and animal-support information tied to active ReadyLaPlata incidents |
| Health & Medical | AirNow monitor records; NWS extreme-temperature products |
| Energy | LPEA outages spatially filtered to La Plata County; NWS temperature guidance for outage thresholds |
| Communications | NWS/CAP 911 Telephone Outage Emergency products |
| Transportation | CDOT COtrip closures and restrictions spatially intersecting La Plata County |
| Hazardous Materials | NWS/CAP hazardous-materials and radiological products |
| Water Systems | River forecasts/observations and WPC excessive-rainfall level from the LPC QPF operational monitor |

The daily GroupMe rollup contains only current retrieved data.

## LPEA notification thresholds

| Temperature exposure | Meter threshold | Persistence |
|---|---:|---:|
| Severe cold, <= 15 F | 25 | 15 minutes |
| Cold, 15-32 F | 50 | 30 minutes |
| Mild, 32-90 F | 100 | 60 minutes |
| High heat, >= 90 F | 50 | 30 minutes |
| Any temperature | 500 | Immediate |

Temperature exposure uses NWS hourly guidance for the next six hours. The
conservative cold-tier threshold is applied internally when temperature
guidance cannot be retrieved. Exact single-customer addresses and coordinates
are never included in messages.

These are initial situational-awareness defaults, not adopted OEM policy.

## Delivery setup

Delivery is disabled by default.

1. Create the dedicated GroupMe group and a GroupMe bot for it.
2. Add the bot ID as repository secret `GROUPME_BOT_ID`.
3. Set repository variable `DELIVERY_ENABLED` to `true`.
4. Run the workflow manually to verify delivery.

When delivery is enabled and a message is due, a missing or rejected GroupMe
credential fails the workflow explicitly. State is saved only after GroupMe
accepts a due message.

## Local use

Python 3.11 or newer is recommended. No third-party Python packages are
required.

```bash
python lifelines.py --dry-run
python lifelines.py --dry-run --force-daily
python -m unittest discover -s tests -v
```
