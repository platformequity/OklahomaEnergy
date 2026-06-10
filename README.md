# OklahomaEnergy — SPP LMP Price Crawler

Hourly tracker of Oklahoma electricity prices (LMP) fetched from the [SPP Real-Time Balancing Market](https://portal.spp.org/pages/rtbm-lmp-by-location), mapped to all 77 Oklahoma counties.

## What It Does

- Fetches real-time LMP (Locational Marginal Price) data directly from SPP's public API every hour
- Filters to Oklahoma-relevant settlement locations (OG&E, PSO, WFEC, GRDA, OMPA utility zones)
- Maps each county to its primary utility's average, min, and max LMP
- Saves a timestamped CSV to `./spp_lmp_output/` for each run

## Output

Each CSV file contains:

| Column | Description |
|---|---|
| County | Oklahoma county name |
| Primary_Utility | Utility serving that county (OGE, PSO, WFEC, etc.) |
| Interval | The 5-minute data interval timestamp (CDT) |
| Avg_LMP | Average LMP across matching nodes ($/MWh) |
| Min_LMP | Lowest node LMP in that utility zone ($/MWh) |
| Max_LMP | Highest node LMP in that utility zone ($/MWh) |
| Node_Count | Number of SPP pricing nodes used |
| Sample_Nodes | Example node names contributing to the average |

## Setup (VS Code)

### 1. Clone this repository

Open a terminal in VS Code (Terminal → New Terminal) and run:

```bash
git clone https://github.com/platformequity/OklahomaEnergy.git
cd OklahomaEnergy
```

### 2. Install dependencies

```bash
pip install requests pandas pytz
```

### 3. Run the script

```bash
python spp_oklahoma_lmp.py
```

The script will run immediately, then repeat every hour. Press **Ctrl+C** to stop.

Output files will be saved to `./spp_lmp_output/` in the project folder.

## Data Source

All data is fetched from SPP's publicly accessible file browser API:
`https://portal.spp.org/file-browser-api/download/rtbm-lmp-by-location`

No API key or authentication is required.

## Notes

- LMP values are in **$/MWh** (dollars per megawatt-hour)
- County-to-utility mapping is an approximation based on published utility service territories
- Some border counties are shared between utilities; the dominant utility is used
- Data updates every 5 minutes on SPP's end; the script fetches the most recent available interval
