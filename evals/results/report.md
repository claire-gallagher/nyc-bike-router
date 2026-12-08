# NYC Bike Router: eval results

## Part A: this app vs plain routing and Google
15 trips across the five boroughs, run 2026-12-08 00:29 UTC. Every route is scored by the same code (USGS 10 m elevation with LiDAR bridge decks, NYC DOT lanes, NYC Parks trees and parks). Climb limits come from the survey: new rider (hills 1, speed 2) = 3%, default (all 3s) = 7%. A long climb is one over the limit that is too long to walk.

### Averages over trips
| Rider | Route from | Trips | Meets climb limit | Long climbs (total) | Steepest climb % | Climbing m | Protected lane | No lane | Scenery 0-1 | Miles |
|---|---|---|---|---|---|---|---|---|---|---|
| new rider | this app | 15 | 33% | 26 | 7.79 | 40.3 | 56% | 25% | 0.42 | 3.15 |
| new rider | plain routing | 15 | 33% | 24 | 7.41 | 35.6 | 49% | 32% | 0.43 | 2.95 |
| new rider | Google | 15 | 27% | 25 | 7.25 | 42.9 | 46% | 28% | 0.45 | 3.07 |
| default | this app | 15 | 73% | 8 | 7.17 | 36.6 | 49% | 27% | 0.45 | 3.07 |
| default | plain routing | 15 | 67% | 10 | 7.41 | 35.6 | 49% | 32% | 0.43 | 2.95 |
| default | Google | 15 | 47% | 11 | 7.25 | 42.9 | 46% | 28% | 0.45 | 3.07 |

