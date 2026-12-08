# NYC Bike Router: eval results

## Part A: this app vs plain routing and Google
15 trips across the five boroughs, run 2026-12-08 00:44 UTC. Every route is scored by the same code (USGS 10 m elevation with LiDAR bridge decks, NYC DOT lanes, NYC Parks trees and parks). Climb limits come from the survey: new rider (hills 1, speed 2) = 3%, default (all 3s) and scenic explorer (hills 3, speed 1, scenery 5) = 7%. The scenic explorer is in no hurry, so the app may take a longer route through a park or along a greenway (a green detour). A long climb is one over the limit that is too long to walk.

### Averages over trips
| Rider | Route from | Trips | Meets climb limit | Long climbs (total) | Steepest climb % | Climbing m | Protected lane | No lane | Scenery 0-1 | Beside park or on greenway | Green detours | Miles |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| new rider | this app | 15 | 33% | 21 | 7.46 | 37.1 | 56% | 20% | 0.52 | 36% | 0 | 3.08 |
| new rider | plain routing | 15 | 33% | 24 | 7.41 | 35.6 | 49% | 32% | 0.51 | 37% | 0 | 2.95 |
| new rider | Google | 15 | 27% | 25 | 7.25 | 42.9 | 46% | 28% | 0.52 | 34% | 0 | 3.07 |
| default | this app | 15 | 67% | 11 | 7.41 | 36.8 | 50% | 32% | 0.50 | 36% | 0 | 3.00 |
| default | plain routing | 15 | 67% | 10 | 7.41 | 35.6 | 49% | 32% | 0.51 | 37% | 0 | 2.95 |
| default | Google | 15 | 47% | 11 | 7.25 | 42.9 | 46% | 28% | 0.52 | 34% | 0 | 3.07 |
| scenic explorer | this app | 15 | 53% | 11 | 7.53 | 39.5 | 54% | 21% | 0.61 | 47% | 5 | 3.33 |
| scenic explorer | plain routing | 15 | 67% | 10 | 7.41 | 35.6 | 49% | 32% | 0.51 | 37% | 0 | 2.95 |
| scenic explorer | Google | 15 | 47% | 11 | 7.25 | 42.9 | 46% | 28% | 0.52 | 34% | 0 | 3.07 |

