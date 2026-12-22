var D = {"scopes":["1","1k","25k","100k","250k"],"q1g":[26.0,605.0,945.0,3083.0,3120.0],"q1c":[42.0,170.0,392.0,729.0,578.0],"q1g5":[14.0,194.0,799.0,3031.0,2926.0],"q1c5":[34.0,165.0,251.0,432.0,414.0],"famCats":["q1 @250k","q2 @100k","q2 @250k","q3 @250k"],"famG":[3120.0,3049.0,3249.0,3081.0],"famC":[578.0,605.0,591.0,735.0],"concLevels":["1","8","32","128"],"concG":[46.0,355.0,1221.0,18817.0],"concC":[180.0,1250.0,3008.0,11105.0],"conc250Levels":["1","4"],"conc250G":[920.0,2190.0],"conc250C":[739.0,1633.0],"rateG":[[2,66667],[3,66667],[4,66667],[5,66667],[6,66667],[7,66667],[8,61669],[9,71665],[10,66667],[11,66667],[12,66667],[13,66667],[14,66667],[15,66667],[16,66667],[17,66667],[18,66667],[19,66667],[20,66667],[21,66667],[22,66667],[23,66667],[24,66667],[25,66667],[26,66667],[27,66667],[28,66667],[29,66667],[30,66667],[31,66667],[32,66667],[33,66667],[34,66667],[35,66667],[36,66667],[37,66667],[38,66667],[39,66667],[40,66667],[41,66667],[42,66667],[43,66667],[44,66667],[45,66667],[46,66667],[47,66667],[48,66667],[49,66667],[50,66667],[51,66667],[52,66667],[53,66667],[54,66667],[55,66667],[56,66667],[57,66667],[58,66667],[59,66667],[60,66666]],"rateC":[[2,51141],[3,42989],[4,42120],[5,39456],[6,38623],[7,41966],[8,37581],[9,33379],[10,33315],[11,40190],[12,38714],[13,31377],[14,39130],[15,24847],[16,24184],[17,36794],[18,49112],[19,42781],[20,53578],[21,47083],[22,44619],[23,55659],[24,61841],[25,64892],[26,74177],[27,64510],[28,68950],[29,66793],[30,70533],[31,63307],[32,57788],[33,62591],[34,65652],[35,59176],[36,56857],[37,63695],[38,77426],[39,66667],[40,66667],[41,61922],[42,67455],[43,63088],[44,71360],[45,63496],[46,69077],[47,60705],[48,64964],[49,66513],[50,65525],[51,63596],[52,63207],[53,66766],[54,61358],[55,66006],[56,63696],[57,63949],[58,65771],[59,66694],[60,72509]]};

