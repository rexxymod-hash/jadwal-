#!/usr/bin/env python3
"""Bot jadwal olahraga Zen TV -> channel Telegram.

Python stdlib saja, tanpa pip install.
Sumber data: TheSportsDB (gratis). API-Football opsional bila API_FOOTBALL_KEY diisi
(khusus bola, menggantikan data Soccer dari TheSportsDB bila berhasil).

Rahasia lewat environment variable / GitHub Secrets:
  TELEGRAM_BOT_TOKEN, TELEGRAM_CHANNEL_ID,
  THESPORTSDB_API_KEY (opsional), API_FOOTBALL_KEY (opsional)
"""
import argparse
import html
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WIB = ZoneInfo("Asia/Jakarta")
UA = {"User-Agent": "ZenTV-JadwalBot/1.0"}


def log(*args):
    print("[bot]", *args, flush=True)


def load_config():
    with open(os.path.join(BASE_DIR, "config.json"), encoding="utf-8") as f:
        return json.load(f)


def http_get_json(url, headers=None, timeout=30):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def parse_event_time(ev):
    """Ambil waktu mulai event sebagai datetime aware (UTC), atau None."""
    ts = (ev.get("strTimestamp") or "").strip()
    if ts:
        try:
            dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError:
            pass
    date = (ev.get("dateEvent") or "").strip()
    time = (ev.get("strTime") or "").strip()
    if date and time and time != "00:00:00":
        try:
            dt = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M:%S")
            return dt.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def league_matches(league, allowed):
    if not allowed:
        return True
    league_l = (league or "").lower()
    return any(a.lower() in league_l or league_l in a.lower() for a in allowed)


def channel_for(league, config):
    cmap = config.get("channel_map", {})
    if league in cmap:
        return cmap[league]
    league_l = (league or "").lower()
    for name, channel in cmap.items():
        if name.lower() in league_l or league_l in name.lower():
            return channel
    return None


def fetch_thesportsdb(config, dates):
    """Ambil event TheSportsDB untuk daftar tanggal (UTC date string)."""
    key = os.environ.get("THESPORTSDB_API_KEY", "").strip() or "123"
    events = []
    for sport in config["sports"]:
        for d in dates:
            url = (
                f"https://www.thesportsdb.com/api/v1/json/{key}/eventsday.php"
                f"?d={d}&s={urllib.parse.quote(sport['api_name'])}"
            )
            try:
                data = http_get_json(url)
            except Exception as e:  # noqa: BLE001 - log jelas, lanjut olahraga lain
                log(f"ERROR TheSportsDB {sport['api_name']} {d}: {e}")
                continue
            rows = data.get("events") or []
            log(f"TheSportsDB {sport['api_name']} {d}: {len(rows)} event")
            for ev in rows:
                if not league_matches(ev.get("strLeague"), sport.get("leagues")):
                    continue
                ev["_sport_label"] = sport["label"]
                ev["_sport_emoji"] = sport["emoji"]
                ev["_dt"] = parse_event_time(ev)
                events.append(ev)
    return events


def fetch_api_football(dates):
    """Opsional: jadwal bola dari API-Football. Return list event format internal, atau None bila gagal."""
    key = os.environ.get("API_FOOTBALL_KEY", "").strip()
    if not key:
        return None
    events = []
    try:
        for d in dates:
            url = f"https://v3.football.api-sports.io/fixtures?date={d}&timezone=Asia/Jakarta"
            data = http_get_json(url, headers={"x-apisports-key": key})
            for item in data.get("response", []):
                league = item.get("league", {}).get("name", "")
                home = item.get("teams", {}).get("home", {}).get("name", "")
                away = item.get("teams", {}).get("away", {}).get("name", "")
                dt = None
                try:
                    dt = datetime.fromisoformat(item["fixture"]["date"]).astimezone(timezone.utc)
                except Exception:  # noqa: BLE001
                    pass
                status = item.get("fixture", {}).get("status", {}).get("short", "")
                events.append({
                    "idEvent": f"apifootball-{item.get('fixture', {}).get('id')}",
                    "strLeague": league,
                    "strHomeTeam": home,
                    "strAwayTeam": away,
                    "strEvent": f"{home} vs {away}",
                    "intHomeScore": item.get("goals", {}).get("home"),
                    "intAwayScore": item.get("goals", {}).get("away"),
                    "strStatus": status,
                    "_sport_label": "BOLA",
                    "_sport_emoji": "⚽",
                    "_dt": dt,
                })
        log(f"API-Football: {len(events)} event bola")
        return events
    except Exception as e:  # noqa: BLE001
        log(f"ERROR API-Football: {e} (fallback ke TheSportsDB)")
        return None


