import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from rankfusion import canonical_url, fuse, main


def hit(path, title=""):
    return {"url": "https://docs.example/" + path, "title": title}


class CanonicalizationTests(unittest.TestCase):
    def test_tracking(self):
        self.assertEqual(
            canonical_url("HTTPS://EXAMPLE.COM:443?t=2&UTM_id=A&gclid=a&%66bclid=b#intro"),
            "https://example.com/?t=2",
        )

    def test_preserves_repeated_parameters_and_encoding(self):
        url = "http://site.example:8080/a?tag=B&tag=A&q=a%20b&empty="
        self.assertEqual(canonical_url(url), url)

    def test_distinct_paths_schemes_and_subdomains(self):
        urls = ["http://x.example", "https://x.example", "http://www.x.example",
                "http://x.example/a", "http://x.example/a/"]
        self.assertEqual(len({canonical_url(u) for u in urls}), len(urls))

    def test_ipv6(self):
        self.assertEqual(canonical_url("http://[2001:db8::1]:80"), "http://[2001:db8::1]/")

    def test_malformed_percent_escapes(self):
        for tail in ("%", "%d", "%xx", "a?x=%fg", "a#%g1"):
            with self.subTest(tail=tail), self.assertRaises(ValueError):
                canonical_url("https://site.example/" + tail)
        self.assertEqual(canonical_url("https://site.example/%25"), "https://site.example/%25")

    def test_unsafe_or_malformed(self):
        for url in ("http://u@x.example", "file:///a", "/b", "https://a:bad",
                    "https://foo\n.example", "https://a\\b", 42):
            with self.subTest(url=url), self.assertRaises(ValueError):
                canonical_url(url)


class RankTests(unittest.TestCase):
    def test_consensus_and_duplicate(self):
        rows = fuse({"a": [hit("a"), hit("b"), hit("b#x")], "b": [hit("b", "Best")]})
        self.assertEqual(rows[0]["title"], "Best")
        self.assertAlmostEqual(rows[0]["score"], 1 / 62 + 1 / 61)
        self.assertEqual([v["source"] for v in rows[0]["votes"]], ["b", "a"])

    def test_raw_positions_and_evidence(self):
        rows = fuse({"a": [hit("a#start"), hit("a#end"), hit("b")]})
        self.assertEqual(rows[0]["votes"][0]["url"], hit("a#start")["url"])
        self.assertEqual(rows[1]["votes"][0]["rank"], 3)

    def test_ties_are_independent_of_mapping_order(self):
        a = {"x": [hit("z")], "y": [hit("a")]}
        self.assertEqual(fuse(a), fuse(dict(reversed(list(a.items())))))
        self.assertEqual(fuse(a, limit=1)[0]["url"], hit("a")["url"])

    def test_weights_change_winner(self):
        sources = {"x": [hit("a"), hit("b")], "y": [hit("b")]}
        self.assertEqual(fuse(sources, k=0, weights={"x": 3})[0]["url"], hit("a")["url"])

    def test_keep_hash_routes(self):
        self.assertEqual(len(fuse({"a": [hit("#/a"), hit("#/b")]}, keep_fragment=True)), 2)

    def test_empty_list(self):
        self.assertEqual(fuse({"empty": []}), [])

    def test_rejects_bad_options(self):
        for opts in ({"k": -1}, {"k": True}, {"limit": 0}, {"weights": {"x": 1}},
                     {"weights": {"a": float("nan")}}, {"weights": {"a": -1}}):
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                fuse({"a": []}, **opts)

    def test_rejects_bad_shape(self):
        for obj in ({}, [], {"a": {}}, {"a": [1]}, {"a": [{}]}, {"": [hit("x")]}):
            with self.subTest(obj=obj), self.assertRaises(ValueError):
                fuse(obj)


class CommandTests(unittest.TestCase):
    def test_stdin_json(self):
        out = io.StringIO()
        with patch("sys.stdin", io.StringIO(json.dumps({"a": [hit("one")]}))), redirect_stdout(out):
            self.assertEqual(main(["-", "--json", "--weight", "a", "2"]), 0)
        self.assertEqual(json.loads(out.getvalue())[0]["score"], 2 / 61)

    def test_duplicate_key_and_bad_url(self):
        for data in ('{"a": [], "a": []}', '{"a": [{"url":"https://who@site.example"}]}'):
            err = io.StringIO()
            with patch("sys.stdin", io.StringIO(data)), redirect_stderr(err), self.assertRaises(SystemExit) as e:
                main(["-"])
            self.assertEqual(e.exception.code, 2)
            self.assertNotIn("who@", err.getvalue())


if __name__ == "__main__":
    unittest.main()
