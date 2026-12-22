// Command datagen generates a deterministic, avalanche-style metrics workload
// for high-cardinality benchmarks and pushes it into GreptimeDB.
//
// Three write modes:
//
//	remote_write : Prometheus remote write (protobuf + snappy) straight into
//	               GreptimeDB, which lands the samples in the metric engine
//	               (one logical table per metric, one shared physical table).
//	expose       : serve a Prometheus /metrics endpoint that an OpenTelemetry
//	               Collector scrapes every interval and forwards via OTLP/HTTP,
//	               reproducing the pipeline of the PhoenixAI article.
//	clickhouse   : one JSON row per sample (JSONEachRow) gzipped into
//	               ClickHouse's HTTP insert endpoint, i.e. the native bulk-load
//	               path for the comparison backend.
//
// The series space is fully deterministic: index i decodes into
// (metric, pod, series_id), so any shard can be recomputed exactly and a
// scrape or remote-write request only needs an index range. That also means
// several generator processes can split one series space without coordinating.
package main

import (
	"bufio"
	"bytes"
	"compress/gzip"
	"context"
	"encoding/binary"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"log"
	"math"
	"net"
	"net/http"
	"os"
	"os/signal"
	"runtime"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"

	"github.com/golang/snappy"
)

// ---------------------------------------------------------------- series space

type space struct {
	pods           int
	seriesPerPod   int
	metrics        int
	podsPerService int
	labelKeys      int
}

func (s *space) total() int { return s.pods * s.seriesPerPod * s.metrics }

// resolve maps a global series index onto (metric index, pod index, series id).
// The layout is metric-major so a contiguous index range covers few metrics,
// which keeps remote-write batches aligned with logical tables.
func (s *space) resolve(i int) (m, pod, sid int) {
	perMetric := s.pods * s.seriesPerPod
	m = i / perMetric
	r := i % perMetric
	return m, r / s.seriesPerPod, r % s.seriesPerPod
}

func (s *space) metricName(m int) string {
	return "avalanche_counter_metric_" + strconv.Itoa(m) + "_0_0_total"
}

func (s *space) serviceFor(pod int) string {
	return "svc-" + strconv.Itoa(pod/s.podsPerService)
}

func (s *space) podName(pod int) string { return "avalanche-" + strconv.Itoa(pod) }

// labelKeyValue returns the value of high-cardinality label label_key_<k>.
// label_key_6 is the selector Q3 filters on: sid%20 == 0 marks ~5% of series
// as failed requests, the same trick the article's Q3 uses.
func (s *space) labelKeyValue(k, pod, sid int) int {
	if k == 6 {
		return sid % 20
	}
	return (pod*7 + sid*13 + k*17) % 1000
}

// ratePerSeries is the deterministic counter slope in requests per second.
func (s *space) ratePerSeries(m, pod, sid int) float64 {
	return 1 + float64((pod*31+sid*17+m*13)%200)/10
}

// valueAt returns the counter value at `elapsed` seconds into the run.
func (s *space) valueAt(m, pod, sid int, elapsed float64) float64 {
	return s.ratePerSeries(m, pod, sid)*elapsed + float64((pod+sid)%7)
}

// ------------------------------------------------------------ protobuf helpers

func appendUvarint(dst []byte, v uint64) []byte {
	var b [binary.MaxVarintLen64]byte
	n := binary.PutUvarint(b[:], v)
	return append(dst, b[:n]...)
}

func appendKey(dst []byte, field int, wireType uint64) []byte {
	return appendUvarint(dst, uint64(field)<<3|wireType)
}

func appendStringField(dst []byte, field int, s string) []byte {
	dst = appendKey(dst, field, 2)
	dst = appendUvarint(dst, uint64(len(s)))
	return append(dst, s...)
}

func appendBytesField(dst []byte, field int, b []byte) []byte {
	dst = appendKey(dst, field, 2)
	dst = appendUvarint(dst, uint64(len(b)))
	return append(dst, b...)
}

func appendDoubleField(dst []byte, field int, v float64) []byte {
	dst = appendKey(dst, field, 1)
	var b [8]byte
	binary.LittleEndian.PutUint64(b[:], math.Float64bits(v))
	return append(dst, b[:]...)
}

func appendInt64Field(dst []byte, field int, v int64) []byte {
	dst = appendKey(dst, field, 0)
	return appendUvarint(dst, uint64(v))
}