def collect_events(config):
    now_wib = datetime.now(WIB)
    # Ambil kemarin/hari ini/besok UTC biar pertandingan dini hari WIB tidak kelewat.
    dates = sorted({(now_wib + timedelta(days=o)).astimezone(timezone.utc).strftime("%Y-%m-%d")
                    for o in (-1, 0, 1)})
    events = fetch_thesportsdb(config, dates)
    football = fetch_api_football(dates)
    if football:
        allowed = next((s.get("leagues") for s in config["sports"] if s["api_name"] == "Soccer"), [])
        football = [e for e in football if league_matches(e["strLeague"], allowed)]
        events = [e for e in events if e["_sport_label"] != "BOLA"] + football
    # Dedupe by id
    seen, unique = set(), []
    for ev in events:
        eid = str(ev.get("idEvent") or ev.get("strEvent"))
        if eid in seen:
            continue
        seen.add(eid)
        unique.append(ev)
    unique.sort(key=lambda e: e["_dt"] or datetime.max.replace(tzinfo=timezone.utc))
    return unique


def event_title(ev):
    home, away = ev.get("strHomeTeam"), ev.get("strAwayTeam")
    if home and away:
        return f"{home} vs {away}"
    return ev.get("strEvent") or "Pertandingan"


def fmt_time_wib(dt):
    return dt.astimezone(WIB).strftime("%H.%M") if dt else "--.--"


def channel_line(ev, config):
    channel = channel_for(ev.get("strLeague"), config)
    if channel:
        return f"📺 {html.escape(channel)}"
    fallback = config.get("channel_fallback", "").strip()
    return html.escape(fallback) if fallback else None


def build_daily(events, config):
    today = datetime.now(WIB).date()
    todays = [e for e in events if e["_dt"] and e["_dt"].astimezone(WIB).date() == today]
    hari = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"][today.weekday()]
    bulan = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
             "Agustus", "September", "Oktober", "November", "Desember"][today.month - 1]
    lines = [f"🗓️ <b>JADWAL OLAHRAGA HARI INI</b>",
             f"{hari}, {today.day} {bulan} {today.year} (WIB)", ""]
    if not todays:
        lines.append("Hari ini ga ada pertandingan dari liga pilihan. Santai dulu Bos 😴")
    for sport in config["sports"]:
        group = [e for e in todays if e["_sport_label"] == sport["label"]]
        if not group:
            continue
        lines.append(f"{sport['emoji']} <b>{sport['label']}</b>")
        current_league = None
        for ev in group:
            if ev.get("strLeague") != current_league:
                current_league = ev.get("strLeague")
                lines.append(f"🏆 {html.escape(current_league or '-')}")
            lines.append(f"🕐 {fmt_time_wib(ev['_dt'])} WIB — {html.escape(event_title(ev))}")
            ch = channel_line(ev, config)
            if ch:
                lines.append(ch)
        lines.append("")
    if config.get("footer"):
        lines.append(html.escape(config["footer"]))
    return "\n".join(lines).strip()


def build_reminder(events, config):
    now = datetime.now(timezone.utc)
    soon = [e for e in events if e["_dt"] and now + timedelta(minutes=20) <= e["_dt"] <= now + timedelta(minutes=50)]
    if not soon:
        return None
    lines = ["⏰ <b>SEBENTAR LAGI MULAI!</b>", ""]
    for ev in soon:
        lines.append(f"{ev['_sport_emoji']} <b>{html.escape(ev.get('strLeague') or '-')}</b>")
        lines.append(f"🕐 {fmt_time_wib(ev['_dt'])} WIB — {html.escape(event_title(ev))}")
        ch = channel_line(ev, config)
        if ch:
            lines.append(ch)
        lines.append("")
    if config.get("footer"):
        lines.append(html.escape(config["footer"]))
    return "\n".join(lines).strip()


