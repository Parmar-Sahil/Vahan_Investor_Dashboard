import os
import time
import pandas as pd
import requests
from bs4 import BeautifulSoup

# Optional Selenium (needed if the page is client-rendered)
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

VAHAN_DASHBOARD_URL = "https://vahan.parivahan.gov.in/vahan4dashboard/vahan/view/reportview.xhtml"

def fetch_vahan_table_html(url: str = VAHAN_DASHBOARD_URL) -> str:
    """
    Tries plain HTTP first; if dynamic content is used, falls back to Selenium.
    Returns page HTML for downstream parsing.
    """
    try:
        resp = requests.get(url, timeout=30)
        if resp.ok and ("html" in resp.headers.get("Content-Type", "")):
            # Some dashboards require JSF postbacks; this gets the static skeleton.
            # If the tables aren't present, use Selenium.
            if "table" in resp.text.lower():
                return resp.text
    except Exception:
        pass

    # Fallback to Selenium for JS-rendered content
    chrome_options = Options()
    chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    driver = webdriver.Chrome(ChromeDriverManager().install(), options=chrome_options)
    driver.get(url)
    time.sleep(5)  # allow dynamic content to load; adjust if needed
    html = driver.page_source
    driver.quit()
    return html

def parse_vahan_tables(html: str) -> pd.DataFrame:
    """
    Generic parser that attempts to extract tables for:
    - Vehicle type-wise data (2W/3W/4W)
    - Manufacturer-wise registration data
    Returns a unified DataFrame with columns:
        date, state (if available), category, manufacturer, registrations
    You may need to adapt selectors per the live page structure.
    """
    soup = BeautifulSoup(html, "lxml")
    tables = soup.find_all("table")
    frames = []
    for t in tables:
        # Try to infer table type using headers
        headers = [th.get_text(strip=True) for th in t.find_all("th")]
        rows = []
        for tr in t.find_all("tr"):
            cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
            if cells and len(cells) == len(headers):
                rows.append(dict(zip(headers, cells)))
        if not rows:
            continue
        df = pd.DataFrame(rows)

        # Heuristics to normalize
        df.columns = [c.lower() for c in df.columns]
        # Example mappings (adapt as per real headings)
        if {"vehicle class", "count"}.issubset(set(df.columns)):
            # Vehicle-type wise
            df = df.rename(columns={"vehicle class": "category", "count": "registrations"})
            df["manufacturer"] = None
        elif {"maker", "registrations"}.issubset(set(df.columns)):
            df = df.rename(columns={"maker": "manufacturer"})
            # try find category if present
            if "category" not in df.columns:
                df["category"] = None
        else:
            # Skip unknown tables
            continue

        # Normalize types
        df["registrations"] = (
            df["registrations"].astype(str)
            .str.replace(",", "", regex=False)
            .str.extract(r"(\d+)", expand=False)
            .fillna("0")
            .astype(int)
        )
        df["date"] = pd.Timestamp.today().normalize()
        if "state" not in df.columns:
            df["state"] = None

        frames.append(df[["date", "state", "category", "manufacturer", "registrations"]])

    if frames:
        out = pd.concat(frames, ignore_index=True)
        return out.dropna(how="all")
    return pd.DataFrame(columns=["date", "state", "category", "manufacturer", "registrations"])

def save_to_csv(df: pd.DataFrame, path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    df.to_csv(path, index=False)