### Per trip
| Trip | Rider | Route from | Meets limit | Steepest % | Protected | Scenery | Miles | Detour through | Error |
|---|---|---|---|---|---|---|---|---|---|
| t01 | new rider | this app | no | 10.7 | 0% | 0.35 | 1.13 |  |  |
| t01 | new rider | plain routing | no | 10.7 | 0% | 0.35 | 1.12 |  |  |
| t01 | new rider | Google | no | 10.6 | 0% | 0.40 | 1.17 |  |  |
| t01 | default | this app | yes | 10.7 | 0% | 0.35 | 1.12 |  |  |
| t01 | default | plain routing | yes | 10.7 | 0% | 0.35 | 1.12 |  |  |
| t01 | default | Google | no | 10.6 | 0% | 0.40 | 1.17 |  |  |
| t01 | scenic explorer | this app | yes | 10.8 | 0% | 0.46 | 1.25 |  |  |
| t01 | scenic explorer | plain routing | yes | 10.7 | 0% | 0.35 | 1.12 |  |  |
| t01 | scenic explorer | Google | no | 10.6 | 0% | 0.40 | 1.17 |  |  |
| t02 | new rider | this app | no | 11.1 | 73% | 0.68 | 12.9 |  |  |
| t02 | new rider | plain routing | no | 11.1 | 66% | 0.77 | 12.1 |  |  |
| t02 | new rider | Google | no | 11.1 | 63% | 0.76 | 12.2 |  |  |
| t02 | default | this app | no | 11.1 | 73% | 0.68 | 12.9 |  |  |
| t02 | default | plain routing | no | 11.1 | 66% | 0.77 | 12.1 |  |  |
| t02 | default | Google | no | 11.1 | 63% | 0.76 | 12.2 |  |  |
| t02 | scenic explorer | this app | no | 11.1 | 66% | 0.77 | 12.1 |  |  |
| t02 | scenic explorer | plain routing | no | 11.1 | 66% | 0.77 | 12.1 |  |  |
| t02 | scenic explorer | Google | no | 11.1 | 63% | 0.76 | 12.2 |  |  |
| t03 | new rider | this app | yes | 7.30 | 89% | 0.73 | 3.10 |  |  |
| t03 | new rider | plain routing | yes | 7.30 | 89% | 0.73 | 3.10 |  |  |
| t03 | new rider | Google | yes | 4.90 | 56% | 0.47 | 3.10 |  |  |
| t03 | default | this app | yes | 7.30 | 89% | 0.73 | 3.10 |  |  |
| t03 | default | plain routing | yes | 7.30 | 89% | 0.73 | 3.10 |  |  |
| t03 | default | Google | yes | 4.90 | 56% | 0.47 | 3.10 |  |  |
| t03 | scenic explorer | this app | yes | 7.30 | 91% | 0.80 | 4.08 | Manhattan Waterfront |  |
| t03 | scenic explorer | plain routing | yes | 7.30 | 89% | 0.73 | 3.10 |  |  |
| t03 | scenic explorer | Google | yes | 4.90 | 56% | 0.47 | 3.10 |  |  |
| t04 | new rider | this app | no | 4.40 | 78% | 0.33 | 1.96 |  |  |
| t04 | new rider | plain routing | no | 4.40 | 78% | 0.33 | 1.96 |  |  |
| t04 | new rider | Google | no | 4.30 | 78% | 0.33 | 1.93 |  |  |
| t04 | default | this app | yes | 4.40 | 78% | 0.33 | 1.96 |  |  |
| t04 | default | plain routing | yes | 4.40 | 78% | 0.33 | 1.96 |  |  |
| t04 | default | Google | yes | 4.30 | 78% | 0.33 | 1.93 |  |  |
| t04 | scenic explorer | this app | yes | 4.40 | 78% | 0.33 | 1.96 |  |  |
| t04 | scenic explorer | plain routing | yes | 4.40 | 78% | 0.33 | 1.96 |  |  |
| t04 | scenic explorer | Google | yes | 4.30 | 78% | 0.33 | 1.93 |  |  |
| t05 | new rider | this app | no | 7.60 | 68% | 0.19 | 2.08 |  |  |
| t05 | new rider | plain routing | no | 7.60 | 68% | 0.19 | 2.08 |  |  |
| t05 | new rider | Google | no | 4.00 | 68% | 0.21 | 2.09 |  |  |
| t05 | default | this app | no | 7.60 | 68% | 0.19 | 2.08 |  |  |
| t05 | default | plain routing | no | 7.60 | 68% | 0.19 | 2.08 |  |  |
| t05 | default | Google | yes | 4.00 | 68% | 0.21 | 2.09 |  |  |
| t05 | scenic explorer | this app | no | 7.60 | 75% | 0.39 | 2.73 | Brooklyn Waterfront |  |
| t05 | scenic explorer | plain routing | no | 7.60 | 68% | 0.19 | 2.08 |  |  |
| t05 | scenic explorer | Google | yes | 4.00 | 68% | 0.21 | 2.09 |  |  |
| t06 | new rider | this app | no | 7.90 | 68% | 0.35 | 2.83 |  |  |
| t06 | new rider | plain routing | no | 7.90 | 68% | 0.35 | 2.83 |  |  |
| t06 | new rider | Google | no | 7.60 | 68% | 0.34 | 2.83 |  |  |
| t06 | default | this app | yes | 7.90 | 68% | 0.35 | 2.83 |  |  |
| t06 | default | plain routing | yes | 7.90 | 68% | 0.35 | 2.83 |  |  |
| t06 | default | Google | no | 7.60 | 68% | 0.34 | 2.83 |  |  |
| t06 | scenic explorer | this app | yes | 5.90 | 62% | 0.53 | 3.84 | Queensbridge Park |  |
| t06 | scenic explorer | plain routing | yes | 7.90 | 68% | 0.35 | 2.83 |  |  |
| t06 | scenic explorer | Google | no | 7.60 | 68% | 0.34 | 2.83 |  |  |
| t07 | new rider | this app | no | 11.9 | 86% | 0.92 | 2.24 |  |  |
| t07 | new rider | plain routing | no | 11.9 | 86% | 0.92 | 2.24 |  |  |
| t07 | new rider | Google | no | 11.4 | 52% | 0.94 | 2.75 |  |  |
| t07 | default | this app | no | 11.9 | 86% | 0.92 | 2.24 |  |  |
| t07 | default | plain routing | no | 11.9 | 86% | 0.92 | 2.24 |  |  |
| t07 | default | Google | no | 11.4 | 52% | 0.94 | 2.75 |  |  |
| t07 | scenic explorer | this app | no | 11.9 | 86% | 0.92 | 2.24 |  |  |
| t07 | scenic explorer | plain routing | no | 11.9 | 86% | 0.92 | 2.24 |  |  |
| t07 | scenic explorer | Google | no | 11.4 | 52% | 0.94 | 2.75 |  |  |
| t08 | new rider | this app | no | 8.20 | 100% | 0.32 | 0.74 |  |  |
| t08 | new rider | plain routing | no | 8.20 | 100% | 0.32 | 0.74 |  |  |
| t08 | new rider | Google | no | 8.50 | 100% | 0.31 | 0.76 |  |  |
| t08 | default | this app | no | 8.20 | 100% | 0.32 | 0.74 |  |  |
| t08 | default | plain routing | no | 8.20 | 100% | 0.32 | 0.74 |  |  |
| t08 | default | Google | no | 8.50 | 100% | 0.31 | 0.76 |  |  |
| t08 | scenic explorer | this app | no | 8.20 | 100% | 0.32 | 0.74 |  |  |
| t08 | scenic explorer | plain routing | no | 8.20 | 100% | 0.32 | 0.74 |  |  |
| t08 | scenic explorer | Google | no | 8.50 | 100% | 0.31 | 0.76 |  |  |
| t09 | new rider | this app | yes | 3.40 | 32% | 0.27 | 1.23 |  |  |
| t09 | new rider | plain routing | yes | 3.40 | 32% | 0.27 | 1.23 |  |  |
| t09 | new rider | Google | yes | 2.50 | 0% | 0.60 | 0.90 |  |  |
| t09 | default | this app | yes | 3.40 | 32% | 0.27 | 1.23 |  |  |
| t09 | default | plain routing | yes | 3.40 | 32% | 0.27 | 1.23 |  |  |
| t09 | default | Google | yes | 2.50 | 0% | 0.60 | 0.90 |  |  |
| t09 | scenic explorer | this app | yes | 6.30 | 18% | 0.61 | 1.58 |  |  |
| t09 | scenic explorer | plain routing | yes | 3.40 | 32% | 0.27 | 1.23 |  |  |
| t09 | scenic explorer | Google | yes | 2.50 | 0% | 0.60 | 0.90 |  |  |
| t10 | new rider | this app | yes | 10.7 | 62% | 0.28 | 3.93 |  |  |
| t10 | new rider | plain routing | yes | 10.7 | 62% | 0.28 | 3.93 |  |  |
| t10 | new rider | Google | no | 10.1 | 27% | 0.37 | 4.11 |  |  |
| t10 | default | this app | yes | 10.7 | 62% | 0.28 | 3.93 |  |  |
| t10 | default | plain routing | yes | 10.7 | 62% | 0.28 | 3.93 |  |  |
| t10 | default | Google | no | 10.1 | 27% | 0.37 | 4.11 |  |  |
| t10 | scenic explorer | this app | no | 10.8 | 41% | 0.61 | 5.46 | Harlem River Park |  |
| t10 | scenic explorer | plain routing | yes | 10.7 | 62% | 0.28 | 3.93 |  |  |
| t10 | scenic explorer | Google | no | 10.1 | 27% | 0.37 | 4.11 |  |  |
| t11 | new rider | this app | yes | 3.70 | 0% | 0.58 | 1.47 |  |  |
| t11 | new rider | plain routing | yes | 3.70 | 0% | 0.58 | 1.47 |  |  |
| t11 | new rider | Google | yes | 4.60 | 0% | 0.53 | 1.67 |  |  |
| t11 | default | this app | yes | 3.70 | 0% | 0.58 | 1.47 |  |  |
| t11 | default | plain routing | yes | 3.70 | 0% | 0.58 | 1.47 |  |  |
| t11 | default | Google | yes | 4.60 | 0% | 0.53 | 1.67 |  |  |
| t11 | scenic explorer | this app | yes | 3.70 | 0% | 0.58 | 1.47 |  |  |
| t11 | scenic explorer | plain routing | yes | 3.70 | 0% | 0.58 | 1.47 |  |  |
| t11 | scenic explorer | Google | yes | 4.60 | 0% | 0.53 | 1.67 |  |  |
| t12 | new rider | this app | no | 6.40 | 4% | 0.92 | 1.77 |  |  |
| t12 | new rider | plain routing | no | 6.40 | 4% | 0.92 | 1.77 |  |  |
| t12 | new rider | Google | no | 8.30 | 10% | 0.86 | 2.11 |  |  |
| t12 | default | this app | yes | 6.40 | 4% | 0.92 | 1.77 |  |  |
| t12 | default | plain routing | yes | 6.40 | 4% | 0.92 | 1.77 |  |  |
| t12 | default | Google | no | 8.30 | 10% | 0.86 | 2.11 |  |  |
| t12 | scenic explorer | this app | yes | 6.40 | 4% | 0.92 | 1.77 |  |  |
| t12 | scenic explorer | plain routing | yes | 6.40 | 4% | 0.92 | 1.77 |  |  |
| t12 | scenic explorer | Google | no | 8.30 | 10% | 0.86 | 2.11 |  |  |
| t13 | new rider | this app | no | 7.20 | 60% | 0.48 | 2.54 |  |  |
| t13 | new rider | plain routing | no | 4.30 | 6% | 0.34 | 1.85 |  |  |
| t13 | new rider | Google | no | 3.50 | 60% | 0.36 | 2.10 |  |  |
| t13 | default | this app | yes | 4.30 | 6% | 0.34 | 1.85 |  |  |
| t13 | default | plain routing | yes | 4.30 | 6% | 0.34 | 1.85 |  |  |
| t13 | default | Google | yes | 3.50 | 60% | 0.36 | 2.10 |  |  |
| t13 | scenic explorer | this app | no | 7.20 | 60% | 0.48 | 2.54 |  |  |
| t13 | scenic explorer | plain routing | yes | 4.30 | 6% | 0.34 | 1.85 |  |  |
| t13 | scenic explorer | Google | yes | 3.50 | 60% | 0.36 | 2.10 |  |  |
| t14 | new rider | this app | yes | 2.40 | 76% | 0.96 | 6.11 |  |  |
| t14 | new rider | plain routing | yes | 2.40 | 82% | 1.00 | 6.15 |  |  |
| t14 | new rider | Google | yes | 8.30 | 69% | 0.88 | 6.14 |  |  |
| t14 | default | this app | yes | 2.40 | 76% | 0.96 | 6.11 |  |  |
| t14 | default | plain routing | yes | 2.40 | 82% | 1.00 | 6.15 |  |  |
| t14 | default | Google | yes | 8.30 | 69% | 0.88 | 6.14 |  |  |
| t14 | scenic explorer | this app | yes | 2.40 | 82% | 1.00 | 6.15 | Historic Brooklyn |  |
| t14 | scenic explorer | plain routing | yes | 2.40 | 82% | 1.00 | 6.15 |  |  |
| t14 | scenic explorer | Google | yes | 8.30 | 69% | 0.88 | 6.14 |  |  |
| t15 | new rider | this app | no | 9.00 | 42% | 0.42 | 2.13 |  |  |
| t15 | new rider | plain routing | no | 11.2 | 1% | 0.31 | 1.66 |  |  |
| t15 | new rider | Google | no | 9.10 | 42% | 0.42 | 2.13 |  |  |
| t15 | default | this app | no | 11.2 | 1% | 0.31 | 1.66 |  |  |
| t15 | default | plain routing | no | 11.2 | 1% | 0.31 | 1.66 |  |  |
| t15 | default | Google | no | 9.10 | 42% | 0.42 | 2.13 |  |  |
| t15 | scenic explorer | this app | no | 9.00 | 42% | 0.42 | 2.13 |  |  |
| t15 | scenic explorer | plain routing | no | 11.2 | 1% | 0.31 | 1.66 |  |  |
| t15 | scenic explorer | Google | no | 9.10 | 42% | 0.42 | 2.13 |  |  |

