import json
import sys
from pathlib import Path
from typing import Dict, List

DEFAULT_PATH = Path("data/players.json")

VALID_TEAMS = {"G", "T", "DB", "C", "S", "D", "H", "F", "M", "E", "L", "B"}
VALID_ROLES = {"player", "manager", "coach", "staff"}
PLAYER_REQUIRED_KEYS = {"id", "team", "role", "number", "name", "position", "status", "salary", "salary_diff", "stats"}
PITCHER_STATS_KEYS = {"era", "w", "l", "sv"}
BATTER_STATS_KEYS = {"avg", "hr", "rbi", "sb"}
TRANSFER_REQUIRED_KEYS = {"date", "type", "name", "from", "to"}


def validate(path: Path) -> List[str]:
    errors: List[str] = []

    if not path.exists():
        return [f"ファイルが存在しません: {path}"]

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"JSONパースエラー: {exc}"]

    if not isinstance(data, dict):
        return ["ルート要素がJSONオブジェクト（dict）ではありません。"]

    if not isinstance(data.get("updated_at"), str) or not data["updated_at"].strip():
        errors.append("updated_at が空または文字列ではありません。")

    players = data.get("players")
    if not isinstance(players, list):
        return errors + ["players が配列（list）ではありません。"]

    seen_ids: Dict[str, int] = {}

    for idx, p in enumerate(players):
        prefix = f"players[{idx}]"
        if not isinstance(p, dict):
            errors.append(f"{prefix}: オブジェクトではありません。")
            continue

        missing = sorted(PLAYER_REQUIRED_KEYS - set(p.keys()))
        if missing:
            errors.append(f"{prefix} ({p.get('name', '名称不明')}): 必須キー欠損 -> {', '.join(missing)}")

        pid = p.get("id")
        if not isinstance(pid, str) or not pid.strip():
            errors.append(f"{prefix}: id が空または不正です。")
        else:
            if pid in seen_ids:
                errors.append(f"{prefix}: id 重複 '{pid}'（初回: players[{seen_ids[pid]}]）")
            else:
                seen_ids[pid] = idx

        team = p.get("team")
        if team not in VALID_TEAMS:
            errors.append(f"{prefix} ({pid}): 不正な球団コード '{team}'")

        role = p.get("role")
        if role not in VALID_ROLES:
            errors.append(f"{prefix} ({pid}): 不正な role '{role}'")

        position = str(p.get("position") or "")
        stats = p.get("stats")

        if role == "player":
            if not isinstance(stats, dict):
                errors.append(f"{prefix} ({pid}): 選手の stats が dict ではありません。")
            else:
                keys = set(stats.keys())
                if "投" in position:
                    if keys != PITCHER_STATS_KEYS:
                        errors.append(
                            f"{prefix} ({pid}): 投手 stats キー不整合 "
                            f"期待={sorted(PITCHER_STATS_KEYS)} 実際={sorted(keys)}"
                        )
                else:
                    if keys != BATTER_STATS_KEYS:
                        errors.append(
                            f"{prefix} ({pid}): 野手 stats キー不整合 "
                            f"期待={sorted(BATTER_STATS_KEYS)} 実際={sorted(keys)}"
                        )
        else:
            if stats not in ({}, None):
                errors.append(f"{prefix} ({pid}): 首脳陣の stats は空 {{}} が望ましいです（実際: {stats}）")

    transfers = data.get("transfers")
    if not isinstance(transfers, list):
        errors.append("transfers が配列（list）ではありません。")
    else:
        for i, t in enumerate(transfers):
            if not isinstance(t, dict):
                errors.append(f"transfers[{i}]: オブジェクトではありません。")
                continue
            missing_t = sorted(TRANSFER_REQUIRED_KEYS - set(t.keys()))
            if missing_t:
                errors.append(f"transfers[{i}]: 必須キー欠損 -> {', '.join(missing_t)}")

    return errors


def main() -> int:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PATH
    errors = validate(target)

    if errors:
        print(f"[NG] {target} で {len(errors)} 件のエラーを検出しました:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(f"[OK] {target} の整合性チェックに合格しました。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
