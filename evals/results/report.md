# NYC Bike Router: eval results

## Part A: this app vs plain routing and Google
15 trips across the five boroughs, run 2026-12-09 23:09 UTC. Every route is scored by the same code (USGS 10 m elevation with LiDAR bridge decks, NYC DOT lanes, NYC Parks trees and parks). Climb limits come from the survey: new rider (hills 1, speed 2) = 3%, default (all 3s) and scenic explorer (hills 3, speed 1, scenery 5) = 7%. The scenic explorer is in no hurry, so the app may take a longer route through a park or along a greenway (a green detour). A long climb is one over the limit that is too long to walk.

### Averages over trips
| Rider | Route from | Trips | Meets climb limit | Long climbs (total) | Steepest climb % | Climbing m | Protected lane | No lane | Scenery 0-1 | Beside park or on greenway | Green detours | On Google's route | Miles |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| new rider | this app | 15 | 33% | 21 | 7.46 | 37.1 | 56% | 20% | 0.52 | 36% | 0 | 68% | 3.08 |
| new rider | plain routing | 15 | 33% | 24 | 7.41 | 35.6 | 49% | 32% | 0.51 | 37% | 0 | 58% | 2.95 |
| new rider | Google | 15 | 27% | 25 | 7.25 | 42.9 | 46% | 28% | 0.52 | 34% | 0 | - | 3.07 |
| default | this app | 15 | 67% | 11 | 7.41 | 36.8 | 50% | 32% | 0.50 | 36% | 0 | 55% | 3.00 |
| default | plain routing | 15 | 67% | 10 | 7.41 | 35.6 | 49% | 32% | 0.51 | 37% | 0 | 58% | 2.95 |
| default | Google | 15 | 47% | 11 | 7.25 | 42.9 | 46% | 28% | 0.52 | 34% | 0 | - | 3.07 |
| scenic explorer | this app | 15 | 53% | 11 | 7.53 | 39.5 | 54% | 21% | 0.61 | 47% | 5 | 60% | 3.33 |
| scenic explorer | plain routing | 15 | 67% | 10 | 7.41 | 35.6 | 49% | 32% | 0.51 | 37% | 0 | 58% | 2.95 |
| scenic explorer | Google | 15 | 47% | 11 | 7.25 | 42.9 | 46% | 28% | 0.52 | 34% | 0 | - | 3.07 |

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

### Strong preferences vs Google
The same sweeps, each route compared with Google's bicycle route for the trip. On Google's route is the share of this app's route within 20 m of Google's. A route counts as different when under 80% of it is on Google's; the last column compares the two on those trips only, on the measures that slider is about.

### Overlap and differences
| Slider | Value | On Google's route (mean) | Trips mostly different | On those trips: this app vs Google |
|---|---|---|---|---|
| elevation | 1 | 58% | 8 of 15 | climb_m 43.3 vs 52.7; steepest_climb_pct 7.95 vs 7.15; protected_share 44% vs 38% |
| elevation | 3 | 55% | 9 of 15 | climb_m 42.1 vs 50.9; steepest_climb_pct 8.26 vs 7.53; protected_share 39% vs 33% |
| elevation | 5 | 51% | 10 of 15 | climb_m 46.8 vs 49.5; steepest_climb_pct 8.58 vs 7.61; protected_share 36% vs 31% |
| speed | 1 | 65% | 8 of 15 | miles 3.57 vs 3.50; minutes 24.4 vs 24.2; protected_share 50% vs 32% |
| speed | 3 | 55% | 9 of 15 | miles 3.28 vs 3.35; minutes 22.4 vs 23.4; protected_share 39% vs 33% |
| speed | 5 | 59% | 10 of 15 | miles 3.48 vs 3.63; minutes 23.7 vs 24.7; protected_share 42% vs 37% |
| scenery | 1 | 55% | 9 of 15 | scenery_index 0.50 vs 0.54; park_share 29% vs 29%; protected_share 39% vs 33% |
| scenery | 3 | 55% | 9 of 15 | scenery_index 0.50 vs 0.54; park_share 29% vs 29%; protected_share 39% vs 33% |
| scenery | 5 | 58% | 10 of 15 | scenery_index 0.62 vs 0.57; park_share 41% vs 34%; protected_share 40% vs 37% |