// ---------------------------------------------------------------- label layout

// appendLabels writes the labels of one series as repeated TimeSeries.labels:
// __name__ plus 24 labels (pod, service, series_id, cluster, label_key_0..19).
func (sp *space) appendLabels(dst, scratch []byte, m, pod, sid int) ([]byte, []byte) {
	put := func(name, value string) {
		scratch = scratch[:0]
		scratch = appendStringField(scratch, 1, name)
		scratch = appendStringField(scratch, 2, value)
		dst = appendBytesField(dst, 1, scratch)
	}
	put("__name__", sp.metricName(m))
	put("pod", sp.podName(pod))
	put("service", sp.serviceFor(pod))
	put("series_id", strconv.Itoa(sid))
	put("cluster", "prod")
	for k := 0; k < sp.labelKeys; k++ {
		put("label_key_"+strconv.Itoa(k), strconv.Itoa(sp.labelKeyValue(k, pod, sid)))
	}
	return dst, scratch
}

// appendSample writes one Sample message as TimeSeries.samples.
func appendSample(dst, scratch []byte, tsMillis int64, v float64) ([]byte, []byte) {
	scratch = scratch[:0]
	scratch = appendDoubleField(scratch, 1, v)
	scratch = appendInt64Field(scratch, 2, tsMillis)
	return appendBytesField(dst, 2, scratch), scratch
}

// -------------------------------------------------------------------- writers

type stats struct {
	attempted atomic.Int64
	committed atomic.Int64
	failed    atomic.Int64
	inFlight  atomic.Int64
	bytesSent atomic.Int64
}

// shared holds everything that is safe to share between write workers.
type shared struct {
	sp         *space
	urls       []string
	client     *http.Client
	st         *stats
	start      time.Time
	batchBytes int
	errLogged  atomic.Bool
	dumped     atomic.Bool
}

// shardRunner 是一个分片的写入循环，remote_write 与 clickhouse 两种编码各实现一份。
type shardRunner interface {
	runShard(ctx context.Context, from, to int, interval time.Duration)
}

// batcher is the per-goroutine encode/flush state. Each worker owns its own
// buffers: sharing them would let one worker's reset truncate another's batch.
type batcher struct {
	s          *shared
	buf        []byte
	series     []byte
	scratch    []byte
	compressed []byte
}

func newShared(sp *space, urls []string, st *stats, start time.Time, batchBytes int) *shared {
	tr := &http.Transport{
		MaxIdleConns:        512,
		MaxIdleConnsPerHost: 512,
		IdleConnTimeout:     60 * time.Second,
		DisableCompression:  true,
		DialContext: (&net.Dialer{
			Timeout:   5 * time.Second,
			KeepAlive: 30 * time.Second,
		}).DialContext,
	}
	return &shared{
		sp:         sp,
		urls:       urls,
		client:     &http.Client{Transport: tr, Timeout: 60 * time.Second},
		st:         st,
		start:      start,
		batchBytes: batchBytes,
	}
}

func (s *shared) newBatcher() *batcher {
	return &batcher{
		s:       s,
		buf:     make([]byte, 0, s.batchBytes+64*1024),
		series:  make([]byte, 0, 4096),
		scratch: make([]byte, 0, 512),
	}
}

func (s *shared) newCHBatcher() *chBatcher {
	gzBuf := &bytes.Buffer{}
	// BestSpeed：这是吞吐测试，压缩率不是目的；等级固定所以不会返回错误。
	gz, _ := gzip.NewWriterLevel(gzBuf, gzip.BestSpeed)
	return &chBatcher{
		s:      s,
		buf:    make([]byte, 0, s.batchBytes+64*1024),
		gzBuf:  gzBuf,
		gz:     gz,
		tsText: make([]byte, 0, 23),
	}
}

