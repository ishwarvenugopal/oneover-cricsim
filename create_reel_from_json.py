# generate_terminal_reel.py

import json
import textwrap
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from moviepy import ImageClip, concatenate_videoclips


JSON_PATH = "match_results_current.json"
OUTPUT_PATH = "match_reel.mp4"

W, H = 1080, 1920
FPS = 30

BALL_DELAY = 1.0
INSTANT_DELAY = 0.15
FINAL_HOLD = 3.0

FONT_SIZE = 30
LINE_SPACING = 10

BG = (8, 10, 12)
GREEN = (70, 255, 150)
TERMINAL_GREEN = (40, 255, 120)
BLUE = (18, 80, 105)


COUNTRY_FLAGS = {
    "India": "🇮🇳",
    "Pakistan": "🇵🇰",
    "Australia": "🇦🇺",
    "England": "🏴",
    "South Africa": "🇿🇦",
    "New Zealand": "🇳🇿",
    "Sri Lanka": "🇱🇰",
    "West Indies": "🏝️",
    "Bangladesh": "🇧🇩",
    "Afghanistan": "🇦🇫",
    "Ireland": "🇮🇪",
    "Zimbabwe": "🇿🇼",
}


def load_font(size, bold=False, mono=False):
    if mono:
        paths = [
            "C:/Windows/Fonts/consola.ttf",
            "C:/Windows/Fonts/cour.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/System/Library/Fonts/Menlo.ttc",
        ]
    else:
        paths = [
            "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]

    for path in paths:
        if Path(path).exists():
            return ImageFont.truetype(path, size)

    return ImageFont.load_default()


FONT_TEAM = load_font(46, True)
FONT_VS = load_font(60, True)
FONT_CARD = load_font(26, True)
FONT_RESULT = load_font(42, True)
FONT_CONSOLE = load_font(FONT_SIZE, mono=True)


def get_flag(country):
    return COUNTRY_FLAGS.get(country, "🏏")


def center_text(draw, text, box, font, fill="white"):
    x1, y1, x2, y2 = box
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]

    draw.text(
        (x1 + (x2 - x1 - tw) / 2, y1 + (y2 - y1 - th) / 2),
        text,
        font=font,
        fill=fill,
    )


def fit_text(draw, text, box, font, fill="white", max_lines=2):
    x1, y1, x2, y2 = box
    max_width = x2 - x1 - 20

    words = str(text).split()
    lines = []
    current = ""

    for word in words:
        test = f"{current} {word}".strip()
        bbox = draw.textbbox((0, 0), test, font=font)

        if bbox[2] - bbox[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word

    if current:
        lines.append(current)

    lines = lines[:max_lines]

    line_height = 30
    total_h = len(lines) * line_height
    y = y1 + ((y2 - y1) - total_h) / 2

    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]

        draw.text(
            (x1 + ((x2 - x1) - tw) / 2, y),
            line,
            font=font,
            fill=fill,
        )
        y += line_height


def build_console_lines(match):
    lines = []

    def add(line="", duration=INSTANT_DELAY):
        lines.append((line, duration))

    add(f"Venue: {match['ground']}")
    add("")
    add("Innings 1: Team A batting")
    add("")

    for ball in match["innings_1"]["balls"]:
        add(
            f"{ball['bowler']} to {ball['striker']}: {ball['outcome']}",
            duration=BALL_DELAY,
        )

    add("")
    add(f"Total: {match['innings_1']['runs']}/{match['innings_1']['wickets']}")

    add("")
    add("Innings 2: Team B batting")
    add("")

    for ball in match["innings_2"]["balls"]:
        add(
            f"{ball['bowler']} to {ball['striker']}: {ball['outcome']}",
            duration=BALL_DELAY,
        )

    add("")
    add(f"Total: {match['innings_2']['runs']}/{match['innings_2']['wickets']}")

    add("")
    add("Simulation complete.", duration=FINAL_HOLD)

    return lines


def build_states(lines):
    states = []
    current = []

    for line, duration in lines:
        current.append(line)
        states.append(
            {
                "text": "\n".join(current),
                "duration": duration,
            }
        )

    return states


def wrap_text_for_screen(text, max_chars=42):
    wrapped_lines = []

    for line in text.split("\n"):
        if not line:
            wrapped_lines.append("")
        else:
            wrapped_lines.extend(
                textwrap.wrap(
                    line,
                    width=max_chars,
                    break_long_words=False,
                    replace_whitespace=False,
                )
            )

    return wrapped_lines


