# Social Media Sentiment Analysis - Reddit and 4chan

Flask + Chart.js app to visualize hourly or daily post counts pulled from Postgres databases (4chan and Reddit).

## Setup

```bash
python -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env         # fill in DSNs
```

## Run

```bash
python server.py
# open http://localhost:5000/plot
```

## Env Vars

- `DATABASE_URL_4CHAN_BIZ`
- `DATABASE_URL_4CHAN_POL`
- `DATABASE_URL_REDDIT_BIZ`
- `DATABASE_URL_REDDIT_POL`
- `FLASK_DEBUG` (0/1, optional)
- `PORT` (default 5000)

## Data Schema (expected)

- Table `posts`: `created_at TIMESTAMP`, `hs_class TEXT` (e.g., `flag`, `normal`).

## Screenshots

![alt text](image.png)
![alt text](image-1.png)
![alt text](image-2.png)