### Most different trips at each extreme
| Slider | Value | Trip | On Google's route | This app's route | This app vs Google |
|---|---|---|---|---|---|
| elevation | 1 | t09 | 1% | Saint Edwards Street/Myrtle Avenue/Ashland Place/DeKalb Aven | climb_m 13.0 vs 16.6; steepest_climb_pct 3.40 vs 2.50; protected_share 32% vs 0% |
| elevation | 1 | t13 | 5% | Park Avenue/Park Avenue South | climb_m 10.5 vs 14.5; steepest_climb_pct 4.30 vs 3.50; protected_share 6% vs 60% |
| elevation | 1 | t10 | 11% | Macombs Dam Bridge/East 165th Street/Park Avenue/East 188th  | climb_m 59.1 vs 78.4; steepest_climb_pct 10.7 vs 10.1; protected_share 62% vs 27% |
| elevation | 5 | t09 | 1% | Saint Edwards Street/Myrtle Avenue/Ashland Place/DeKalb Aven | climb_m 13.0 vs 16.6; steepest_climb_pct 3.40 vs 2.50; protected_share 32% vs 0% |
| elevation | 5 | t13 | 5% | Park Avenue/Park Avenue South | climb_m 10.5 vs 14.5; steepest_climb_pct 4.30 vs 3.50; protected_share 6% vs 60% |
| elevation | 5 | t10 | 11% | Macombs Dam Bridge/East 165th Street/Park Avenue/East 188th  | climb_m 59.1 vs 78.4; steepest_climb_pct 10.7 vs 10.1; protected_share 62% vs 27% |
| speed | 1 | t09 | 1% | Saint Edwards Street/Myrtle Avenue/Ashland Place/DeKalb Aven | miles 1.23 vs 0.90; minutes 9 vs 14; protected_share 32% vs 0% |
| speed | 1 | t10 | 11% | Macombs Dam Bridge/East 165th Street/Park Avenue/East 188th  | miles 3.93 vs 4.11; minutes 27 vs 29; protected_share 62% vs 27% |
| speed | 1 | t03 | 30% | Columbus Circle/Broadway/West 55th Street/9th Avenue/West 29 | miles 3.10 vs 3.10; minutes 21 vs 19; protected_share 90% vs 56% |
| speed | 5 | t09 | 1% | Saint Edwards Street/Myrtle Avenue/Ashland Place/DeKalb Aven | miles 1.23 vs 0.90; minutes 9 vs 14; protected_share 32% vs 0% |
| speed | 5 | t13 | 5% | Park Avenue/Park Avenue South | miles 1.85 vs 2.10; minutes 12 vs 17; protected_share 6% vs 60% |
| speed | 5 | t10 | 11% | Macombs Dam Bridge/East 165th Street/Park Avenue/East 188th  | miles 3.93 vs 4.11; minutes 27 vs 29; protected_share 62% vs 27% |
| scenery | 1 | t09 | 1% | Saint Edwards Street/Myrtle Avenue/Ashland Place/DeKalb Aven | scenery_index 0.27 vs 0.60; park_share 12% vs 31%; protected_share 32% vs 0% |
| scenery | 1 | t13 | 5% | Park Avenue/Park Avenue South | scenery_index 0.34 vs 0.36; park_share 18% vs 9%; protected_share 6% vs 60% |
| scenery | 1 | t10 | 11% | Macombs Dam Bridge/East 165th Street/Park Avenue/East 188th  | scenery_index 0.28 vs 0.37; park_share 13% vs 14%; protected_share 62% vs 27% |
| scenery | 5 | t13 | 5% | Park Avenue/Park Avenue South | scenery_index 0.34 vs 0.36; park_share 18% vs 9%; protected_share 6% vs 60% |
| scenery | 5 | t15 | 6% | West 242nd Street/Broadway/Manhattan College Parkway/Delafie | scenery_index 0.45 vs 0.42; park_share 35% vs 28%; protected_share 1% vs 42% |
| scenery | 5 | t10 | 11% | Macombs Dam Bridge/East 165th Street/Park Avenue/East 188th  | scenery_index 0.28 vs 0.37; park_share 13% vs 14%; protected_share 62% vs 27% |

