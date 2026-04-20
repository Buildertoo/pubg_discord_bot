"""PUBG player lookups - resolves username to account ID, fetches season stats, and weapon mastery."""

from dataclasses import dataclass

import requests


def _safe_div(numerator, denominator, ndigits=2):
    if denominator == 0:
        return 0
    return round(numerator / denominator, ndigits)


# Pretty names for the most common weapons; anything else falls back to the
# stripped internal ID (e.g. Item_Weapon_XYZ_C -> XYZ).
_WEAPON_NAMES = {
    "Item_Weapon_HK416_C": "M416",
    "Item_Weapon_AK47_C": "AKM",
    "Item_Weapon_BerylM762_C": "Beryl M762",
    "Item_Weapon_SCAR-L_C": "SCAR-L",
    "Item_Weapon_M16A4_C": "M16A4",
    "Item_Weapon_Groza_C": "Groza",
    "Item_Weapon_AUG_C": "AUG A3",
    "Item_Weapon_G36C_C": "G36C",
    "Item_Weapon_QBZ_C": "QBZ",
    "Item_Weapon_ACE32_C": "ACE32",
    "Item_Weapon_FAMASG2_C": "FAMAS",
    "Item_Weapon_Mk47Mutant_C": "Mk47 Mutant",
    "Item_Weapon_Mini14_C": "Mini 14",
    "Item_Weapon_SKS_C": "SKS",
    "Item_Weapon_SLR_C": "SLR",
    "Item_Weapon_VSS_C": "VSS",
    "Item_Weapon_QBU88_C": "QBU",
    "Item_Weapon_Mk14_C": "Mk14 EBR",
    "Item_Weapon_Mk12_C": "Mk12",
    "Item_Weapon_Kar98k_C": "Kar98k",
    "Item_Weapon_AWM_C": "AWM",
    "Item_Weapon_M24_C": "M24",
    "Item_Weapon_Win94_C": "Win94",
    "Item_Weapon_Winchester_C": "Win94",
    "Item_Weapon_Lynx_AMR_C": "Lynx AMR",
    "Item_Weapon_UMP_C": "UMP45",
    "Item_Weapon_UZI_C": "Micro UZI",
    "Item_Weapon_Vector_C": "Vector",
    "Item_Weapon_Thompson_C": "Tommy Gun",
    "Item_Weapon_MP5K_C": "MP5K",
    "Item_Weapon_MP9_C": "MP9",
    "Item_Weapon_P90_C": "P90",
    "Item_Weapon_BizonPP19_C": "PP-19 Bizon",
    "Item_Weapon_M249_C": "M249",
    "Item_Weapon_DP28_C": "DP-28",
    "Item_Weapon_MG3_C": "MG3",
    "Item_Weapon_Berreta686_C": "S686",
    "Item_Weapon_Saiga12_C": "S12K",
    "Item_Weapon_Winchester1897_C": "S1897",
    "Item_Weapon_OriginS12_C": "O12",
    "Item_Weapon_DuckBill_C": "DBS",
    "Item_Weapon_Crossbow_C": "Crossbow",
    "Item_Weapon_Glock_C": "P18C",
    "Item_Weapon_M9_C": "P92",
    "Item_Weapon_M1911_C": "P1911",
    "Item_Weapon_Rhino_C": "R45",
    "Item_Weapon_NagantM1895_C": "R1895",
    "Item_Weapon_DesertEagle_C": "Deagle",
    "Item_Weapon_vz61Skorpion_C": "Skorpion",
    "Item_Weapon_Sawnoff_C": "Sawed-Off",
    "Item_Weapon_FlareGun_C": "Flare Gun",
    "Item_Weapon_Pan_C": "Pan",
    "Item_Weapon_Machete_C": "Machete",
    "Item_Weapon_Crowbar_C": "Crowbar",
    "Item_Weapon_Sickle_C": "Sickle",
}


