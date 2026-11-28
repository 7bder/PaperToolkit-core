#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/refs-gate.py — 文献引用验真门控（M2）

四索引：openalex / crossref / semantic_scholar / arxiv
四态：verified / id_mismatch / suspected / unresolvable
输入：`20-lit/22-refs.json`（列表，或 {"refs":[...]}）
输出：逐条报表 + 汇总；`--report` 可落 JSON。

用法：
    python tools/refs-gate.py --refs 20-lit/22-refs.json
    python tools/refs-gate.py --refs 20-lit/22-refs.json --strict
    python tools/refs-gate.py --refs 20-lit/22-refs.json --round scoping
    python tools/refs-gate.py --selftest

退出码：
    0  advisory 完成 / strict 全 verified
    1  strict 有非 verified / scoping 超配额
    2  用法错（缺 --refs、refs 非法、skip 参数非法、配额配置缺失）
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    import yaml
except Exception:  # pyyaml 缺失时用内置默认端点/限流
    yaml = None

STATES = ("verified", "id_mismatch", "suspected", "unresolvable")
ACCESS_STATES = ("fulltext", "abstract-only", "none")
DEFAULT_SCOPING_MODE = "data-first"
REGEX_INPUT_BUDGET = 4096

_DEFAULT_ENDPOINTS = {
    "indices": {
        "openalex": "https://api.openalex.org",
        "crossref": "https://api.crossref.org",
        "semantic_scholar": "https://api.semanticscholar.org",
        "arxiv": "https://export.arxiv.org",
    },
    "headers": {
        "user_agent": ("paper-toolkit-refs-gate/{version} "
                       "(+https://github.com/7bder/PaperToolkit)"),
        "accept": "application/json, application/atom+xml, text/xml, */*",
    },
    "rate": {
        "min_interval_s": 1.0,
        "host_interval_s": {"export.arxiv.org": 3.5},
        "retries": 2,
        "backoff_s": 2.0,
        "request_timeout_s": 20,
        "retry_status": [408, 425, 429, 406, 500, 502, 503, 504],
    },
    "thresholds": {"min_hits": 2, "min_answered": 2, "similarity": 0.70},
}
_ENDPOINTS_PATH = (Path(__file__).resolve().parent.parent
                   / "contracts" / "literature-endpoints.yaml")


def _load_endpoints() -> dict:
    data = {}
    if yaml is not None and _ENDPOINTS_PATH.is_file():
        try:
            data = yaml.safe_load(_ENDPOINTS_PATH.read_text(encoding="utf-8")) or {}
        except Exception:
            data = {}
    out = {}
    for key, default in _DEFAULT_ENDPOINTS.items():
        value = data.get(key)
        if isinstance(default, dict) and isinstance(value, dict):
            merged = dict(default)
            merged.update(value)
            out[key] = merged
        else:
            out[key] = value if value is not None else default
    return out


ENDPOINTS = _load_endpoints()
INDICES = tuple(ENDPOINTS["indices"].keys())
JSON_INDICES = tuple(i for i in INDICES if i != "arxiv")
PREFIX = dict(ENDPOINTS["indices"])


def _read_version() -> str:
    p = Path(__file__).resolve().parent.parent / "VERSION"
    try:
        return p.read_text(encoding="utf-8").strip()
    except OSError:
        return "unknown"


HEADERS = {
    "User-Agent": str(ENDPOINTS["headers"]["user_agent"]).replace(
        "{version}", _read_version()),
    "Accept": str(ENDPOINTS["headers"]["accept"]),
}
MIN_INTERVAL_S = float(ENDPOINTS["rate"]["min_interval_s"])
HOST_INTERVAL_S = dict(ENDPOINTS["rate"]["host_interval_s"])
RETRIES = int(ENDPOINTS["rate"]["retries"])
BACKOFF_S = float(ENDPOINTS["rate"]["backoff_s"])
REQUEST_TIMEOUT_S = float(ENDPOINTS["rate"]["request_timeout_s"])
RETRY_STATUS = tuple(int(x) for x in ENDPOINTS["rate"]["retry_status"])
MIN_HITS = int(ENDPOINTS["thresholds"]["min_hits"])
MIN_ANSWERED = int(ENDPOINTS["thresholds"]["min_answered"])
SIM_THRESHOLD = float(ENDPOINTS["thresholds"]["similarity"])


