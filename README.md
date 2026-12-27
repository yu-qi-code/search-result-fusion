# Search Result Fusion

English · [简体中文](README.zh-CN.md)

Combine search results from several indexes without trying to calibrate their scores. The output explains which lists backed each document and how much each vote contributed. All processing stays local. No search service, keys or third-party packages are required.

## Try it in a minute

Use Python 3.10+ from the repository root.

```sh
python -m rankfusion examples/rankings.json
```

```text
  1  0.032522  Harbor guide
     https://port.example/guide
     'index' #1, 'catalog' #2
  2  0.016393  Tide tables
     https://coast.example/tides
     'catalog' #1
  3  0.016129  Ferry schedule
     https://port.example/ferry?season=winter
     'index' #2
```

The harbor guide appears twice in the catalog and once in the index. Only the best position in each list counts. Its score is 1/61 + 1/62. A second mention in one list cannot inflate the score.

Try emphasizing the first result from the catalog. Tide tables now wins with a score of 3.

```sh
python -m rankfusion examples/rankings.json --k 0 --weight catalog 3 --limit 1
python -m rankfusion - --json < examples/rankings.json
```

## Input and output

Use one UTF-8 JSON object. Each key names a source. Its array runs from best to worst. Each object needs an HTTP(S) URL and may have a string title. Extra fields are ignored. Empty lists are fine. See [the sample](examples/rankings.json).

```python
from rankfusion import fuse

lists = {
    "manual": [{"url": "https://docs.example/start", "title": "Getting started"}],
    "index": [{"url": "https://docs.example/start#install"}],
}
first = fuse(lists, weights={"manual": 1.5}, limit=1)[0]
assert len(first["votes"]) == 2
print(first["url"], first["score"])
```

The Python API and `--json` return a list of documents. Each has a normalized URL, a title, a numeric score and a list of votes. Each vote contains its source, original rank, original URL, title and contribution. Treat reports as sensitive if the inputs contain private URLs. The program never fetches them. It does not sanitize URLs for sharing.

## Ranking rules

- **Weighted reciprocal rank fusion** adds `weight / (k + rank)` for each contributing source. Positions start at 1 and include duplicate slots. Default weight is 1. Repeat `--weight SOURCE VALUE` for different sources. Values must be positive and at most 1e12.
- **Offset** defaults to 60. Smaller values give early positions more influence. Use an integer from 0 to 1,000,000,000.
- **Ties** favor the best original rank, then the normalized URL in lexical order. The first nonempty title by position and source name is displayed. Apply `--limit` after ranking.
- **Document identity** lowercases the host and scheme, strips default ports, gives an empty path a slash and drops fragments and common tracking fields (`utm_*`, `fbclid`, `gclid`). Use `--keep-fragment` for hash-based routes. Schemes, subdomains, path case, trailing slashes on nonempty paths, query order and repeated parameters stay distinct.
- **Limits** include no page-content comparison, URL resolution or source verification. Correlated lists can overstate consensus. Deduplication can merge distinct anchors. Review the original votes when it matters.

Exit code 0 indicates success. Invalid inputs or arguments produce a diagnostic and exit code 2. In Python, invalid ranks or settings raise `ValueError`.

## Development

```sh
python -B -m unittest discover -s tests -v
python -m rankfusion --help
```

[MIT License](LICENSE)
