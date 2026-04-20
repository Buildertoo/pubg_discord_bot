"""PUBG season lookups — maps a season number (or 'current') to an API season ID."""

from dataclasses import dataclass

import requests

_SEASONS_URL = "https://api.pubg.com/shards/steam/seasons"
_PC_SEASON_PREFIX = "division.bro.official.pc-2018-"


@dataclass
class Season:
    @staticmethod
    def get_current_season_id(header: dict) -> str:
        r = requests.get(_SEASONS_URL, headers=header, timeout=10)
        if r.status_code != 200:
            return f"Error: Unable to fetch seasons. Status code: {r.status_code}"
        for season in r.json().get("data", []):
            if season.get("attributes", {}).get("isCurrentSeason"):
                return season["id"]
        return "Error: Current season not found."

    @staticmethod
    def get_specific_season_id(number: int, header: dict) -> str:
        r = requests.get(_SEASONS_URL, headers=header, timeout=10)
        if r.status_code != 200:
            return f"Error: Unable to fetch seasons. Status code: {r.status_code}"
        for season in r.json().get("data", []):
            if season.get("type") == "season" and season["id"].startswith(_PC_SEASON_PREFIX):
                try:
                    if int(season["id"].split("-")[-1]) == number:
                        return season["id"]
                except ValueError:
                    continue
        return f"Error: Season {number} not found."
