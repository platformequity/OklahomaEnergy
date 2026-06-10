"""
SPP Oklahoma LMP Price Crawler
================================
Fetches RTBM LMP-by-location data from SPP's public portal every hour,
filters for Oklahoma settlement locations, and saves a timestamped CSV.

Requirements:
    pip install requests pandas pytz

Usage:
    python spp_oklahoma_lmp.py

Output:
    ./spp_lmp_output/Oklahoma_LMP_YYYYMMDD_HHMM_CDT.csv  (one per hour)
"""

import requests
import pandas as pd
import os
import time
from datetime import datetime
from io import StringIO
import pytz

# ── Configuration ──────────────────────────────────────────────────────────────

OUTPUT_DIR = "./spp_lmp_output"
SPP_BASE   = "https://portal.spp.org/file-browser-api/download/rtbm-lmp-by-location"
CDT        = pytz.timezone("America/Chicago")

# Oklahoma settlement location prefixes (utility codes used in SPP node names)
OKLAHOMA_SETTLEMENT_LOCATIONS = [
    "OGE", "OCGE", "OKGE",   # OG&E (Oklahoma Gas & Electric)
    "PSO", "AEPW",            # PSO / AEP Oklahoma
    "GRDA",                   # Grand River Dam Authority
    "WFEC",                   # Western Farmers Electric Cooperative
    "OMPA",                   # Oklahoma Municipal Power Authority
]

# County -> Primary Utility mapping
COUNTY_UTILITY_MAP = {
    # OG&E territory (central/western Oklahoma)
    "Oklahoma": "OGE", "Cleveland": "OGE", "Canadian": "OGE", "Grady": "OGE",
    "McClain": "OGE", "Garvin": "OGE", "Pottawatomie": "OGE", "Lincoln": "OGE",
    "Logan": "OGE", "Kingfisher": "OGE", "Blaine": "OGE", "Caddo": "OGE",
    "Washita": "OGE", "Custer": "OGE", "Beckham": "OGE", "Dewey": "OGE",
    "Woodward": "OGE", "Major": "OGE", "Garfield": "OGE", "Noble": "OGE",
    "Payne": "OGE", "Creek": "OGE",
    # PSO territory (northeastern/eastern/southern Oklahoma)
    "Tulsa": "PSO", "Rogers": "PSO", "Wagoner": "PSO", "Osage": "PSO",
    "Washington": "PSO", "Nowata": "PSO", "Craig": "PSO", "Mayes": "PSO",
    "Cherokee": "PSO", "Adair": "PSO", "Delaware": "PSO", "Ottawa": "PSO",
    "Muskogee": "PSO", "Sequoyah": "PSO", "Okmulgee": "PSO", "McIntosh": "PSO",
    "Haskell": "PSO", "Pittsburg": "PSO", "Latimer": "PSO", "Le Flore": "PSO",
    "McCurtain": "PSO", "Pushmataha": "PSO", "Choctaw": "PSO", "Bryan": "PSO",
    "Atoka": "PSO", "Coal": "PSO", "Hughes": "PSO", "Seminole": "PSO",
    "Muskfuskee": "PSO", "Pontotoc": "PSO", "Murray": "PSO", "Carter": "PSO",
    "Johnston": "PSO", "Marshall": "PSO", "Love": "PSO", "Kiowa": "PSO",
    "Comanche": "PSO", "Cotton": "PSO", "Stephens": "PSO", "Jefferson": "PSO",
    "Greer": "PSO", "Harmon": "PSO", "Jackson": "PSO", "Tillman": "PSO",
    # WFEC territory (western panhandle area)
    "Roger Mills": "WFEC", "Ellis": "WFEC", "Harper": "WFEC", "Beaver": "WFEC",
    "Texas": "WFEC", "Cimarron": "WFEC", "Alfalfa": "WFEC", "Woods": "WFEC",
    "Kay": "WFEC", "Grant": "WFEC", "Pawnee": "WFEC",
}

# ── Helper Functions ───────────────────────────────────────────────────────────