def build_result(events, config):
    now = datetime.now(timezone.utc)
    finished = []
    for ev in events:
        if ev.get("intHomeScore") in (None, "") or ev.get("intAwayScore") in (None, ""):
            continue
        status = (ev.get("strStatus") or "").upper()
        # Selesai bila status FT/finished, atau mulai >2,5 jam lalu dan skor sudah ada.
        if status in ("FT", "AET", "PEN", "MATCH FINISHED", "FINISHED") or (
            ev["_dt"] and now - timedelta(hours=5) <= ev["_dt"] <= now - timedelta(hours=2, minutes=30)
        ):
            finished.append(ev)
    if not finished:
        return None
    lines = ["🏁 <b>HASIL PERTANDINGAN</b>", ""]
    for ev in finished:
        lines.append(f"{ev['_sport_emoji']} <b>{html.escape(ev.get('strLeague') or '-')}</b>")
        lines.append(
            f"{html.escape(event_title(ev))}  "
            f"<b>{ev['intHomeScore']} - {ev['intAwayScore']}</b>"
        )
        lines.append("")
    if config.get("footer"):
        lines.append(html.escape(config["footer"]))
    return "\n".join(lines).strip()


SAMPLE_EVENTS = [
    {"idEvent": "sample-1", "strLeague": "English Premier League",
     "strHomeTeam": "Liverpool", "strAwayTeam": "Arsenal",
     "intHomeScore": None, "intAwayScore": None, "strStatus": "NS",
     "_sport_label": "BOLA", "_sport_emoji": "⚽"},
    {"idEvent": "sample-2", "strLeague": "NBA",
     "strHomeTeam": "LA Lakers", "strAwayTeam": "Golden State Warriors",
     "intHomeScore": None, "intAwayScore": None, "strStatus": "NS",
     "_sport_label": "BASKET", "_sport_emoji": "🏀"},
    {"idEvent": "sample-3", "strLeague": "UFC",
     "strEvent": "UFC Fight Night: Main Card",
     "intHomeScore": None, "intAwayScore": None, "strStatus": "NS",
     "_sport_label": "TINJU / MMA", "_sport_emoji": "🥊"},
    {"idEvent": "sample-4", "strLeague": "MotoGP",
     "strEvent": "MotoGP Grand Prix Race",
     "intHomeScore": None, "intAwayScore": None, "strStatus": "NS",
     "_sport_label": "BALAP", "_sport_emoji": "🏍️"},
]


def sample_events():
    now = datetime.now(timezone.utc)
    events = []
    for i, ev in enumerate(SAMPLE_EVENTS):
        ev = dict(ev)
        ev["_dt"] = now + timedelta(minutes=35 + i * 90)
        events.append(ev)
    return events


def send_telegram(text):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    channel = os.environ.get("TELEGRAM_CHANNEL_ID", "").strip()
    if not token or not channel:
        log("ERROR: TELEGRAM_BOT_TOKEN / TELEGRAM_CHANNEL_ID belum diisi di Secrets.")
        return False
    # Telegram membatasi 4096 karakter per pesan; potong per baris bila perlu.
    chunks, current = [], ""
    for line in text.split("\n"):
        if len(current) + len(line) + 1 > 4000:
            chunks.append(current)
            current = line
        else:
            current = f"{current}\n{line}" if current else line
    if current:
        chunks.append(current)
    ok = True
    for chunk in chunks:
        payload = json.dumps({
            "chat_id": channel,
            "text": chunk,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }).encode("utf-8")
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data=payload,
            headers={**UA, "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read().decode("utf-8"))
            if result.get("ok"):
                log("Terkirim ke channel Telegram ✔")
            else:
                log(f"ERROR Telegram: {result}")
                ok = False
        except urllib.error.HTTPError as e:
            log(f"ERROR Telegram HTTP {e.code}: {e.read().decode('utf-8', 'replace')}")
            ok = False
        except Exception as e:  # noqa: BLE001
            log(f"ERROR kirim Telegram: {e}")
            ok = False
    return ok


def main():
    parser = argparse.ArgumentParser(description="Bot jadwal olahraga Zen TV")
    parser.add_argument("--mode", choices=["daily", "reminder", "result"], default="daily")
    parser.add_argument("--dry-run", action="store_true", help="Cetak pesan, jangan kirim")
    parser.add_argument("--sample", action="store_true", help="Pakai data contoh (tes format)")
    args = parser.parse_args()

    config = load_config()
    events = sample_events() if args.sample else collect_events(config)
    log(f"Mode {args.mode}: {len(events)} event terkumpul")

    builders = {"daily": build_daily, "reminder": build_reminder, "result": build_result}
    text = builders[args.mode](events, config)
    if not text:
        log("Ga ada yang perlu diposting sekarang. Beres.")
        return 0
    if args.dry_run:
        print("\n----- PESAN (dry-run, tidak dikirim) -----")
        print(text)
        print("----- SELESAI -----")
        return 0
    return 0 if send_telegram(text) else 1


if __name__ == "__main__":
    sys.exit(main())