## Part B: does each survey slider change the route the way it promises?
One slider at a time from 1 to 5, the other two at 3, own bike. A promise holds on a trip when the route at 5 is not better than the route at 1 on that measure: hills 5 may climb more, speed 5 is not longer, scenery 5 is not less green.

### Summary
| Slider | Trips where the route changed | Promise checked on | Result |
|---|---|---|---|
| elevation | 3 of 15 | steepest_climb_pct | 15 held, 0 broken |
| elevation | 3 of 15 | climb_m | 15 held, 0 broken |
| speed | 6 of 15 | miles | 14 held, 1 broken |
| scenery | 6 of 15 | scenery_index | 15 held, 0 broken |

### elevation slider: averages at each value
| Value | steepest_climb_pct | climb_m | miles | minutes | protected_share | scenery_index | park_share | meets_limit |
|---|---|---|---|---|---|---|---|---|
| 1 | 7.41 | 36.8 | 3.00 | 20.5 | 50% | 0.50 | 27% | 33% |
| 2 | 7.41 | 36.8 | 3.00 | 20.5 | 50% | 0.50 | 27% | 53% |
| 3 | 7.41 | 36.8 | 3.00 | 20.5 | 50% | 0.50 | 28% | 67% |
| 4 | 7.40 | 37.0 | 2.98 | 20.5 | 50% | 0.50 | 27% | 80% |
| 5 | 7.75 | 41.1 | 3.01 | 20.7 | 50% | 0.46 | 26% | 100% |

