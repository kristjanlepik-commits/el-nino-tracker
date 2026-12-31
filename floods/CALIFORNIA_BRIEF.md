# "A river in the sky": California flood explainer

Kristjan approved the concept on 31 December 2026: "yes please", and then on the
look: "design can also do a fresh take on the visuals". So the story below is
fixed, and the visuals are Design's to rethink; `/floods/how-a-flood-is-made/`
is the starting point, not the template. Owner of the data: FLO. Build: Design.
Prose: Editor. FLO signs off before publish.

**Why now.** NOAA's highest flood risk (High, 4 of 4) covers Los Angeles to San
Diego for Friday 1 January. The page should be up while that is the news.

**What must change from the Mediterranean page.** That storm was a pool of cold
air over a warm sea. This one is an atmospheric river: a long band of vapour
that runs into mountains. Scenes 3 and 4 are new pictures, not recoloured ones.

| # | Scene | What the reader sees | Data (payload key) |
|---|---|---|---|
| 1 | The rain so far | Rain since 1 October drawn to scale. San Francisco airport: 14.58 in (370 mm), 2.3 times normal; only 2021 was wetter in a record from 1945 | `rain` |
| 2 | The sea | Record-warm water off California this December | `sea` |
| 3 | The river | The vapour band crossing the Pacific, frame by frame, 27 December to 2 January. The centrepiece | `river` |
| 4 | The mountains | The band climbs the slope and drops its rain: coast against mountain gauges | `mountains` |
| 5 | The ground | Already soaked, plus burn scars that shed water | `ground`, `burn_scars` |
| 6 | El Nino | It loads the dice for a wet California winter; 2015-16, also very strong, disappointed | `el_nino` |
| 7 | Friday | NOAA's forecast first; replaced in place by what fell | `friday` |

**Rules that bind the build**
- Payload: `floods/data/explainer_california_2027-01.json`. Keys land as they
  are ready; a missing key means not ready, never zero.
- Scene 3 joins NOAA's analysis (what happened) and NOAA's forecast (what may).
  Every frame carries `kind`: `analysis` or `forecast`. The reader must see
  which is which.
- The forecast is NOAA's, never ours, and says when it was issued.
- Inches first with millimetres alongside, Fahrenheit alongside Celsius.
- Every 2026 station figure is preliminary.
- Say "El Nino loads the dice", never that it caused this storm.
- People have died in this storm. No jokes, no game look.