def get_file_path(target_dt_cdt):
    """Build the SPP file path for the most recent 5-min interval."""
    minute  = (target_dt_cdt.minute // 5) * 5
    rounded = target_dt_cdt.replace(minute=minute, second=0, microsecond=0)
    ts      = rounded.strftime("%Y%m%d%H%M")
    year    = rounded.strftime("%Y")
    month   = rounded.strftime("%m")
    day     = rounded.strftime("%d")
    path    = f"/{year}/{month}/By_Interval/{day}/RTBM-LMP-SL-{ts}.csv"
    return path, rounded


def fetch_lmp_data(path):
    """Download and parse a LMP CSV file from SPP portal."""
    url = f"{SPP_BASE}?path={path}"
    print(f"  Fetching: {url}")
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    return pd.read_csv(StringIO(r.text))


def filter_oklahoma_nodes(df):
    """Filter to Oklahoma-relevant settlement locations."""
    pattern = "|".join(OKLAHOMA_SETTLEMENT_LOCATIONS)
    return df[df["Settlement Location"].str.contains(pattern, case=False, na=False)].copy()


def build_county_csv(df_ok, interval_dt):
    """Map Oklahoma node LMPs to counties and summarise."""
    utility_lmp = {}
    for prefix in set(COUNTY_UTILITY_MAP.values()):
        mask   = df_ok["Settlement Location"].str.contains(prefix, case=False, na=False)
        subset = df_ok[mask]
        if not subset.empty:
            utility_lmp[prefix] = {
                "avg_lmp":      round(subset["LMP"].mean(), 4),
                "min_lmp":      round(subset["LMP"].min(), 4),
                "max_lmp":      round(subset["LMP"].max(), 4),
                "node_count":   len(subset),
                "sample_nodes": ", ".join(subset["Settlement Location"].head(3).tolist()),
            }
    interval_str = interval_dt.strftime("%Y-%m-%d %H:%M CDT")
    rows = []
    for county, utility in sorted(COUNTY_UTILITY_MAP.items()):
        if utility in utility_lmp:
            u = utility_lmp[utility]
            rows.append({
                "County": county, "Primary_Utility": utility,
                "Interval": interval_str, "Avg_LMP": u["avg_lmp"],
                "Min_LMP": u["min_lmp"], "Max_LMP": u["max_lmp"],
                "Node_Count": u["node_count"], "Sample_Nodes": u["sample_nodes"],
            })
        else:
            rows.append({
                "County": county, "Primary_Utility": utility,
                "Interval": interval_str, "Avg_LMP": None,
                "Min_LMP": None, "Max_LMP": None,
                "Node_Count": 0, "Sample_Nodes": "No matching nodes",
            })
    return pd.DataFrame(rows)


def run_analysis():
    """Fetch current LMP data and save county-level CSV."""
    now_cdt = datetime.now(CDT)
    print(f"\n{'='*60}")
    print(f"Running analysis at {now_cdt.strftime('%Y-%m-%d %H:%M CDT')}")
    try:
        path, interval_dt = get_file_path(now_cdt)
        df_full           = fetch_lmp_data(path)
        print(f"  Loaded {len(df_full)} total SPP nodes")
        df_ok             = filter_oklahoma_nodes(df_full)
        print(f"  Found {len(df_ok)} Oklahoma-relevant nodes")
        df_counties       = build_county_csv(df_ok, interval_dt)
        filename  = f"Oklahoma_LMP_{now_cdt.strftime('%Y%m%d_%H%M')}_CDT.csv"
        filepath  = os.path.join(OUTPUT_DIR, filename)
        df_counties.to_csv(filepath, index=False)
        print(f"  Saved: {filepath}")
        print(df_counties[["County", "Primary_Utility", "Avg_LMP", "Min_LMP", "Max_LMP"]].head(20).to_string(index=False))
        return df_counties
    except Exception as e:
        print(f"  Error: {e}")
        import traceback
        traceback.print_exc()


# ── Main: Hourly Loop ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print("SPP Oklahoma LMP Monitor starting...")
    print(f"Output directory: {os.path.abspath(OUTPUT_DIR)}")
    print("Schedule: Every hour on the hour")
    print("Press Ctrl+C to stop.\n")

    INTERVAL_HOURS = 1  # Change to 0.5 for every 30 minutes

    while True:
        run_analysis()
        now = datetime.now(CDT)
        print(f"  Sleeping {INTERVAL_HOURS}h. Next run around {now.strftime('%H:%M CDT')} + {INTERVAL_HOURS}h")
        time.sleep(INTERVAL_HOURS * 3600)