def _load_ref_enums() -> tuple:
    """从 contracts/refs.schema.json 读枚举；失败时用内置默认值。"""
    path = Path(__file__).resolve().parent.parent / "contracts" / "refs.schema.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        props = data["definitions"]["ref"]["properties"]
        return (tuple(props["verified_state"]["enum"]),
                tuple(props["access"]["enum"]))
    except Exception:
        return STATES, ACCESS_STATES


VERIFIED_STATES, ACCESS_STATES = _load_ref_enums()
ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV_NS = "{http://arxiv.org/schemas/atom}"

_last_request: dict[str, float] = {}


class TransportError(Exception):
    """网络层失败；与“索引回答了但没有这条文献”严格区分。"""

    def __init__(self, kind: str, detail: str = ""):
        super().__init__(f"{kind}:{detail[:80]}")
        self.kind = kind
        self.detail = detail


def _throttle(host: str) -> None:
    interval = HOST_INTERVAL_S.get(host, MIN_INTERVAL_S)
    last = _last_request.get(host, 0.0)
    wait = interval - (time.monotonic() - last)
    if wait > 0:
        time.sleep(wait)
    _last_request[host] = time.monotonic()


def _fetch_raw(url: str, retries: int = RETRIES):
    host = urllib.parse.urlparse(url).netloc
    last_error = ""
    for attempt in range(retries + 1):
        _throttle(host)
        req = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_S) as resp:
                return resp.status, resp.read(), resp.headers.get("Content-Type", "")
        except urllib.error.HTTPError as exc:
            body = exc.read()
            if exc.code in RETRY_STATUS and attempt < retries:
                time.sleep(BACKOFF_S * (attempt + 1))
                continue
            return exc.code, body, exc.headers.get("Content-Type", "")
        except Exception as exc:  # noqa: BLE001 — 网络层统一归 TransportError
            last_error = str(exc)
            if attempt < retries:
                time.sleep(BACKOFF_S * (attempt + 1))
                continue
            raise TransportError("network", last_error) from exc
    raise TransportError("network", last_error or "unknown")


def _norm_title(text) -> str:
    s = str(text or "").lower()
    s = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _norm_doi(text) -> str:
    s = str(text or "").strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/",
                   "http://dx.doi.org/", "doi:"):
        if s.startswith(prefix):
            s = s[len(prefix):]
    return s.strip()


def _arxiv_id(raw) -> str:
    s = str(raw or "").strip()
    s = re.sub(r"(?i)^arxiv:", "", s).strip()
    s = re.sub(r"(?i)^10\.48550/arxiv\.", "", s).strip()
    m = re.search(r"(\d{4}\.\d{4,5}(?:v\d+)?)", s)
    if m:
        return m.group(1)
    m = re.search(r"([a-z-]+/\d{7})", s, re.I)
    return m.group(1) if m else ""


def _arxiv_phrase(title: str) -> str:
    return " ".join(_norm_title(title).split()[:8])


def title_similarity(ref_title, rec_title) -> float:
    a, b = _norm_title(ref_title), _norm_title(rec_title)
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a[:REGEX_INPUT_BUDGET],
                                   b[:REGEX_INPUT_BUDGET]).ratio()


def _encode(value: str, safe: str = "") -> str:
    return urllib.parse.quote(str(value), safe=safe)


def _endpoint(index: str, doi: str | None, title: str | None,
              arxiv_id: str | None) -> str | None:
    if index == "openalex":
        if doi:
            return f"{PREFIX[index]}/works/doi:{_encode(doi)}"
        if title:
            return f"{PREFIX[index]}/works?search={_encode(title)}&per-page=1"
        return None
    if index == "crossref":
        if doi:
            return f"{PREFIX[index]}/works/{_encode(doi)}"
        if title:
            return f"{PREFIX[index]}/works?query.bibliographic={_encode(title)}&rows=1"
        return None
    if index == "semantic_scholar":
        fields = "title,year,venue,isRetracted"
        if doi:
            return f"{PREFIX[index]}/graph/v1/paper/DOI:{_encode(doi)}?fields={fields}"
        if title:
            return (f"{PREFIX[index]}/graph/v1/paper/search?"
                    f"query={_encode(title)}&limit=1&fields={fields}")
        return None
    if index == "arxiv":
        if arxiv_id:
            return f"{PREFIX[index]}/api/query?id_list={_encode(arxiv_id)}"
        if title:
            return (f"{PREFIX[index]}/api/query?"
                    f"search_query=ti:{_encode(_arxiv_phrase(title))}&max_results=1")
        return None
    return None


