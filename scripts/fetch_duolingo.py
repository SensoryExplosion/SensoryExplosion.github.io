from zoneinfo import ZoneInfo
import os
import json
import requests
from datetime import datetime, timedelta, timezone
from collections import defaultdict

USERNAME = "Beresalfred"
JWT = os.getenv("DUOLINGO_JWT", "").strip()
if JWT.lower().startswith("bearer "):
    JWT = JWT[7:].strip()
if not JWT or JWT.count(".") != 2 or any(c.isspace() for c in JWT):
    raise SystemExit("DUOLINGO_JWT missing or malformed. Check the Actions secret.")

XP_THRESHOLDS = [
    0, 60, 120, 200, 350, 500, 750, 1000, 1500, 2000,
    3000, 4000, 5000, 6000, 8000, 10000, 13000, 16000,
    19000, 22000, 26000, 30000, 35000, 40000, 50000
]

LEAGUE_NAMES = {
    1: "Bronze", 2: "Silver", 3: "Gold", 4: "Pearl",
    5: "Sapphire", 6: "Ruby", 7: "Emerald", 8: "Amethyst",
    9: "Diamond", 10: "Obsidian"
}

def xp_to_level(xp):
    level = 1
    for i, threshold in enumerate(XP_THRESHOLDS):
        if xp >= threshold:
            level = i + 1
    return min(level, 25)

def fetch_user():
    base = "https://www.duolingo.com/2017-06-30/users"
    end = datetime.now(ZoneInfo("Europe/Budapest")).date()
    start = end - timedelta(days=14)
    for mode, auth in [
        ("cookie", {"cookies": {"jwt_token": JWT}}),
        ("bearer", {"headers": {"Authorization": f"Bearer {JWT}"}}),
    ]:
        def get(url, params, label):
            r = requests.get(url, params=params, timeout=15, allow_redirects=False, **auth)
            print(f"{mode} {label}: HTTP {r.status_code}", flush=True)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429 or r.status_code >= 500:
                r.raise_for_status()
            return {}

        users = get(base, {"username": USERNAME}, "profile").get("users", [])
        if not users:
            continue
        user = users[0]
        uid = int(user["id"])
        if uid != 419967464327669:
            raise SystemExit("Unexpected Duolingo account. JSON unchanged.")
        gains = user.get("xpGains")
        if isinstance(gains, list) and gains:
            print("Using profile xpGains.")
            return user

        data = get(f"{base}/{uid}/xp_summaries",
                   {"startDate": start.isoformat(), "endDate": end.isoformat()},
                   "daily summaries")
        rows = data.get("summaries") or []
        daily = {}
        for row in rows:
            day = datetime.fromtimestamp(row["date"], timezone.utc).date()
            if (int(row["userId"]) != uid or day in daily or
                    type(row["gainedXp"]) is not int or row["gainedXp"] < 0):
                raise SystemExit("Invalid daily summaries. JSON unchanged.")
            daily[day] = row
        if all(start + timedelta(days=i) in daily for i in range(15)):
            print("Using 15 daily summaries.")
            user["xpGains"] = [{"time": row["date"], "xp": row["gainedXp"]}
                               for day, row in daily.items() if start <= day <= end]
            return user
    raise SystemExit("Neither authentication method returned usable XP history. JSON unchanged.")


def build_heatmap(xp_gains):
    daily_xp = defaultdict(int)
    for g in xp_gains:
        day = datetime.fromtimestamp(g["time"], tz=timezone.utc).strftime("%Y-%m-%d")
        daily_xp[day] += g["xp"]
    if not daily_xp:
        return {}

    # Include inactive days so the heatmap keeps its calendar order.
    day = datetime.strptime(min(daily_xp), "%Y-%m-%d").date()
    last_day = datetime.strptime(max(daily_xp), "%Y-%m-%d").date()
    while day <= last_day:
        daily_xp.setdefault(day.isoformat(), 0)
        day += timedelta(days=1)

    return dict(sorted(daily_xp.items()))

def fetch_stats():
    user = fetch_user()

    course = user.get("courses", [{}])[0]
    course_xp = course.get("xp", 0)
    streak_data = user.get("streakData", {})
    tracking = user.get("trackingProperties", {})

    league_tier = tracking.get("leaderboard_league")

    stats = {
        "streak": user.get("streak", 0),
        "longestStreak": streak_data.get("longestStreak", {}).get("length"),
        "streakStart": streak_data.get("currentStreak", {}).get("startDate"),
        "totalXp": user.get("totalXp", 0),
        "xpGoal": user.get("xpGoal"),
        "xpGoalMetToday": user.get("xpGoalMetToday"),
        "hasPlus": user.get("hasPlus", False),
        "weeklyXp": user.get("weeklyXp"),
        "course": {
            "title": course.get("title", ""),
            "xp": course_xp,
            "level": xp_to_level(course_xp),
            "crowns": course.get("crowns", 0),
        },
        "league": {
            "tier": league_tier,
            "name": LEAGUE_NAMES.get(league_tier, "Unknown"),
        },
        "heatmap": build_heatmap(user["xpGains"]),
        "updatedAt": datetime.now(timezone.utc).isoformat(),
    }

    return stats

if __name__ == "__main__":
    stats = fetch_stats()

    with open("duolingo-stats.json", "w") as f:
        json.dump(stats, f, separators=(",", ":"))

    size_kb = len(json.dumps(stats)) / 1024
    print(f"✓ Streak: {stats['streak']} days | XP: {stats['totalXp']:,} | Level: {stats['course']['level']}")
    print(f"✓ League: {stats['league']['name']} | Heatmap days: {len(stats['heatmap'])}")
    print(f"✓ JSON size: {size_kb:.1f} KB")