def _prettify_weapon(weapon_id):
    if weapon_id in _WEAPON_NAMES:
        return _WEAPON_NAMES[weapon_id]
    # Fallback: strip Item_Weapon_ prefix and _C suffix
    name = weapon_id
    if name.startswith("Item_Weapon_"):
        name = name[len("Item_Weapon_"):]
    if name.endswith("_C"):
        name = name[:-2]
    return name


@dataclass
class Player:
    player_name: str
    platform: str

    def get_top_weapons(self, player_id, header: dict, top_n: int = 3):
        """Return top-N weapons by kills and by damage (lifetime, Official modes).

        Returns a dict with 'by_kills' and 'by_damage' keys, each a list of
        (pretty_name, kills, damage) tuples. Returns None on any API error -
        the caller can treat this as "no weapon section this time" without
        blocking the rest of the embed.
        """
        url = f"https://api.pubg.com/shards/{self.platform}/players/{player_id}/weapon_mastery"
        try:
            r = requests.get(url, headers=header, timeout=10)
            if r.status_code != 200:
                return None
            summaries = r.json()["data"]["attributes"]["weaponSummaries"]
        except (requests.RequestException, KeyError, ValueError):
            return None

        rows = []
        for weapon_id, summary in summaries.items():
            official = summary.get("OfficialStatsTotal") or {}
            kills = official.get("Kills", 0) or 0
            damage = official.get("DamagePlayer", 0) or 0
            if kills == 0 and damage == 0:
                continue
            rows.append((_prettify_weapon(weapon_id), kills, round(damage)))

        by_kills = sorted(rows, key=lambda r: r[1], reverse=True)[:top_n]
        by_damage = sorted(rows, key=lambda r: r[2], reverse=True)[:top_n]
        return {"by_kills": by_kills, "by_damage": by_damage}

    def get_player_id(self, header: dict) -> str:
        url = f"https://api.pubg.com/shards/{self.platform}/players?filter[playerNames]={self.player_name}"
        r = requests.get(url, headers=header, timeout=10)
        if r.status_code != 200:
            return f"Error: Unable to fetch player ID for {self.player_name}. Status code: {r.status_code}"
        try:
            return r.json()["data"][0]["id"]
        except (IndexError, KeyError):
            return "Error: Player not found."

    def get_player_season_stats(self, player_id, season_id: str, header: dict, mode: str):
        url = f"https://api.pubg.com/shards/{self.platform}/players/{player_id}/seasons/{season_id}"
        r = requests.get(url, headers=header, timeout=10)
        if r.status_code != 200:
            return f"Error: Unable to fetch data for {self.player_name}. Status code: {r.status_code}"

        try:
            stats = r.json()["data"]["attributes"]["gameModeStats"][mode]
        except KeyError:
            return f"Error: No stats available for {self.player_name} in mode {mode}."

        rounds = stats["roundsPlayed"]
        if rounds == 0:
            return f"Error: {self.player_name} has no games played in {mode} this season."

        return {
            "player_name": self.player_name,
            "Summary": {
                "K/D": _safe_div(stats["kills"], stats["losses"]),
                "Avg. Damage": _safe_div(stats["damageDealt"], rounds),
                "Win Rate": round((stats["wins"] / rounds) * 100, 1),
                "Total Kills": stats["kills"],
                "Top 10s": stats["top10s"],
            },
            "Combat Stats": {
                "Kills": stats["kills"],
                "Assists": stats["assists"],
                "Headshots": stats["headshotKills"],
                "Longest Kill": stats["longestKill"],
                "DBNOs": stats["dBNOs"],
                "Team Kills": stats["teamKills"],
                "Most Kills in a Round": stats["roundMostKills"],
                "Suicides": stats["suicides"],
            },
            "Survival Stats": {
                "Total Heals": stats["heals"],
                "Total Boosts": stats["boosts"],
                "Teammates Revived": stats["revives"],
                "Avg. Heals": _safe_div(stats["heals"], rounds),
                "Avg. Boosts": _safe_div(stats["boosts"], rounds),
                "Avg. Teammates Revived": _safe_div(stats["revives"], rounds),
                "Longest Time Survived (mins)": round(stats["mostSurvivalTime"] / 60),
            },
        }