### elevation slider: averages at each value
| Value | steepest_climb_pct | climb_m | miles | minutes | protected_share | scenery_index | park_share | overlap_google | meets_limit |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 7.41 | 36.8 | 3.00 | 20.5 | 50% | 0.50 | 27% | 58% | 33% |
| 2 | 7.41 | 36.8 | 3.00 | 20.5 | 50% | 0.50 | 27% | 58% | 53% |
| 3 | 7.41 | 36.8 | 3.00 | 20.5 | 50% | 0.50 | 28% | 55% | 67% |
| 4 | 7.40 | 37.0 | 2.98 | 20.5 | 50% | 0.50 | 27% | 56% | 80% |
| 5 | 7.75 | 41.1 | 3.01 | 20.7 | 50% | 0.46 | 26% | 51% | 100% |

### speed slider: averages at each value
| Value | steepest_climb_pct | climb_m | miles | minutes | protected_share | scenery_index | park_share | overlap_google |
|---|---|---|---|---|---|---|---|---|
| 1 | 7.41 | 36.7 | 3.08 | 21.1 | 56% | 0.50 | 28% | 65% |
| 2 | 7.46 | 37.1 | 3.08 | 21.1 | 56% | 0.52 | 28% | 65% |
| 3 | 7.41 | 36.8 | 3.00 | 20.5 | 50% | 0.50 | 28% | 55% |
| 4 | 7.41 | 36.8 | 3.00 | 20.5 | 50% | 0.50 | 28% | 55% |
| 5 | 7.41 | 35.6 | 2.94 | 20.1 | 49% | 0.52 | 29% | 59% |

### scenery slider: averages at each value
| Value | steepest_climb_pct | climb_m | miles | minutes | protected_share | scenery_index | park_share | overlap_google |
|---|---|---|---|---|---|---|---|---|
| 1 | 7.41 | 36.8 | 3.00 | 20.5 | 50% | 0.50 | 28% | 55% |
| 2 | 7.41 | 36.8 | 3.00 | 20.5 | 50% | 0.50 | 28% | 55% |
| 3 | 7.41 | 36.8 | 3.00 | 20.5 | 50% | 0.50 | 28% | 55% |
| 4 | 7.43 | 37.9 | 3.06 | 20.9 | 50% | 0.52 | 30% | 52% |
| 5 | 7.63 | 37.0 | 3.02 | 20.6 | 48% | 0.55 | 32% | 58% |

## Part C: planner and critic agents
6 tasks: five trips with the new-rider survey (3% climb limit), own bike, through the live planner/critic loop on Gemini, plus grader task 1 (notes, a coffee stop, Citi Bike). Accepted 6 of 6; sent back at least once on 3; mean 1.50 rounds and 43.8 s (max 92 s); final route meets the limit on 3, with unavoidable climbs disclosed on 3.

### Per trip
| trip | seconds | rounds | sent_back | accepted | must_fix_first_round | reply_issues_last_round | unavoidable_disclosed | final_route_meets_limit | tool_calls | error |
|---|---|---|---|---|---|---|---|---|---|---|
| t01 | 74 | 2 | yes | yes | 2 | 0 | yes | no | 5 | - |
| t02 | 92 | 2 | yes | yes | 8 | 0 | yes | no | 2 | - |
| t03 | 21 | 1 | no | yes | 0 | 0 | no | yes | 1 | - |
| t04 | 28 | 2 | yes | yes | 1 | 0 | yes | no | 1 | - |
| t10 | 23 | 1 | no | yes | 0 | 0 | no | yes | 1 | - |
| task 1 | 25 | 1 | no | yes | 0 | 0 | no | yes | 2 | - |

