"""ClickHouse HTTP 客户端：PromQL（Prometheus HTTP API）+ SQL 辅助。

为什么单独一份而不是复用 bench_core.Client：

  * GreptimeDB 走 `POST /v1/sql` + {"output": [...]} 信封，ClickHouse 走
    `POST /?database=` + 原生结果格式，两边的解析和错误信息都不一样；
  * 查询路径虽然都是 Prometheus API，但前缀不同：ClickHouse 是
    `/prometheus/api/v1/...`（由 config.d 的 http_handlers 挂出），
    GreptimeDB 是 `/v1/prometheus/api/v1/...`。

计时口径与 bench_core 一致：从发请求到读完响应体的墙钟时间。
仍然只依赖标准库。
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request


class ClickHouseError(RuntimeError):
    pass


class ClickHouseClient:
    def __init__(self, base="http://localhost:8123", db="default", timeout=300,
                 promql_base=None):
        self.base = base.rstrip("/")
        self.db = db
        self.timeout = timeout
        # Prometheus API 前缀可覆盖：默认按 26.12 的自托管配置挂在主端口。
        self.promql_base = (promql_base or f"{self.base}/prometheus/api/v1").rstrip("/")

    # -- PromQL（Prometheus HTTP API）--------------------------------------
    def promql_range(self, query, start, end, step, timeout=None, params=None):
        """执行一次 range query，返回 (数据点数, 墙钟秒数)。

        与 bench_core.Client.promql_range 同签名、同返回口径，所以
        run_queries.py 可以用同一段代码打两个后端。
        """
        q = {"query": query, "start": int(start), "end": int(end), "step": str(step)}
        if params:
            q.update(params)
        url = f"{self.promql_base}/query_range?{urllib.parse.urlencode(q)}"
        t0 = time.perf_counter()
        payload = json.loads(self._get(url, timeout or self.timeout))
        wall = time.perf_counter() - t0
        if payload.get("status") != "success":
            raise ClickHouseError(f"PromQL failed: {payload.get('error')}")
        data = payload.get("data") or {}
        result = data.get("result") or []
        if result and "values" in result[0]:
            points = sum(len(r["values"]) for r in result)
        else:
            points = len(result)
        return points, wall

    def promql_instant(self, query, at, timeout=None, params=None):
        """instant query，用于冒烟验证表达式本身能不能解析。"""
        q = {"query": query, "time": int(at)}
        if params:
            q.update(params)
        url = f"{self.promql_base}/query?{urllib.parse.urlencode(q)}"
        payload = json.loads(self._get(url, timeout or self.timeout))
        if payload.get("status") != "success":
            raise ClickHouseError(f"PromQL failed: {payload.get('error')}")
        return payload.get("data") or {}

    # -- 查询（SQL）--------------------------------------------------------
    def query(self, sql, timeout=None):
        """执行一条查询，返回 (行列表, 墙钟秒数)。行是值组成的列表。"""
        payload, wall = self._json(sql, timeout or self.timeout)
        return payload.get("data") or [], wall

    def sql_one(self, sql, timeout=None):
        rows, _ = self.query(sql, timeout)
        return rows[0][0] if rows and rows[0] else None

    def query_text(self, sql, timeout=None):
        """执行一条查询并返回原始文本结果（TabSeparated），用于打印表结构。"""
        return self._post(sql, {}, timeout or self.timeout).decode("utf-8", "replace")

    # -- 非查询语句 --------------------------------------------------------
    def execute(self, sql, timeout=None):
        """执行 DDL / OPTIMIZE 一类没有结果集的语句，返回墙钟秒数。"""
        t0 = time.perf_counter()
        self._post(sql, {}, timeout or self.timeout)
        return time.perf_counter() - t0

    def ping(self, timeout=5):
        body = self._post("SELECT 1", {}, timeout)
        return body.strip() == b"1"

    # -- 低层 --------------------------------------------------------------
    def _json(self, sql, timeout):
        params = {"default_format": "JSONCompact"}
        t0 = time.perf_counter()
        raw = self._post(sql, params, timeout)
        wall = time.perf_counter() - t0
        return json.loads(raw), wall

    def _post(self, sql, params, timeout):
        query = {"database": self.db}
        query.update(params)
        url = f"{self.base}/?{urllib.parse.urlencode(query)}"
        req = urllib.request.Request(url, data=sql.encode(), method="POST")
        req.add_header("Content-Type", "text/plain; charset=utf-8")
        return self._read(req, timeout)

    def _get(self, url, timeout):
        return self._read(urllib.request.Request(url), timeout)

    @staticmethod
    def _read(req, timeout):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:  # 把服务端的报错原样抛出来
            detail = exc.read()[:500].decode("utf-8", "replace").strip()
            raise ClickHouseError(f"HTTP {exc.code}: {detail}") from exc


def split_statements(text):
    """把 SQL 文件拆成单条语句：注释去掉、按分号切、空语句丢弃。

    ClickHouse 的 HTTP 接口默认只收一条语句，所以建表脚本要自己拆。
    """
    kept = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        if "--" in line:  # 行尾注释
            line = line.split("--", 1)[0]
        kept.append(line)
    return [stmt.strip() for stmt in "\n".join(kept).split(";") if stmt.strip()]
