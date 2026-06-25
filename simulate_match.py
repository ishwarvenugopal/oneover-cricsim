import json
import random

from cricket_params import (
    PLAYERS,
    BOWLER_MODS,
    GROUNDS,
    TOP_BATTERS,
    TOP_BOWLERS,
    PLAYER_COUNTRIES,
)


OUT_FILE = "match_results_current.json"


def normalise(d):
    total = sum(d.values())
    return {k: v / total for k, v in d.items()}


def filter_players_by_country(players, desired_countries=None):
    if desired_countries is None:
        return list(players)

    if isinstance(desired_countries, str):
        desired_countries = [desired_countries]

    desired_countries = set(desired_countries)

    filtered = [
        player for player in players
        if PLAYER_COUNTRIES.get(player) in desired_countries
    ]

    if not filtered:
        raise ValueError(f"No players found for countries: {desired_countries}")

    return filtered


def adjusted_probs(striker, bowler, ground):
    p = PLAYERS[striker].copy()

    m = BOWLER_MODS.get(
        bowler,
        {"dot": 1.0, "boundary": 1.0, "wicket": 1.0},
    )

    ground_boost = GROUNDS.get(ground, 1.0)

    p["0"] *= m["dot"]
    p["W"] *= m["wicket"]
    p["4"] *= m["boundary"] * ground_boost
    p["6"] *= m["boundary"] * ground_boost

    return normalise(p)


def runs_of(outcome):
    return 0 if outcome == "W" else int(outcome)


def simulate_innings(
    team_name,
    opener,
    second_batter,
    opposition_bowler,
    ground,
    chase_target=None,
):
    striker = opener
    non_striker = second_batter

    score = 0
    wickets = 0
    max_wickets = 2

    balls = []

    for ball_no in range(1, 7):
        striker_before_ball = striker

        probs = adjusted_probs(striker, opposition_bowler, ground)

        outcome = random.choices(
            list(probs.keys()),
            weights=list(probs.values()),
            k=1,
        )[0]

        runs = runs_of(outcome)
        score_before = score

        if outcome == "W":
            wickets += 1

            if wickets < max_wickets:
                striker = non_striker
        else:
            score += runs

            if runs % 2 == 1:
                striker, non_striker = non_striker, striker

        balls.append({
            "ball": ball_no,
            "striker": striker_before_ball,
            "bowler": opposition_bowler,
            "outcome": outcome,
            "runs": runs,
            "score_before": score_before,
            "score_after": score,
            "wickets": wickets,
            "current_batter_name": striker_before_ball,
        })

        if wickets >= max_wickets:
            break

        if chase_target is not None and score > chase_target:
            break

    return {
        "team": team_name,
        "opener": opener,
        "second_batter": second_batter,
        "bowler_faced": opposition_bowler,
        "runs": score,
        "wickets": wickets,
        "balls": balls,
    }


def get_country(player):
    return PLAYER_COUNTRIES.get(player)


def pick_distinct_batter_and_bowler(batters, bowlers):
    batter = random.choice(batters)

    valid_bowlers = [b for b in bowlers if b != batter]

    if not valid_bowlers:
        valid_bowlers = bowlers

    bowler = random.choice(valid_bowlers)

    return batter, bowler


def pick_two_teams_from_pool(batters, bowlers, batter_bowler_list = None):
    """
    Picks Team A and Team B from the same country-filtered pool.
    Allows any combination of countries inside the pool.

    Ensures:
    - Team A batter != Team A bowler when possible
    - Team B batter != Team B bowler when possible
    - Team A and Team B are not identical pairs when possible
    """

    
    team_a_batter, team_a_bowler = pick_distinct_batter_and_bowler(
        batters,
        bowlers,
    )

    for _ in range(100):
        team_b_batter, team_b_bowler = pick_distinct_batter_and_bowler(
            batters,
            bowlers,
        )

        # if (team_b_batter, team_b_bowler) != (team_a_batter, team_a_bowler):
        if (team_b_batter!=team_a_batter) & (team_b_bowler!=team_a_bowler):
            break
            # return (
            #     team_a_batter,
            #     team_a_bowler,
            #     team_b_batter,
            #     team_b_bowler,
            # )
    # Override choices if list already passed
    if batter_bowler_list!=None:
        team_a_batter = batter_bowler_list["team_a_batter"] or team_a_batter
        team_a_bowler = batter_bowler_list['team_a_bowler'] or team_a_bowler
        team_b_batter = batter_bowler_list['team_b_batter'] or team_b_batter
        team_b_bowler = batter_bowler_list['team_b_bowler'] or team_b_bowler

    return (
        team_a_batter,
        team_a_bowler,
        team_b_batter,
        team_b_bowler,
    )