(function () {
  var st = getComputedStyle(document.documentElement);
  var accent = st.getPropertyValue('--accent').trim();   // GreptimeDB
  var accent2 = st.getPropertyValue('--accent2').trim(); // ClickHouse
  var ink = st.getPropertyValue('--ink').trim();
  var muted = st.getPropertyValue('--muted').trim();
  var rule = st.getPropertyValue('--rule').trim();
  var MONO = "'JetBrains Mono', ui-monospace, monospace";

  function base(o) {
    return Object.assign({
      animation: false,
      textStyle: { fontFamily: MONO, color: muted, fontSize: 11 },
      tooltip: { appendToBody: true, backgroundColor: ink, borderWidth: 0,
        textStyle: { color: '#fff', fontFamily: MONO, fontSize: 11 },
        extraCssText: 'border-radius:3px;padding:8px 10px;' },
      grid: { left: 62, right: 22, top: 46, bottom: 42 }
    }, o);
  }
  function ax(e) {
    return Object.assign({
      axisLine: { lineStyle: { color: rule } }, axisTick: { show: false },
      axisLabel: { color: muted, fontFamily: MONO, fontSize: 10 },
      splitLine: { lineStyle: { color: rule, type: 'dashed' } }
    }, e);
  }
  function legend(d) {
    return { data: d, right: 6, top: 4, itemWidth: 14, itemHeight: 2,
      textStyle: { color: muted, fontFamily: MONO, fontSize: 10 } };
  }
  var G = 'GreptimeDB 1.4.0-beta.2', C = 'ClickHouse 26.12';

  // 1. 写入速率
  var w = echarts.init(document.getElementById('chart-write'), null, { renderer: 'svg' });
  w.setOption(base({
    legend: legend([G, C]),
    tooltip: Object.assign({}, base({}).tooltip, { trigger: 'axis',
      formatter: function (ps) {
        var s = '第 ' + ps[0].axisValue + ' 分钟';
        ps.forEach(function (p) { s += '<br/>' + p.seriesName + '  ' + Number(p.value[1] || 0).toLocaleString() + ' /s'; });
        return s;
      } }),
    xAxis: ax({ type: 'value', min: 1, max: 60, splitLine: { show: false } }),
    yAxis: ax({ type: 'value', min: 0, max: 80000,
      axisLabel: { color: muted, fontFamily: MONO, fontSize: 10, formatter: function (v) { return (v / 1000) + 'k'; } } }),
    series: [
      { name: G, type: 'line', data: D.rateG, showSymbol: false, lineStyle: { color: accent, width: 2 },
        markLine: { silent: true, symbol: 'none', lineStyle: { color: muted, type: 'dotted', width: 1 },
          data: [{ yAxis: 66667, label: { formatter: '目标 66.7k/s', color: muted, fontFamily: MONO, fontSize: 9, position: 'insideEndTop' } }] } },
      { name: C, type: 'line', data: D.rateC, showSymbol: false, lineStyle: { color: accent2, width: 2 } }
    ]
  }));
  window.addEventListener('resize', function () { w.resize(); });

  // 2. 单查询延迟 vs 序列范围（对数轴）
  var l = echarts.init(document.getElementById('chart-scope'), null, { renderer: 'svg' });
  function bar(name, data, color, dashed) {
    return { name: name, type: 'bar', data: data, barMaxWidth: 26,
      itemStyle: { color: color, opacity: dashed ? 0.45 : 0.9 },
      label: { show: true, position: 'top', fontFamily: MONO, fontSize: 9, color: muted,
        formatter: function (p) { return p.value >= 1000 ? (p.value / 1000).toFixed(2) + 's' : p.value + 'ms'; } } };
  }
  l.setOption(base({
    legend: legend([G, C]),
    tooltip: Object.assign({}, base({}).tooltip, { trigger: 'axis',
      formatter: function (ps) {
        var s = ps[0].axisValue + ' 序列';
        ps.forEach(function (p) { s += '<br/>' + p.seriesName + '  ' + Number(p.value).toLocaleString() + ' ms'; });
        return s;
      } }),
    xAxis: ax({ type: 'category', data: D.scopes, splitLine: { show: false },
      axisLabel: { color: muted, fontFamily: MONO, fontSize: 10, formatter: function (v) { return v + ' 序列'; } } }),
    yAxis: ax({ type: 'log', min: 10, max: 10000,
      axisLabel: { color: muted, fontFamily: MONO, fontSize: 10, formatter: function (v) { return v >= 1000 ? (v / 1000) + 's' : v + 'ms'; } } }),
    series: [bar(G, D.q1g, accent), bar(C, D.q1c, accent2)]
  }));
  window.addEventListener('resize', function () { l.resize(); });

  // 3. 三个 PromQL 用例 @ 大范围
  var f = echarts.init(document.getElementById('chart-family'), null, { renderer: 'svg' });
  f.setOption(base({
    legend: legend([G, C]),
    tooltip: Object.assign({}, base({}).tooltip, { trigger: 'axis',
      formatter: function (ps) {
        var s = ps[0].axisValue;
        ps.forEach(function (p) { s += '<br/>' + p.seriesName + '  ' + Number(p.value).toLocaleString() + ' ms'; });
        return s;
      } }),
    xAxis: ax({ type: 'category', data: D.famCats, splitLine: { show: false } }),
    yAxis: ax({ type: 'value', min: 0,
      axisLabel: { color: muted, fontFamily: MONO, fontSize: 10, formatter: function (v) { return (v / 1000) + 's'; } } }),
    series: [bar(G, D.famG, accent), bar(C, D.famC, accent2)]
  }));
  window.addEventListener('resize', function () { f.resize(); });

  // 4. 并发：每请求 p50
  var k = echarts.init(document.getElementById('chart-conc'), null, { renderer: 'svg' });
  k.setOption(base({
    legend: legend([G, C]),
    tooltip: Object.assign({}, base({}).tooltip, { trigger: 'axis',
      formatter: function (ps) {
        var s = ps[0].axisValue + ' 路并发';
        ps.forEach(function (p) { s += '<br/>' + p.seriesName + '  p50 ' + Number(p.value).toLocaleString() + ' ms'; });
        return s;
      } }),
    xAxis: ax({ type: 'category', data: D.concLevels, splitLine: { show: false },
      axisLabel: { color: muted, fontFamily: MONO, fontSize: 10, formatter: function (v) { return v + ' 路'; } } }),
    yAxis: ax({ type: 'log', min: 10, max: 100000,
      axisLabel: { color: muted, fontFamily: MONO, fontSize: 10, formatter: function (v) { return v >= 1000 ? (v / 1000) + 's' : v + 'ms'; } } }),
    series: [
      { name: G, type: 'line', data: D.concG, symbol: 'circle', symbolSize: 5,
        lineStyle: { color: accent, width: 2 }, itemStyle: { color: accent },
        label: { show: true, position: 'top', fontFamily: MONO, fontSize: 9, color: muted,
          formatter: function (p) { return p.value >= 1000 ? (p.value / 1000).toFixed(1) + 's' : p.value + 'ms'; } } },
      { name: C, type: 'line', data: D.concC, symbol: 'circle', symbolSize: 5,
        lineStyle: { color: accent2, width: 2 }, itemStyle: { color: accent2 },
        label: { show: true, position: 'bottom', fontFamily: MONO, fontSize: 9, color: muted,
          formatter: function (p) { return p.value >= 1000 ? (p.value / 1000).toFixed(1) + 's' : p.value + 'ms'; } } }
    ]
  }));
  window.addEventListener('resize', function () { k.resize(); });
})();
