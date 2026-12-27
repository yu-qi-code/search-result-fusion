"""Merge ranked URL lists offline with explainable weighted reciprocal rank fusion."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote_plus, urlsplit, urlunsplit


def canonical_url(url: str, *, keep_fragment: bool = False) -> str:
    """Normalize a document identifier without fetching it or re-encoding parameters."""
    if (not isinstance(url, str) or not url or "\\" in url
            or any(c.isspace() or not c.isprintable() for c in url)):
        raise ValueError("invalid URL")
    if re.search(r"%(?![0-9a-fA-F]{2})", url):
        raise ValueError("malformed percent escape")
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None:
        raise ValueError("expected HTTP(S) without credentials")
    host = parts.hostname.lower()
    if ":" in host:
        host = f"[{host}]"
    port = parts.port
    if port is not None and port != (443 if parts.scheme == "https" else 80):
        host += f":{port}"
    keep = []
    for field in parts.query.split("&"):
        key = unquote_plus(field.partition("=")[0]).lower()
        if key.startswith("utm_") or key in {"fbclid", "gclid"}:
            continue
        keep.append(field)
    return urlunsplit((parts.scheme, host, parts.path or "/", "&".join(keep),
                       parts.fragment if keep_fragment else ""))


def _number(value: float) -> bool:
    return type(value) in (int, float) and 0 < value <= 1e12


def fuse(lists: dict, *, weights: dict | None = None, k: int = 60,
         limit: int | None = None, keep_fragment: bool = False) -> list[dict]:
    """Combine a mapping of source names to ordered lists of URL/title objects.

    Each source contributes at most once per normalized URL. Duplicates do
    not change the positions of later items. Higher scores sort first.
    """
    if not isinstance(lists, dict) or not lists:
        raise ValueError("expected a nonempty object of ranked lists")
    if any(not isinstance(name, str) or not name.strip() for name in lists):
        raise ValueError("source names must be nonempty strings")
    if type(k) is not int or not 0 <= k <= 10**9:
        raise ValueError("k must be an integer between 0 and 1000000000")
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError("limit must be a positive integer")
    if weights is None:
        weights = {}
    if not isinstance(weights, dict) or weights.keys() - lists.keys():
        raise ValueError("weights must refer to known sources")
    if not all(_number(w) for w in weights.values()):
        raise ValueError("weights must be positive numbers up to 1e12")

    grouped = defaultdict(list)
    for name in sorted(lists):
        ranked = lists[name]
        if not isinstance(ranked, list):
            raise ValueError("each source must contain a list")
        weight = weights.get(name, 1)
        seen = set()
        for rank, item in enumerate(ranked, 1):
            if not isinstance(item, dict) or not isinstance(item.get("title", ""), str):
                raise ValueError(f"invalid item at rank {rank}")
            try:
                key = canonical_url(item.get("url"), keep_fragment=keep_fragment)
            except ValueError:
                raise ValueError(f"invalid URL at rank {rank}") from None
            if key in seen:
                continue
            seen.add(key)
            grouped[key].append({
                "source": name, "rank": rank, "contribution": weight / (k + rank),
                "title": item.get("title", "").strip(), "url": item["url"],
            })

    results = []
    for key, votes in grouped.items():
        votes.sort(key=lambda v: (v["rank"], v["source"]))
        title = next((v["title"] for v in votes if v["title"]), "")
        results.append({
            "url": key, "title": title,
            "score": math.fsum(v["contribution"] for v in votes),
            "votes": votes,
        })
    results.sort(key=lambda r: (-r["score"], r["votes"][0]["rank"], r["url"]))
    return results[:limit]


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate key in input")
        obj[key] = value
    return obj


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", help="JSON file or - to read standard input")
    parser.add_argument("--weight", nargs=2, action="append", default=[], metavar=("SOURCE", "VALUE"))
    parser.add_argument("--k", type=int, default=60, help="rank offset (default 60)")
    parser.add_argument("--limit", type=int, help="maximum number of documents to return")
    parser.add_argument("--keep-fragment", action="store_true", help="rank URL anchors separately")
    parser.add_argument("--json", action="store_true", help="include full vote details in JSON")
    args = parser.parse_args(argv)
    try:
        text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8-sig")
        data = json.loads(text, object_pairs_hook=_unique)
        weights = {}
        for source, raw in args.weight:
            if source in weights:
                raise ValueError("duplicate source weight")
            weights[source] = float(raw)
        rows = fuse(data, weights=weights, limit=args.limit, k=args.k,
                    keep_fragment=args.keep_fragment)
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))

    if args.json:
        print(json.dumps(rows, indent=2, allow_nan=False))
    else:
        for pos, row in enumerate(rows, 1):
            title = ascii(row["title"]) if not row["title"].isprintable() else row["title"]
            print(f"{pos:>3}  {row['score']:.6f}  {title}")
            print(f"     {row['url']}")
            print("     " + ", ".join(f"{v['source']!r} #{v['rank']}" for v in row["votes"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