def _json_body(body):
    if isinstance(body, (dict, list)):
        return body
    return json.loads(body.decode("utf-8", errors="replace"))


def _parse_atom(body) -> dict | None:
    text = body if isinstance(body, str) else body.decode("utf-8", errors="replace")
    root = ET.fromstring(text)
    entry = root.find(f"{ATOM}entry")
    if entry is None:
        return None
    title = (entry.findtext(f"{ATOM}title") or "").strip()
    published = entry.findtext(f"{ATOM}published") or ""
    year = published[:4] if published[:4].isdigit() else None
    journal = entry.findtext(f"{ARXIV_NS}journal_ref") or ""
    doi = entry.findtext(f"{ARXIV_NS}doi") or ""
    return {"title": title, "year": year, "venue": journal, "doi": doi,
            "retracted": False}


def _decode(index: str, status: int, body, ctype: str):
    if status == 404:
        return None
    if status in RETRY_STATUS:
        raise TransportError("unavailable_status", str(status))
    if status != 200:
        raise TransportError("http_status", str(status))
    try:
        if index == "arxiv":
            return _parse_atom(body)
        return _json_body(body)
    except Exception as exc:  # noqa: BLE001
        raise TransportError("decode", type(exc).__name__) from exc


def _extract(index: str, doc) -> dict | None:
    if doc is None:
        return None
    if index == "openalex":
        item = doc
        if isinstance(doc, dict) and "results" in doc:
            results = doc.get("results") or []
            item = results[0] if results else None
        if not isinstance(item, dict):
            return None
        source = ((item.get("primary_location") or {}).get("source") or {})
        return {
            "title": item.get("display_name") or item.get("title") or "",
            "year": item.get("publication_year"),
            "venue": source.get("display_name") or "",
            "doi": item.get("doi") or "",
            "retracted": bool(item.get("is_retracted")),
        }
    if index == "crossref":
        item = doc.get("message", doc) if isinstance(doc, dict) else None
        if not isinstance(item, dict):
            return None
        titles = item.get("title") or []
        parts = ((item.get("issued") or {}).get("date-parts") or [[None]])
        year = (parts[0] or [None])[0]
        venues = item.get("container-title") or []
        updates = item.get("update-to") or []
        return {
            "title": titles[0] if titles else "",
            "year": year,
            "venue": venues[0] if venues else "",
            "doi": item.get("DOI") or "",
            "retracted": any(str(u.get("type", "")).lower() == "retraction"
                             for u in updates if isinstance(u, dict)),
        }
    if index == "semantic_scholar":
        if not isinstance(doc, dict):
            return None
        return {
            "title": doc.get("title") or "",
            "year": doc.get("year"),
            "venue": doc.get("venue") or "",
            "doi": doc.get("externalIds", {}).get("DOI", "") if isinstance(
                doc.get("externalIds"), dict) else "",
            "retracted": bool(doc.get("isRetracted")),
        }
    if index == "arxiv":
        return doc if isinstance(doc, dict) else None
    return None


def query_index(index: str, doi: str | None, title: str | None,
                fetch=None, arxiv_id: str | None = None):
    """返回 (source, record|None, by_id, reason)。"""
    doi = _norm_doi(doi) if doi else ""
    title = str(title or "").strip()
    aid = _arxiv_id(arxiv_id or "") or (_arxiv_id(doi) if doi else "")
    if index == "arxiv" and not aid:
        return ("not_applicable", None, False, "no_arxiv_id")
    if not doi and not title:
        return ("not_applicable", None, False, "no_query_key")
    url = _endpoint(index, doi or None, title or None, aid or None)
    if url is None:
        return ("not_applicable", None, False, "no_endpoint")
    by_id = bool(aid) if index == "arxiv" else bool(doi)
    try:
        status, body, ctype = (fetch or _fetch_raw)(url)
    except TransportError as exc:
        return ("unavailable", None, by_id, exc.kind)
    try:
        doc = _decode(index, status, body, ctype)
    except TransportError as exc:
        return ("unavailable", None, by_id, exc.kind)
    if doc is None:
        return ("unmatched", None, by_id, "not_found")
    record = _extract(index, doc)
    if not record or not (record.get("title") or record.get("doi")):
        return ("unmatched", None, by_id, "empty_record")
    return ("matched", record, by_id, "ok")