def draw_player_box(draw, box, player_name, role, country=None):
    x1, y1, x2, y2 = box

    draw.rectangle(box, fill=BLUE, outline=GREEN, width=3)

    flag = get_flag(country)
    country_text = country.upper() if country else "UNKNOWN"

    center_text(
        draw,
        flag,
        (x1 + 15, y1 + 10, x2 - 15, y1 + 68),
        FONT_TEAM,
        fill="white",
    )

    center_text(
        draw,
        country_text,
        (x1 + 15, y1 + 70, x2 - 15, y1 + 108),
        FONT_CARD,
        fill=(180, 230, 255),
    )

    fit_text(
        draw,
        str(player_name).upper(),
        (x1 + 12, y1 + 112, x2 - 12, y2 - 48),
        FONT_CARD,
        fill="white",
        max_lines=2,
    )

    center_text(
        draw,
        role.upper(),
        (x1 + 15, y2 - 45, x2 - 15, y2 - 5),
        FONT_CARD,
        fill=(255, 215, 0),
    )


def draw_top_matchup(draw, match):
    team_a = match["team_a"]
    team_b = match["team_b"]

    center_text(draw, team_a["name"], (70, 85, 390, 135), FONT_TEAM)
    center_text(draw, team_b["name"], (690, 85, 1010, 135), FONT_TEAM)

    draw_player_box(
        draw,
        (90, 160, 350, 360),
        team_a["bowler"],
        "Bowler",
        team_a.get("bowler_country"),
    )

    draw_player_box(
        draw,
        (90, 360, 350, 560),
        team_a["batter"],
        "Batter",
        team_a.get("batter_country"),
    )

    draw_player_box(
        draw,
        (730, 160, 990, 360),
        team_b["batter"],
        "Batter",
        team_b.get("batter_country"),
    )

    draw_player_box(
        draw,
        (730, 360, 990, 560),
        team_b["bowler"],
        "Bowler",
        team_b.get("bowler_country"),
    )

    center_text(draw, "VS", (420, 280, 660, 440), FONT_VS)


def draw_winner_banner(draw, match):
    result = match["result"]

    x1, y1, x2, y2 = 130, 760, 950, 1060

    draw.rectangle(
        (x1, y1, x2, y2),
        fill=(15, 25, 20),
        outline=GREEN,
        width=6,
    )

    draw.rectangle(
        (x1 + 14, y1 + 14, x2 - 14, y2 - 14),
        outline=GREEN,
        width=2,
    )

    center_text(
        draw,
        "MATCH RESULT",
        (x1, y1 + 25, x2, y1 + 110),
        FONT_TEAM,
        fill="white",
    )

    fit_text(
        draw,
        result,
        (x1 + 45, y1 + 125, x2 - 45, y2 - 35),
        FONT_RESULT,
        fill=(255, 215, 0),
        max_lines=3,
    )


def render_terminal_frame(match, text, show_result_banner=False):
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    # Terminal top bar
    draw.rectangle((0, 0, W, 60), fill=(28, 30, 34))
    draw.ellipse((25, 18, 48, 41), fill=(255, 95, 86))
    draw.ellipse((65, 18, 88, 41), fill=(255, 189, 46))
    draw.ellipse((105, 18, 128, 41), fill=(39, 201, 63))

    draw_top_matchup(draw, match)

    draw.line((55, 610, W - 55, 610), fill=GREEN, width=2)

    console_x = 55
    console_y = 645
    console_w = W - 110
    console_h = H - console_y - 70

    draw.rectangle(
        (console_x, console_y, console_x + console_w, console_y + console_h),
        fill=(5, 8, 10),
        outline=GREEN,
        width=3,
    )

    lines = wrap_text_for_screen(text, max_chars=42)

    y = console_y + 35
    max_y = console_y + console_h - 45

    line_height = FONT_SIZE + LINE_SPACING
    max_lines = int((max_y - y) / line_height)

    visible_lines = lines[-max_lines:] if len(lines) > max_lines else lines

    for line in visible_lines:
        draw.text(
            (console_x + 28, y),
            line,
            font=FONT_CONSOLE,
            fill=TERMINAL_GREEN,
        )
        y += line_height

    if show_result_banner:
        draw_winner_banner(draw, match)

    return np.array(img)


def create_reel(json_path=JSON_PATH, output_path=OUTPUT_PATH):
    with open(json_path, "r", encoding="utf-8") as f:
        match = json.load(f)

    lines = build_console_lines(match)
    states = build_states(lines)

    clips = []

    for i, state in enumerate(states):
        is_last = i == len(states) - 1

        frame = render_terminal_frame(
            match,
            state["text"],
            show_result_banner=is_last,
        )

        clips.append(
            ImageClip(
                frame,
                duration=state["duration"],
            )
        )

    video = concatenate_videoclips(clips, method="compose")

    video.write_videofile(
        output_path,
        fps=FPS,
        codec="libx264",
        audio=False,
    )

    print(f"Created: {output_path}")


if __name__ == "__main__":
    create_reel()