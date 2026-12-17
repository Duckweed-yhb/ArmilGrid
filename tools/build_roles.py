"""从离线 JD 索引派生岗位预设标尺（`data/roles.json`）。

输入是 job-skill 技能包的 `references/job-index.json`——字节跳动招聘官网的
离线快照按方向聚合后的结果。**原始语料不入库**：21MB 第三方抓取的招聘数据
既没有授权说明，也不是运行时要用的东西。这里只把统计口径内的派生结果落盘，
原文核对走每条代表 JD 的官网链接。

用法（索引文件在本机任意位置）：

    python tools/build_roles.py --index <path-to-job-index.json>

派生规则全部写在下面，改规则就重跑一次，`data/roles.json` 里的 `rules` 字段
会跟着变，读的人能对上号。
"""

import argparse
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 只做技术研发方向：雷达六维和题库都是照技术岗定的，非研发进来会失真。
SECTION = "engineering"

# 同一份 JD 常写「Go/Java/Python 至少一门」，拆成三条会把语言权重放大三倍。
# 合成一条，覆盖率取组内最高的一项——那是「至少一门」的下限，不是并集。
LANGUAGES = {
    "Python", "Go", "Java", "C/C++", "JavaScript/TypeScript", "Rust",
    "Swift", "Kotlin", "Objective-C", "C#", "Lua",
}

# 能力靠哪一层回路练出来：算法是笔试关，通用能力是面试关，其余靠项目。
WRITTEN = {"数据结构与算法"}

# need 是岗位要求的分量，不是用户的分数。按覆盖率分档，档位写进产物。
BANDS = [(0.75, 5), (0.50, 4), (0.30, 3), (0.15, 2), (0.0, 1)]

# 原方法对「样本较少」的阈值是 10；这里收紧到 30，宁可多提醒。
LOW_SAMPLE = 30

MAX_ITEMS = 6


def need_of(coverage: float) -> int:
    for floor, value in BANDS:
        if coverage >= floor:
            return value
    return 1


def stage_of(label: str, kind: str) -> str:
    if kind == "common":
        return "面试"
    return "笔试" if label in WRITTEN else "项目"


def items_of(rankings: dict) -> list[dict]:
    """把技能榜压成 2-6 条标尺：语言合并一条，其余按覆盖率取，末位留给通用能力。"""
    hard = rankings.get("hard") or []
    langs = [s for s in hard if s["label"] in LANGUAGES]
    rest = [s for s in hard if s["label"] not in LANGUAGES]

    picked = []
    if langs:
        top = max(langs, key=lambda s: s["coverage"])
        names = " / ".join(s["label"] for s in langs[:3])
        picked.append({
            "name": f"编程语言（{names}）",
            "coverage": top["coverage"],
            "count": top["count"],
            "total": top["total"],
            "kind": "hard",
            "why": (
                f"校招 {top['total']} 份中 {top['count']} 份提到 {top['label']}"
                f"（{top['coverage']:.0%}）。JD 多写「至少一门」，"
                "覆盖率按组内最高一项计，不是三门相加。"
            ),
        })
    for s in rest:
        picked.append({
            "name": s["label"],
            "coverage": s["coverage"],
            "count": s["count"],
            "total": s["total"],
            "kind": "hard",
            "why": f"校招 {s['total']} 份中 {s['count']} 份提到（{s['coverage']:.0%}）。",
        })
    picked = picked[: MAX_ITEMS - 1]

    common = rankings.get("common") or []
    if common:
        s = common[0]
        picked.append({
            "name": s["label"],
            "coverage": s["coverage"],
            "count": s["count"],
            "total": s["total"],
            "kind": "common",
            "why": f"校招 {s['total']} 份中 {s['count']} 份提到（{s['coverage']:.0%}）。",
        })

    out = []
    for i, p in enumerate(picked[:MAX_ITEMS], start=1):
        out.append({
            "id": f"R{i}",
            "name": p["name"],
            "need": need_of(p["coverage"]),
            "stage": stage_of(p["name"], p["kind"]),
            "coverage": round(p["coverage"], 4),
            "count": p["count"],
            "total": p["total"],
            "why": p["why"],
        })
    return out