def decide(entry: dict, per_index: dict, min_hits: int = MIN_HITS,
           min_answered: int = MIN_ANSWERED, skipped=()) -> tuple[str, dict]:
    """四态判定；语义与 V1 `35-refs-gate.py::decide` 对齐。"""
    skipped = tuple(dict.fromkeys(skipped or ()))
    applicable, answered, unavailable, not_applicable = [], [], [], []
    index_status = {}
    for ix in INDICES:
        t = per_index.get(ix) or ("not_applicable", None, False, "missing")
        if t[0] in ("unavailable", "not_applicable"):
            origin = ""
        elif t[2]:
            origin = "[id]"
        else:
            origin = "[title]" if t[0] == "matched" else ""
        index_status[ix] = f"{t[0]}:{t[3]}{origin}"
        if ix in skipped:
            index_status[ix] = "skipped"
            continue
        if t[0] == "not_applicable":
            not_applicable.append(ix)
        elif t[0] == "unavailable":
            unavailable.append(ix)
        else:
            applicable.append(ix)
            answered.append(ix)
    hits = sum(1 for ix in answered if per_index[ix][0] == "matched")
    k = len(answered) - hits
    pool = len(INDICES) - len(skipped)
    need = min(min_hits, pool)
    doi = _norm_doi(entry.get("doi"))
    raw_aid = _arxiv_id(entry.get("arxiv_id") or entry.get("arxivId") or "")
    aid = raw_aid or _arxiv_id(doi)
    id_kinds = (["doi"] if doi else []) + (["arxiv_id"] if raw_aid else [])
    has_id = bool(id_kinds)
    recs = [per_index[ix][1] for ix in answered if per_index[ix][1]]
    sims = [title_similarity(entry.get("title"), r.get("title"))
            for r in recs if r.get("title")]
    sim = max(sims, default=0.0)
    agree = sum(1 for s in sims if s >= SIM_THRESHOLD)
    sim_ok = bool(sims) and agree * 2 >= len(sims)
    venue_ok = any(_norm_title(r.get("venue")) == _norm_title(entry.get("venue"))
                   and _norm_title(r.get("venue")) for r in recs)
    year_ok = any(str(r.get("year")) == str(entry.get("year"))
                  and entry.get("year") is not None for r in recs)
    retracted = any(bool(r.get("retracted")) for r in recs)
    title_given = bool(str(entry.get("title") or "").strip())
    ctx_given = entry.get("year") is not None or bool(
        str(entry.get("venue") or "").strip())
    input_gap = ([] if title_given else ["title"]) + (
        [] if ctx_given else ["year|venue"])
    mismatch_state = "suspected" if has_id else "unresolvable"
    detail = {
        "answered": len(answered), "applicable": len(applicable), "need": need,
        "k": k, "hits": hits, "similarity": round(sim, 3),
        "similarity_agree": f"{agree}/{len(sims)}",
        "venue_match": venue_ok, "year_match": year_ok, "retracted": retracted,
        "queried_by_id": has_id, "id_kinds": id_kinds, "input_gap": input_gap,
        "unavailable": unavailable, "not_applicable": not_applicable,
        "skipped": list(skipped), "index_status": index_status,
        "degraded": bool(unavailable or not_applicable or skipped),
    }
    if len(answered) < max(1, min_answered):
        detail["reason"] = "insufficient_index_coverage"
        return "unresolvable", detail
    if hits == 0:
        detail["reason"] = ("doi_not_found_in_any_index" if doi
                            else "arxiv_id_not_found_in_any_index" if aid
                            else "title_only_no_match")
        return ("suspected" if has_id else "unresolvable"), detail
    if retracted:
        detail["reason"] = "retracted"
        return "suspected", detail
    if input_gap:
        detail["reason"] = "input_field_missing:" + "+".join(input_gap)
        return "unresolvable", detail
    if not sim_ok:
        detail["reason"] = "title_similarity_below_threshold"
        return mismatch_state, detail
    if not (venue_ok or year_ok):
        detail["reason"] = "neither_venue_nor_year_matches"
        return mismatch_state, detail
    if len(answered) < need:
        detail["reason"] = "insufficient_index_coverage"
        return "unresolvable", detail
    if hits < need:
        detail["reason"] = "coverage_below_min_hits"
        return mismatch_state, detail
    detail["reason"] = "all_checks_passed"
    return "verified", detail


