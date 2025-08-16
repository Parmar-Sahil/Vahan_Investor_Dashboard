import pandas as pd

def ensure_types(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df["registrations"] = pd.to_numeric(df["registrations"], errors="coerce").fillna(0).astype(int)
    # Optional normalization
    df["category"] = df["category"].astype(str)
    df["manufacturer"] = df["manufacturer"].astype(str)
    df["state"] = df.get("state", "NA")
    return df

def filter_by_controls(df: pd.DataFrame, start_date, end_date, categories, manufacturers, states):
    df = df[(df["date"] >= pd.to_datetime(start_date)) & (df["date"] <= pd.to_datetime(end_date))]
    if categories:
        df = df[df["category"].isin(categories)]
    if manufacturers:
        df = df[df["manufacturer"].isin(manufacturers)]
    if states:
        df = df[df["state"].isin(states)]
    return df

def aggregate_by_period(df: pd.DataFrame, level: str):
    # level: 'category' or 'manufacturer'
    df = df.copy()
    df["quarter"] = df["date"].dt.to_period("Q")
    df["year"] = df["date"].dt.to_period("Y")
    q = df.groupby([level, "quarter"], as_index=False)["registrations"].sum().rename(columns={"registrations": "registrations_q"})
    y = df.groupby([level, "year"], as_index=False)["registrations"].sum().rename(columns={"registrations": "registrations_y"})
    return q, y

def compute_growth_quarterly(qdf: pd.DataFrame, key: str):
    # QoQ: quarter-over-quarter; YoY on quarters: compare same quarter last year (lag 4 in monthly, here we already have quarters)
    qdf = qdf.sort_values([key, "quarter"]).copy()
    qdf["QoQ_%"] = qdf.groupby(key)["registrations_q"].pct_change(periods=1) * 100.0
    # YoY for quarters (vs same quarter last year). We can align by quarter index within each key.
    # Convert Period to index number for diff by 4 if multiple quarter rows exist per key
    qdf["q_index"] = qdf.groupby(key)["quarter"].rank(method="first").astype(int)
    qdf["YoY_%"] = qdf.groupby(key)["registrations_q"].pct_change(periods=4) * 100.0
    return qdf.drop(columns=["q_index"])

def compute_growth_yearly(ydf: pd.DataFrame, key: str):
    ydf = ydf.sort_values([key, "year"]).copy()
    ydf["YoY_%"] = ydf.groupby(key)["registrations_y"].pct_change(periods=1) * 100.0
    return ydf
