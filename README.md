# Clean Air Lab

**Did policy clean the air in six Indian cities, or did the wind?**

## Why this project

I believe the environment is something we have to preserve and conserve, and that taking care of it is our greatest responsibility today. Air quality is a serious concern in India's metropolitan cities, where the AQI can reach extreme levels. Polluted air can cause respiratory problems and other illness, and the harm does not stop with people. It affects the whole ecosystem.

So I did not want to build this only for the sake of having a project. The subject matters to everyday life, and it deserves to be reviewed from the point of view of a government or an NGO. Each of us also shares the responsibility, and can take our own steps to make the air better.

## What it does

This Power BI report covers Delhi, Mumbai, Kolkata, Chennai, Bengaluru and Coimbatore, using hourly AQI from 108 monitoring stations between January 2017 and November 2026. It separates the effect of weather from everything else, tests whether well-known measures worked, and turns the results into a plan: choose the cuts, see how many healthy days they add, and see where each city should start.

- **Emergency rules in Delhi show no effect beyond ordinary weather.** AQI falls about 10% in the three days after the strictest order, and about 10% on similar days with no order.
- **The 2020 lockdown did clean Delhi's air**, but it took stopping a whole city, and the average was still above the healthy line of 100.
- **89% of Delhi's healthy days in the last two years came in the four monsoon months.** From November to February there were none, so winter is where a plan has to work.

![Overview page](docs/screenshots/1-overview.png)

*The images here are screenshots of an HTML copy of the report (`web/index.html`), built from the same data and page layout. They are not captures of Power BI, where fonts and spacing differ slightly.*

## What it found

| Question | Answer |
|---|---|
| How many unhealthy days (AQI above 100) a year? | Delhi 295, Mumbai 144, Kolkata 125, Chennai 80, Bengaluru 72, Coimbatore 44 |
| When does Delhi get healthy air? | 89% of its healthy days came in June to September (124 of 140, Dec 2024 to Nov 2026). November to February had none. In Mumbai the monsoon share is 55%, in Coimbatore 36% |
| Did the 2020 lockdown clean the air? | Clearly in Delhi: AQI was 35% below what the weather alone would give. Likely in Mumbai, Chennai and Bengaluru. Not proven in Kolkata. Coimbatore had too few readings |
| Does GRAP Stage IV work? | No visible extra effect. AQI fell 10% in the three days after an order, and 10% on look-alike days with no order. An effect smaller than about 10% would not show |
| Did odd-even work in 2019? | Delhi moved 2% against its neighbours, well inside the normal range of -8% to +11% |
| Did Delhi's firecracker bans work? | Ban years were not cleaner than other years after Diwali. The sample is small: six ban years and four others |
| What would help most? | Delhi: action with its neighbours, since about 69% of its PM2.5 comes from outside. A 30% cut inside the city adds about 31 healthy days a year; the same cut across the region adds about 110 |

## Open the report

1. Install [Power BI Desktop](https://www.microsoft.com/power-platform/products/power-bi/desktop) (Windows only).
2. Open `powerbi/Clean Air Lab.pbip`.
3. Press **Refresh** once. The data is packed inside the model, so there are no paths or logins to set.

## Pages

| | |
|---|---|
| **City detail**: which months are healthy, and which stations are worst<br>![City detail](docs/screenshots/2-city.png) | **Lockdown**: 2020 against what the weather would give<br>![Lockdown](docs/screenshots/3-lockdown.png) |
| **Policy tests**: GRAP Stage IV, odd-even and Diwali<br>![Policy tests](docs/screenshots/4-policy.png) | **Solutions lab**: choose cuts, see the healthy days<br>![Solutions lab](docs/screenshots/5-lab.png) |
| **Action plan**: what each city should do first<br>![Action plan](docs/screenshots/6-plan.png) | **Method**: data, model and limits<br>![Method](docs/screenshots/7-method.png) |

**No Power BI?** Download `web/index.html` and open it in a browser. City, page and Solutions lab choices all work there.

## How it works

1. **Clean.** Remove off-scale readings and stuck sensors.
2. **Compare like with like.** Networks grew (Mumbai from 1 station to 28), so each city's daily figure is corrected for which stations were reporting, using two-way fixed effects.
3. **Model the weather.** Gradient-boosted trees on 18 weather measures and the season. Every year is predicted by a model that never saw it.
4. **Test.**
   - Lockdown: compare the gap in 2020 with the same dates in every other year.
   - Odd-even: compare Delhi with four neighbours that had no scheme.
   - GRAP Stage IV: compare each order with ten look-alike days.
   - Diwali: compare the day after with the days before, after removing weather.
5. **Plan.** Apply cuts to published source shares and count the days that would drop to AQI 100 or below.

## Limits

- The weather model fits well in Delhi (0.83), Kolkata (0.84) and Mumbai (0.72), and poorly in Bengaluru (0.42), Chennai (0.25) and Coimbatore (0.20). Weather-adjusted figures for those three are rough.
- Finding no visible effect is not proof that a measure did nothing.
- CPCB's AQI is a rolling 24-hour figure, which flattens short spikes.
- The Solutions lab is an estimate. It assumes particles fall in step with each source, and it applies PM2.5 source shares in cities where PM10 usually sets the AQI.
- Delhi's source shares come from a different study from the other five cities, and treat 31% as local all year.
- CPCB changed its data portal in 2026, so treat that year with care.

## Rebuild it

```bash
pip install -r requirements.txt
bash analysis/00_download.sh raw
mkdir -p work
python analysis/01_prepare.py --aqi raw/india-cpcb-aqi/data/cpcb-aqi.parquet --weather raw/weather --out work
python analysis/02_analyse.py --work work
python analysis/03_export.py --work work --out data
python powerbi/build_model.py
python powerbi/build_report.py   # overwrites edits made in Power BI Desktop
python web/build_html.py         # HTML copy; only reads the Power BI project
```

## Sources

- AQI: Central Pollution Control Board, through [india-cpcb-aqi](https://github.com/Vonter/india-cpcb-aqi), Open Database License. The tables in `data/` are derived from it and are shared under the same licence.
- Weather: NOAA [GHCNh](https://noaa-ghcnh-pds.s3.amazonaws.com/index.html) and ISD.
- Source shares: [APnA, UrbanEmissions](https://zenodo.org/records/6919069) (five cities); [TERI-ARAI 2018](https://www.teriin.org/sites/default/files/2018-08/AQM-SA_0.pdf) (Delhi).
- Action evidence: [TERI cost-effectiveness study](https://www.teriin.org/sites/default/files/2021-12/Cost-effectiveness-of%20-interventions-for-control-of%20-air-pollution-in-Delhi.pdf), [CEEW on road sweeping](https://www.ceew.in/blogs/how-can-mechanical-road-sweeping-deliver-cleaner-air-delhi%E2%80%99s-citizens), [e-bus prices](https://evautoindia.co.in/how-much-does-an-electric-bus-cost-in-india-price-list-vs-per-km-contract).
- Life years lost (state averages): [AQLI 2025](https://aqli.epic.uchicago.edu/files/India%20FactSheet_2025_IndiaWV.pdf). Programme spending: [CREA 2026](https://energyandcleanair.org/publication/2026-progress-report-on-national-clean-air-programme/).
- GRAP dates: [grapinfo.com](https://grapinfo.com/grap-orders.php), a third-party list of CAQM orders. Firecracker rules: [SCC Times](https://www.scconline.com/blog/post/2026/11/04/supreme-court-green-crackers-delhi-ncr-diwali-2026/), [Wikipedia](https://en.wikipedia.org/wiki/Firecrackers_in_India).
