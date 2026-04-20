"""One-shot script to register the /stats slash command with Discord.

Run locally (not in Lambda): `python register_commands.py`
Re-run any time the command schema changes. Global slash commands can
take up to an hour to propagate to all guilds.

Reads APPLICATION_ID and DISCORD_TOKEN from a local .env file.
"""

import os
import sys

import requests
from dotenv import load_dotenv

load_dotenv()

APP_ID = os.environ["APPLICATION_ID"]
BOT_TOKEN = os.environ["DISCORD_TOKEN"]

COMMAND = {
    "name": "stats",
    "description": "Look up PUBG stats for a player",
    "options": [
        {
            "type": 3,  # STRING
            "name": "username",
            "description": "PUBG (Steam) username",
            "required": True,
        },
        {
            "type": 3,  # STRING
            "name": "gamemode",
            "description": "Which mode to pull stats for (defaults to Squad FPP)",
            "required": False,
            "choices": [
                {"name": "Solo FPP", "value": "solo-fpp"},
                {"name": "Duo FPP", "value": "duo-fpp"},
                {"name": "Squad FPP", "value": "squad-fpp"},
            ],
        },
        {
            "type": 4,  # INTEGER
            "name": "season",
            "description": "Season number (defaults to current)",
            "required": False,
            "min_value": 1,
            "max_value": 99,
        },
    ],
}


def main():
    url = f"https://discord.com/api/v10/applications/{APP_ID}/commands"
    r = requests.post(
        url,
        headers={"Authorization": f"Bot {BOT_TOKEN}"},
        json=COMMAND,
        timeout=10,
    )
    if r.status_code >= 300:
        print(f"Failed ({r.status_code}): {r.text}", file=sys.stderr)
        sys.exit(1)
    data = r.json()
    print(f"Registered /{data['name']} (id={data['id']})")


if __name__ == "__main__":
    main()