// runShard writes series [from, to) every interval until ctx is cancelled.
func (b *batcher) runShard(ctx context.Context, from, to int, interval time.Duration) {
	ticker := time.NewTicker(interval)
	defer ticker.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
			now := time.Now()
			ts := now.Truncate(interval).UnixMilli()
			elapsed := now.Sub(b.s.start).Seconds()
			b.buf = b.buf[:0]
			nSamples := 0
			for i := from; i < to; i++ {
				m, pod, sid := b.s.sp.resolve(i)
				// One TimeSeries message per series, then wrapped as
				// WriteRequest.timeseries (field 1).
				b.series = b.series[:0]
				b.series, b.scratch = b.s.sp.appendLabels(b.series, b.scratch, m, pod, sid)
				b.series, b.scratch = appendSample(b.series, b.scratch, ts, b.s.sp.valueAt(m, pod, sid, elapsed))
				b.buf = appendBytesField(b.buf, 1, b.series)
				b.s.st.attempted.Add(1)
				nSamples++
				if len(b.buf) >= b.s.batchBytes {
					b.flush(i, nSamples)
					b.buf = b.buf[:0]
					nSamples = 0
				}
			}
			if nSamples > 0 {
				b.flush(to-1, nSamples)
				b.buf = b.buf[:0]
			}
		}
	}
}

// flush snappy-compresses the current batch and POSTs it to one endpoint.
// A batch's series always go to the same endpoint (last index modulo endpoint
// count), mirroring "each series always goes to the same collector".
func (b *batcher) flush(lastIndex, nSamples int) {
	if nSamples == 0 || len(b.buf) == 0 {
		return
	}
	s := b.s
	url := s.urls[lastIndex%len(s.urls)]
	if dumpPath := os.Getenv("DATAGEN_DUMP"); dumpPath != "" && s.dumped.CompareAndSwap(false, true) {
		_ = os.WriteFile(dumpPath, b.buf, 0o644)
	}
	payload := snappy.Encode(b.compressed[:0], b.buf)
	b.compressed = payload

	req, err := http.NewRequest(http.MethodPost, url, bytes.NewReader(payload))
	if err != nil {
		s.st.failed.Add(1)
		return
	}
	req.Header.Set("Content-Type", "application/x-protobuf")
	req.Header.Set("Content-Encoding", "snappy")
	req.Header.Set("X-Prometheus-Remote-Write-Version", "0.1.0")

	s.st.inFlight.Add(1)
	resp, err := s.client.Do(req)
	s.st.inFlight.Add(-1)
	if err != nil {
		s.st.failed.Add(1)
		return
	}
	defer resp.Body.Close()
	if resp.StatusCode/100 == 2 {
		s.st.committed.Add(int64(nSamples))
		s.st.bytesSent.Add(int64(len(payload)))
		return
	}
	s.st.failed.Add(1)
	if s.errLogged.CompareAndSwap(false, true) {
		body, _ := io.ReadAll(io.LimitReader(resp.Body, 1024))
		log.Printf("remote write rejected (%d): %s", resp.StatusCode, string(body))
	}
}

// ------------------------------------------------------------ clickhouse 模式

// chBatcher 把样本编码成 JSONEachRow（一行一个样本），gzip 后 POST 到
// ClickHouse 的 HTTP 插入接口。批大小（-batch-bytes）、worker 分片、每
// interval 一轮的节奏都与 remote_write 完全一致，这样两边的写入压力可比。
type chBatcher struct {
	s      *shared
	buf    []byte
	gzBuf  *bytes.Buffer
	gz     *gzip.Writer
	tsText []byte
}

// runShard writes series [from, to) every interval until ctx is cancelled.
func (b *chBatcher) runShard(ctx context.Context, from, to int, interval time.Duration) {
	ticker := time.NewTicker(interval)
	defer ticker.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
			now := time.Now()
			ts := now.Truncate(interval).UnixMilli()
			elapsed := now.Sub(b.s.start).Seconds()
			// 时间戳写成 UTC 字符串：DateTime64(3) 是无时区的 epoch，
			// 服务端按容器时区解析字符串，容器已钉成 TZ=UTC。
			b.tsText = time.UnixMilli(ts).UTC().AppendFormat(b.tsText[:0], "2006-01-02 15:04:05.000")
			b.buf = b.buf[:0]
			nSamples := 0
			for i := from; i < to; i++ {
				m, pod, sid := b.s.sp.resolve(i)
				b.appendLine(m, pod, sid, b.s.sp.valueAt(m, pod, sid, elapsed))
				b.s.st.attempted.Add(1)
				nSamples++
				if len(b.buf) >= b.s.batchBytes {
					b.flush(i, nSamples)
					b.buf = b.buf[:0]
					nSamples = 0
				}
			}
			if nSamples > 0 {
				b.flush(to-1, nSamples)
				b.buf = b.buf[:0]
			}
		}
	}
}