### Tokens per task
Model tokens per task (one rider message, planner and critic rounds included; task 1 also reads the survey notes), counted from the Agents SDK's usage on each run. Thinking tokens are part of output (Google bills them as output). Cached input is part of input. A round cut off by the time budget isn't counted, so these are lower bounds when that happens. Cost = input x input price + output x output price, at the model's Vertex AI rates.

### Tokens
|  | calls | input | cached_input | output | thinking |
|---|---|---|---|---|---|
| mean per task | 5.17 | 15592 | 549.8 | 2580 | 1961.5 |
| max per task | 9 | 33018 | 3299 | 3835 | 2940 |
| Critic (mean) | 1.50 | 3760.8 | 0 | 749 | 661.5 |
| Planner (mean) | 3.50 | 11683.3 | 549.8 | 1709.7 | 1199.7 |
| Profile reader (mean) | 0.17 | 147.8 | 0 | 121.3 | 100.3 |

### Tokens by trip
| Trip | Rounds | Model calls | Input | Output | Thinking |
|---|---|---|---|---|---|
| t01 | 2 | 9 | 33018 | 3835 | 2940 |
| t02 | 2 | 6 | 22278 | 3827 | 2798 |
| t03 | 1 | 3 | 7449 | 1816 | 1477 |
| t04 | 2 | 5 | 11136 | 1387 | 905 |
| t10 | 1 | 3 | 8046 | 2037 | 1693 |
| task 1 | 1 | 5 | 11625 | 2578 | 1956 |

## Part D: bridge elevation, 10 m model vs LiDAR
Every trip whose route (default survey, own bike) crosses a bridge, scored three ways: the 10 m bare-earth model alone (it follows the water or ground under a bridge), a straight ramp across each bridge (what a city without LiDAR gets), and LiDAR deck heights (what the app uses). The route is the same in all three, so differences come from the bridges alone. LiDAR is used for bridge decks only, so hills on streets can't be compared this way. Possible artifacts are climbs the app flags as likely elevation errors rather than real hills.

### Averages over trips with a bridge
| Elevation source | Trips | Steepest climb % | Climbing m | Possible artifacts | Meets 7% limit |
|---|---|---|---|---|---|
| 10 m model only | 10 | 8.37 | 39.8 | 21 | 7 of 10 |
| straight ramp on bridges | 10 | 6.92 | 33.9 | 16 | 7 of 10 |
| LiDAR bridge decks | 10 | 7.88 | 43.8 | 19 | 6 of 10 |