### Per trip
| Trip | Rider | Route from | Meets limit | Steepest % | Protected | Scenery | Miles | Error |
|---|---|---|---|---|---|---|---|---|
| t01 | new rider | this app | no | 10.7 | 0% | 0.35 | 1.13 |  |
| t01 | new rider | plain routing | no | 10.7 | 0% | 0.35 | 1.12 |  |
| t01 | new rider | Google | no | 10.6 | 0% | 0.40 | 1.17 |  |
| t01 | default | this app | yes | 10.7 | 0% | 0.35 | 1.12 |  |
| t01 | default | plain routing | yes | 10.7 | 0% | 0.35 | 1.12 |  |
| t01 | default | Google | no | 10.6 | 0% | 0.40 | 1.17 |  |
| t02 | new rider | this app | no | 11.1 | 73% | 0.54 | 12.9 |  |
| t02 | new rider | plain routing | no | 11.1 | 66% | 0.55 | 12.1 |  |
| t02 | new rider | Google | no | 11.1 | 63% | 0.55 | 12.2 |  |
| t02 | default | this app | no | 11.1 | 73% | 0.54 | 12.9 |  |
| t02 | default | plain routing | no | 11.1 | 66% | 0.55 | 12.1 |  |
| t02 | default | Google | no | 11.1 | 63% | 0.55 | 12.2 |  |
| t03 | new rider | this app | yes | 7.30 | 89% | 0.42 | 3.10 |  |
| t03 | new rider | plain routing | yes | 7.30 | 89% | 0.42 | 3.10 |  |
| t03 | new rider | Google | yes | 4.90 | 56% | 0.31 | 3.10 |  |
| t03 | default | this app | yes | 7.30 | 89% | 0.42 | 3.10 |  |
| t03 | default | plain routing | yes | 7.30 | 89% | 0.42 | 3.10 |  |
| t03 | default | Google | yes | 4.90 | 56% | 0.31 | 3.10 |  |
| t04 | new rider | this app | no | 4.40 | 78% | 0.23 | 1.96 |  |
| t04 | new rider | plain routing | no | 4.40 | 78% | 0.23 | 1.96 |  |
| t04 | new rider | Google | no | 4.30 | 78% | 0.23 | 1.93 |  |
| t04 | default | this app | yes | 4.40 | 78% | 0.23 | 1.96 |  |
| t04 | default | plain routing | yes | 4.40 | 78% | 0.23 | 1.96 |  |
| t04 | default | Google | yes | 4.30 | 78% | 0.23 | 1.93 |  |
| t05 | new rider | this app | no | 7.60 | 68% | 0.17 | 2.08 |  |
| t05 | new rider | plain routing | no | 7.60 | 68% | 0.17 | 2.08 |  |
| t05 | new rider | Google | no | 4.00 | 68% | 0.20 | 2.09 |  |
| t05 | default | this app | no | 7.60 | 68% | 0.17 | 2.08 |  |
| t05 | default | plain routing | no | 7.60 | 68% | 0.17 | 2.08 |  |
| t05 | default | Google | yes | 4.00 | 68% | 0.20 | 2.09 |  |
| t06 | new rider | this app | no | 7.90 | 68% | 0.32 | 2.83 |  |
| t06 | new rider | plain routing | no | 7.90 | 68% | 0.32 | 2.83 |  |
| t06 | new rider | Google | no | 7.60 | 68% | 0.32 | 2.83 |  |
| t06 | default | this app | yes | 7.90 | 68% | 0.32 | 2.83 |  |
| t06 | default | plain routing | yes | 7.90 | 68% | 0.32 | 2.83 |  |
| t06 | default | Google | no | 7.60 | 68% | 0.32 | 2.83 |  |
| t07 | new rider | this app | no | 11.9 | 86% | 0.60 | 2.24 |  |
| t07 | new rider | plain routing | no | 11.9 | 86% | 0.60 | 2.24 |  |
| t07 | new rider | Google | no | 11.4 | 52% | 0.59 | 2.75 |  |
| t07 | default | this app | no | 11.9 | 86% | 0.60 | 2.24 |  |
| t07 | default | plain routing | no | 11.9 | 86% | 0.60 | 2.24 |  |
| t07 | default | Google | no | 11.4 | 52% | 0.59 | 2.75 |  |
| t08 | new rider | this app | no | 8.20 | 100% | 0.32 | 0.74 |  |
| t08 | new rider | plain routing | no | 8.20 | 100% | 0.32 | 0.74 |  |
| t08 | new rider | Google | no | 8.50 | 100% | 0.31 | 0.76 |  |
| t08 | default | this app | yes | 6.70 | 45% | 0.69 | 1.34 |  |
| t08 | default | plain routing | no | 8.20 | 100% | 0.32 | 0.74 |  |
| t08 | default | Google | no | 8.50 | 100% | 0.31 | 0.76 |  |
| t09 | new rider | this app | yes | 3.40 | 32% | 0.29 | 1.23 |  |
| t09 | new rider | plain routing | yes | 3.40 | 32% | 0.29 | 1.23 |  |
| t09 | new rider | Google | yes | 2.50 | 0% | 0.63 | 0.90 |  |
| t09 | default | this app | yes | 3.40 | 32% | 0.29 | 1.23 |  |
| t09 | default | plain routing | yes | 3.40 | 32% | 0.29 | 1.23 |  |
| t09 | default | Google | yes | 2.50 | 0% | 0.63 | 0.90 |  |
| t10 | new rider | this app | yes | 10.7 | 62% | 0.26 | 3.93 |  |
| t10 | new rider | plain routing | yes | 10.7 | 62% | 0.26 | 3.93 |  |
| t10 | new rider | Google | no | 10.1 | 27% | 0.36 | 4.11 |  |
| t10 | default | this app | yes | 10.7 | 62% | 0.26 | 3.93 |  |
| t10 | default | plain routing | yes | 10.7 | 62% | 0.26 | 3.93 |  |
| t10 | default | Google | no | 10.1 | 27% | 0.36 | 4.11 |  |
| t11 | new rider | this app | yes | 3.70 | 0% | 0.54 | 1.47 |  |
| t11 | new rider | plain routing | yes | 3.70 | 0% | 0.54 | 1.47 |  |
| t11 | new rider | Google | yes | 4.60 | 0% | 0.61 | 1.67 |  |
| t11 | default | this app | yes | 3.70 | 0% | 0.54 | 1.47 |  |
| t11 | default | plain routing | yes | 3.70 | 0% | 0.54 | 1.47 |  |
| t11 | default | Google | yes | 4.60 | 0% | 0.61 | 1.67 |  |
| t12 | new rider | this app | no | 11.3 | 7% | 0.46 | 2.89 |  |
| t12 | new rider | plain routing | no | 6.40 | 4% | 0.70 | 1.77 |  |
| t12 | new rider | Google | no | 8.30 | 10% | 0.67 | 2.11 |  |
| t12 | default | this app | yes | 6.40 | 4% | 0.70 | 1.77 |  |
| t12 | default | plain routing | yes | 6.40 | 4% | 0.70 | 1.77 |  |
| t12 | default | Google | no | 8.30 | 10% | 0.67 | 2.11 |  |
| t13 | new rider | this app | no | 7.20 | 60% | 0.44 | 2.54 |  |
| t13 | new rider | plain routing | no | 4.30 | 6% | 0.37 | 1.85 |  |
| t13 | new rider | Google | no | 3.50 | 60% | 0.34 | 2.10 |  |
| t13 | default | this app | yes | 4.30 | 6% | 0.37 | 1.85 |  |
| t13 | default | plain routing | yes | 4.30 | 6% | 0.37 | 1.85 |  |
| t13 | default | Google | yes | 3.50 | 60% | 0.34 | 2.10 |  |
| t14 | new rider | this app | yes | 2.40 | 76% | 0.98 | 6.11 |  |
| t14 | new rider | plain routing | yes | 2.40 | 82% | 1.00 | 6.15 |  |
| t14 | new rider | Google | yes | 8.30 | 69% | 0.87 | 6.14 |  |
| t14 | default | this app | yes | 2.40 | 76% | 0.98 | 6.11 |  |
| t14 | default | plain routing | yes | 2.40 | 82% | 1.00 | 6.15 |  |
| t14 | default | Google | yes | 8.30 | 69% | 0.87 | 6.14 |  |
| t15 | new rider | this app | no | 9.00 | 42% | 0.36 | 2.13 |  |
| t15 | new rider | plain routing | no | 11.2 | 1% | 0.27 | 1.66 |  |
| t15 | new rider | Google | no | 9.10 | 42% | 0.36 | 2.13 |  |
| t15 | default | this app | no | 9.00 | 42% | 0.36 | 2.13 |  |
| t15 | default | plain routing | no | 11.2 | 1% | 0.27 | 1.66 |  |
| t15 | default | Google | no | 9.10 | 42% | 0.36 | 2.13 |  |