### speed slider: averages at each value
| Value | steepest_climb_pct | climb_m | miles | minutes | protected_share | scenery_index | park_share |
|---|---|---|---|---|---|---|---|
| 1 | 7.41 | 36.7 | 3.08 | 21.1 | 56% | 0.50 | 28% |
| 2 | 7.46 | 37.1 | 3.08 | 21.1 | 56% | 0.52 | 28% |
| 3 | 7.41 | 36.8 | 3.00 | 20.5 | 50% | 0.50 | 28% |
| 4 | 7.41 | 36.8 | 3.00 | 20.5 | 50% | 0.50 | 28% |
| 5 | 7.41 | 35.6 | 2.94 | 20.1 | 49% | 0.52 | 29% |

### scenery slider: averages at each value
| Value | steepest_climb_pct | climb_m | miles | minutes | protected_share | scenery_index | park_share |
|---|---|---|---|---|---|---|---|
| 1 | 7.41 | 36.8 | 3.00 | 20.5 | 50% | 0.50 | 28% |
| 2 | 7.41 | 36.8 | 3.00 | 20.5 | 50% | 0.50 | 28% |
| 3 | 7.41 | 36.8 | 3.00 | 20.5 | 50% | 0.50 | 28% |
| 4 | 7.43 | 37.9 | 3.06 | 20.9 | 50% | 0.52 | 30% |
| 5 | 7.63 | 37.0 | 3.02 | 20.6 | 48% | 0.55 | 32% |

## Part C: planner and critic agents
5 trips with the new-rider survey (3% climb limit), own bike, through the live planner/critic loop on Gemini. Accepted 5 of 5; sent back at least once on 3; mean 1.60 rounds and 27.6 s (max 41 s); final route meets the limit on 2, with unavoidable climbs disclosed on 3.

### Per trip
| trip | seconds | rounds | sent_back | accepted | must_fix_first_round | reply_issues_last_round | unavoidable_disclosed | final_route_meets_limit | tool_calls | error |
|---|---|---|---|---|---|---|---|---|---|---|
| t01 | 41 | 2 | yes | yes | 1 | 0 | yes | no | 4 | - |
| t02 | 37 | 2 | yes | yes | 6 | 0 | yes | no | 4 | - |
| t03 | 13 | 1 | no | yes | 0 | 0 | no | yes | 1 | - |
| t04 | 27 | 2 | yes | yes | 1 | 0 | yes | no | 3 | - |
| t10 | 20 | 1 | no | yes | 0 | 0 | no | yes | 2 | - |
