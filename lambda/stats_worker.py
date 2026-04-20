"""Lambda 2 — async PUBG stats worker.

Invoked by interactions_handler with the interaction's application_id,
token, and the command's options. Does the PUBG API round-trip, then
PATCHes the original Discord interaction response with an embed
(or an error message). Discord allows up to 15 minutes after the
deferred ack to send this followup.
"""

import os

import requests

from player import Player
from season import Season

_PUBG_API_KEY = os.environ["PUBG_API_KEY"]

_PUBG_HEADER = {
    "Authorization": f"Bearer {_PUBG_API_KEY}",
    "Accept": "application/vnd.api+json",
}

_GAMEMODE_LABELS = {
    "solo-fpp": "Solo FPP",
    "duo-fpp": "Duo FPP",
    "squad-fpp": "Squad FPP",
}


def _followup_url(application_id, token):
    return f"https://discord.com/api/v10/webhooks/{application_id}/{token}/messages/@original"


def _edit_response(application_id, token, payload):
    requests.patch(
        _followup_url(application_id, token),
        json=payload,
        timeout=10,
    )


def _reply_error(app_id, token, message):
    _edit_response(app_id, token, {"content": message})


def _option(options, name, default=None):
    for opt in options or []:
        if opt["name"] == name:
            return opt["value"]
    return default


def _season_number(season_id):
    try:
        return int(season_id.split("-")[-1])
    except (ValueError, AttributeError):
        return None


def _build_embed(stats, gamemode, season_id, top_weapons=None):
    summary = stats["Summary"]
    combat = stats["Combat Stats"]
    survival = stats["Survival Stats"]
    season_num = _season_number(season_id)
    season_part = f"Season {season_num}" if season_num is not None else "Season ?"
    fields = [
        {
            "name": "Summary",
            "value": (
                f"K/D: {summary['K/D']}\n"
                f"Avg. Damage: {summary['Avg. Damage']}\n"
                f"Win Rate: {summary['Win Rate']}%\n"
                f"Total Kills: {summary['Total Kills']}"
            ),
            "inline": False,
        },
        {
            "name": "Combat Stats",
            "value": "\n".join(f"{k}: {v}" for k, v in combat.items()),
            "inline": True,
        },
        {
            "name": "Survival Stats",
            "value": "\n".join(f"{k}: {v}" for k, v in survival.items()),
            "inline": True,
        },
    ]
    if top_weapons and (top_weapons["by_kills"] or top_weapons["by_damage"]):
        kills_text = "\n".join(
            f"{name}: {kills:,} kills" for name, kills, _ in top_weapons["by_kills"]
        ) or "No data"
        damage_text = "\n".join(
            f"{name}: {damage:,} dmg" for name, _, damage in top_weapons["by_damage"]
        ) or "No data"
        fields.extend([
            {
                "name": "Top Weapons by Kills (Lifetime, Official)",
                "value": kills_text,
                "inline": True,
            },
            {
                "name": "Top Weapons by Damage (Lifetime, Official)",
                "value": damage_text,
                "inline": True,
            },
        ])
    return {
        "title": f"PUBG Stats for {stats['player_name']} - {season_part}, {_GAMEMODE_LABELS.get(gamemode, gamemode)}",
        "color": 0x00FF00,
        "fields": fields,
    }


def handler(event, _context):
    app_id = event["application_id"]
    token = event["token"]
    options = event["data"].get("options", [])

    username = _option(options, "username")
    gamemode = _option(options, "gamemode", "squad-fpp")
    season = _option(options, "season")  # int or None

    player = Player(player_name=username, platform="steam")
    player_id = player.get_player_id(_PUBG_HEADER)
    if isinstance(player_id, str) and player_id.startswith("Error"):
        _reply_error(app_id, token, player_id)
        return

    if season is None:
        season_id = Season.get_current_season_id(_PUBG_HEADER)
    else:
        season_id = Season.get_specific_season_id(int(season), _PUBG_HEADER)

    if isinstance(season_id, str) and season_id.startswith("Error"):
        _reply_error(app_id, token, season_id)
        return

    stats = player.get_player_season_stats(player_id, season_id, _PUBG_HEADER, gamemode)
    if isinstance(stats, str) and stats.startswith("Error"):
        _reply_error(app_id, token, stats)
        return

    top_weapons = player.get_top_weapons(player_id, _PUBG_HEADER)
    _edit_response(app_id, token, {"embeds": [_build_embed(stats, gamemode, season_id, top_weapons)]})
