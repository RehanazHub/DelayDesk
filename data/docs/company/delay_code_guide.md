# Corvia Airways: Delay Code Guide

| Field | Value |
|---|---|
| Document | OPS-OCC-014, Delay Code Guide |
| Version | 3.1, effective 1 January 2026 |
| Owner | Operations Control Centre (OCC), Vienna |
| Basis | IATA standard delay codes (Airport Handling Manual, AHM 730) |

Station staff enter one or more delay codes for every departure that leaves more than 15 minutes late. Each code has the number of minutes it caused and a free-text remark. The code with the most minutes is the **main cause**.

> **Codes are entered by station staff under time pressure, and they are sometimes wrong.** The OCC reviews every delay over 2 hours and writes the confirmed cause in `flights.remarks` and in the OCC duty log (`docs/ops/`). When a remark says "recode pending" or names an "actual cause", the OCC version wins.

## Codes used at Corvia

| Code | Meaning | Group | Typical EU261 view (see Claims Handbook section 6) |
|:--|:--|:--|:--|
| 11 | Late check-in, acceptance after deadline | Passenger and baggage | Not extraordinary |
| 15 | Boarding: discrepancies and paging, missing checked-in passenger | Passenger and baggage | Not extraordinary |
| 31 | Aircraft documentation late or inaccurate | Cargo and mail | Not extraordinary |
| 32 | Loading and unloading: bulky, special load, lack of staff | Handling | Not extraordinary |
| 33 | Loading equipment: lack of or breakdown | Handling | Not extraordinary |
| 41 | Aircraft defects | Technical | **Not extraordinary** |
| 42 | Scheduled maintenance, late release | Technical | Not extraordinary |
| 46 | Aircraft change for technical reasons | Technical | Not extraordinary |
| 51 | Damage during flight operations: bird or lightning strike, turbulence, heavy or overweight landing | Damage | Extraordinary for bird strikes (C-315/15), with OCC confirmation |
| 52 | Damage during ground operations: collision with ground equipment | Damage | Not extraordinary (C-394/14) |
| 61 | Flight plan: late completion or change | Operations | Not extraordinary |
| 63 | Late crew boarding or departure procedures | Crew | Not extraordinary |
| 64 | Flight deck crew shortage | Crew | Not extraordinary |
| 67 | Cabin crew shortage | Crew | Not extraordinary |
| 71 | Weather at the departure station | Weather | Extraordinary **only with evidence** |
| 72 | Weather at the destination station | Weather | Extraordinary **only with evidence** |
| 73 | Weather en route or at an alternate | Weather | Extraordinary **only with evidence** |
| 75 | De-icing of the aircraft | Weather | Extraordinary **only with evidence** of snow or freezing conditions |
| 76 | Removal of snow, ice, water or sand from the airport | Weather | Extraordinary **only with evidence** |
| 77 | Ground handling impaired by adverse weather | Weather | Extraordinary **only with evidence** |
| 81 | ATFM due to ATC en-route demand or capacity | ATC | Extraordinary **only with a matching ATFM regulation** |
| 82 | ATFM due to ATC staff or equipment en route, including industrial action | ATC | Extraordinary **only with a matching ATFM regulation** |
| 83 | ATFM due to a restriction at the destination airport | ATC | Extraordinary **only with a matching ATFM regulation** |
| 84 | ATFM due to weather at the destination | ATC and weather | Extraordinary **only with evidence** |
| 85 | Mandatory security | Airport | Extraordinary, confirmed by the OCC |
| 87 | Airport facilities: parking stands, ramp congestion | Airport | Not extraordinary |
| 89 | Restrictions at the departure airport | Airport | Extraordinary **only with a matching ATFM regulation** |
| 93 | Aircraft rotation: late arrival of the aircraft from its previous sector | Reactionary | **Follow the aircraft back.** Extraordinary only if the previous sector was (Claims Handbook section 6) |
| 96 | Operations control: rerouting, diversion, consolidation, cancellation | Operations | Look at the reason behind the decision |
| 98 | Industrial action within our own airline | Miscellaneous | **Not extraordinary** (C-195/17, C-28/20) |

## Reading ATFM regulation reasons

`external/atfm_regulations.csv` lists the air traffic flow management regulations from the European Network Manager feed. The `reason_code` column uses these values:

| Reason | Meaning |
|:--|:--|
| C | ATC capacity |
| S | ATC staffing |
| I | ATC industrial action (air traffic controllers' strike) |
| W | Weather |
| G | Aerodrome capacity |
| E | Aerodrome services |
| T | ATC equipment |
| P | Special event |

`location` is either an airport ICAO code (for example LOWW for Vienna) or an en-route control centre (see `docs/ops/route_airspace.md`).

## Reading METAR reports

`external/metar_archive.csv` holds hourly METAR weather reports for the stations and days the OCC archived.

| METAR group | Meaning |
|:--|:--|
| `FG` | Fog |
| `VV001` | Sky obscured, vertical visibility about 100 ft |
| `0100` | Visibility 100 m |
| `SN` / `-SN` | Snow / light snow |
| `TS`, `+TSRA` | Thunderstorm / heavy thunderstorm with rain |
| `CB` | Cumulonimbus cloud |
| `CAVOK` | Ceiling and visibility OK: good weather |
| `9999` | Visibility 10 km or more |
| `R29/0150N` | Runway 29 visual range 150 m, no change |
