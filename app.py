# app.py

import json
import random
import time

import streamlit as st

from cricket_params import (
    PLAYERS,
    BOWLER_MODS,
    GROUNDS,
    TOP_BATTERS,
    TOP_BOWLERS,
    PLAYER_COUNTRIES,
)


BALL_DELAY = 1.0


def normalise(d):
    total = sum(d.values())
    return {k: v / total for k, v in d.items()}


def adjusted_probs(striker, bowler, ground):
    p = PLAYERS[striker].copy()
    m = BOWLER_MODS.get(bowler, {"dot": 1.0, "boundary": 1.0, "wicket": 1.0})
    ground_boost = GROUNDS.get(ground, 1.0)

    p["0"] *= m["dot"]
    p["W"] *= m["wicket"]
    p["4"] *= m["boundary"] * ground_boost
    p["6"] *= m["boundary"] * ground_boost

    return normalise(p)


def runs_of(outcome):
    return 0 if outcome == "W" else int(outcome)


def roll_team():
    batter = random.choice(TOP_BATTERS)
    possible_bowlers = [p for p in TOP_BOWLERS if p != batter] or TOP_BOWLERS
    bowler = random.choice(possible_bowlers)
    return batter, bowler


def simulate_innings(team_name, opener, second_batter, opposition_bowler, ground, chase_target=None):
    striker = opener
    non_striker = second_batter
    score = 0
    wickets = 0
    max_wickets = 2
    balls = []

    for ball_no in range(1, 7):
        striker_before_ball = striker
        probs = adjusted_probs(striker, opposition_bowler, ground)

        outcome = random.choices(list(probs.keys()), weights=list(probs.values()), k=1)[0]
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


def simulate_match(team_a, team_b, ground):
    innings_1 = simulate_innings(
        team_name="YOUR TEAM",
        opener=team_a["batter"],
        second_batter=team_a["bowler"],
        opposition_bowler=team_b["bowler"],
        ground=ground,
    )

    innings_2 = simulate_innings(
        team_name="OPPONENT",
        opener=team_b["batter"],
        second_batter=team_b["bowler"],
        opposition_bowler=team_a["bowler"],
        ground=ground,
        chase_target=innings_1["runs"],
    )

    if innings_1["runs"] > innings_2["runs"]:
        result = f"YOUR TEAM WON BY {innings_1['runs'] - innings_2['runs']} RUNS"
        winner = "YOUR TEAM"
    elif innings_2["runs"] > innings_1["runs"]:
        result = "OPPONENT WON THE CHASE"
        winner = "OPPONENT"
    else:
        result = "MATCH TIED"
        winner = "TIE"

    return {
        "ground": ground,
        "team_a": team_a,
        "team_b": team_b,
        "innings_1": innings_1,
        "innings_2": innings_2,
        "winner": winner,
        "result": result,
    }


