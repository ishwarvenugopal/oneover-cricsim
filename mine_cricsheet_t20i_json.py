import json
import pprint
import tempfile
import zipfile
from pathlib import Path

import pandas as pd
import requests


CRICSHEET_T20I_JSON_ZIP = "https://cricsheet.org/downloads/t20s_json.zip"

TOP_N_BATTERS = 250
TOP_N_BOWLERS = 250

MIN_BATTING_BALLS = 200
MIN_BOWLING_BALLS = 200

KEEP_MEN_ONLY = True
KEEP_FULL_MEMBERS_ONLY = True

OUT_FILE = "cricket_params.py"

OUTCOMES = ["0", "1", "2", "3", "4", "6", "W"]

FULL_MEMBER_TEAMS = {
    "India", "Australia", "England", "Pakistan",
    "South Africa", "New Zealand", "Sri Lanka",
    "West Indies", "Bangladesh", "Afghanistan",
    "Ireland", "Zimbabwe",
}

TARGET_GROUNDS = {
    "Melbourne": ["Melbourne Cricket Ground", "MCG"],
    "Lord's": ["Lord's"],
    "The Oval": ["Oval"],
    "Eden Park": ["Eden Park"],
    "Wankhede": ["Wankhede"],
    "Eden Gardens": ["Eden Gardens"],
    "Dubai": ["Dubai International"],
    "Sharjah": ["Sharjah"],
    "SCG": ["Sydney Cricket Ground", "SCG"],
    "Wanderers": ["Wanderers"],
}


def download_zip(url: str, out_path: Path) -> None:
    print(f"Downloading {url}")
    response = requests.get(url, timeout=180)
    response.raise_for_status()
    out_path.write_bytes(response.content)


def venue_bucket(venue):
    if not venue:
        return None

    venue_lower = venue.lower()

    for ground, patterns in TARGET_GROUNDS.items():
        if any(pattern.lower() in venue_lower for pattern in patterns):
            return ground

    return None


def is_male_match(match: dict) -> bool:
    gender = str(match.get("info", {}).get("gender", "")).lower()
    return gender in {"male", "men"}


def is_full_member_match(match: dict) -> bool:
    teams = match.get("info", {}).get("teams", [])

    if not isinstance(teams, list) or len(teams) < 2:
        return False

    return all(team in FULL_MEMBER_TEAMS for team in teams)


def batter_out_from_wickets(delivery: dict, batter: str) -> bool:
    for wicket in delivery.get("wickets", []):
        if wicket.get("player_out") == batter:
            return True
    return False


def get_bowling_team(teams, batting_team):
    if not isinstance(teams, list) or len(teams) != 2:
        return None

    return teams[1] if teams[0] == batting_team else teams[0]


def parse_json_zip(zip_path: Path) -> pd.DataFrame:
    rows = []

    male_matches = 0
    non_male_matches = 0
    full_member_matches = 0
    non_full_member_matches = 0
    parsed_matches = 0

    with zipfile.ZipFile(zip_path, "r") as z:
        files = [f for f in z.namelist() if f.endswith(".json")]
        print(f"Found {len(files)} JSON files")

        for i, file_name in enumerate(files, 1):
            if i % 250 == 0:
                print(f"Parsing {i}/{len(files)}")

            with z.open(file_name) as f:
                match = json.load(f)

            if KEEP_MEN_ONLY:
                if not is_male_match(match):
                    non_male_matches += 1
                    continue
                male_matches += 1

            if KEEP_FULL_MEMBERS_ONLY:
                if not is_full_member_match(match):
                    non_full_member_matches += 1
                    continue
                full_member_matches += 1

            parsed_matches += 1

            info = match.get("info", {})
            venue = info.get("venue")
            teams = info.get("teams", [])

            for innings in match.get("innings", []):
                batting_team = innings.get("team")
                bowling_team = get_bowling_team(teams, batting_team)

                for over in innings.get("overs", []):
                    over_number = over.get("over")

                    for delivery in over.get("deliveries", []):
                        extras = delivery.get("extras", {})

                        if "wides" in extras or "noballs" in extras:
                            continue

                        batter = delivery.get("batter")
                        bowler = delivery.get("bowler")

                        if not batter or not bowler:
                            continue

                        batter_runs = delivery.get("runs", {}).get("batter", 0)

                        if batter_out_from_wickets(delivery, batter):
                            outcome = "W"
                        elif batter_runs in [0, 1, 2, 3, 4, 6]:
                            outcome = str(batter_runs)
                        elif batter_runs == 5:
                            outcome = "3"
                        else:
                            outcome = "0"

                        rows.append({
                            "match_file": file_name,
                            "venue": venue,
                            "ground_bucket": venue_bucket(venue),
                            "teams": tuple(teams),
                            "batting_team": batting_team,
                            "bowling_team": bowling_team,
                            "over": over_number,
                            "batter": batter,
                            "bowler": bowler,
                            "runs_batter": batter_runs,
                            "outcome": outcome,
                        })

    print("Male matches kept:", male_matches)
    print("Non-male matches skipped:", non_male_matches)
    print("Full-member matches kept:", full_member_matches)
    print("Non-full-member matches skipped:", non_full_member_matches)
    print("Parsed matches:", parsed_matches)

    if not rows:
        raise RuntimeError("No delivery rows parsed after filters.")

    return pd.DataFrame(rows)