// appendLine 手写一行 JSON。字段值只有 ASCII、不含引号或反斜杠（pod/service
// 是固定前缀 + 整数，标签值是 0..999），所以不需要走 encoding/json 的转义。
func (b *chBatcher) appendLine(m, pod, sid int, v float64) {
	sp := b.s.sp
	buf := append(b.buf, `{"ts":"`...)
	buf = append(buf, b.tsText...)
	buf = append(buf, `","metric":"`...)
	buf = append(buf, sp.metricName(m)...)
	buf = append(buf, `","pod":"`...)
	buf = append(buf, sp.podName(pod)...)
	buf = append(buf, `","service":"`...)
	buf = append(buf, sp.serviceFor(pod)...)
	buf = append(buf, `","series_id":"`...)
	buf = strconv.AppendInt(buf, int64(sid), 10)
	buf = append(buf, `","cluster":"prod"`...)
	for k := 0; k < sp.labelKeys; k++ {
		buf = append(buf, `,"label_key_`...)
		buf = strconv.AppendInt(buf, int64(k), 10)
		buf = append(buf, `":"`...)
		buf = strconv.AppendInt(buf, int64(sp.labelKeyValue(k, pod, sid)), 10)
		buf = append(buf, '"')
	}
	buf = append(buf, `,"value":`...)
	buf = strconv.AppendFloat(buf, v, 'f', -1, 64)
	buf = append(buf, "}\n"...)
	b.buf = buf
}

// flush gzip 压缩当前批次并 POST 到一个插入端点。分片规则与 remote_write
// 相同：一个批次的末尾序列号取模决定端点。
func (b *chBatcher) flush(lastIndex, nSamples int) {
	if nSamples == 0 || len(b.buf) == 0 {
		return
	}
	s := b.s
	url := s.urls[lastIndex%len(s.urls)]

	b.gzBuf.Reset()
	b.gz.Reset(b.gzBuf)
	if _, err := b.gz.Write(b.buf); err != nil {
		s.st.failed.Add(1)
		return
	}
	if err := b.gz.Close(); err != nil {
		s.st.failed.Add(1)
		return
	}
	payload := b.gzBuf.Bytes()

	req, err := http.NewRequest(http.MethodPost, url, bytes.NewReader(payload))
	if err != nil {
		s.st.failed.Add(1)
		return
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Content-Encoding", "gzip")

	s.st.inFlight.Add(1)
	resp, err := s.client.Do(req)
	s.st.inFlight.Add(-1)
	if err != nil {
		s.st.failed.Add(1)
		return
	}
	defer resp.Body.Close()
	if resp.StatusCode/100 == 2 {
		s.st.committed.Add(int64(nSamples))
		s.st.bytesSent.Add(int64(len(payload)))
		return
	}
	s.st.failed.Add(1)
	if s.errLogged.CompareAndSwap(false, true) {
		body, _ := io.ReadAll(io.LimitReader(resp.Body, 1024))
		log.Printf("clickhouse insert rejected (%d): %s", resp.StatusCode, string(body))
	}
}

// ------------------------------------------------------------------ expose mode

func (sp *space) serveMetrics(addr string, shardIndex, shardCount int, start time.Time) {
	mux := http.NewServeMux()
	mux.HandleFunc("/metrics", func(w http.ResponseWriter, r *http.Request) {
		elapsed := time.Since(start).Seconds()
		w.Header().Set("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
		bw := bufio.NewWriterSize(w, 4<<20)
		defer bw.Flush()
		lastMetric := -1
		var sb strings.Builder
		for i := 0; i < sp.total(); i++ {
			if i%shardCount != shardIndex {
				continue
			}
			m, pod, sid := sp.resolve(i)
			if m != lastMetric {
				fmt.Fprintf(bw, "# TYPE %s counter\n", sp.metricName(m))
				lastMetric = m
			}
			sb.Reset()
			sb.WriteString(sp.metricName(m))
			sb.WriteString(`{pod="`)
			sb.WriteString(sp.podName(pod))
			sb.WriteString(`",service="`)
			sb.WriteString(sp.serviceFor(pod))
			sb.WriteString(`",series_id="`)
			sb.WriteString(strconv.Itoa(sid))
			sb.WriteString(`",cluster="prod"`)
			for k := 0; k < sp.labelKeys; k++ {
				sb.WriteString(`,label_key_`)
				sb.WriteString(strconv.Itoa(k))
				sb.WriteString(`="`)
				sb.WriteString(strconv.Itoa(sp.labelKeyValue(k, pod, sid)))
				sb.WriteString(`"`)
			}
			sb.WriteString("} ")
			sb.WriteString(strconv.FormatFloat(sp.valueAt(m, pod, sid, elapsed), 'f', 1, 64))
			sb.WriteString("\n")
			bw.WriteString(sb.String())
		}
	})
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte("ok\n"))
	})
	srv := &http.Server{Addr: addr, Handler: mux, ReadHeaderTimeout: 10 * time.Second}
	go func() {
		if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			log.Fatalf("expose mode: %v", err)
		}
	}()
	log.Printf("expose mode: serving /metrics on http://%s/metrics (shard %d/%d, %d series)",
		addr, shardIndex, shardCount, sp.total()/shardCount)
}

