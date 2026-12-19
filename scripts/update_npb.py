import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, List, Any

import requests
from bs4 import BeautifulSoup

DATA_PATH = Path("data/players.json")
JST = timezone(timedelta(hours=9))

# 球団名・略称 → 球団コード
TEAM_MAP = {
    "読売": "G", "巨人": "G",
    "阪神": "T",
    "横浜DeNA": "DB", "DeNA": "DB", "横浜": "DB",
    "広島東洋": "C", "広島": "C",
    "東京ヤクルト": "S", "ヤクルト": "S",
    "中日": "D",
    "福岡ソフトバンク": "H", "ソフトバンク": "H",
    "北海道日本ハム": "F", "日本ハム": "F",
    "千葉ロッテ": "M", "ロッテ": "M",
    "東北楽天": "E", "楽天": "E",
    "埼玉西武": "L", "西武": "L",
    "オリックス": "B",
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; MyNPBDirectoryBot/1.0)"
}


def load_existing_data() -> Dict[str, Any]:
    if DATA_PATH.exists():
        try:
            return json.loads(DATA_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "updated_at": "",
        "players": [],
        "transfers": [],
    }


def detect_team_code(text: str) -> str:
    for key, code in TEAM_MAP.items():
        if key in text:
            return code
    return ""


def fetch_npb_transactions() -> List[Dict[str, str]]:
    """NPB公式サイトの公示ページから直近の移籍・契約系のお知らせを抽出する"""
    url = "https://npb.jp/announcement/2026/pn_registered.html"
    transfers: List[Dict[str, str]] = []

    try:
        res = requests.get(url, headers=HEADERS, timeout=15)
        res.raise_for_status()
        res.encoding = res.apparent_encoding or "utf-8"
    except Exception as exc:
        print(f"[WARN] 公示ページの取得に失敗しました: {exc}")
        return transfers

    soup = BeautifulSoup(res.text, "html.parser")
    # テーブル行やリストから日付・球団・選手名を簡易抽出
    for tr in soup.select("table tr"):
        cols = [re.sub(r"\s+", " ", td.get_text(strip=True)) for td in tr.find_all(["th", "td"])]
        if len(cols) < 3:
            continue
        row_text = " ".join(cols)
        if not any(k in row_text for k in ("FA", "トレード", "移籍", "契約", "育成", "支配下", "退団", "自由契約")):
            continue

        team_code = detect_team_code(row_text)
        date_match = re.search(r"(\d{4})[/-年](\d{1,2})[/-月](\d{1,2})", row_text)
        date_str = (
            f"{date_match.group(1)}/{int(date_match.group(2)):02d}/{int(date_match.group(3)):02d}"
            if date_match
            else datetime.now(JST).strftime("%Y/%m/%d")
        )

        # 種別判定
        if "FA" in row_text:
            tr_type = "FA関連"
        elif "トレード" in row_text:
            tr_type = "トレード"
        elif "育成" in row_text:
            tr_type = "育成関連"
        elif "退団" in row_text or "自由契約" in row_text:
            tr_type = "退団・自由契約"
        else:
            tr_type = "公示・契約"

        transfers.append({
            "date": date_str,
            "type": tr_type,
            "name": cols[2][:30] if len(cols) > 2 else cols[1][:30],
            "from": "-",
            "to": team_code or "-",
        })

    return transfers[:20]


def merge_transfers(
    existing: List[Dict[str, str]], fetched: List[Dict[str, str]]
) -> List[Dict[str, str]]:
    seen = {(t.get("date"), t.get("name"), t.get("type")) for t in existing}
    merged = list(existing)
    for item in fetched:
        key = (item.get("date"), item.get("name"), item.get("type"))
        if key not in seen:
            merged.insert(0, item)
            seen.add(key)
    return merged[:50]


def main() -> None:
    data = load_existing_data()

    # 既存の選手データ（年俸・成績・経歴など）は維持したまま、異動情報と更新日時を更新
    fetched_transfers = fetch_npb_transactions()
    if fetched_transfers:
        data["transfers"] = merge_transfers(data.get("transfers", []), fetched_transfers)

    data["updated_at"] = datetime.now(JST).strftime("%Y-%m-%d %H:%M")

    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATA_PATH.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"[OK] {DATA_PATH} を更新しました（選手数: {len(data.get('players', []))} / 異動数: {len(data.get('transfers', []))}）")


if __name__ == "__main__":
    main()