def grade_refs(refs: list[dict], fetch=None, min_hits: int = MIN_HITS,
               min_answered: int = MIN_ANSWERED, skipped=()) -> list[dict]:
    results = []
    for i, entry in enumerate(refs):
        doi = _norm_doi(entry.get("doi"))
        title = str(entry.get("title") or "").strip()
        aid = str(entry.get("arxiv_id") or entry.get("arxivId") or "").strip()
        per_index = {
            ix: query_index(ix, doi or None, title or None, fetch=fetch,
                            arxiv_id=aid or None)
            for ix in INDICES
        }
        need = min(min_hits, len(INDICES) - len(set(skipped or ())))
        fell_back = []
        if (doi or aid) and title and sum(
                1 for v in per_index.values() if v[0] == "matched") < max(1, need):
            for ix in JSON_INDICES:
                status, _, by_id, _ = per_index[ix]
                if status == "unmatched" and by_id:
                    alt = query_index(ix, None, title, fetch=fetch)
                    if alt[0] == "matched":
                        per_index[ix] = alt
                        fell_back.append(ix)
        state, detail = decide(entry, per_index, min_hits=min_hits,
                               min_answered=min_answered, skipped=skipped)
        doi_non_arxiv = bool(doi) and not re.match(r"(?i)^10\.48550/arxiv\.", doi)
        if state == "verified" and any(ix in fell_back for ix in JSON_INDICES) \
                and doi_non_arxiv:
            state = "id_mismatch"
            detail["reason"] = "id_round_denied_title_rescued"
        detail["state"] = state
        detail["index"] = i
        detail["ref"] = (doi or title)[:120]
        detail["title_fallback"] = fell_back
        results.append(detail)
    return results


def load_refs(path: Path) -> tuple[list[dict], str | None]:
    if not path.is_file():
        return [], f"refs 文件不存在: {path}"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return [], f"refs 读取/解码失败: {exc}"
    items = data if isinstance(data, list) else data.get("refs") if isinstance(
        data, dict) else None
    if not isinstance(items, list):
        return [], "refs 形态错：应为列表或 {\"refs\":[...]}"
    refs = []
    for item in items:
        if not isinstance(item, dict):
            return [], "refs 条目必须是对象"
        access = item.get("access")
        if access is not None and access not in ACCESS_STATES:
            return [], (f"refs 条目 access 非法：{access!r}"
                        f"（允许 {list(ACCESS_STATES)}）")
        state = item.get("verified_state")
        if state is not None and state not in VERIFIED_STATES:
            return [], (f"refs 条目 verified_state 非法：{state!r}"
                        f"（允许 {list(VERIFIED_STATES)}）")
        if not (item.get("doi") or item.get("arxiv_id") or item.get("title")):
            return [], "refs 条目至少需要 doi / arxiv_id / title 之一"
        refs.append(item)
    return refs, None


def print_report(results: list[dict], mode: str, skipped=()) -> None:
    print(f"[refs-gate] mode={mode} 共 {len(results)} 条"
          + (f" skipped={list(skipped)}" if skipped else ""))
    for r in results:
        print(f"  {r['index'] + 1:03d} {r['state']:12s} "
              f"hits={r['hits']}/{r['answered']} "
              f"sim={r['similarity']:.2f} {r['reason']:38s} {r['ref']}")
    counts = {state: sum(1 for r in results if r["state"] == state)
              for state in STATES}
    print("汇总：" + " ".join(f"{s}={counts[s]}" for s in STATES))


def _quota_from_mode(mode_id: str) -> tuple[int | None, str | None]:
    path = Path(__file__).resolve().parent.parent / "modes" / f"{mode_id}.yaml"
    if not path.is_file():
        return None, f"找不到 mode 文件: {path}"
    text = path.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"(?m)^scoping_quota:\s*(\d+)\s*$", text)
    if not match:
        return None, f"{path.name} 未声明 scoping_quota"
    return int(match.group(1)), None


def _parse_skipped(raw: str | None) -> tuple[list[str], str | None]:
    if not raw:
        return [], None
    values = [s.strip() for s in raw.split(",") if s.strip()]
    bad = [s for s in values if s not in INDICES]
    if bad:
        return [], f"--skip-indices 取值非法: {bad}"
    dups = sorted({s for s in values if values.count(s) > 1})
    if dups:
        return [], f"--skip-indices 含重名: {dups}"
    if len(set(values)) >= len(INDICES):
        return [], "不能摘除全部索引"
    return list(dict.fromkeys(values)), None