### Per trip
| Trip | Bridges | LiDAR coverage | Elevation source | Steepest % | Climbing m | Possible artifacts |
|---|---|---|---|---|---|---|
| t02 | Manhattan Bridge, West 46 St Pedestrian Overpass | 43% | 10 m model only | 11.1 | 118.9 | 2 |
| t02 | Manhattan Bridge, West 46 St Pedestrian Overpass | 43% | straight ramp on bridges | 11.1 | 105.4 | 1 |
| t02 | Manhattan Bridge, West 46 St Pedestrian Overpass | 43% | LiDAR bridge decks | 11.1 | 136.7 | 2 |
| t03 | West 46 St Pedestrian Overpass, West 55 Street | 6% | 10 m model only | 8.40 | 9.60 | 0 |
| t03 | West 46 St Pedestrian Overpass, West 55 Street | 6% | straight ramp on bridges | 7.30 | 9.20 | 0 |
| t03 | West 46 St Pedestrian Overpass, West 55 Street | 6% | LiDAR bridge decks | 7.30 | 12.2 | 1 |
| t04 | Brooklyn Bridge Pedestrian Path | 64% | 10 m model only | 4.80 | 32.5 | 2 |
| t04 | Brooklyn Bridge Pedestrian Path | 64% | straight ramp on bridges | 2.40 | 9.10 | 0 |
| t04 | Brooklyn Bridge Pedestrian Path | 64% | LiDAR bridge decks | 4.40 | 32.4 | 0 |
| t05 | Williamsburg Bridge | 83% | 10 m model only | 11.8 | 19.0 | 0 |
| t05 | Williamsburg Bridge | 83% | straight ramp on bridges | 0.00 | 2.60 | 0 |
| t05 | Williamsburg Bridge | 83% | LiDAR bridge decks | 7.60 | 33.8 | 0 |
| t06 | Ed Koch Queensboro Br Bike Path | 100% | 10 m model only | 7.90 | 21.4 | 0 |
| t06 | Ed Koch Queensboro Br Bike Path | 100% | straight ramp on bridges | 7.90 | 21.4 | 0 |
| t06 | Ed Koch Queensboro Br Bike Path | 100% | LiDAR bridge decks | 7.90 | 31.3 | 1 |
| t07 | Inwood Hill Park Greenway, West 181 Street Pedestr | 0% | 10 m model only | 11.0 | 35.9 | 3 |
| t07 | Inwood Hill Park Greenway, West 181 Street Pedestr | 0% | straight ramp on bridges | 11.9 | 33.0 | 1 |
| t07 | Inwood Hill Park Greenway, West 181 Street Pedestr | 0% | LiDAR bridge decks | 11.9 | 33.0 | 1 |
| t10 | East 165 Street, East 178 St Footbridge, East 179  | 0% | 10 m model only | 10.7 | 60.2 | 12 |
| t10 | East 165 Street, East 178 St Footbridge, East 179  | 0% | straight ramp on bridges | 10.7 | 59.1 | 12 |
| t10 | East 165 Street, East 178 St Footbridge, East 179  | 0% | LiDAR bridge decks | 10.7 | 59.1 | 12 |
| t13 | Park Avenue Viaduct | 0% | 10 m model only | 4.30 | 10.5 | 0 |
| t13 | Park Avenue Viaduct | 0% | straight ramp on bridges | 4.30 | 10.5 | 0 |
| t13 | Park Avenue Viaduct | 0% | LiDAR bridge decks | 4.30 | 10.5 | 0 |
| t14 | East 8-Sherman St Ped Overpass, Ocean Parkway | 0% | 10 m model only | 2.40 | 15.1 | 1 |
| t14 | East 8-Sherman St Ped Overpass, Ocean Parkway | 0% | straight ramp on bridges | 2.40 | 14.4 | 1 |
| t14 | East 8-Sherman St Ped Overpass, Ocean Parkway | 0% | LiDAR bridge decks | 2.40 | 14.4 | 1 |
| t15 | West 252 Street | 0% | 10 m model only | 11.3 | 74.6 | 1 |
| t15 | West 252 Street | 0% | straight ramp on bridges | 11.2 | 74.1 | 1 |
| t15 | West 252 Street | 0% | LiDAR bridge decks | 11.2 | 74.1 | 1 |

## Part E: lane data, NYC DOT vs OpenStreetMap
Every route from part A for the default rider (this app, plain routing, Google; 217.5 km in all), with its lane at each point read from NYC DOT's bike map and from OpenStreetMap's cycleway tags (scripts/prep_osm_lanes.py), matched by the same direction-aware code. OSM is what another city would have. The two agree on the lane type for 91% of the distance. Protected: DOT 58%, OSM 64%. No lane: DOT 21%, OSM 18%.

### Share of all distance, by DOT's lane type (rows) and OSM's (columns)
|  | OSM: protected | OSM: painted | OSM: shared | OSM: unpaved | OSM: none |
|---|---|---|---|---|---|
| DOT: protected | 57% | 0% | 0% | 0% | 0% |
| DOT: painted | 1% | 13% | 0% | 0% | 0% |
| DOT: shared | 2% | 1% | 4% | 0% | 1% |
| DOT: unpaved | 0% | 0% | 0% | 0% | 0% |
| DOT: none | 4% | 0% | 0% | 0% | 17% |

