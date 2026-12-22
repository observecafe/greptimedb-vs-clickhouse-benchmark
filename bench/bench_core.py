"""Shared helpers: GreptimeDB HTTP client, config loading, latency statistics.

Deliberately dependency free (stdlib only) - a benchmark harness that needs a
virtualenv is a benchmark harness people do not run.
"""

import json
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request


class GreptimeError(RuntimeError):
    pass


class Client:
    def __init__(self, base, db="public", timeout=300):
        self.base = base.rstrip("/")
        self.db = db
        self.timeout = timeout

    # -- SQL ---------------------------------------------------------------
    def sql(self, query, timeout=None):
        """Run one SQL statement, return (rows, wall_seconds)."""
        url = f"{self.base}/v1/sql?db={urllib.parse.quote(self.db)}"
        body = urllib.parse.urlencode({"sql": query}).encode()
        t0 = time.perf_counter()
        raw = self._post(url, body, timeout or self.timeout)
        wall = time.perf_counter() - t0
        payload = json.loads(raw)
        if payload.get("code", 0) != 0:
            raise GreptimeError(f"SQL failed: {payload.get('error')}")
        out = payload.get("output") or []
        rows = out[0]["records"]["rows"] if out and "records" in out[0] else []
        return rows, wall

    def sql_one(self, query, timeout=None):
        rows, _ = self.sql(query, timeout)
        return rows[0][0] if rows else None

    # -- PromQL ------------------------------------------------------------
    def promql_range(self, query, start, end, step, timeout=None, params=None):
        """Run one PromQL range query, return (series_count, wall_seconds).

        `params` adds per-request engine switches, e.g.
        {"experimental_narthex": "true"} selects the native PromQL engine in
        v1.4 (docs: user-guide/query-data/promql → 原生 PromQL).
        """
        q = {"query": query, "start": int(start), "end": int(end), "step": str(step), "db": self.db}
        if params:
            q.update(params)
        url = f"{self.base}/v1/prometheus/api/v1/query_range?{urllib.parse.urlencode(q)}"
        t0 = time.perf_counter()
        payload = json.loads(self._get(url, timeout or self.timeout))
        wall = time.perf_counter() - t0
        if payload.get("status") != "success":
            raise GreptimeError(f"PromQL failed: {payload.get('error')}")
        data = payload.get("data") or {}
        result = data.get("result") or []
        if result and "values" in result[0]:
            points = sum(len(r["values"]) for r in result)
        else:
            points = len(result)
        return points, wall

    # -- low level ---------------------------------------------------------
    def _post(self, url, body, timeout):
        req = urllib.request.Request(url, data=body, method="POST")
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
        return self._read(req, timeout)

    def _get(self, url, timeout):
        return self._read(urllib.request.Request(url), timeout)

    @staticmethod
    def _read(req, timeout):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:  # surface the server's message
            detail = exc.read()[:400].decode("utf-8", "replace")
            raise GreptimeError(f"HTTP {exc.code}: {detail}") from exc


def load_config(path):
    with open(path) as fh:
        return json.load(fh)


def backend_cfg(cfg, name):
    """取某个后端的连接配置，兼容没有 backends 列表的旧配置。"""
    for backend in cfg.get("backends") or []:
        if backend["name"] == name:
            return backend
    if name == "greptime":
        legacy = cfg.get("greptime") or {}
        return {
            "name": "greptime",
            "type": "greptime",
            "http": legacy.get("http", "http://localhost:4000"),
            "db": legacy.get("db", "public"),
        }
    raise KeyError(f"config has no backend {name!r}")


def ingest_cfg(cfg, name):
    """取某个后端的写入配置：新配置挂在 backends[i].ingest 下。"""
    backend = backend_cfg(cfg, name)
    if backend.get("ingest"):
        return backend["ingest"]
    if name == "greptime" and cfg.get("ingest"):
        return cfg["ingest"]
    raise KeyError(f"config has no ingest settings for {name!r}")


def pctl(values, q):
    """Nearest-rank percentile, the same definition the article's medians use."""
    if not values:
        return float("nan")
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    idx = min(len(ordered) - 1, max(0, int(round(q * (len(ordered) - 1)))))
    return ordered[idx]


def summarise(values):
    return {
        "n": len(values),
        "p50": pctl(values, 0.50),
        "p95": pctl(values, 0.95),
        "min": min(values) if values else float("nan"),
        "max": max(values) if values else float("nan"),
        "mean": statistics.fmean(values) if values else float("nan"),
    }
