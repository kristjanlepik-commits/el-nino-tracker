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

**The long run (added 31 December).** Kristjan: "it looks like the storms might be
going for a few weeks - so it might make sense to compare towards the historical
data over the longer run as well". So the page is about a winter, not one storm:
scenes 1 and 7 carry the season so far, the next two weeks and past winters.

| # | Scene | What the reader sees | Data: `floods/data/explainer_california_*.json` |
|---|---|---|---|
| 1 | The rain so far | Rain since 1 October as a line climbing through every past winter. San Jose 8.80 in, 2.2 times normal, 7th of 130. San Diego 2.8 times, 11th of 172. Los Angeles 2.1 times, 19th of 147. San Francisco downtown 1.8 times, 25th of 177 | `rain` (`cumulative_in`, every year, every city) |
| 2 | The sea. LEADS THE PAGE since 31 December (Kristjan: "how the warm seas generate the prerequisite for a flood / rains") | Three facts, from the tropics to the coast; see "What the warm sea did" below | `sea` (`temp_c_2026`, `anom_c`, `areas`, `area_ranks`, 20S to 60N) |
| 3 | The river | The vapour band crossing the Pacific, every 6 hours, 27 December to 2 January. The centrepiece. At its peak on 29 December it carried about 814,000 cubic metres of water a second past 130W, near 48 times the average flow of the Mississippi | `river` |
| 4 | The mountains | 28 to 30 December: 2.90 in at San Jose airport, 9.85 in on the ridge above Los Gatos, about 15 miles away | `mountains` |
| 5 | The ground | It was NOT soaked before this storm: topsoil in the Los Angeles basin was 32% drier than normal on 21 to 25 December, San Diego County 43% drier. The storm itself filled it. By Friday NOAA expects saturated soil. Then the burn scars, which shed water: Palisades and Eaton (2025) sit above Los Angeles | `ground`, `burn_scars` |
| 6 | El Nino | It loads the dice, it does not decide. Los Angeles, whole winters: 30.41 in (1982-83), 30.56 in (1997-98), then 6.88 in (2015-16). Normal is 12.59 | `rain` (`whole_winter`) |
| 7 | What comes next | Friday: NOAA's High risk map. Then two weeks: if ECMWF's forecast holds, San Jose has its wettest 1 October to 13 January in 130 years of records, even at the low end of the forecast. NOAA: over 70% chance of a wetter than normal 5 to 9 January in central and northern California; wet signal for the Southwest 9 to 22 January | `friday`, `rain` (`outlook`) |

**What the warm sea did, and what it did not.** Late December 2026 against 1991-2020:
- **The El Nino belt** (Nino 3.4) is 30.3 C (86 F), 3.8 C (6.8 F) above normal. This is
  how El Nino loads the dice: the heat there shifts the storm track. NOAA's outlook
  credits "strong El Nino conditions" for the pattern.
- **Along the coast**, 32 to 38N, the water is 3.3 C (6.0 F) above normal, the warmest for late
  December in 46 years of satellite record. Warm water next to the storm adds
  vapour and warmth on the last stretch.
- **Under the river itself, mid-ocean, the sea was about normal** (0.3 C above) on
  29 December. So never say a record-hot sea "made" this river.
- The lesson that is always true: every river in the sky starts as sea water, and air
  holds about 7% more vapour for each 1 C (1.8 F) of warmth.
- The wider box (30 to 42N, 130 to 117W) is 1.6 C above, second to 2014. Name the area
  whenever a rank is printed. The coast box was chosen after seeing the map.

**Place names on the coast.** 40.5N is Eureka; 38.0N is Point Reyes, just north of San
Francisco; 36.5N is Monterey; 34.5N is Point Conception, not Santa Barbara; 33.5N is Los
Angeles; 32.5N is San Diego. For vapour say the river "was strongest near San
Francisco", never "hit hardest": San Francisco airport had 4.23 in on 28 to 30 December,
but San Jose, with 2.90 in, had the record river crest.

**Which city leads.** San Francisco AIRPORT ranks 2nd, but only since 1945; downtown,
measured since 1849, ranks 25th. Never print the airport rank without its start year,
and do not lead with it. San Jose is the honest lead: long record, high rank, and the
city that flooded.

**The outlook is scaled.** ECMWF's model ran 1.68 times too wet at San Jose this
autumn and 2.4 times at Fresno, so each city's outlook is divided by its own ratio.
Always show the range (10th to 90th percentile), never the middle alone.

**Rules that bind the build**
- One payload file per layer. A missing file means not ready, never zero.
- Scene 3 joins NOAA's analysis (what happened) and NOAA's forecast (what may).
  Every frame carries `kind`: `analysis` or `forecast`. The reader must see
  which is which.
- The forecast is NOAA's, never ours, and says when it was issued.
- Inches first with millimetres alongside, Fahrenheit alongside Celsius.
- Every 2026 station figure is preliminary.
- Say "El Nino loads the dice", never that it caused this storm.
- People have died in this storm. No jokes, no game look.