def initialise_state():
    defaults = {
        "user_batter": None,
        "user_bowler": None,
        "opponent_batter": None,
        "opponent_bowler": None,
        "ground": None,
        "match_result": None,
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def reset_game():
    for key in [
        "user_batter",
        "user_bowler",
        "opponent_batter",
        "opponent_bowler",
        "ground",
        "match_result",
    ]:
        st.session_state[key] = None


def player_card(title, player):
    if player is None:
        name = "Not rolled yet"
        country = ""
        border = "2px dashed #45ff96"
    else:
        name = player
        country = PLAYER_COUNTRIES.get(player, "Unknown")
        border = "2px solid #45ff96"

    html = f"""
    <div style="border:{border}; border-radius:10px; padding:8px; background-color:#0d1b1e; color:white; text-align:center; height:120px; overflow:hidden;">
        <div style="font-size:12px; color:#ffd700; font-weight:bold;">{title}</div>
        <div style="font-size:16px; font-weight:bold; margin-top:10px; line-height:1.15;">{name}</div>
        <div style="font-size:12px; margin-top:8px; color:#cccccc;">{country}</div>
    </div>
    """

    st.markdown(html, unsafe_allow_html=True)

def format_outcome(outcome):
    if outcome == "W":
        return "🔴 WICKET"
    if outcome == "0":
        return "⚫ DOT"
    if outcome == "4":
        return "🔵 FOUR"
    if outcome == "6":
        return "🟡 SIX"
    return f"⚪ {outcome}"


def render_ball_line(ball):
    return (
        f"{ball['ball']}. {ball['bowler']} to {ball['striker']}: "
        f"**{format_outcome(ball['outcome'])}**  "
        f"`{ball['score_after']}/{ball['wickets']}`"
    )


def result_banner(result):
    st.markdown(
        f"""
        <div style="
            border: 3px solid #45ff96;
            border-radius: 16px;
            padding: 18px;
            background-color: #111;
            color: #ffd700;
            text-align: center;
            font-size: 26px;
            font-weight: bold;
            margin-top: 12px;
        ">
            {result}
        </div>
        """,
        unsafe_allow_html=True,
    )


def animate_innings(innings, parent_container):
    with parent_container:
        st.subheader(f"{innings['team']} batting")
        st.caption(f"{innings['opener']} + {innings['second_batter']} vs {innings['bowler_faced']}")

        ball_container = st.container()

        for ball in innings["balls"]:
            time.sleep(BALL_DELAY)
            with ball_container:
                st.write(render_ball_line(ball))

        st.success(f"Total: {innings['runs']}/{innings['wickets']}")


def build_team(name, batter, bowler):
    return {
        "name": name,
        "batter": batter,
        "batter_country": PLAYER_COUNTRIES.get(batter),
        "bowler": bowler,
        "bowler_country": PLAYER_COUNTRIES.get(bowler),
    }


st.set_page_config(
    page_title="One Over Cricket Simulator",
    page_icon="🏏",
    layout="wide",
)

initialise_state()

st.title("🏏 One Over Cricket Simulator")
st.caption("Roll your 2-player team, generate an opponent, and simulate a one-over battle.")

left, right = st.columns([0.9, 1.1], gap="large")


with left:
    st.header("🎲 Build match")

    if st.button("🔄 Reset game", use_container_width=True):
        reset_game()
        st.rerun()

    st.subheader("Your team")

    user_card_1, user_card_2 = st.columns(2)
    with user_card_1:
        player_card("Batter", st.session_state.user_batter)
    with user_card_2:
        player_card("Bowler", st.session_state.user_bowler)

    c1, c2 = st.columns(2)

    with c1:
        if st.button("🎲 Reroll batter", use_container_width=True):
            st.session_state.user_batter = random.choice(TOP_BATTERS)

            if st.session_state.user_batter == st.session_state.user_bowler:
                possible_bowlers = [
                    p for p in TOP_BOWLERS
                    if p != st.session_state.user_batter
                ] or TOP_BOWLERS
                st.session_state.user_bowler = random.choice(possible_bowlers)

            st.session_state.match_result = None
            st.rerun()

    with c2:
        if st.button("🎲 Reroll bowler", use_container_width=True):
            possible_bowlers = [
                p for p in TOP_BOWLERS
                if p != st.session_state.user_batter
            ] or TOP_BOWLERS

            st.session_state.user_bowler = random.choice(possible_bowlers)
            st.session_state.match_result = None
            st.rerun()

    if st.button("🎲 Roll team", use_container_width=True):
            st.session_state.user_batter, st.session_state.user_bowler = roll_team()
            st.session_state.match_result = None
            st.rerun()

    st.divider()

    st.subheader("Opponent")

    opp_card_1, opp_card_2 = st.columns(2)
    with opp_card_1:
        player_card("Batter", st.session_state.opponent_batter)
    with opp_card_2:
        player_card("Bowler", st.session_state.opponent_bowler)

    if st.button("🤖 Generate opponent", use_container_width=True):
        st.session_state.opponent_batter, st.session_state.opponent_bowler = roll_team()
        st.session_state.match_result = None
        st.rerun()

    st.divider()

    st.subheader("Ground")

    if st.session_state.ground is None:
        st.info("Ground not selected yet.")
    else:
        st.success(f"**{st.session_state.ground}**")

    if st.button("🎲 Roll ground", use_container_width=True):
        st.session_state.ground = random.choice(list(GROUNDS.keys()))
        st.session_state.match_result = None
        st.rerun()


with right:
    st.header("🎬 Live simulation")

    ready = all([
        st.session_state.user_batter,
        st.session_state.user_bowler,
        st.session_state.opponent_batter,
        st.session_state.opponent_bowler,
        st.session_state.ground,
    ])

    if not ready:
        st.warning("Roll your team, opponent and ground first.")
        simulate_clicked = False
    else:
        simulate_clicked = st.button(
            "▶️ Simulate match",
            type="primary",
            use_container_width=True,
        )

    live_area = st.container()

    if simulate_clicked:
        team_a = build_team(
            "YOUR TEAM",
            st.session_state.user_batter,
            st.session_state.user_bowler,
        )

        team_b = build_team(
            "OPPONENT",
            st.session_state.opponent_batter,
            st.session_state.opponent_bowler,
        )

        result = simulate_match(
            team_a=team_a,
            team_b=team_b,
            ground=st.session_state.ground,
        )

        st.session_state.match_result = result

        with live_area:
            st.info(f"Ground: **{result['ground']}**")

            animate_innings(result["innings_1"], st.container())

            time.sleep(0.8)

            animate_innings(result["innings_2"], st.container())

            time.sleep(0.8)

            st.header("🏆 Result")
            result_banner(result["result"])

            # st.download_button(
            #     "Download match JSON",
            #     data=json.dumps(result, indent=2),
            #     file_name="match_results_current.json",
            #     mime="application/json",
            #     use_container_width=True,
            # )

    elif st.session_state.match_result:
        result = st.session_state.match_result

        st.info(f"Ground: **{result['ground']}**")
        st.subheader("Previous result")
        result_banner(result["result"])

        with st.expander("Show innings details", expanded=True):
            st.subheader("YOUR TEAM batting")
            for ball in result["innings_1"]["balls"]:
                st.write(render_ball_line(ball))
            st.success(f"Total: {result['innings_1']['runs']}/{result['innings_1']['wickets']}")

            st.subheader("OPPONENT batting")
            for ball in result["innings_2"]["balls"]:
                st.write(render_ball_line(ball))
            st.success(f"Total: {result['innings_2']['runs']}/{result['innings_2']['wickets']}")

    else:
        st.info("Simulation will appear here.")