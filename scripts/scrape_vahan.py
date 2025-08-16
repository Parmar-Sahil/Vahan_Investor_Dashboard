#!/usr/bin/env python3
import os
from data_fetch import fetch_vahan_table_html, parse_vahan_tables, save_to_csv

if __name__ == "__main__":
    html = fetch_vahan_table_html()
    df = parse_vahan_tables(html)
    out_path = os.path.join("data", "vahan_registrations.csv")
    save_to_csv(df, out_path)
    print(f"Saved scraped data to {out_path} with {len(df)} rows")