def select_top_batters(df: pd.DataFrame) -> list[str]:
    batting = (
        df.groupby("batter")
        .agg(
            balls=("outcome", "size"),
            runs=("runs_batter", "sum"),
            wickets=("outcome", lambda x: (x == "W").sum()),
            fours=("outcome", lambda x: (x == "4").sum()),
            sixes=("outcome", lambda x: (x == "6").sum()),
        )
    )

    batting["strike_rate"] = batting["runs"] / batting["balls"] * 100
    batting["boundary_rate"] = (batting["fours"] + batting["sixes"]) / batting["balls"]
    batting["six_rate"] = batting["sixes"] / batting["balls"]

    batting = batting[batting["balls"] >= MIN_BATTING_BALLS].copy()

    batting["volume_score"] = batting["runs"].rank(pct=True)

    batting["impact_score"] = (
        batting["strike_rate"].rank(pct=True) * 0.45
        + batting["boundary_rate"].rank(pct=True) * 0.25
        + batting["six_rate"].rank(pct=True) * 0.30
    )

    batting["top_score"] = (
        0.55 * batting["volume_score"]
        + 0.45 * batting["impact_score"]
    )

    batting = batting.sort_values("top_score", ascending=False)

    return batting.head(TOP_N_BATTERS).index.tolist()


def select_top_bowlers(df: pd.DataFrame) -> list[str]:
    bowling = (
        df.groupby("bowler")
        .agg(
            balls=("outcome", "size"),
            wickets=("outcome", lambda x: (x == "W").sum()),
            dots=("outcome", lambda x: (x == "0").sum()),
            boundaries=("outcome", lambda x: x.isin(["4", "6"]).sum()),
            runs_conceded=("runs_batter", "sum"),
        )
    )

    bowling["economy"] = bowling["runs_conceded"] / bowling["balls"] * 6
    bowling["wicket_rate"] = bowling["wickets"] / bowling["balls"]
    bowling["dot_rate"] = bowling["dots"] / bowling["balls"]
    bowling["boundary_rate"] = bowling["boundaries"] / bowling["balls"]

    bowling = bowling[bowling["balls"] >= MIN_BOWLING_BALLS].copy()

    bowling["volume_score"] = bowling["wickets"].rank(pct=True)

    bowling["impact_score"] = (
        bowling["wicket_rate"].rank(pct=True) * 0.45
        + bowling["dot_rate"].rank(pct=True) * 0.35
        + (1 - bowling["boundary_rate"].rank(pct=True)) * 0.20
    )

    bowling["top_score"] = (
        0.55 * bowling["volume_score"]
        + 0.45 * bowling["impact_score"]
    )

    bowling = bowling.sort_values("top_score", ascending=False)

    return bowling.head(TOP_N_BOWLERS).index.tolist()


def get_player_countries(df: pd.DataFrame) -> dict:
    batter_country = (
        df.groupby(["batter", "batting_team"])
        .size()
        .reset_index(name="n")
        .sort_values(["batter", "n"], ascending=[True, False])
        .drop_duplicates("batter")
        .set_index("batter")["batting_team"]
        .to_dict()
    )

    bowler_country = (
        df.groupby(["bowler", "bowling_team"])
        .size()
        .reset_index(name="n")
        .sort_values(["bowler", "n"], ascending=[True, False])
        .drop_duplicates("bowler")
        .set_index("bowler")["bowling_team"]
        .to_dict()
    )

    all_players = sorted(set(batter_country) | set(bowler_country))

    return {
        player: batter_country.get(player) or bowler_country.get(player)
        for player in all_players
    }


def calculate_batter_probs(df: pd.DataFrame, players: list[str]) -> dict:
    result = {}

    for player in players:
        sub = df[df["batter"] == player]
        counts = sub["outcome"].value_counts().to_dict()
        total = sum(counts.values())

        probs = {
            outcome: counts.get(outcome, 0) / total if total else 0
            for outcome in OUTCOMES
        }

        eps = 0.002
        probs = {k: v + eps for k, v in probs.items()}

        total_prob = sum(probs.values())
        probs = {k: round(v / total_prob, 4) for k, v in probs.items()}

        result[player] = probs

    return result


