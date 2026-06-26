# 🏏 One Over Cricket Simulator

A data-driven cricket simulation game and content engine built in Python.

Users build a two-player team, face a randomly generated opponent, and simulate a one-over cricket battle. The same simulation engine powers both:

* Interactive Streamlit web app (https://oneover-cricsim.streamlit.app/)
* Automated video generation
* JSON-based match exports

---

# Demo

### Team Selection

Choose:

* 1 Batter
* 1 Bowler

Opponent is generated automatically.

### Match Format

Each side gets:

* 2 players
* 1 over batting
* 1 bowler bowls all six deliveries

Rules:

* Batter starts innings
* If batter gets out, bowler comes in
* Singles rotate strike
* Chase ends immediately when target exceeded

---

# Project Structure

```text
├── app.py
├── create_reel_from_json.py
├── cricket_params.py
├── mine_cricsheet_t20i_json.py
├── pyproject.toml
├── README.md
├── simulate_match.py
└── uv.lock
```

---

# Components

## 1. Data Mining Engine

File:

```text
mine_cricsheet_t20i_json.py
```

Purpose:

Build player probability profiles directly from real cricket data.

Source:

* Cricsheet ball-by-ball datasets
* T20 Internationals

Output:

```python
PLAYERS
BOWLER_MODS
TOP_BATTERS
TOP_BOWLERS
PLAYER_COUNTRIES
```

Stored in:

```python
cricket_params.py
```

---

## 2. Simulation Engine

Core logic used by both the app and the video generator.

### Batting Profile

Example:

```python
PLAYERS["Virat Kohli"]
```

Returns:

```python
{
    "0": 0.23,
    "1": 0.37,
    "2": 0.08,
    "3": 0.01,
    "4": 0.19,
    "6": 0.09,
    "W": 0.03
}
```

Meaning:

For a given ball:

* 23% chance dot ball
* 37% chance single
* etc.

---

### Bowler Modifiers

Example:

```python
BOWLER_MODS["Jasprit Bumrah"]
```

Returns:

```python
{
    "dot": 1.22,
    "boundary": 0.82,
    "wicket": 1.31
}
```

Interpretation:

Compared to an average bowler:

* More dot balls
* Fewer boundaries
* More wickets

---

### Ground Modifiers

Example:

```python
GROUNDS["Chinnaswamy"]
```

Returns:

```python
1.22
```

Meaning:

Boundary scoring becomes 22% easier.

---

# Match Simulation Logic

## Team Structure

Each side contains:

```python
{
    "batter": player1,
    "bowler": player2
}
```

---

## Innings Flow

### Ball 1

```text
Kohli on strike
```

Possible outcomes:

```text
0
1
2
3
4
6
W
```

Random outcome sampled from probability distribution.

---

### Strike Rotation

If:

```text
1 run
3 runs
```

Then:

```text
striker <-> non_striker
```

swap.

---

### Wicket

If:

```text
W
```

then:

```text
batter out
bowler comes in
```

If second wicket falls:

```text
innings over
```

---

### Chase

Second innings ends immediately if:

```text
score > target
```

---

# Probability Calculation

Before each ball:

```python
adjusted_probs()
```

combines:

```text
Batter profile
+
Bowler modifier
+
Ground modifier
```

Example:

```text
Virat Kohli
vs
Bumrah
at Chinnaswamy
```

produces a custom ball probability distribution.

---

# Streamlit Frontend

File:

```text
app.py
```

Layout:

```text
┌─────────────────────┬─────────────────────────┐
│ Team Builder        │ Live Simulation         │
│                     │                         │
│ Batter Card         │ Simulate Match         │
│ Bowler Card         │                         │
│                     │ Ball-by-ball output    │
│ Opponent            │                         │
│                     │ Result                 │
└─────────────────────┴─────────────────────────┘
```

---

## Team Building

User actions:

```text
Roll Team
Reroll Batter
Reroll Bowler
Generate Opponent
Roll Ground
```

---

## Live Simulation

When:

```text
Simulate Match
```

is clicked:

### Innings 1

Each ball appears after:

```python
BALL_DELAY = 1.0
```

seconds.

Example:

```text
1. Bumrah to Kohli: FOUR
2. Bumrah to Kohli: DOT
3. Bumrah to Kohli: SINGLE
...
```

---

### Innings 2

Starts after innings 1 completes.

---

### Result

Example:

```text
YOUR TEAM WON BY 4 RUNS
```

or

```text
OPPONENT WON THE CHASE
```

---

# Video Generation

File:

```text
create_reel_from_json.py
```

Purpose:

Turn match JSON into vertical video.

Output:

```text
1080x1920 MP4
```

Suitable for:

* Instagram Reels
* TikTok
* YouTube Shorts

---

## Reel Layout

```text
┌───────────────────────┐
│ Team A vs Team B      │
│                       │
│ Player Cards          │
│                       │
├───────────────────────┤
│ Terminal Simulation   │
│                       │
│ Ball-by-ball updates  │
│                       │
├───────────────────────┤
│ Final Result          │
└───────────────────────┘
```

---

# Match JSON Format

Example:

```json
{
  "ground": "Wankhede",
  "team_a": {
    "batter": "Virat Kohli",
    "bowler": "Jasprit Bumrah"
  },
  "team_b": {
    "batter": "Babar Azam",
    "bowler": "Shaheen Afridi"
  },
  "innings_1": {},
  "innings_2": {},
  "result": "YOUR TEAM WON BY 3 RUNS"
}
```

---

# Data Pipeline

```text
Cricsheet Data
       ↓
mine_cricsheet_t20i_json.py
       ↓
cricket_params.py
       ↓
Simulation Engine
       ↓
┌──────────────┬──────────────┐
│ Streamlit    │ Video Engine  │
└──────────────┴──────────────┘
```

---

# Why This Project Exists

The project started as an experiment in:

* Sports simulation
* Data science
* Probability modelling
* Automated content generation

The same engine powers both a playable game and a scalable short-form content pipeline.

One simulation can become:

* A web game
* A JSON record
* A video/reel

from the exact same underlying match data.
