import json
import os
from datetime import datetime

import pandas as pd
import psycopg2
from dotenv import load_dotenv
from flask import Flask, render_template, request

load_dotenv()

# ---- Database configuration (from .env) ----
DATABASES = {
    "4chan": {
        "biz": os.getenv("DATABASE_URL_4CHAN_BIZ"),
        "pol": os.getenv("DATABASE_URL_4CHAN_POL"),
    },
    "reddit": {
        "biz": os.getenv("DATABASE_URL_REDDIT_BIZ"),
        "pol": os.getenv("DATABASE_URL_REDDIT_POL"),
    },
}

VALID_PLATFORMS = set(DATABASES.keys())
VALID_BOARDS = {"biz", "pol"}
VALID_GROUP_BY = {"hourly", "daily"}
VALID_POST_TYPES = {"flag", "normal", "all"}

app = Flask(__name__)


def validate_timestamp(ts: str) -> datetime | None:
    try:
        return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def complete_time_index(start_dt: datetime, end_dt: datetime, group_by: str) -> pd.DatetimeIndex:
    """Create a continuous index of hours or days inclusive of start and end."""
    freq = "H" if group_by == "hourly" else "D"
    return pd.date_range(start=start_dt, end=end_dt, freq=freq)


def query_database(
    start_dt: datetime,
    end_dt: datetime,
    group_by: str,
    platform: str,
    board: str,
    post_type: str,
) -> pd.DataFrame:
    """Return post counts grouped by the requested interval."""
    if platform not in VALID_PLATFORMS or board not in VALID_BOARDS:
        raise ValueError(f"Invalid platform '{platform}' or board '{board}'.")

    dsn = DATABASES.get(platform, {}).get(board)
    if not dsn:
        raise ValueError(
            f"Database URL not configured for platform='{platform}', board='{board}'. "
            "Set it in your .env file."
        )

    group_trunc = "hour" if group_by == "hourly" else "day"

    where_parts = ["created_at >= %s", "created_at <= %s"]
    params: list = [start_dt, end_dt]

    if post_type in {"flag", "normal"}:
        where_parts.append("hs_class = %s")
        params.append(post_type)
    elif post_type != "all":
        raise ValueError(f"Invalid post_type '{post_type}'.")

    sql = f"""
        SELECT DATE_TRUNC(%s, created_at) AS post_time,
               COUNT(*) AS post_count
        FROM posts
        WHERE {' AND '.join(where_parts)}
        GROUP BY post_time
        ORDER BY post_time;
    """

    try:
        with psycopg2.connect(dsn=dsn) as conn:
            df = pd.read_sql_query(sql, conn, params=[group_trunc, *params])
    except psycopg2.Error as exc:
        print(f"[DB ERROR] {exc}")
        return pd.DataFrame(columns=["post_time", "post_count"])

    if not df.empty:
        df["post_time"] = pd.to_datetime(df["post_time"], utc=False)
    return df


@app.route("/")
def home():
    return "OK"


@app.route("/plot")
def plot():
    start_hour = request.args.get("start_hour", "2024-11-01 00:00:00")
    end_hour = request.args.get("end_hour", "2024-11-30 23:59:59")
    platform = request.args.get("platform", "4chan")
    board = request.args.get("board", "biz")
    group_by = request.args.get("group_by", "hourly")
    post_types_raw = request.args.get("post_types", "flag")
    post_types = [pt.strip() for pt in post_types_raw.split(",") if pt.strip()]

    start_dt = validate_timestamp(start_hour)
    end_dt = validate_timestamp(end_hour)
    if not start_dt or not end_dt:
        return "Invalid timestamp format. Use 'YYYY-MM-DD HH:MM:SS'.", 400
    if end_dt < start_dt:
        return "end_hour must be after start_hour.", 400
    if group_by not in VALID_GROUP_BY:
        return f"Invalid group_by. Choose from {sorted(VALID_GROUP_BY)}.", 400
    if platform not in VALID_PLATFORMS:
        return f"Invalid platform. Choose from {sorted(VALID_PLATFORMS)}.", 400
    if board not in VALID_BOARDS:
        return f"Invalid board. Choose from {sorted(VALID_BOARDS)}.", 400
    if not post_types:
        return "Select at least one post type.", 400
    for pt in post_types:
        if pt not in VALID_POST_TYPES:
            return f"Invalid post type '{pt}'. Choose from {sorted(VALID_POST_TYPES)}.", 400

    if "all" in post_types:
        post_types = ["all"]

    full_index = complete_time_index(start_dt, end_dt, group_by)
    labels = full_index.strftime("%Y-%m-%d %H:%M:%S" if group_by == "hourly" else "%Y-%m-%d").tolist()

    datasets = []
    palette = [
        "rgba(75, 192, 192, 1)",
        "rgba(192, 75, 192, 1)",
        "rgba(192, 192, 75, 1)",
        "rgba(75, 75, 192, 1)",
        "rgba(192, 75, 75, 1)",
    ]

    for i, pt in enumerate(post_types):
        df = query_database(start_dt, end_dt, group_by, platform, board, pt)
        if df.empty:
            series = pd.Series(0, index=full_index)
        else:
            series = (
                df.set_index("post_time")["post_count"]
                .reindex(full_index, fill_value=0)
                .sort_index()
            )
        datasets.append(
            {
                "label": f"{pt.capitalize()} Posts" if pt != "all" else "All Posts",
                "data": series.tolist(),
                "color": palette[i % len(palette)],
            }
        )

    chart_data = {"labels": labels, "datasets": datasets}
    return render_template("chart.html", chart_data=json.dumps(chart_data))


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        debug=bool(int(os.getenv("FLASK_DEBUG", "0")))
    )