def _fixture_record(index: str, title: str, year: int, venue: str, doi: str):
    """按索引真实响应形状造记录，避免用同一形状喂四家导致解析假绿。"""
    if index == "openalex":
        return {"display_name": title, "publication_year": year,
                "primary_location": {"source": {"display_name": venue}},
                "doi": f"https://doi.org/{doi}", "is_retracted": False}
    if index == "crossref":
        return {"message": {"title": [title],
                            "issued": {"date-parts": [[year]]},
                            "container-title": [venue], "DOI": doi}}
    if index == "semantic_scholar":
        return {"title": title, "year": year, "venue": venue,
                "externalIds": {"DOI": doi}, "isRetracted": False}
    return {"title": title, "year": str(year), "venue": venue, "doi": doi,
            "retracted": False}


def run_selftest() -> int:
    def fetch(url: str):
        url = urllib.parse.unquote(url)
        if "export.arxiv.org" in url:
            return 200, (
                "<feed xmlns='http://www.w3.org/2005/Atom'><entry>"
                "<title>Deep Learning</title><published>2015-05-01T00:00:00Z</published>"
                "</entry></feed>"
            ).encode("utf-8"), "application/atom+xml"
        if "api.openalex.org" in url:
            index = "openalex"
        elif "api.crossref.org" in url:
            index = "crossref"
        elif "api.semanticscholar.org" in url:
            index = "semantic_scholar"
        else:
            return 429, b"", "application/json"

        def body(title, year, venue, doi):
            record = _fixture_record(index, title, year, venue, doi)
            return 200, json.dumps(record).encode("utf-8"), "application/json"

        if "10.1000/ghost" in url:
            return 404, b"", "application/json"
        if "10.1000/fake" in url and any(
                k in url for k in ("/works/doi:", "/works/10.1000/fake",
                                   "DOI:10.1000/fake")):
            return 404, b"", "application/json"
        if "10.1000/real" in url or "Deep Learning" in url:
            return body("Deep Learning", 2015, "Nature", "10.1000/real")
        if "10.1000/fake" in url or "A Real Paper" in url:
            return body("A Real Paper", 2020, "Journal", "10.1000/fake")
        return 429, b"", "application/json"

    refs = [
        {"doi": "10.1000/real", "title": "Deep Learning", "year": 2015,
         "venue": "Nature"},
        {"doi": "10.1000/fake", "title": "A Real Paper", "year": 2020,
         "venue": "Journal"},
        {"doi": "10.1000/ghost", "title": "Ghost Paper", "year": 2020,
         "venue": "Nowhere"},
        {"title": "Unknown Paper", "year": 2020, "venue": "Nowhere"},
    ]
    results = grade_refs(refs, fetch=fetch)
    got = [r["state"] for r in results]
    want = ["verified", "id_mismatch", "suspected", "unresolvable"]
    ok = got == want
    print(f"  [{'ok' if ok else 'BAD'}] 四态: {got} (期望 {want})")
    for r in results:
        print(f"      {r['state']:12s} {r['reason']}")

    quota, err = _quota_from_mode(DEFAULT_SCOPING_MODE)
    quota_ok = err is None and quota == 30
    print(f"  [{'ok' if quota_ok else 'BAD'}] scoping_quota={quota} "
          f"({err or DEFAULT_SCOPING_MODE})")
    ok = ok and quota_ok

    # 真闸门：31 条走 CLI 的 scoping 分支，必须在**发请求前**硬拦。
    # 此前这里只算 len(31) > quota(30) —— 算术恒真，根本没碰 gate 分支，
    # 配额逻辑改坏了也照样 PASS（"覆盖"是假的）。
    import shutil
    import tempfile
    too_many = [{"title": f"Paper {i}", "year": 2020, "venue": "J"} for i in range(31)]
    tmpdir = tempfile.mkdtemp(prefix="ptk-quota-")
    try:
        fp = Path(tmpdir) / "refs-31.json"
        fp.write_text(json.dumps(too_many, ensure_ascii=False), encoding="utf-8")
        rc = main(["--refs", str(fp), "--round", "scoping"])
        gate_ok = rc == 1
        print(f"  [{'ok' if gate_ok else 'BAD'}] 31 条 → scoping 门实测 rc={rc}（期望 1，发请求前拦）")
        ok = ok and gate_ok
        # 不超配额不得被配额分支拦成 2（形态错）。用 --min-hits 越界制造一个必然的
        # 用法错，确认 rc=2 来自参数校验而非配额分支——两条分支必须可区分。
        rc2 = main(["--refs", str(fp), "--round", "scoping", "--min-answered", "0"])
        split_ok = rc2 == 2
        print(f"  [{'ok' if split_ok else 'BAD'}] 参数错独立出来 rc={rc2}（期望 2，非配额）")
        ok = ok and split_ok
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    # refs 契约：access / verified_state 枚举（contracts/refs.schema.json）
    tmpdir2 = tempfile.mkdtemp(prefix="ptk-refs-shape-")
    try:
        good = Path(tmpdir2) / "good.json"
        good.write_text(json.dumps([{"title": "X", "access": "abstract-only"}]),
                        encoding="utf-8")
        refs_good, err_good = load_refs(good)
        good_ok = err_good is None and len(refs_good) == 1
        print(f"  [{'ok' if good_ok else 'BAD'}] refs access=abstract-only 通过")
        ok = ok and good_ok
        bad = Path(tmpdir2) / "bad.json"
        bad.write_text(json.dumps([{"title": "X", "access": "bogus"}]),
                       encoding="utf-8")
        _, err_bad = load_refs(bad)
        bad_ok = err_bad is not None
        print(f"  [{'ok' if bad_ok else 'BAD'}] refs access 非法 → 报错")
        ok = ok and bad_ok
    finally:
        shutil.rmtree(tmpdir2, ignore_errors=True)

    print("SELFTEST:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="refs-gate.py")
    parser.add_argument("--refs", help="22-refs.json 路径")
    parser.add_argument("--mode", choices=("advisory", "strict"),
                        default="advisory")
    parser.add_argument("--strict", action="store_true",
                        help="等价于 --mode strict")
    parser.add_argument("--round", choices=("none", "scoping", "targeting"),
                        default="none")
    parser.add_argument("--scoping-mode", default=DEFAULT_SCOPING_MODE,
                        help="--round scoping 读取配额的 mode id")
    parser.add_argument("--min-hits", type=int, default=MIN_HITS)
    parser.add_argument("--min-answered", type=int, default=MIN_ANSWERED)
    parser.add_argument("--skip-indices")
    parser.add_argument("--report")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)

    if args.selftest:
        return run_selftest()

    if args.round == "targeting":
        # 此前 --round targeting 只是 argparse 的一个合法取值，没有任何行为分支：
        # 用户会以为 targeted 轮已验真，实际什么都没发生。宁可显式拒绝。
        print("[用法错] --round targeting 尚未实现（当前只有 none / scoping）："
              "targeted 轮的门限与四态规则未定，不要用它假装已验真", file=sys.stderr)
        return 2
    if not args.refs:
        print("用法错误：--refs 必需（或用 --selftest）", file=sys.stderr)
        return 2
    if args.min_hits < 0 or args.min_answered < 1:
        print("用法错误：--min-hits 不得为负，--min-answered 至少为 1",
              file=sys.stderr)
        return 2
    skipped, skip_err = _parse_skipped(args.skip_indices)
    if skip_err:
        print(f"用法错误：{skip_err}", file=sys.stderr)
        return 2
    refs, refs_err = load_refs(Path(args.refs))
    if refs_err:
        print(f"用法错误：{refs_err}", file=sys.stderr)
        return 2
    if args.round == "scoping":
        quota, quota_err = _quota_from_mode(args.scoping_mode)
        if quota_err:
            print(f"用法错误：{quota_err}", file=sys.stderr)
            return 2
        if len(refs) > quota:
            print(f"[refs-gate] scoping 超配额：{len(refs)} > {quota}"
                  f"（mode={args.scoping_mode}）", file=sys.stderr)
            return 1
    results = grade_refs(refs, min_hits=args.min_hits,
                         min_answered=args.min_answered, skipped=skipped)
    mode = "strict" if args.strict else args.mode
    print_report(results, mode, skipped=skipped)
    if args.report:
        path = Path(args.report)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(results, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    if mode == "strict" and any(r["state"] != "verified" for r in results):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