### Per route
| Trip | Route from | km | Same lane type | Protected (DOT) | Protected (OSM) | No lane (DOT) | No lane (OSM) |
|---|---|---|---|---|---|---|---|
| t01 | this app | 1.81 | 98% | 0% | 0% | 90% | 90% |
| t01 | plain routing | 1.81 | 98% | 0% | 0% | 90% | 90% |
| t01 | Google | 1.88 | 98% | 0% | 0% | 68% | 68% |
| t02 | this app | 20.8 | 88% | 73% | 82% | 10% | 2% |
| t02 | plain routing | 19.4 | 86% | 66% | 79% | 13% | 2% |
| t02 | Google | 19.6 | 93% | 64% | 69% | 14% | 12% |
| t03 | this app | 4.98 | 96% | 89% | 88% | 5% | 6% |
| t03 | plain routing | 4.98 | 96% | 89% | 88% | 5% | 6% |
| t03 | Google | 4.99 | 96% | 56% | 57% | 25% | 26% |
| t04 | this app | 3.15 | 82% | 78% | 96% | 13% | 4% |
| t04 | plain routing | 3.15 | 82% | 78% | 96% | 13% | 4% |
| t04 | Google | 3.10 | 84% | 78% | 94% | 4% | 4% |
| t05 | this app | 3.35 | 98% | 68% | 70% | 24% | 24% |
| t05 | plain routing | 3.35 | 98% | 68% | 70% | 24% | 24% |
| t05 | Google | 3.36 | 98% | 68% | 70% | 24% | 24% |
| t06 | this app | 4.56 | 98% | 68% | 68% | 10% | 11% |
| t06 | plain routing | 4.56 | 98% | 68% | 68% | 10% | 11% |
| t06 | Google | 4.56 | 99% | 68% | 68% | 10% | 11% |
| t07 | this app | 3.60 | 88% | 86% | 87% | 1% | 2% |
| t07 | plain routing | 3.60 | 88% | 86% | 87% | 1% | 2% |
| t07 | Google | 4.43 | 91% | 52% | 53% | 25% | 25% |
| t08 | this app | 1.19 | 98% | 100% | 98% | 0% | 0% |
| t08 | plain routing | 1.19 | 98% | 100% | 98% | 0% | 0% |
| t08 | Google | 1.23 | 97% | 100% | 97% | 0% | 0% |
| t09 | this app | 1.97 | 81% | 32% | 46% | 28% | 28% |
| t09 | plain routing | 1.97 | 81% | 32% | 46% | 28% | 28% |
| t09 | Google | 1.45 | 100% | 0% | 0% | 100% | 100% |
| t10 | this app | 6.32 | 98% | 62% | 62% | 6% | 7% |
| t10 | plain routing | 6.32 | 98% | 62% | 62% | 6% | 7% |
| t10 | Google | 6.61 | 98% | 27% | 27% | 16% | 17% |
| t11 | this app | 2.36 | 53% | 0% | 47% | 90% | 44% |
| t11 | plain routing | 2.36 | 53% | 0% | 47% | 90% | 44% |
| t11 | Google | 2.68 | 53% | 0% | 37% | 64% | 18% |
| t12 | this app | 2.84 | 89% | 4% | 0% | 15% | 19% |
| t12 | plain routing | 2.84 | 89% | 4% | 0% | 15% | 19% |
| t12 | Google | 3.40 | 89% | 10% | 16% | 16% | 11% |
| t13 | this app | 2.97 | 99% | 6% | 5% | 94% | 95% |
| t13 | plain routing | 2.97 | 99% | 6% | 5% | 94% | 95% |
| t13 | Google | 3.39 | 97% | 60% | 58% | 21% | 21% |
| t14 | this app | 9.83 | 91% | 76% | 82% | 5% | 6% |
| t14 | plain routing | 9.90 | 82% | 82% | 88% | 0% | 11% |
| t14 | Google | 9.88 | 93% | 69% | 75% | 19% | 19% |
| t15 | this app | 2.66 | 96% | 1% | 1% | 84% | 84% |
| t15 | plain routing | 2.66 | 96% | 1% | 1% | 84% | 84% |
| t15 | Google | 3.43 | 97% | 42% | 42% | 18% | 18% |

