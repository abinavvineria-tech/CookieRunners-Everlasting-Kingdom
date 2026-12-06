# CRUSMI Training Dashboard 🍪🏃

Training dashboard for **CRUSMI — Cookie Runners United Shadow Milk India**, the fictional
CRU team based at United Stadium, Trichy.

> **Canonical status:** CRUSMI is a *fictional continuity* inside Everbloom Kingdom.
> It is kept separate from official Cookie Run canon and is not affiliated with or
> endorsed by Devsisters.
>
> **Everbloom Kingdom (the AI assistant) is NOT a CRUSMI team member.**

---

## Quick start

No `pip install` needed — Python standard library only, so it runs on Termux out of the box.

```bash
cd crusmi-dashboard

# Start the dashboard (background, writes .server.pid / .server.log)
./run.sh start

# Open: http://127.0.0.1:8891/
```

Other launcher commands: `./run.sh stop` · `./run.sh restart` · `./run.sh status` · `./run.sh logs`

Run it in the foreground instead:

```bash
python3 app.py --host 127.0.0.1 --port 8891
```

---

## What the dashboard shows

| Panel | Content |
|---|---|
| Team Snapshot | Squad size, average readiness, sessions + minutes in the last 7 days, best form, W/D/L record and win rate, next fixture |
| Squad Readiness | One card per member: readiness %, form band, 7-day sessions/minutes, average rating, days since last session, coach flags |
| Training Log | Every logged session with date, member, session name, focus areas, duration and rating |
| Match Records | Result badge, opponent, score, competition and venue |
| Coach Alerts | Readiness warnings (light weeks, heavy loads, days off, availability) |
| Readiness Formula | The exact weights and bands used, so the numbers are never a mystery |

Theme is Royal Blue / Gold / White with a dark ⇄ light toggle. The page refreshes itself every 60 seconds.

---

## CLI — read and log from the terminal

```bash
python3 cli.py status        # full team status, squad readiness, alerts, recent activity
python3 cli.py squad         # just the roster

# Log a real training session
python3 cli.py log-training \
  --member "Shadow Milk Cookie" \
  --session "Trickster's Ladder drills" \
  --minutes 45 --rating 8 \
  --focus coordination,endurance

# Record a match result (W / D / L)
python3 cli.py record-match \
  --opponent "Training Scrimmage Squad" --result W --score "3-1"

# Add a confirmed squad member
python3 cli.py add-member --name "Cookie Name" --role "Striker" --position "Front"

# Update a member (position, role, availability, status, notes)
python3 cli.py set-member --member "Pure Vanilla Cookie" --availability limited
```

Useful flags: `--date YYYY-MM-DD` (defaults to today), `--notes "..."`, `--simulated`
(marks the record as sample/demo data instead of a real entry).

---

## Readiness formula

Each member gets a readiness score out of 100, built from three components:

| Component | Calculation | Weight |
|---|---|---|
| Volume | sessions in the last 7 days × 25 (max 100) | 0.35 |
| Performance | average session rating (1–10) × 10 | 0.30 |
| Consistency | active training days in the last 14 days × 12.5 (max 100) | 0.35 |

Bands: **85+** Peak Condition · **70+** Match Sharp · **50+** Training Hard ·
**25+** Building Form · **1+** Needs Focus · **0** No Sessions Logged.

Coach flags fire on: no sessions logged, 7+ days since the last session, no sessions in
the last 7 days, heavy load (300+ minutes in 7 days), light week (under 60 minutes),
and any availability other than `fit`.

---

## Files

```
crusmi-dashboard/
├── app.py             # stdlib HTTP server + JSON API
├── cli.py             # terminal interface (status, log-training, record-match, …)
├── crusmi_core.py     # data layer + readiness computation
├── run.sh             # start/stop/status launcher
├── data/
│   ├── squad.json         # roster + team metadata
│   ├── training_log.json  # training sessions
│   └── matches.json       # match records
├── static/
│   ├── index.html
│   ├── css/style.css
│   └── js/dashboard.js
└── tests/
    └── test_crusmi.py
```

### JSON API

| Route | Returns |
|---|---|
| `GET /api/dashboard` | Full computed dashboard payload |
| `GET /api/squad` | Raw squad roster |
| `GET /api/training` | Raw training log |
| `GET /api/matches` | Raw match records |
| `GET /api/health` | Health check |

---

## Roster policy

Only **confirmed** members are on the roster. Unconfirmed members are never invented —
add them yourself with `cli.py add-member` once the captain confirms them.

The current roster is the confirmed CRUSMI continuity:

- **Shadow Milk Cookie** — Head Coach
- **Captain Abinav** — Captain
- **OG White Lily** — PureLily (original White Lily appearance/chapter; OG Lily / Eternal Lily / Happi Lily refer to the same character, not separate members). Retirement and legacy honored.
- **Pure Vanilla Cookie** — PureLily. Equally important half of PureLily alongside White Lily Cookie.

Sample records in `data/` are tagged `"simulated": true` and appear marked **sample** in
the UI, so demo data is never mistaken for real logged training. Delete them once real
records exist.

---

## Tests

```bash
python3 -m unittest discover -s tests -v
```

24 tests covering data loading, the CRUSMI continuity roster, readiness math,
validation rules, persistence and dashboard payload shape.

---

*One Run. One Dream. One United.* — Everbloom Kingdom · One Kingdom. Every Cookie. One Everlasting Bloom.