// ----------------------------------------------------------------------- main

type statLine struct {
	TS        int64   `json:"ts"`
	Elapsed   float64 `json:"elapsed_s"`
	Target    int64   `json:"target_samples_per_s"`
	WindowSPS float64 `json:"window_samples_per_s"`
	CumSPS    float64 `json:"cumulative_samples_per_s"`
	Attempted int64   `json:"attempted"`
	Committed int64   `json:"committed_samples"`
	FailedReq int64   `json:"failed_requests"`
	InFlight  int64   `json:"in_flight_requests"`
	BytesSent int64   `json:"bytes_sent"`
}

func main() {
	var (
		pods         = flag.Int("pods", 250, "number of pods (series groups)")
		seriesPerPod = flag.Int("series-per-pod", 1000, "series per pod per metric")
		metrics      = flag.Int("metrics", 100, "number of counter metrics")
		podsPerSvc   = flag.Int("pods-per-service", 25, "pods per service label value")
		labelKeys    = flag.Int("label-keys", 20, "high-cardinality labels per series")
		interval     = flag.Duration("interval", 15*time.Second, "scrape / flush interval")
		mode         = flag.String("mode", "remote_write", "remote_write | expose | clickhouse")
		rwURLs       = flag.String("remote-write-url", "http://localhost:4000/v1/prometheus/write?db=public&physical_table=greptime_physical_table", "comma separated remote write URLs; sharded by series index")
		chURL        = flag.String("ch-url", "http://localhost:8123/?database=default&query=INSERT%20INTO%20metrics%20FORMAT%20JSONEachRow", "clickhouse mode: comma separated HTTP insert URLs, already URL-encoded and used verbatim; sharded by series index")
		listen       = flag.String("listen", "0.0.0.0:9100", "listen address for expose mode")
		shardIndex   = flag.Int("shard-index", 0, "this generator's shard index (expose mode)")
		shardCount   = flag.Int("shard-count", 1, "total generator shards (expose mode)")
		workers      = flag.Int("workers", 0, "write workers for remote_write mode (0 = NumCPU)")
		batchBytes   = flag.Int("batch-bytes", 4<<20, "target uncompressed batch size for remote write")
		duration     = flag.Duration("duration", 10*time.Minute, "run duration (0 = until SIGINT)")
		statsOut     = flag.String("stats-out", "", "append JSON lines of ingest stats to this file")
		dryRun       = flag.Bool("dry-run", false, "print the series space and exit")
	)
	flag.Parse()
	switch *mode {
	case "remote_write", "expose", "clickhouse":
	default:
		log.Fatalf("unknown -mode %q (remote_write | expose | clickhouse)", *mode)
	}

	sp := &space{pods: *pods, seriesPerPod: *seriesPerPod, metrics: *metrics, podsPerService: *podsPerSvc, labelKeys: *labelKeys}
	total := sp.total()
	target := int64(float64(total) / interval.Seconds())

	log.Printf("series space: %d pods x %d series/pod x %d metrics = %d active series",
		*pods, *seriesPerPod, *metrics, total)
	log.Printf("target: %d series / %s = %d samples/s", total, *interval, target)
	if *dryRun {
		return
	}

	start := time.Now()
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	var st stats
	var statsFile *os.File
	if *statsOut != "" {
		f, err := os.OpenFile(*statsOut, os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0o644)
		if err != nil {
			log.Fatalf("open stats file: %v", err)
		}
		statsFile = f
		defer f.Close()
	}

	if *mode == "expose" {
		sp.serveMetrics(*listen, *shardIndex, *shardCount, start)
		sig := make(chan os.Signal, 1)
		signal.Notify(sig, syscall.SIGINT, syscall.SIGTERM)
		if *duration > 0 {
			select {
			case <-time.After(*duration):
			case <-sig:
			}
		} else {
			<-sig
		}
		log.Printf("expose mode stopped")
		return
	}

	// clickhouse 模式与 remote_write 模式共用同一套 worker 分片与节奏控制，
	// 只有编码方式与端点不同，这样两条链路的写入压力可以直接比较。
	urls := strings.Split(*rwURLs, ",")
	if *mode == "clickhouse" {
		urls = strings.Split(*chURL, ",")
	}
	if *workers <= 0 {
		*workers = runtime.NumCPU()
	}
	sh := newShared(sp, urls, &st, start, *batchBytes)
	newRunner := func() shardRunner { return sh.newBatcher() }
	if *mode == "clickhouse" {
		newRunner = func() shardRunner { return sh.newCHBatcher() }
	}
	log.Printf("%s: %d workers, %d endpoint(s), batch %d bytes", *mode, *workers, len(urls), *batchBytes)

	var wg sync.WaitGroup
	chunk := (total + *workers - 1) / *workers
	started := 0
	for i := 0; i < *workers; i++ {
		from := i * chunk
		to := from + chunk
		if to > total {
			to = total
		}
		if from >= to {
			break
		}
		started++
		wg.Add(1)
		go func(from, to int) {
			defer wg.Done()
			newRunner().runShard(ctx, from, to, *interval)
		}(from, to)
	}
	log.Printf("series distributed over %d shards", started)
	go func() { wg.Wait(); cancel() }()

	go func() {
		var lastCommitted int64
		lastAt := time.Now()
		tk := time.NewTicker(5 * time.Second)
		defer tk.Stop()
		var fileEnc *json.Encoder
		if statsFile != nil {
			fileEnc = json.NewEncoder(statsFile)
		}
		for {
			select {
			case <-ctx.Done():
				return
			case now := <-tk.C:
				c := st.committed.Load()
				win := float64(c-lastCommitted) / now.Sub(lastAt).Seconds()
				lastCommitted, lastAt = c, now
				line := statLine{
					TS: now.Unix(), Elapsed: now.Sub(start).Seconds(), Target: target,
					WindowSPS: win, CumSPS: float64(c) / now.Sub(start).Seconds(),
					Attempted: st.attempted.Load(), Committed: c,
					FailedReq: st.failed.Load(), InFlight: st.inFlight.Load(),
					BytesSent: st.bytesSent.Load(),
				}
				if fileEnc != nil {
					_ = fileEnc.Encode(line)
				}
				log.Printf("committed=%d window=%.0f/s cum=%.0f/s failed=%d inflight=%d",
					c, win, line.CumSPS, line.FailedReq, line.InFlight)
			}
		}
	}()

	if *duration > 0 {
		time.AfterFunc(*duration, cancel)
	}
	sig := make(chan os.Signal, 1)
	signal.Notify(sig, syscall.SIGINT, syscall.SIGTERM)
	select {
	case <-ctx.Done():
	case <-sig:
		cancel()
	}
	time.Sleep(2 * time.Second) // let in-flight flushes land
	log.Printf("done: attempted=%d committed=%d failed_req=%d",
		st.attempted.Load(), st.committed.Load(), st.failed.Load())
	// The 5s ticker stops with the context, so the last batch would never reach
	// the stats file and the run would look 1 interval short. Emit a final
	// record so committed_samples in the file matches what the server got.
	if statsFile != nil {
		c := st.committed.Load()
		elapsed := time.Since(start).Seconds()
		if elapsed <= 0 {
			elapsed = 1
		}
		_ = json.NewEncoder(statsFile).Encode(statLine{
			TS: time.Now().Unix(), Elapsed: elapsed, Target: target,
			CumSPS: float64(c) / elapsed,
			Attempted: st.attempted.Load(), Committed: c,
			FailedReq: st.failed.Load(), BytesSent: st.bytesSent.Load(),
		})
		_ = statsFile.Sync()
	}
}