## Part F: street elevation, USGS 10 m vs 1 m LiDAR
This app's route (default survey) and Google's for every trip (30 routes, 146.4 km), graded with the USGS 10 m model the app uses and with the 2017 NYC LiDAR bare-earth DEM averaged to 1 m (streamed from NOAA's copy along each route; the survey Project 1 used). Bridges get the same LiDAR deck heights in both, so differences come from streets. A climb counts when it is over the limit and too long to walk. Missed: LiDAR finds it and 10 m has nothing within 50 m. Invented: the reverse. Mean elevation difference 0.59 m.

### Averages per route
| Elevation | Steepest climb % | Climbing m |
|---|---|---|
| USGS 10 m | 7.33 | 39.9 |
| LiDAR 1 m | 6.50 | 41.0 |

### Climbs too long to walk, at each survey limit
| Limit | Found by LiDAR | Found by 10 m | Missed by 10 m | Invented by 10 m | Routes where pass/fail differs |
|---|---|---|---|---|---|
| 3% | 48 | 50 | 12 | 12 | 5 |
| 5% | 28 | 36 | 12 | 18 | 9 |
| 7% | 16 | 22 | 8 | 14 | 9 |

### Climbs 10 m missed
| Trip | Route from | Limit % | Climb (LiDAR grade, where) |
|---|---|---|---|
| t01 | this app | 7 | La Salle Street (8.4%, mile 0.73) |
| t02 | this app | 3 | Clermont Avenue (2.6%, mile 11.61) |
| t02 | this app | 5 | Clermont Avenue (4.0%, mile 10.97) |
| t02 | Google | 3 | Riverside Dr (3.9%, mile 0.70) |
| t02 | Google | 5 | Empire State Trl/Hudson River Greenway (6.2%, mile 2.39) |
| t02 | Google | 7 | Empire State Trl/Hudson River Greenway (3.5%, mile 2.41) |
| t07 | Google | 3 | Beak St (8.2%, mile 2.16); Beak St (8.3%, mile 2.58) |
| t07 | Google | 5 | Beak St (8.2%, mile 2.16); Beak St (8.3%, mile 2.59) |
| t07 | Google | 7 | Beak St (8.2%, mile 2.17); Beak St (8.3%, mile 2.60) |
| t08 | Google | 3 | 9th St (3.0%, mile 0.63) |
| t09 | Google | 3 | S Portland Ave (6.5%, mile 0.02) |
| t09 | Google | 5 | S Portland Ave (6.5%, mile 0.03) |
| t09 | Google | 7 | S Portland Ave (6.5%, mile 0.03) |
| t10 | this app | 3 | Park Avenue (3.9%, mile 1.88); East 188th Street (5.1%, mile 3.53) |
| t10 | this app | 5 | East 188th Street (5.1%, mile 3.53) |
| t10 | Google | 5 | E 188th St (5.1%, mile 3.38) |
| t10 | Google | 7 | E 167th St (7.9%, mile 0.69) |
| t11 | Google | 3 | College Point Blvd (2.8%, mile 0.39) |
| t12 | this app | 5 | Richmond Terrace (4.0%, mile 1.65) |
| t13 | this app | 5 | Park Avenue South (6.1%, mile 0.58) |
| t13 | this app | 7 | Park Avenue South (5.2%, mile 0.61) |
| t15 | this app | 3 | Henry Hudson Parkway East (4.7%, mile 1.32) |
| t15 | Google | 3 | Arlington Ave (5.7%, mile 1.83); Arlington Ave (6.1%, mile 1.97) |
| t15 | Google | 5 | W 254th St (6.2%, mile 1.76); Arlington Ave (5.7%, mile 1.84); Arlington Ave (6.1%, mile 1.99) |
| t15 | Google | 7 | W 254th St (6.2%, mile 1.77) |

### Per route
| Trip | Route from | km | Mean diff m | Max diff m | Steepest 10 m | Steepest LiDAR | Climbing 10 m | Climbing LiDAR | Error |
|---|---|---|---|---|---|---|---|---|---|
| t01 | this app | 1.81 | 1.46 | 5.20 | 10.7 | 8.80 | 33.2 | 32.4 |  |
| t01 | Google | 1.88 | 0.92 | 1.80 | 10.6 | 6.60 | 36.2 | 37.6 |  |
| t02 | this app | 20.8 | 0.36 | 4.40 | 11.1 | 10.5 | 136.7 | 145.4 |  |
| t02 | Google | 19.6 | 0.24 | 2.90 | 11.1 | 9.90 | 126.7 | 130.4 |  |
| t03 | this app | 4.98 | 0.21 | 3.40 | 7.30 | 0.00 | 12.2 | 10.5 |  |
| t03 | Google | 4.99 | 0.39 | 2.10 | 4.90 | 4.90 | 11.7 | 8.70 |  |
| t04 | this app | 3.15 | 0.16 | 1.50 | 4.40 | 4.40 | 32.4 | 33.2 |  |
| t04 | Google | 3.10 | 0.18 | 1.70 | 4.30 | 4.30 | 31.8 | 32.8 |  |
| t05 | this app | 3.35 | 0.19 | 1.80 | 7.60 | 7.60 | 33.8 | 36.4 |  |
| t05 | Google | 3.36 | 0.19 | 1.80 | 4.00 | 4.00 | 33.9 | 36.5 |  |
| t06 | this app | 4.56 | 0.66 | 2.10 | 7.90 | 5.30 | 31.3 | 31.0 |  |
| t06 | Google | 4.56 | 0.66 | 2.10 | 7.60 | 5.50 | 31.2 | 31.0 |  |
| t07 | this app | 3.60 | 0.92 | 3.10 | 11.9 | 10.0 | 33.0 | 30.2 |  |
| t07 | Google | 4.43 | 1.42 | 7.70 | 11.4 | 12.0 | 98.0 | 90.4 |  |
| t08 | this app | 1.19 | 0.51 | 1.60 | 8.20 | 4.20 | 37.0 | 36.8 |  |
| t08 | Google | 1.23 | 0.48 | 1.40 | 8.50 | 4.10 | 37.6 | 37.0 |  |
| t09 | this app | 1.97 | 0.45 | 1.40 | 3.40 | 4.50 | 13.0 | 14.1 |  |
| t09 | Google | 1.45 | 0.60 | 2.50 | 2.50 | 8.30 | 16.6 | 16.6 |  |
| t10 | this app | 6.32 | 1.23 | 4.30 | 10.7 | 5.70 | 59.1 | 63.2 |  |
| t10 | Google | 6.61 | 0.82 | 5.60 | 10.1 | 9.70 | 78.4 | 70.6 |  |
| t11 | this app | 2.36 | 0.87 | 2.50 | 3.70 | 4.20 | 7.50 | 13.6 |  |
| t11 | Google | 2.68 | 0.88 | 2.30 | 4.60 | 4.10 | 9.70 | 15.9 |  |
| t12 | this app | 2.84 | 0.14 | 2.10 | 6.40 | 6.00 | 24.1 | 23.8 |  |
| t12 | Google | 3.40 | 0.11 | 2.40 | 8.30 | 6.10 | 37.6 | 38.2 |  |
| t13 | this app | 2.97 | 0.63 | 3.80 | 4.30 | 8.00 | 10.5 | 12.9 |  |
| t13 | Google | 3.39 | 0.58 | 6.10 | 3.50 | 3.70 | 14.5 | 25.2 |  |
| t14 | this app | 9.83 | 0.43 | 7.20 | 2.40 | 11.9 | 14.4 | 17.8 |  |
| t14 | Google | 9.88 | 0.47 | 7.00 | 8.30 | 4.00 | 13.8 | 17.8 |  |
| t15 | this app | 2.66 | 0.84 | 3.90 | 11.2 | 8.40 | 74.1 | 74.6 |  |
| t15 | Google | 3.43 | 0.70 | 2.50 | 9.10 | 8.20 | 66.0 | 64.8 |  |