def calculate_bowler_mods(df: pd.DataFrame, bowlers: list[str]) -> dict:
    league_dot = (df["outcome"] == "0").mean()
    league_boundary = df["outcome"].isin(["4", "6"]).mean()
    league_wicket = (df["outcome"] == "W").mean()

    result = {}

    for bowler in bowlers:
        sub = df[df["bowler"] == bowler]

        if len(sub) == 0:
            result[bowler] = {
                "dot": 1.0,
                "boundary": 1.0,
                "wicket": 1.0,
            }
            continue

        dot = (sub["outcome"] == "0").mean()
        boundary = sub["outcome"].isin(["4", "6"]).mean()
        wicket = (sub["outcome"] == "W").mean()

        result[bowler] = {
            "dot": round(dot / league_dot, 3) if league_dot else 1.0,
            "boundary": round(boundary / league_boundary, 3) if league_boundary else 1.0,
            "wicket": round(wicket / league_wicket, 3) if league_wicket else 1.0,
        }

    return result


def calculate_ground_mods(df: pd.DataFrame) -> dict:
    league_boundary = df["outcome"].isin(["4", "6"]).mean()
    result = {}

    for ground in TARGET_GROUNDS:
        sub = df[df["ground_bucket"] == ground]

        if len(sub) == 0:
            result[ground] = 1.0
            continue

        boundary = sub["outcome"].isin(["4", "6"]).mean()
        result[ground] = round(boundary / league_boundary, 3) if league_boundary else 1.0

    return result


def write_list(f, name: str, values: list[str]) -> None:
    f.write(f"{name} = [\n")
    for value in values:
        f.write(f"    {repr(value)},\n")
    f.write("]\n\n")


def write_params(
    players: dict,
    bowler_mods: dict,
    grounds: dict,
    top_batters: list[str],
    top_bowlers: list[str],
    player_countries: dict,
    out_file: str = OUT_FILE,
) -> None:
    all_selected_players = sorted(set(top_batters + top_bowlers))

    with open(out_file, "w", encoding="utf-8") as f:
        f.write("# Auto-generated from Cricsheet men's T20I JSON ball-by-ball data\n")
        f.write(f"# Men only: {KEEP_MEN_ONLY}\n")
        f.write(f"# Full members only: {KEEP_FULL_MEMBERS_ONLY}\n")
        f.write("# Overs used: all overs\n\n")
        
        f.write("import numpy as np\n")
        write_list(f, "TOP_BATTERS", top_batters)
        write_list(f, "TOP_BOWLERS", top_bowlers)
        write_list(f, "ALL_SELECTED_PLAYERS", all_selected_players)

        f.write("PLAYER_COUNTRIES = ")
        f.write(pprint.pformat(player_countries, sort_dicts=False, width=120))
        f.write("\n\n")

        f.write("PLAYERS = ")
        f.write(pprint.pformat(players, sort_dicts=False, width=120))
        f.write("\n\n")

        f.write("BOWLER_MODS = ")
        f.write(pprint.pformat(bowler_mods, sort_dicts=False, width=120))
        f.write("\n\n")

        f.write("GROUNDS = ")
        f.write(pprint.pformat(grounds, sort_dicts=False, width=120))
        f.write("\n")

    print(f"Written: {out_file}")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        zip_path = Path(tmp) / "t20s_json.zip"
        download_zip(CRICSHEET_T20I_JSON_ZIP, zip_path)
        df = parse_json_zip(zip_path)

    print("Legal deliveries parsed:", len(df))
    print("Using all overs.")

    top_batters = select_top_batters(df)
    top_bowlers = select_top_bowlers(df)
    all_selected_players = sorted(set(top_batters + top_bowlers))

    player_countries_all = get_player_countries(df)
    player_countries = {
        player: player_countries_all.get(player)
        for player in all_selected_players
    }

    print("Top batters:", len(top_batters))
    print("Top bowlers:", len(top_bowlers))
    print("Unique selected players:", len(all_selected_players))

    players = calculate_batter_probs(df, all_selected_players)
    bowler_mods = calculate_bowler_mods(df, all_selected_players)
    grounds = calculate_ground_mods(df)

    write_params(
        players=players,
        bowler_mods=bowler_mods,
        grounds=grounds,
        top_batters=top_batters,
        top_bowlers=top_bowlers,
        player_countries=player_countries,
    )

    print("\nExample TOP_BATTERS:")
    print(top_batters[:10])

    print("\nExample TOP_BOWLERS:")
    print(top_bowlers[:10])


if __name__ == "__main__":
    main()