def board(rankings: dict, kind: str, n: int) -> list[dict]:
    return [
        {"label": s["label"], "count": s["count"], "total": s["total"],
         "coverage": round(s["coverage"], 4)}
        for s in (rankings.get(kind) or [])[:n]
    ]


def samples(cat: dict, market: str) -> list[dict]:
    """只留标题和官网链接：原文是别人的招聘文案，转载整段没有依据。"""
    return [
        {"title": j.get("title", ""), "url": j.get("url", ""), "market": market}
        for j in (cat.get("representative_jobs") or [])[:3]
        if j.get("url")
    ]


def build(index: dict) -> dict:
    meta = index["metadata"]
    campus = index["markets"]["campus"]
    experienced = index["markets"]["experienced"]
    roles = []
    for t in index["taxonomy"]:
        if t["section"] != SECTION:
            continue
        cm = campus["categories"].get(t["id"])
        em = experienced["categories"].get(t["id"])
        if not cm or not cm.get("count"):
            continue
        roles.append({
            "id": t["id"],
            "name": t["label"],
            "summary": t.get("description", ""),
            "campus_n": cm["count"],
            "experienced_n": (em or {}).get("count", 0),
            "low_sample": cm["count"] < LOW_SAMPLE,
            "requirements": items_of(cm["skill_rankings"]),
            "skills": {
                "hard": board(cm["skill_rankings"], "hard", 8),
                "common": board(cm["skill_rankings"], "common", 3),
                "experience": board(cm["skill_rankings"], "experience", 3),
            },
            "senior_skills": board((em or {}).get("skill_rankings", {}), "hard", 5),
            "samples": samples(cm, "campus") + samples(em or {}, "experienced"),
        })
    roles.sort(key=lambda r: -r["campus_n"])

    src = meta["sources"]
    return {
        "version": 1,
        "generated": date.today().isoformat(),
        "source": {
            "name": "字节跳动招聘官网离线 JD 快照",
            "method_version": meta.get("method_version"),
            "index_generated_at": meta.get("generated_at"),
            "campus": {
                "url": src["campus"]["source_url"],
                "observed_at": src["campus"]["observed_at"],
                "observed_at_note": src["campus"].get("observed_at_note", ""),
                "records": src["campus"]["source_records"],
            },
            "experienced": {
                "url": src["experienced"]["source_url"],
                "records": src["experienced"]["source_records"],
                "scraped_at": [s["scraped_at"] for s in src["experienced"]["snapshots"]],
            },
            "coverage_rule": (
                "技能只在职位要求字段匹配，同一份 JD 内重复出现只计一次；"
                "分母是该方向该招聘类型的岗位数。"
            ),
        },
        "rules": {
            "need_bands": [[f, v] for f, v in BANDS],
            "languages_merged": sorted(LANGUAGES),
            "written_test": sorted(WRITTEN),
            "low_sample_below": LOW_SAMPLE,
            "max_requirements": MAX_ITEMS,
        },
        "limits": [
            "只覆盖字节跳动样本，不能外推成全行业事实。",
            "覆盖率是 JD 提及率，不是招聘人数、录取概率或薪资。",
            "社招榜用于观察 3-5 年的能力演进，工作年限不是应届门槛。",
            "预设是参考标尺，不是 JD 原文；用户给了 JD 一律以 JD 为准。",
            "学历、届次、每周出勤、实习月数属硬门槛，预设不覆盖，看 JD 原文。",
            "快照是历史数据，岗位可能已调整或下线。",
        ],
        "roles": roles,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--index", required=True, help="job-skill 的 references/job-index.json")
    ap.add_argument("--out", default=str(ROOT / "data" / "roles.json"))
    args = ap.parse_args()

    index = json.loads(Path(args.index).read_text(encoding="utf-8"))
    data = build(index)
    out = Path(args.out)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{out}  {len(data['roles'])} 个方向  {out.stat().st_size / 1024:.1f} KB")
    for r in data["roles"]:
        flag = "  样本较少" if r["low_sample"] else ""
        print(f"  {r['name']:18s} 校招 {r['campus_n']:4d} 社招 {r['experienced_n']:5d}"
              f"  {len(r['requirements'])} 条{flag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