def countries_label(desired_countries):
    if desired_countries is None:
        return "All countries"

    if isinstance(desired_countries, str):
        return desired_countries

    return " / ".join(desired_countries)


def simulate_match(desired_countries=None, batter_bowler_list = None):
    ground = random.choice(list(GROUNDS.keys()))

    batters_pool = filter_players_by_country(
        TOP_BATTERS,
        desired_countries,
    )

    bowlers_pool = filter_players_by_country(
        TOP_BOWLERS,
        desired_countries,
    )

    (
        team_a_batter,
        team_a_bowler,
        team_b_batter,
        team_b_bowler,
    ) = pick_two_teams_from_pool(
        batters_pool,
        bowlers_pool,
        batter_bowler_list
    )

    team_a = {
        "name": "TEAM A",
        "country_pool": countries_label(desired_countries),
        "batter": team_a_batter,
        "batter_country": get_country(team_a_batter),
        "bowler": team_a_bowler,
        "bowler_country": get_country(team_a_bowler),
    }

    team_b = {
        "name": "TEAM B",
        "country_pool": countries_label(desired_countries),
        "batter": team_b_batter,
        "batter_country": get_country(team_b_batter),
        "bowler": team_b_bowler,
        "bowler_country": get_country(team_b_bowler),
    }

    innings_1 = simulate_innings(
        team_name=team_a["name"],
        opener=team_a["batter"],
        second_batter=team_a["bowler"],
        opposition_bowler=team_b["bowler"],
        ground=ground,
    )

    innings_2 = simulate_innings(
        team_name=team_b["name"],
        opener=team_b["batter"],
        second_batter=team_b["bowler"],
        opposition_bowler=team_a["bowler"],
        ground=ground,
        chase_target=innings_1["runs"],
    )

    if innings_1["runs"] > innings_2["runs"]:
        winner = team_a["name"]
        result = f"{team_a['name']} WON BY {innings_1['runs'] - innings_2['runs']} RUNS"
    elif innings_2["runs"] > innings_1["runs"]:
        winner = team_b["name"]
        result = f"{team_b['name']} WON THE CHASE"
    else:
        winner = "TIE"
        result = "MATCH TIED"

    return {
        "ground": ground,
        "country_pool": countries_label(desired_countries),
        "team_a": team_a,
        "team_b": team_b,
        "innings_1": innings_1,
        "innings_2": innings_2,
        "winner": winner,
        "result": result,
    }


def print_match_results(match_results):
    print(f"Ground: {match_results['ground']}")
    print(f"Country pool: {match_results['country_pool']}")
    print(f"Team A: {match_results['team_a']}")
    print(f"Team B: {match_results['team_b']}")

    print("\nInnings 1: Team A batting\n")

    for ball in match_results["innings_1"]["balls"]:
        print(f"{ball['bowler']} to {ball['striker']}: {ball['outcome']}")

    print()
    print(f"Total: {match_results['innings_1']['runs']}/{match_results['innings_1']['wickets']}")

    print("\nInnings 2: Team B batting\n")

    for ball in match_results["innings_2"]["balls"]:
        print(f"{ball['bowler']} to {ball['striker']}: {ball['outcome']}")

    print()
    print(f"Total: {match_results['innings_2']['runs']}/{match_results['innings_2']['wickets']}")

    print()
    print(match_results["result"])


def save_match_results(match_results, out_file=OUT_FILE):
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(match_results, f, indent=2)

    print(f"\nSaved: {out_file}")


if __name__ == "__main__":
    match_results = simulate_match(
        # desired_countries=["India", "Pakistan", "England", "West Indies", "Australia"],
        # batter_bowler_list = {
        #     'team_a_batter': None,#'MS Dhoni',
        #     'team_a_bowler': None,#'Mohammed Shami',
        #     'team_b_batter': 'V Kohli',
        #     'team_b_bowler': 'DW Steyn',
        # }
    )

    print_match_results(match_results)
    save_match_results(match_results)