## Part B: does each survey slider change the route the way it promises?
One slider at a time from 1 to 5, the other two at 3, own bike. A promise holds on a trip when the route at 5 is not better than the route at 1 on that measure: hills 5 may climb more, speed 5 is not longer, scenery 5 is not less green.

### Summary
| Slider | Trips where the route changed | Promise checked on | Result |
|---|---|---|---|
| elevation | 4 of 15 | steepest_climb_pct | 15 held, 0 broken |
| elevation | 4 of 15 | climb_m | 15 held, 0 broken |
| speed | 4 of 15 | miles | 14 held, 1 broken |
| scenery | 2 of 15 | scenery_index | 15 held, 0 broken |

### elevation slider: averages at each value
| Value | steepest_climb_pct | climb_m | miles | minutes | protected_share | scenery_index | meets_limit |
|---|---|---|---|---|---|---|---|
| 1 | 7.59 | 39.5 | 3.11 | 21.1 | 52% | 0.41 | 33% |
| 2 | 7.27 | 36.3 | 3.03 | 20.7 | 52% | 0.43 | 53% |
| 3 | 7.17 | 36.6 | 3.07 | 21 | 49% | 0.45 | 73% |
| 4 | 7.40 | 37.0 | 2.98 | 20.5 | 50% | 0.42 | 80% |
| 5 | 7.75 | 41.1 | 3.01 | 20.7 | 50% | 0.40 | 100% |

### speed slider: averages at each value
| Value | steepest_climb_pct | climb_m | miles | minutes | protected_share | scenery_index |
|---|---|---|---|---|---|---|
| 1 | 7.31 | 37.1 | 3.12 | 21.3 | 52% | 0.45 |
| 2 | 7.36 | 37.4 | 3.12 | 21.3 | 52% | 0.46 |
| 3 | 7.17 | 36.6 | 3.07 | 21 | 49% | 0.45 |
| 4 | 7.17 | 36.6 | 3.07 | 21 | 49% | 0.45 |
| 5 | 7.27 | 36.3 | 3.03 | 20.7 | 53% | 0.43 |

### scenery slider: averages at each value
| Value | steepest_climb_pct | climb_m | miles | minutes | protected_share | scenery_index |
|---|---|---|---|---|---|---|
| 1 | 7.17 | 36.6 | 3.07 | 21 | 49% | 0.45 |
| 2 | 7.17 | 36.6 | 3.07 | 21 | 49% | 0.45 |
| 3 | 7.17 | 36.6 | 3.07 | 21 | 49% | 0.45 |
| 4 | 7.37 | 37.8 | 3.10 | 21.1 | 48% | 0.49 |
| 5 | 7.37 | 37.8 | 3.10 | 21.1 | 48% | 0.49 |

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
