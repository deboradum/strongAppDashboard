/* Strong Training Analytics Dashboard - Client Engine */
(function () {
  "use strict";

  const DATA = window.DASHBOARD_DATA;
  const EX_NAMES = DATA.exercises;
  const EX_SPECS = DATA.exSpecs;
  const SESSIONS = DATA.sessions;
  const CONFIG = DATA.config;
  const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const WEEKDAYS_FULL = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

  const COV_BY_YEAR = Object.fromEntries((DATA.audit.coverage_by_year || []).map((c) => [c.year, c]));
  const DEFAULT_STR_EXERCISE = (() => {
    const counts = {};
    for (const s of SESSIONS) {
      for (const row of s.sets) {
        const ex = EX_NAMES[row[0]];
        const sp = EX_SPECS[ex];
        if (sp && sp.modality === "weighted_resistance" && row[2] > 0) {
          counts[ex] = (counts[ex] || 0) + 1;
        }
      }
    }
    const top = Object.entries(counts).sort((a, b) => b[1] - a[1])[0];
    return top ? top[0] : (EX_NAMES[0] || "");
  })();

  const TOTAL_SPAN_DAYS = DATA.meta.minDate && DATA.meta.maxDate
    ? Math.max(1, Math.round((new Date(DATA.meta.maxDate + "T00:00:00Z") - new Date(DATA.meta.minDate + "T00:00:00Z")) / 86400000))
    : 0;
  const SHIFT_HALF_DAYS = Math.min(364, Math.max(30, Math.floor(TOTAL_SPAN_DAYS / 2)));
  const DEFAULT_A_END = DATA.meta.minDate ? new Date(new Date(DATA.meta.minDate + "T00:00:00Z").getTime() + SHIFT_HALF_DAYS * 86400000).toISOString().slice(0, 10) : "";
  const DEFAULT_B_START = DATA.meta.maxDate ? new Date(new Date(DATA.meta.maxDate + "T00:00:00Z").getTime() - SHIFT_HALF_DAYS * 86400000).toISOString().slice(0, 10) : "";

  const state = {
    activeTab: "overview",
    preset: "all",
    dateStart: DATA.meta.minDate,
    dateEnd: DATA.meta.maxDate,
    year: "all",
    category: "all",
    muscle: "all",
    exerciseFilter: "",
    unit: DATA.meta.defaultWeightUnit || "kg",
    maxDurMin: DATA.meta.defaultMaxDurMin || 180,
    minDurMin: DATA.meta.defaultMinDurMin || 1,
    secondaryWeight: DATA.meta.defaultSecondaryWeight || 0.5,
    epleyMaxReps: DATA.meta.defaultEpleyMaxReps || 12,
    prMinReps: DATA.meta.defaultPrMinReps || 1,

    // Section-local controls
    ovActivityGran: "monthly",
    ovActivityMetric: "sessions",
    ovActivitySmooth: false,
    ovHeatmapMetric: "sessions",

    calDowMode: "sessions",
    calMatrixMetric: "days",
    calMatrixRel: false,
    calMonth: DATA.meta.maxDate.slice(0, 7),
    calRhythmMode: "years",

    musIncludeSecondary: false,
    musRelMode: false,
    musSvgMode: "total",
    musTimeGran: "monthly",
    musShiftMode: "12m",
    musShiftCustomAStart: DATA.meta.minDate,
    musShiftCustomAEnd: DEFAULT_A_END,
    musShiftCustomBStart: DEFAULT_B_START,
    musShiftCustomBEnd: DATA.meta.maxDate,

    strExercise: DEFAULT_STR_EXERCISE,
    strMetric: "max_e1rm",
    strSmooth: 0,
    strTargetWeight: 80,
    strPrMetricFilter: "all",

    patSplitRel: true,
    patRepRel: true,
    patYearFocus: String(DATA.meta.maxDate.slice(0, 4)),
    patGapIndex: 0,

    expSearch: "",
    expSortCol: "id",
    expSortDir: "desc",
    expPage: 1,
    expPageSize: 25,
    expDurFilter: "all",
  };

  // --- Utilities ---
  function fmtNum(v, dec = 0) {
    if (v === null || v === undefined || Number.isNaN(v)) return "—";
    return Number(v).toLocaleString("en-US", {
      minimumFractionDigits: dec,
      maximumFractionDigits: dec,
    });
  }

  function fmtDateShort(d) {
    return d || "—";
  }

  function esc(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function addDays(isoDate, delta) {
    const dt = new Date(isoDate + "T00:00:00Z");
    dt.setUTCDate(dt.getUTCDate() + delta);
    return dt.toISOString().slice(0, 10);
  }

  function diffDays(isoA, isoB) {
    const a = new Date(isoA + "T00:00:00Z");
    const b = new Date(isoB + "T00:00:00Z");
    return Math.round((b - a) / 86400000);
  }

  function isoWeekKey(isoDate) {
    const d = new Date(isoDate + "T00:00:00Z");
    const dayNum = d.getUTCDay() || 7;
    d.setUTCDate(d.getUTCDate() + 4 - dayNum);
    const yearStart = new Date(Date.UTC(d.getUTCFullYear(), 0, 1));
    const wk = Math.ceil(((d - yearStart) / 86400000 + 1) / 7);
    return `${d.getUTCFullYear()}-W${String(wk).padStart(2, "0")}`;
  }

  function epley1RM(weight, reps) {
    if (weight <= 0 || reps <= 0) return 0;
    if (reps === 1) return weight;
    return weight * (1 + reps / 30);
  }

  function repBucket(reps) {
    if (reps <= 0) return null;
    if (reps <= 5) return "1-5";
    if (reps <= 8) return "6-8";
    if (reps <= 12) return "9-12";
    if (reps <= 20) return "13-20";
    return "21+";
  }

  function isDurValid(s) {
    return s.dMin >= state.minDurMin && s.dMin <= state.maxDurMin;
  }

  function sessionSetsInfo(s) {
    const res = [];
    const timed = [];
    const cardio = [];
    const exercises = [];
    const exSeen = new Set();
    let tonnage = 0;
    let totalReps = 0;
    const muscleDirect = {};

    for (const row of s.sets) {
      const ex = EX_NAMES[row[0]];
      const spec = EX_SPECS[ex];
      if (!spec || spec.modality === "non_exercise") continue;
      if (!exSeen.has(ex)) {
        exSeen.add(ex);
        exercises.push(ex);
      }
      const w = row[2];
      const r = row[3];
      const sec = row[5];
      const isRes = spec.modality === "weighted_resistance" || spec.modality === "weighted_bodyweight" || spec.modality === "bodyweight";
      if (isRes && r > 0) {
        res.push({ ex, spec, setOrder: row[1], w, r, sec, dist: row[6], note: row[7] });
        totalReps += r;
        if (w > 0) tonnage += w * r;
        for (const [m, share] of Object.entries(spec.primary)) {
          muscleDirect[m] = (muscleDirect[m] || 0) + share;
        }
      } else if (spec.modality === "timed_hold" && (sec > 0 || w > 0)) {
        timed.push({ ex, spec, setOrder: row[1], w, r, sec, dist: row[6], note: row[7] });
      } else if (spec.modality === "cardio" && (sec > 0 || row[6] > 0 || r > 0)) {
        cardio.push({ ex, spec, setOrder: row[1], w, r, sec, dist: row[6], note: row[7] });
      }
    }

    return { res, timed, cardio, exercises, tonnage, totalReps, muscleDirect };
  }

  // Pre-hydrate lightweight parsed helpers onto SESSIONS once
  for (const s of SESSIONS) {
    s._info = sessionSetsInfo(s);
    s._hasActivity = s._info.res.length + s._info.timed.length + s._info.cardio.length > 0;
  }

  function sessionMatchesNonDateFilters(s) {
    if (state.year !== "all" && String(s.y) !== state.year) return false;
    if (state.category !== "all" && s.cat !== state.category) return false;
    if (state.muscle !== "all") {
      const val = s._info.muscleDirect[state.muscle] || 0;
      if (val <= 0) return false;
    }
    if (state.exerciseFilter.trim()) {
      const q = state.exerciseFilter.trim().toLowerCase();
      if (!s._info.exercises.some((e) => e.toLowerCase().includes(q))) return false;
    }
    return true;
  }

  function getFilteredSessions() {
    return SESSIONS.filter((s) => {
      if (s.d < state.dateStart || s.d > state.dateEnd) return false;
      return sessionMatchesNonDateFilters(s);
    });
  }

  // --- PR Engine (matches Python detect_all_prs) ---
  function computeAllPrEvents() {
    const baselines = {};
    const bests = {};
    const events = [];

    for (const s of SESSIONS) {
      const byEx = new Map();
      for (const row of s.sets) {
        const ex = EX_NAMES[row[0]];
        const spec = EX_SPECS[ex];
        if (!spec || spec.modality === "non_exercise" || spec.modality === "rating") continue;
        if (!byEx.has(ex)) byEx.set(ex, []);
        byEx.get(ex).push({ ex, spec, w: row[2], r: row[3], sec: row[5] });
      }

      for (const [ex, rows] of byEx.entries()) {
        const spec = rows[0].spec;
        const isWRes = spec.modality === "weighted_resistance";
        const isWBW = spec.modality === "weighted_bodyweight";
        const isBW = spec.modality === "bodyweight";
        const isTC = spec.modality === "timed_hold" || spec.modality === "cardio";

        const cands = {};
        if (isWRes || isWBW) {
          const qw = rows.filter((x) => x.w > 0 && x.r >= state.prMinReps);
          if (qw.length) {
            qw.sort((a, b) => b.w - a.w || b.r - a.r);
            cands.weight = { val: qw[0].w, meta: { w: qw[0].w, r: qw[0].r, added: isWBW } };
          }
        }
        if (isWRes) {
          const q1 = rows.filter((x) => x.w > 0 && x.r >= 1 && x.r <= state.epleyMaxReps);
          if (q1.length) {
            let best = q1[0];
            let bestVal = epley1RM(best.w, best.r);
            for (const item of q1) {
              const v = epley1RM(item.w, item.r);
              if (v > bestVal) {
                bestVal = v;
                best = item;
              }
            }
            cands.e1rm = { val: Math.round(bestVal * 100) / 100, meta: { w: best.w, r: best.r } };
          }
          const qv = rows.filter((x) => x.w > 0 && x.r > 0);
          if (qv.length) {
            const vol = Math.round(qv.reduce((acc, x) => acc + x.w * x.r, 0) * 100) / 100;
            cands.volume = { val: vol, meta: { sets: qv.length, reps: qv.reduce((a, x) => a + x.r, 0) } };
          }
        }
        if (isBW || isWBW) {
          const qbw = rows.filter((x) => x.w === 0 && x.r > 0);
          if (qbw.length) {
            const best = qbw.reduce((a, b) => (b.r > a.r ? b : a));
            cands.bw_reps = { val: best.r, meta: { r: best.r } };
          }
        }
        if (isTC) {
          const qd = rows.filter((x) => x.sec > 0);
          if (qd.length) {
            const best = qd.reduce((a, b) => (b.sec > a.sec ? b : a));
            cands.duration = { val: best.sec, meta: { sec: best.sec } };
          }
        }

        if (!bests[ex]) bests[ex] = {};
        if (!baselines[ex]) baselines[ex] = {};

        for (const [metric, info] of Object.entries(cands)) {
          if (bests[ex][metric] === undefined) {
            bests[ex][metric] = info.val;
            baselines[ex][metric] = { date: s.d, sessionId: s.id, val: info.val, meta: info.meta };
          } else if (info.val > bests[ex][metric]) {
            const prev = bests[ex][metric];
            const absImp = Math.round((info.val - prev) * 100) / 100;
            const pctImp = prev > 0 ? Math.round(((info.val - prev) / prev) * 10000) / 100 : 0;
            bests[ex][metric] = info.val;
            events.push({
              date: s.d,
              sessionId: s.id,
              year: s.y,
              month: s.m,
              exercise: ex,
              metric,
              prev,
              val: info.val,
              absImp,
              pctImp,
              meta: info.meta,
            });
          }
        }
      }
    }
    return { events, baselines, bests };
  }

  // --- Plotly Base Styling ---
  const PLOT_CONFIG = {
    responsive: true,
    displaylogo: false,
    modeBarButtonsToRemove: ["lasso2d", "select2d", "autoScale2d"],
    toImageButtonOptions: { format: "png", scale: 2, filename: "strong-analytics" },
  };

  function baseLayout(overrides = {}) {
    const base = {
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      font: {
        family: '-apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", Roboto, sans-serif',
        color: "#9aa7bd",
        size: 11.5,
      },
      margin: { l: 48, r: 20, t: 20, b: 40 },
      xaxis: {
        gridcolor: "rgba(148,163,184,0.08)",
        zerolinecolor: "rgba(148,163,184,0.15)",
        tickfont: { size: 11 },
      },
      yaxis: {
        gridcolor: "rgba(148,163,184,0.08)",
        zerolinecolor: "rgba(148,163,184,0.15)",
        tickfont: { size: 11 },
      },
      hoverlabel: {
        bgcolor: "#0b1220",
        bordercolor: "#334155",
        font: { color: "#eef2f7", size: 12 },
      },
      legend: {
        orientation: "h",
        y: -0.18,
        font: { size: 11, color: "#cbd5e1" },
      },
    };
    const merged = Object.assign({}, base, overrides);
    if (overrides.margin) merged.margin = Object.assign({}, base.margin, overrides.margin);
    if (overrides.xaxis) merged.xaxis = Object.assign({}, base.xaxis, overrides.xaxis);
    if (overrides.yaxis) merged.yaxis = Object.assign({}, base.yaxis, overrides.yaxis);
    if (overrides.legend) merged.legend = Object.assign({}, base.legend, overrides.legend);
    if (overrides.font) merged.font = Object.assign({}, base.font, overrides.font);
    return merged;
  }

  function renderPlot(elId, traces, layout) {
    const el = document.getElementById(elId);
    if (!el) return;
    if (el.querySelector(".empty-state") || (el._fullLayout && !el.querySelector(".plot-container"))) {
      try { Plotly.purge(el); } catch (_) {}
      el.innerHTML = "";
    }
    try {
      Plotly.react(el, traces, baseLayout(layout), PLOT_CONFIG);
    } catch (_) {
      try { Plotly.purge(el); } catch (__) {}
      el.innerHTML = "";
      Plotly.newPlot(el, traces, baseLayout(layout), PLOT_CONFIG);
    }
  }

  function showEmpty(elId, title, detail = "Try widening the date range or clearing filters.") {
    const el = document.getElementById(elId);
    if (!el) return;
    try { Plotly.purge(el); } catch (_) {}
    el.innerHTML = `<div class="empty-state"><strong>${esc(title)}</strong><span>${esc(detail)}</span></div>`;
  }

  // --- Streaks Helper ---
  function calcStreaks(sessions) {
    const dates = [...new Set(sessions.filter((s) => s._hasActivity).map((s) => s.d))].sort();
    if (!dates.length) return { longest: 0, longestStart: null, longestEnd: null, current: 0, currentStart: null, lastDate: null };
    let best = 1, bestStart = dates[0], bestEnd = dates[0];
    let cur = 1, curStart = dates[0];
    for (let i = 1; i < dates.length; i++) {
      if (diffDays(dates[i - 1], dates[i]) === 1) {
        cur++;
      } else {
        if (cur > best) { best = cur; bestStart = curStart; bestEnd = dates[i - 1]; }
        cur = 1;
        curStart = dates[i];
      }
    }
    if (cur > best) { best = cur; bestStart = curStart; bestEnd = dates[dates.length - 1]; }
    return { longest: best, longestStart: bestStart, longestEnd: bestEnd, current: cur, currentStart: curStart, lastDate: dates[dates.length - 1] };
  }

  // --- Tooltip helper for custom SVGs / GitHub heatmap ---
  const tipEl = document.getElementById("floating-tip");
  function showTip(evt, html) {
    tipEl.innerHTML = html;
    tipEl.style.display = "block";
    const x = Math.min(window.innerWidth - 295, evt.clientX + 12);
    const y = Math.min(window.innerHeight - 110, evt.clientY + 12);
    tipEl.style.left = x + "px";
    tipEl.style.top = y + "px";
  }
  function hideTip() {
    tipEl.style.display = "none";
  }

  // --- SECTION 1: OVERVIEW ---
  function renderOverview(filtered, prBundle) {
    const scopeLabel = state.preset === "all" && state.year === "all" ? "All Time" : "Selected Period";
    const validActs = filtered.filter((s) => s._hasActivity);
    const daysSet = new Set(validActs.map((s) => s.d));
    const totalResSets = filtered.reduce((a, s) => a + s._info.res.length, 0);
    const totalTimedCardio = filtered.reduce((a, s) => a + s._info.timed.length + s._info.cardio.length, 0);
    const totalReps = filtered.reduce((a, s) => a + s._info.totalReps, 0);
    const totalTonnage = filtered.reduce((a, s) => a + s._info.tonnage, 0);
    const validDurSessions = filtered.filter(isDurValid);
    const flaggedDurCount = filtered.length - validDurSessions.length;
    const totalValidMin = validDurSessions.reduce((a, s) => a + s.dMin, 0);
    const avgValidDur = validDurSessions.length ? totalValidMin / validDurSessions.length : 0;
    const avgExPerSess = filtered.length ? filtered.reduce((a, s) => a + s._info.exercises.length, 0) / filtered.length : 0;

    // Effective span weeks for avg workouts/wk
    const spanStart = state.year !== "all" ? `${state.year}-01-01` : state.dateStart;
    const spanEnd = state.year !== "all" ? (`${state.year}-12-31` > DATA.meta.maxDate ? DATA.meta.maxDate : `${state.year}-12-31`) : state.dateEnd;
    const effStart = spanStart > DATA.meta.minDate ? spanStart : DATA.meta.minDate;
    const effEnd = spanEnd < DATA.meta.maxDate ? spanEnd : DATA.meta.maxDate;
    const spanDays = Math.max(1, diffDays(effStart, effEnd) + 1);
    const spanWeeks = Math.max(1, spanDays / 7);
    const avgPerWk = filtered.length / spanWeeks;

    // Preceding equivalent period comparison when preset != all and year == all
    let prevSessions = null;
    let prevDesc = "";
    if (state.preset !== "all" && state.year === "all") {
      const pEnd = addDays(effStart, -1);
      const pStart = addDays(pEnd, -(spanDays - 1));
      if (pEnd >= DATA.meta.minDate) {
        prevSessions = SESSIONS.filter((s) => s.d >= pStart && s.d <= pEnd && sessionMatchesNonDateFilters(s));
        prevDesc = `vs prior ${spanDays}d`;
      }
    }

    function deltaHtml(cur, prev) {
      if (prev === null || prev === undefined || prev === 0) return `<span class="delta-neu">${prevDesc || "—"}</span>`;
      const pct = ((cur - prev) / prev) * 100;
      const cls = pct > 0.5 ? "delta-pos" : pct < -0.5 ? "delta-neg" : "delta-neu";
      return `<span class="${cls}">${pct >= 0 ? "+" : ""}${pct.toFixed(1)}% ${prevDesc}</span>`;
    }

    const prevResSets = prevSessions ? prevSessions.reduce((a, s) => a + s._info.res.length, 0) : null;
    const prevReps = prevSessions ? prevSessions.reduce((a, s) => a + s._info.totalReps, 0) : null;
    const prevTonnage = prevSessions ? prevSessions.reduce((a, s) => a + s._info.tonnage, 0) : null;
    const prevValidDur = prevSessions ? prevSessions.filter(isDurValid) : null;
    const prevAvgDur = prevValidDur && prevValidDur.length ? prevValidDur.reduce((a, s) => a + s.dMin, 0) / prevValidDur.length : null;
    const prevValidHours = prevValidDur ? prevValidDur.reduce((a, s) => a + s.dMin, 0) / 60 : null;

    const streaks = calcStreaks(filtered);
    const allStreaks = calcStreaks(SESSIONS);
    const filteredPrs = prBundle.events.filter((e) => {
      if (e.date < state.dateStart || e.date > state.dateEnd) return false;
      if (state.year !== "all" && String(e.year) !== state.year) return false;
      if (state.exerciseFilter.trim() && !e.exercise.toLowerCase().includes(state.exerciseFilter.trim().toLowerCase())) return false;
      return true;
    });

    const kpis = [
      { label: "Workout Sessions", scope: scopeLabel, val: fmtNum(filtered.length), foot: prevSessions ? deltaHtml(filtered.length, prevSessions.length) : `${fmtNum(allStreaks.lastDate ? SESSIONS.length : 0)} total logged` },
      { label: "Training Days", scope: scopeLabel, val: fmtNum(daysSet.size), foot: `${filtered.length - daysSet.size > 0 ? (filtered.length - daysSet.size) + " same-day doubles" : "1 session/day max"}` },
      { label: "Resistance Sets", scope: scopeLabel, val: fmtNum(totalResSets), foot: prevSessions ? deltaHtml(totalResSets, prevResSets) : `+${fmtNum(totalTimedCardio)} timed/cardio` },
      { label: "Total Repetitions", scope: scopeLabel, val: fmtNum(totalReps), foot: prevSessions ? deltaHtml(totalReps, prevReps) : "Qualifying resistance sets" },
      { label: `Logged Tonnage (${state.unit})`, scope: scopeLabel, val: fmtNum(totalTonnage, 0), foot: prevSessions ? deltaHtml(totalTonnage, prevTonnage) : "External load × reps" },
      { label: "Valid Workout Hours", scope: scopeLabel, val: fmtNum(totalValidMin / 60, 1) + "h", foot: prevSessions ? deltaHtml(totalValidMin / 60, prevValidHours) : `${flaggedDurCount} flagged outlier(s) excl.` },
      { label: "Workouts / Week", scope: scopeLabel, val: avgPerWk.toFixed(2), foot: prevSessions ? deltaHtml(avgPerWk, prevSessions.length / spanWeeks) : `Across ${spanDays} days` },
      { label: "Avg Valid Duration", scope: scopeLabel, val: validDurSessions.length ? `${avgValidDur.toFixed(0)}m` : "—", foot: prevAvgDur ? deltaHtml(avgValidDur, prevAvgDur) : `≤ ${state.maxDurMin}m threshold` },
      { label: "Avg Exercises / Session", scope: scopeLabel, val: avgExPerSess.toFixed(1), foot: "Excludes Rating & Forgot" },
      { label: "Longest Streak", scope: scopeLabel, val: `${streaks.longest}d`, foot: streaks.longestStart ? `${streaks.longestStart}..${streaks.longestEnd}` : "All-time: " + allStreaks.longest + "d" },
      { label: "Current Streak", scope: `As of ${DATA.meta.maxDate}`, val: `${allStreaks.current}d`, foot: `Started ${allStreaks.currentStart || "—"}` },
      { label: "Recorded PR Events", scope: scopeLabel, val: fmtNum(filteredPrs.length), foot: "Post-baseline improvements" },
    ];

    document.getElementById("ov-kpis").innerHTML = kpis
      .map(
        (k) => `<div class="kpi-card">
          <div class="kpi-top"><span class="kpi-label">${esc(k.label)}</span><span class="kpi-scope">${esc(k.scope)}</span></div>
          <div class="kpi-value">${esc(k.val)}</div>
          <div class="kpi-foot">${k.foot}</div>
        </div>`
      )
      .join("");

    // A. Training activity over time
    if (!filtered.length) {
      showEmpty("ov-activity-chart", "No sessions in selected filter");
    } else {
      const buckets = new Map();
      for (const s of filtered) {
        const key = state.ovActivityGran === "weekly" ? isoWeekKey(s.d) : s.m;
        if (!buckets.has(key)) buckets.set(key, { sessions: 0, days: new Set(), sets: 0, reps: 0, durMin: 0, tonnage: 0 });
        const b = buckets.get(key);
        b.sessions += 1;
        if (s._hasActivity) b.days.add(s.d);
        b.sets += s._info.res.length;
        b.reps += s._info.totalReps;
        if (isDurValid(s)) b.durMin += s.dMin;
        b.tonnage += s._info.tonnage;
      }
      const keys = [...buckets.keys()].sort();
      const metricMap = {
        sessions: { label: "Sessions", fn: (b) => b.sessions, color: "#4f8ef7" },
        days: { label: "Distinct Training Days", fn: (b) => b.days.size, color: "#2cc4a6" },
        sets: { label: "Resistance Sets", fn: (b) => b.sets, color: "#8b7df8" },
        reps: { label: "Total Reps", fn: (b) => b.reps, color: "#e6a23c" },
        durMin: { label: "Valid Duration (min)", fn: (b) => Math.round(b.durMin), color: "#38bdf8" },
        tonnage: { label: `Tonnage (${state.unit})`, fn: (b) => Math.round(b.tonnage), color: "#ec6b6b" },
      };
      const mCfg = metricMap[state.ovActivityMetric];
      const yVals = keys.map((k) => mCfg.fn(buckets.get(k)));
      const traces = [
        {
          type: "bar",
          x: keys,
          y: yVals,
          name: mCfg.label,
          marker: { color: mCfg.color, opacity: 0.85 },
          hovertemplate: `%{x}<br>${mCfg.label}: %{y:,.0f}<extra></extra>`,
        },
      ];
      if (state.ovActivitySmooth && yVals.length >= 3) {
        const win = state.ovActivityGran === "weekly" ? 4 : 3;
        const sma = yVals.map((_, i) => {
          const sl = yVals.slice(Math.max(0, i - win + 1), i + 1);
          return sl.reduce((a, b) => a + b, 0) / sl.length;
        });
        traces.push({
          type: "scatter",
          mode: "lines",
          x: keys,
          y: sma,
          name: `${win}-period moving avg`,
          line: { color: "#f8fafc", width: 2 },
        });
      }
      renderPlot("ov-activity-chart", traces, {
        yaxis: { title: mCfg.label, gridcolor: "rgba(148,163,184,0.08)" },
        xaxis: { gridcolor: "rgba(148,163,184,0.04)" },
        bargap: 0.2,
      });
    }

    // B. Consistency Heatmap (GitHub style)
    renderOverviewHeatmap(filtered);

    // C. Workout Distribution Donut
    if (!filtered.length) {
      showEmpty("ov-dist-chart", "No workouts match current filters");
    } else {
      const catCounts = {};
      for (const s of filtered) catCounts[s.cat] = (catCounts[s.cat] || 0) + 1;
      const entries = Object.entries(catCounts).sort((a, b) => b[1] - a[1]);
      renderPlot(
        "ov-dist-chart",
        [
          {
            type: "pie",
            hole: 0.56,
            labels: entries.map((e) => e[0]),
            values: entries.map((e) => e[1]),
            marker: { colors: entries.map((e) => CONFIG.categoryColors[e[0]] || "#64748b") },
            textinfo: "percent",
            textposition: "inside",
            hovertemplate: "%{label}<br>%{value} sessions (%{percent})<extra></extra>",
          },
        ],
        {
          margin: { l: 10, r: 10, t: 10, b: 40 },
          legend: { orientation: "h", y: -0.05 },
        }
      );
    }

    // D. Recent Activity
    const recent = [...filtered].sort((a, b) => b.id.localeCompare(a.id)).slice(0, 10);
    const recEl = document.getElementById("ov-recent-body");
    if (!recent.length) {
      recEl.innerHTML = `<tr><td colspan="6" style="text-align:center;color:var(--text-muted)">No sessions match current filters.</td></tr>`;
    } else {
      recEl.innerHTML = recent
        .map((s) => {
          const muscles = Object.entries(s._info.muscleDirect)
            .filter(([m]) => m !== "Other / Unclassified")
            .sort((a, b) => b[1] - a[1])
            .slice(0, 3)
            .map(([m]) => `<span class="badge" style="border-left:3px solid ${CONFIG.muscleColors[m] || "#64748b"}">${esc(m)}</span>`)
            .join(" ");
          const durTxt = isDurValid(s) ? `${Math.round(s.dMin)}m` : `<span class="badge badge-amber" title="Flagged outlier">${esc(s.dRaw)} ⚠</span>`;
          const ratTxt = s.rat ? `<span class="badge badge-teal">${s.rat}/5</span>` : `<span style="color:var(--text-muted)">—</span>`;
          return `<tr class="clickable" data-session-id="${esc(s.id)}">
            <td class="mono">${esc(s.d)} <span style="color:var(--text-muted)">${esc(s.t)}</span></td>
            <td><strong>${esc(s.wn)}</strong><br><span style="font-size:11px;color:var(--text-muted)">${esc(s.cat)}</span></td>
            <td>${muscles || "—"}</td>
            <td class="num">${s._info.exercises.length} ex · ${s._info.res.length + s._info.timed.length + s._info.cardio.length} sets</td>
            <td class="num">${durTxt}</td>
            <td class="num">${ratTxt}</td>
          </tr>`;
        })
        .join("");
      recEl.querySelectorAll("tr[data-session-id]").forEach((tr) => {
        tr.addEventListener("click", () => openSessionModal(tr.dataset.sessionId));
      });
    }

    // E. Key Insights
    document.getElementById("ov-insights-grid").innerHTML = DATA.insights
      .map(
        (ins) => `<div class="insight-card">
          <div>
            <div class="insight-cat">${esc(ins.category)}</div>
            <div class="insight-head">${esc(ins.headline)}</div>
            <div class="insight-nums">${esc(ins.numbers)}</div>
          </div>
          <div>
            <div class="insight-meta">${esc(ins.period)}</div>
            <p class="insight-interp" style="margin:5px 0 8px">${esc(ins.interpretation)}</p>
            <button class="btn btn-sm btn-primary insight-jump" data-tab="${esc(ins.target_tab)}" data-ex="${esc(ins.target_exercise || "")}">${esc(ins.target_label)} →</button>
          </div>
        </div>`
      )
      .join("");
    document.querySelectorAll(".insight-jump").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (btn.dataset.ex) state.strExercise = btn.dataset.ex;
        switchTab(btn.dataset.tab);
      });
    });
  }

  function renderOverviewHeatmap(filtered) {
    const container = document.getElementById("ov-heatmap");
    const byDate = new Map();
    for (const s of filtered) {
      if (!byDate.has(s.d)) byDate.set(s.d, { sessions: 0, sets: 0, durMin: 0, tonnage: 0, names: [] });
      const d = byDate.get(s.d);
      d.sessions += 1;
      d.sets += s._info.res.length;
      if (isDurValid(s)) d.durMin += s.dMin;
      d.tonnage += s._info.tonnage;
      d.names.push(s.wn);
    }

    const metric = state.ovHeatmapMetric;
    const vals = [...byDate.values()].map((d) => d[metric]).filter((v) => v > 0).sort((a, b) => a - b);
    const maxVal = vals.length ? vals[Math.floor(vals.length * 0.95)] || vals[vals.length - 1] : 1;

    const years = state.year !== "all" ? [Number(state.year)] : [...new Set(SESSIONS.map((s) => s.y))].sort((a, b) => b - a);
    const colors = ["rgba(148,163,184,0.08)", "#164e63", "#0e7490", "#0284c7", "#38bdf8"];

    let html = `<div class="gh-heatmap-wrap">`;
    for (const yr of years) {
      const jan1 = `${yr}-01-01`;
      const yrMax = `${yr}-12-31`;
      const dec31 = yrMax > DATA.meta.maxDate ? DATA.meta.maxDate : yrMax;
      if (dec31 < state.dateStart || jan1 > state.dateEnd) continue;

      const startDt = new Date(jan1 + "T00:00:00Z");
      const dow = (startDt.getUTCDay() + 6) % 7; // Mon=0
      startDt.setUTCDate(startDt.getUTCDate() - dow);

      const yrCov = COV_BY_YEAR[yr];
      const yrLabel = yrCov && yrCov.is_partial ? `${yr} (${yrCov.min_date.slice(5)}..${yrCov.max_date.slice(5)})` : String(yr);
      html += `<div class="gh-year-block"><div class="gh-year-label">${yrLabel}</div><div class="gh-grid">`;
      let cur = new Date(startDt);
      while (cur.toISOString().slice(0, 10) <= dec31) {
        html += `<div class="gh-week">`;
        for (let r = 0; r < 7; r++) {
          const iso = cur.toISOString().slice(0, 10);
          const inYear = iso.startsWith(String(yr)) && iso <= dec31;
          const inRange = iso >= state.dateStart && iso <= state.dateEnd;
          const rec = byDate.get(iso);
          let color = colors[0];
          let cls = "gh-cell";
          if (!inYear) {
            cls += " out-range";
          } else if (rec && rec[metric] > 0) {
            const ratio = Math.min(1, rec[metric] / Math.max(1, maxVal));
            const lvl = ratio > 0.75 ? 4 : ratio > 0.5 ? 3 : ratio > 0.25 ? 2 : 1;
            color = colors[lvl];
            cls += " has-data";
          } else if (!inRange) {
            cls += " out-range";
          }
          html += `<div class="${cls}" style="background:${inYear ? color : "transparent"}" data-date="${inYear ? iso : ""}"></div>`;
          cur.setUTCDate(cur.getUTCDate() + 1);
        }
        html += `</div>`;
      }
      html += `</div></div>`;
    }
    html += `</div>`;
    container.innerHTML = html;

    container.querySelectorAll(".gh-cell.has-data").forEach((cell) => {
      cell.addEventListener("mouseenter", (e) => {
        const d = cell.dataset.date;
        const rec = byDate.get(d);
        if (!rec) return;
        showTip(
          e,
          `<strong>${d}</strong><br>${rec.names.map(esc).join(", ")}<br>${rec.sessions} session(s) · ${rec.sets} sets · ${Math.round(rec.durMin)}m valid · ${fmtNum(rec.tonnage)} ${state.unit}`
        );
      });
      cell.addEventListener("mouseleave", hideTip);
      cell.addEventListener("click", () => openDayModal(cell.dataset.date));
    });
  }

  // --- SECTION 2: TRAINING CALENDAR ---
  function renderCalendar(filtered) {
    if (!filtered.length) {
      showEmpty("cal-dow-chart", "No sessions in selected filter");
      showEmpty("cal-matrix-chart", "No sessions in selected filter");
      showEmpty("cal-weekly-chart", "No sessions in selected filter");
      showEmpty("cal-gaps-chart", "No sessions in selected filter");
      showEmpty("cal-rhythm-chart", "No sessions in selected filter");
      renderMonthGrid([]);
      return;
    }

    // A. Day of week distribution
    const dowCounts = new Array(7).fill(0);
    const dowDays = Array.from({ length: 7 }, () => new Set());
    for (const s of filtered) {
      dowCounts[s.wd] += 1;
      if (s._hasActivity) dowDays[s.wd].add(s.d);
    }
    const vals = state.calDowMode === "days" ? dowDays.map((x) => x.size) : dowCounts;
    const tot = vals.reduce((a, b) => a + b, 0) || 1;
    renderPlot(
      "cal-dow-chart",
      [
        {
          type: "bar",
          x: WEEKDAYS_FULL,
          y: vals,
          text: vals.map((v) => `${v} (${((v / tot) * 100).toFixed(1)}%)`),
          textposition: "outside",
          marker: { color: "#4f8ef7" },
          hovertemplate: "%{x}<br>Count: %{y}<extra></extra>",
        },
      ],
      { yaxis: { title: state.calDowMode === "days" ? "Distinct Training Days" : "Sessions", rangemode: "tozero" } }
    );

    // B. Day of week x Muscle matrix heatmap
    const matMuscles = CONFIG.muscleGroups.filter((m) => m !== "Other / Unclassified");
    const matDays = Array.from({ length: 7 }, () => Object.fromEntries(matMuscles.map((m) => [m, new Set()])));
    const matSets = Array.from({ length: 7 }, () => Object.fromEntries(matMuscles.map((m) => [m, 0])));
    for (const s of filtered) {
      for (const r of s._info.res) {
        for (const [m, share] of Object.entries(r.spec.primary)) {
          if (m === "Other / Unclassified") continue;
          matSets[s.wd][m] += share;
          if (share > 0) matDays[s.wd][m].add(s.d);
        }
      }
    }
    const zRaw = WEEKDAYS.map((_, wd) =>
      matMuscles.map((m) => (state.calMatrixMetric === "days" ? matDays[wd][m].size : Math.round(matSets[wd][m] * 10) / 10))
    );
    const colTotals = matMuscles.map((_, ci) => zRaw.reduce((a, row) => a + row[ci], 0) || 1);
    const zPlot = state.calMatrixRel
      ? zRaw.map((row) => row.map((v, ci) => Math.round((v / colTotals[ci]) * 1000) / 10))
      : zRaw;

    renderPlot(
      "cal-matrix-chart",
      [
        {
          type: "heatmap",
          x: matMuscles,
          y: WEEKDAYS_FULL,
          z: zPlot,
          colorscale: [
            [0, "#0f172a"],
            [0.3, "#1e3a5f"],
            [0.65, "#0284c7"],
            [1, "#2cc4a6"],
          ],
          customdata: zRaw.map((row) => row.map((v, ci) => `${v} (${((v / colTotals[ci]) * 100).toFixed(1)}% of muscle)`)),
          hovertemplate: "%{y} · %{x}<br>%{customdata}<extra></extra>",
        },
      ],
      {
        margin: { l: 85, r: 20, t: 15, b: 95 },
        yaxis: { autorange: "reversed" },
        xaxis: { tickangle: -35 },
      }
    );

    // C. Monthly Chronological Calendar
    renderMonthGrid(filtered);

    // D. Consistency & Rest Patterns
    // 1. Sessions per week
    const wkMap = new Map();
    for (const s of filtered) {
      const wk = isoWeekKey(s.d);
      if (!wkMap.has(wk)) wkMap.set(wk, { sess: 0, days: new Set() });
      wkMap.get(wk).sess += 1;
      if (s._hasActivity) wkMap.get(wk).days.add(s.d);
    }
    const wks = [...wkMap.keys()].sort();
    renderPlot(
      "cal-weekly-chart",
      [
        {
          type: "scatter",
          mode: "lines",
          x: wks,
          y: wks.map((w) => wkMap.get(w).sess),
          name: "Sessions / week",
          line: { color: "#4f8ef7", width: 2 },
        },
        {
          type: "scatter",
          mode: "lines",
          x: wks,
          y: wks.map((w) => wkMap.get(w).days.size),
          name: "Training days / week",
          line: { color: "#2cc4a6", width: 1.8, dash: "dot" },
        },
      ],
      { yaxis: { title: "Count", rangemode: "tozero" } }
    );

    // 2. Rest gaps histogram + Training time of day
    const sortedDates = [...new Set(filtered.filter((s) => s._hasActivity).map((s) => s.d))].sort();
    const restGaps = [];
    const gapRows = [];
    for (let i = 1; i < sortedDates.length; i++) {
      const rest = diffDays(sortedDates[i - 1], sortedDates[i]) - 1;
      restGaps.push(rest);
      if (rest >= 7) gapRows.push({ from: sortedDates[i - 1], to: sortedDates[i], rest });
    }
    gapRows.sort((a, b) => b.rest - a.rest);

    const gapBuckets = { "0d (consecutive)": 0, "1d": 0, "2d": 0, "3-4d": 0, "5-6d": 0, "7+d gap": 0 };
    for (const g of restGaps) {
      if (g === 0) gapBuckets["0d (consecutive)"]++;
      else if (g === 1) gapBuckets["1d"]++;
      else if (g === 2) gapBuckets["2d"]++;
      else if (g <= 4) gapBuckets["3-4d"]++;
      else if (g <= 6) gapBuckets["5-6d"]++;
      else gapBuckets["7+d gap"]++;
    }
    renderPlot(
      "cal-gaps-chart",
      [
        {
          type: "bar",
          x: Object.keys(gapBuckets),
          y: Object.values(gapBuckets),
          marker: { color: ["#2cc4a6", "#4f8ef7", "#38bdf8", "#8b7df8", "#e6a23c", "#ec6b6b"] },
        },
      ],
      { yaxis: { title: "Occurrences" } }
    );

    // Time of day + weekday vs weekend summary
    const hrs = new Array(24).fill(0);
    let wkdaySess = 0, wkendSess = 0;
    for (const s of filtered) {
      hrs[s.hr]++;
      if (s.wd >= 5) wkendSess++;
      else wkdaySess++;
    }
    renderPlot(
      "cal-tod-chart",
      [
        {
          type: "bar",
          x: hrs.map((_, h) => `${String(h).padStart(2, "0")}:00`),
          y: hrs,
          marker: { color: "#8b7df8" },
        },
      ],
      { yaxis: { title: "Sessions" }, xaxis: { title: `Weekday: ${wkdaySess} | Weekend: ${wkendSess}` } }
    );

    document.getElementById("cal-gaps-body").innerHTML = gapRows.slice(0, 10).length
      ? gapRows
          .slice(0, 10)
          .map(
            (g) => `<tr>
              <td class="mono">${g.from}</td>
              <td class="mono">${g.to}</td>
              <td class="num"><span class="badge badge-amber">${g.rest} days</span></td>
              <td style="color:var(--text-secondary)">Gap in recorded training</td>
            </tr>`
          )
          .join("")
      : `<tr><td colspan="4" style="color:var(--text-muted);text-align:center">No gaps ≥ 7 days in current filter.</td></tr>`;

    // E. Weekly Training Rhythm comparison
    const rhythmTraces = [];
    if (state.calRhythmMode === "years") {
      const yrs = [...new Set(filtered.map((s) => s.y))].sort();
      const palette = ["#64748b", "#8b7df8", "#e6a23c", "#2cc4a6", "#4f8ef7"];
      yrs.forEach((yr, idx) => {
        const ySess = filtered.filter((s) => s.y === yr);
        const yDates = ySess.map((s) => s.d).sort();
        const weeks = yDates.length ? Math.max(1, diffDays(yDates[0], yDates[yDates.length - 1]) / 7) : 1;
        const c = new Array(7).fill(0);
        ySess.forEach((s) => c[s.wd]++);
        const yrCov = COV_BY_YEAR[yr];
        rhythmTraces.push({
          type: "scatter",
          mode: "lines+markers",
          name: `${yr}${yrCov && yrCov.is_partial ? " (partial)" : ""}`,
          x: WEEKDAYS_FULL,
          y: c.map((v) => Math.round((v / weeks) * 100) / 100),
          line: { width: 2.2, color: palette[idx % palette.length] },
        });
      });
    } else {
      const allDates = filtered.map((s) => s.d).sort();
      const midDate = allDates.length ? allDates[Math.floor(allDates.length / 2)] : DATA.meta.maxDate;
      const groups = [
        { label: `First Half (≤ ${midDate})`, test: (s) => s.d <= midDate, color: "#e6a23c" },
        { label: `Second Half (> ${midDate})`, test: (s) => s.d > midDate, color: "#2cc4a6" },
      ];
      for (const g of groups) {
        const gs = filtered.filter(g.test);
        const gd = gs.map((s) => s.d).sort();
        const weeks = gd.length ? Math.max(1, diffDays(gd[0], gd[gd.length - 1]) / 7) : 1;
        const c = new Array(7).fill(0);
        gs.forEach((s) => c[s.wd]++);
        rhythmTraces.push({
          type: "scatter",
          mode: "lines+markers",
          name: g.label,
          x: WEEKDAYS_FULL,
          y: c.map((v) => Math.round((v / weeks) * 100) / 100),
          line: { width: 2.5, color: g.color },
        });
      }
    }
    renderPlot("cal-rhythm-chart", rhythmTraces, {
      yaxis: { title: "Avg Sessions per Weekday", rangemode: "tozero" },
    });
  }

  function renderMonthGrid(filtered) {
    const labelEl = document.getElementById("cal-month-label");
    const gridEl = document.getElementById("cal-month-grid");
    const [yrStr, moStr] = state.calMonth.split("-");
    const yr = Number(yrStr), mo = Number(moStr);
    const monthNames = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
    labelEl.textContent = `${monthNames[mo - 1]} ${yr}`;

    const byDate = new Map();
    for (const s of filtered) {
      if (!byDate.has(s.d)) byDate.set(s.d, []);
      byDate.get(s.d).push(s);
    }

    const firstDt = new Date(Date.UTC(yr, mo - 1, 1));
    const startOffset = (firstDt.getUTCDay() + 6) % 7;
    const gridStart = new Date(firstDt);
    gridStart.setUTCDate(gridStart.getUTCDate() - startOffset);

    let html = WEEKDAYS.map((d) => `<div class="cal-dow">${d}</div>`).join("");
    for (let i = 0; i < 42; i++) {
      const cur = new Date(gridStart);
      cur.setUTCDate(cur.getUTCDate() + i);
      const iso = cur.toISOString().slice(0, 10);
      const inMonth = cur.getUTCMonth() === mo - 1;
      const daySess = byDate.get(iso) || [];
      const has = daySess.length > 0;
      const pills = daySess
        .slice(0, 3)
        .map((s) => `<div class="cal-pill" style="background:${CONFIG.categoryColors[s.cat] || "#94a3b8"}">${esc(s.wn)}</div>`)
        .join("");
      html += `<div class="cal-day ${inMonth ? "" : "outside"} ${has ? "has-sessions" : ""}" data-cal-date="${has ? iso : ""}">
        <div class="cal-day-num"><span>${cur.getUTCDate()}</span>${has ? `<span class="badge badge-blue">${daySess.length}</span>` : ""}</div>
        ${pills}
      </div>`;
    }
    gridEl.innerHTML = html;

    gridEl.querySelectorAll(".cal-day.has-sessions").forEach((el) => {
      const d = el.dataset.calDate;
      const daySess = byDate.get(d) || [];
      el.addEventListener("mouseenter", (e) => {
        const lines = daySess.map((s) => {
          const mus = Object.keys(s._info.muscleDirect).slice(0, 3).join(", ");
          return `<strong>${esc(s.wn)}</strong> (${esc(s.cat)}) · ${mus || "Timed/Cardio"}`;
        });
        showTip(e, `<strong>${d}</strong><br>${lines.join("<br>")}`);
      });
      el.addEventListener("mouseleave", hideTip);
      el.addEventListener("click", () => openDayModal(d));
    });
  }

  // --- SECTION 3: MUSCLE ANALYSIS ---
  function computeFilteredMuscles(sessions) {
    const direct = Object.fromEntries(CONFIG.muscleGroups.map((m) => [m, 0]));
    const secondary = Object.fromEntries(CONFIG.muscleGroups.map((m) => [m, 0]));
    const datesByM = Object.fromEntries(CONFIG.muscleGroups.map((m) => [m, new Set()]));
    let pushSets = 0, pullSets = 0;

    for (const s of sessions) {
      for (const r of s._info.res) {
        if (r.spec.movement_pattern === "push") pushSets++;
        else if (r.spec.movement_pattern === "pull") pullSets++;
        for (const [m, share] of Object.entries(r.spec.primary)) {
          direct[m] = (direct[m] || 0) + share;
          if (share > 0) datesByM[m].add(s.d);
        }
        for (const [m, share] of Object.entries(r.spec.secondary || {})) {
          secondary[m] = (secondary[m] || 0) + share * state.secondaryWeight;
        }
      }
    }
    const lastDate = sessions.length ? sessions[sessions.length - 1].d : DATA.meta.maxDate;
    const minDate = sessions.length ? sessions[0].d : DATA.meta.minDate;
    const spanWeeks = Math.max(1, (diffDays(minDate, lastDate) + 1) / 7);
    const spanMonths = Math.max(1, spanWeeks / 4.345);

    const spacing = {};
    for (const m of CONFIG.muscleGroups) {
      const ds = [...datesByM[m]].sort();
      const ivs = [];
      let consec = 0;
      for (let i = 1; i < ds.length; i++) {
        const g = diffDays(ds[i - 1], ds[i]);
        ivs.push(g);
        if (g === 1) consec++;
      }
      ivs.sort((a, b) => a - b);
      const med = ivs.length ? (ivs.length % 2 ? ivs[(ivs.length - 1) / 2] : (ivs[ivs.length / 2 - 1] + ivs[ivs.length / 2]) / 2) : null;
      const daysSince = ds.length ? diffDays(ds[ds.length - 1], DATA.meta.maxDate) : null;
      spacing[m] = {
        days: ds.length,
        daysPerWeek: ds.length / spanWeeks,
        daysPerMonth: ds.length / spanMonths,
        medianGap: med,
        consec,
        daysSince,
        lastDate: ds.length ? ds[ds.length - 1] : null,
      };
    }
    return { direct, secondary, spacing, pushSets, pullSets, spanWeeks };
  }

  function renderMuscles(filtered) {
    if (!filtered.length) {
      showEmpty("mus-dist-chart", "No sessions in selected filter");
      showEmpty("mus-time-chart", "No sessions in selected filter");
      showEmpty("mus-shift-chart", "No sessions in selected filter");
      document.getElementById("mus-anatomy-legend").innerHTML = "";
      document.getElementById("mus-spacing-body").innerHTML = "";
      return;
    }

    const mm = computeFilteredMuscles(filtered);
    const activeMuscles = CONFIG.muscleGroups.filter((m) => m !== "Other / Unclassified");
    const totDirect = activeMuscles.reduce((a, m) => a + mm.direct[m], 0) || 1;

    // A. Anatomical SVG coloring + legend
    const svgVals = {};
    for (const m of activeMuscles) {
      if (state.musSvgMode === "total") svgVals[m] = mm.direct[m];
      else if (state.musSvgMode === "weekly") svgVals[m] = mm.direct[m] / mm.spanWeeks;
      else if (state.musSvgMode === "recency") svgVals[m] = mm.spacing[m].daysSince ?? 999;
      else svgVals[m] = (mm.direct[m] / totDirect) * 100;
    }
    const maxSvg = Math.max(...activeMuscles.map((m) => (state.musSvgMode === "recency" ? 0 : svgVals[m])), 1);

    function regionFill(m) {
      const val = svgVals[m] || 0;
      if (state.musSvgMode === "recency") {
        if (mm.spacing[m].days === 0) return "#1e293b";
        if (val <= 3) return "#2cc4a6";
        if (val <= 7) return "#4f8ef7";
        if (val <= 14) return "#e6a23c";
        return "#ec6b6b";
      }
      if (val <= 0) return "#1e293b";
      const ratio = Math.min(1, val / maxSvg);
      const alpha = 0.25 + ratio * 0.75;
      const hex = CONFIG.muscleColors[m] || "#4f8ef7";
      const r = parseInt(hex.slice(1, 3), 16), g = parseInt(hex.slice(3, 5), 16), b = parseInt(hex.slice(5, 7), 16);
      return `rgba(${r},${g},${b},${alpha.toFixed(2)})`;
    }

    document.querySelectorAll(".muscle-region").forEach((el) => {
      const m = el.dataset.muscle;
      el.style.fill = regionFill(m);
      el.onmouseenter = (e) => {
        const dSets = mm.direct[m] || 0;
        const sExp = mm.secondary[m] || 0;
        const sp = mm.spacing[m];
        showTip(
          e,
          `<strong>${esc(m)}</strong><br>Direct Sets: ${dSets.toFixed(1)} (${((dSets / totDirect) * 100).toFixed(1)}%)<br>Est. Secondary (${state.secondaryWeight}x): ${sExp.toFixed(1)}<br>Weekly Avg: ${(dSets / mm.spanWeeks).toFixed(2)} direct sets/wk<br>Last Trained: ${sp.lastDate || "—"} (${sp.daysSince !== null ? sp.daysSince + "d ago" : "—"})`
        );
      };
      el.onmouseleave = hideTip;
      el.onclick = () => {
        state.muscle = state.muscle === m ? "all" : m;
        syncControlsFromState();
        renderAll();
      };
    });

    const sortedLegend = [...activeMuscles].sort((a, b) => mm.direct[b] - mm.direct[a]);
    document.getElementById("mus-anatomy-legend").innerHTML = sortedLegend
      .map((m) => {
        let valTxt = "";
        if (state.musSvgMode === "total") valTxt = `${mm.direct[m].toFixed(1)} sets`;
        else if (state.musSvgMode === "weekly") valTxt = `${(mm.direct[m] / mm.spanWeeks).toFixed(2)} /wk`;
        else if (state.musSvgMode === "recency") valTxt = mm.spacing[m].daysSince !== null ? `${mm.spacing[m].daysSince}d ago` : "—";
        else valTxt = `${((mm.direct[m] / totDirect) * 100).toFixed(1)}%`;
        return `<div class="anatomy-legend-row" data-m="${esc(m)}">
          <span><span class="swatch" style="background:${CONFIG.muscleColors[m]}"></span>${esc(m)}</span>
          <span class="mono" style="color:var(--text-secondary)">${valTxt}</span>
        </div>`;
      })
      .join("");
    document.querySelectorAll(".anatomy-legend-row").forEach((row) => {
      row.addEventListener("click", () => {
        state.muscle = state.muscle === row.dataset.m ? "all" : row.dataset.m;
        syncControlsFromState();
        renderAll();
      });
    });

    // B. Muscle Distribution Horizontal Bar
    const ranked = [...CONFIG.muscleGroups].filter((m) => mm.direct[m] > 0 || (state.musIncludeSecondary && mm.secondary[m] > 0))
      .sort((a, b) => mm.direct[a] - mm.direct[b]);
    const distTraces = [
      {
        type: "bar",
        orientation: "h",
        name: "Direct Sets (Primary)",
        y: ranked,
        x: ranked.map((m) => (state.musRelMode ? Math.round((mm.direct[m] / totDirect) * 1000) / 10 : Math.round(mm.direct[m] * 10) / 10)),
        marker: { color: ranked.map((m) => CONFIG.muscleColors[m] || "#64748b") },
        hovertemplate: state.musRelMode ? "%{y}: %{x:.1f}%<extra></extra>" : "%{y}: %{x:.1f} direct sets<extra></extra>",
      },
    ];
    if (state.musIncludeSecondary && !state.musRelMode) {
      distTraces.push({
        type: "bar",
        orientation: "h",
        name: `Est. Secondary Exposure (${state.secondaryWeight}x)`,
        y: ranked,
        x: ranked.map((m) => Math.round(mm.secondary[m] * 10) / 10),
        marker: { color: "rgba(148,163,184,0.35)", line: { color: "rgba(148,163,184,0.6)", width: 1 } },
        hovertemplate: "%{y}: +%{x:.1f} secondary exposure (not direct sets)<extra></extra>",
      });
    }
    renderPlot("mus-dist-chart", distTraces, {
      barmode: "stack",
      margin: { l: 135, r: 20, t: 15, b: 40 },
      xaxis: { title: state.musRelMode ? "% of Direct Resistance Sets" : "Sets / Exposure" },
    });

    // C. Muscle Training Over Time (Stacked Area)
    const timeBuckets = new Map();
    for (const s of filtered) {
      const k = state.musTimeGran === "weekly" ? isoWeekKey(s.d) : s.m;
      if (!timeBuckets.has(k)) timeBuckets.set(k, {});
      const b = timeBuckets.get(k);
      for (const [m, v] of Object.entries(s._info.muscleDirect)) {
        if (m === "Other / Unclassified") continue;
        b[m] = (b[m] || 0) + v;
      }
    }
    const tKeys = [...timeBuckets.keys()].sort();
    const topMuscles = sortedLegend.slice(0, 10);
    const areaTraces = topMuscles.map((m) => ({
      type: "scatter",
      mode: "lines",
      stackgroup: "one",
      name: m,
      x: tKeys,
      y: tKeys.map((k) => Math.round((timeBuckets.get(k)[m] || 0) * 10) / 10),
      line: { width: 0.8, color: CONFIG.muscleColors[m] },
      fillcolor: CONFIG.muscleColors[m],
    }));
    renderPlot("mus-time-chart", areaTraces, {
      yaxis: { title: "Direct Sets" },
    });

    // D. Muscle Balance Bars
    const backSets = mm.direct["Lats"] + mm.direct["Upper/Mid Back"] + mm.direct["Lower Back"];
    const balItems = [
      { title: "Chest vs Back (Lats + Upper/Mid + Lower)", aLabel: "Chest", aVal: mm.direct["Chest"], aCol: CONFIG.muscleColors["Chest"], bLabel: "Back", bVal: backSets, bCol: CONFIG.muscleColors["Lats"] },
      { title: "Biceps vs Triceps", aLabel: "Biceps", aVal: mm.direct["Biceps"], aCol: CONFIG.muscleColors["Biceps"], bLabel: "Triceps", bVal: mm.direct["Triceps"], bCol: CONFIG.muscleColors["Triceps"] },
      { title: "Quads vs Hamstrings", aLabel: "Quads", aVal: mm.direct["Quads"], aCol: CONFIG.muscleColors["Quads"], bLabel: "Hamstrings", bVal: mm.direct["Hamstrings"], bCol: CONFIG.muscleColors["Hamstrings"] },
      { title: "Push vs Pull Movements", aLabel: "Push Sets", aVal: mm.pushSets, aCol: "#4f8ef7", bLabel: "Pull Sets", bVal: mm.pullSets, bCol: "#e6a23c" },
    ];
    document.getElementById("mus-balance-grid").innerHTML = balItems
      .map((item) => {
        const sum = item.aVal + item.bVal || 1;
        const aPct = (item.aVal / sum) * 100;
        const bPct = (item.bVal / sum) * 100;
        const ratio = item.bVal > 0 ? (item.aVal / item.bVal).toFixed(2) : "—";
        return `<div class="balance-item">
          <div style="font-size:11px;color:var(--text-muted);text-transform:uppercase;letter-spacing:0.05em;margin-bottom:4px">${esc(item.title)}</div>
          <div class="balance-labels">
            <span style="color:${item.aCol}">${esc(item.aLabel)}: ${item.aVal.toFixed(0)} (${aPct.toFixed(1)}%)</span>
            <span style="color:${item.bCol}">${esc(item.bLabel)}: ${item.bVal.toFixed(0)} (${bPct.toFixed(1)}%)</span>
          </div>
          <div class="balance-bar">
            <div style="width:${aPct}%;background:${item.aCol}"></div>
            <div style="width:${bPct}%;background:${item.bCol}"></div>
          </div>
          <div class="balance-meta"><span>Ratio (${item.aLabel}/${item.bLabel}): ${ratio}</span><span>Direct set exposure</span></div>
        </div>`;
      })
      .join("");

    // E & F. Frequency & Spacing Table
    document.getElementById("mus-spacing-body").innerHTML = sortedLegend
      .map((m) => {
        const sp = mm.spacing[m];
        return `<tr>
          <td><span class="swatch" style="background:${CONFIG.muscleColors[m]}"></span><strong>${esc(m)}</strong></td>
          <td class="num">${mm.direct[m].toFixed(1)}</td>
          <td class="num" style="color:var(--text-muted)">${mm.secondary[m].toFixed(1)}</td>
          <td class="num">${sp.days}</td>
          <td class="num">${sp.daysPerWeek.toFixed(2)}</td>
          <td class="num">${sp.medianGap !== null ? sp.medianGap.toFixed(1) + "d" : "—"}</td>
          <td class="num">${sp.consec}</td>
          <td class="mono num">${sp.lastDate || "—"} ${sp.daysSince !== null ? `(${sp.daysSince}d)` : ""}</td>
        </tr>`;
      })
      .join("");

    // G. Changes in Training Priorities
    const maxD = DATA.meta.maxDate, minD = DATA.meta.minDate;
    let aStart, aEnd, bStart, bEnd;
    if (state.musShiftMode === "6m") {
      aStart = minD; aEnd = addDays(minD, 179);
      bStart = addDays(maxD, -179); bEnd = maxD;
    } else if (state.musShiftMode === "12m") {
      aStart = minD; aEnd = addDays(minD, 364);
      bStart = addDays(maxD, -364); bEnd = maxD;
    } else {
      aStart = state.musShiftCustomAStart; aEnd = state.musShiftCustomAEnd;
      bStart = state.musShiftCustomBStart; bEnd = state.musShiftCustomBEnd;
    }
    const sessA = SESSIONS.filter((s) => s.d >= aStart && s.d <= aEnd);
    const sessB = SESSIONS.filter((s) => s.d >= bStart && s.d <= bEnd);
    const mmA = computeFilteredMuscles(sessA);
    const mmB = computeFilteredMuscles(sessB);
    const totA = activeMuscles.reduce((acc, m) => acc + mmA.direct[m], 0) || 1;
    const totB = activeMuscles.reduce((acc, m) => acc + mmB.direct[m], 0) || 1;
    const deltas = activeMuscles.map((m) => {
      const pA = (mmA.direct[m] / totA) * 100;
      const pB = (mmB.direct[m] / totB) * 100;
      return { m, diff: Math.round((pB - pA) * 10) / 10, pA: pA.toFixed(1), pB: pB.toFixed(1) };
    }).sort((a, b) => a.diff - b.diff);

    renderPlot(
      "mus-shift-chart",
      [
        {
          type: "bar",
          orientation: "h",
          y: deltas.map((d) => d.m),
          x: deltas.map((d) => d.diff),
          marker: { color: deltas.map((d) => (d.diff >= 0 ? "#2cc4a6" : "#ec6b6b")) },
          customdata: deltas.map((d) => `${d.pA}% (${aStart}..${aEnd}) -> ${d.pB}% (${bStart}..${bEnd})`),
          hovertemplate: "%{y}: %{x:+.1f} pp<br>%{customdata}<extra></extra>",
        },
      ],
      {
        margin: { l: 135, r: 20, t: 15, b: 40 },
        xaxis: { title: `Share Shift (pp): ${aStart}..${aEnd} vs ${bStart}..${bEnd}` },
      }
    );
  }

  // --- SECTION 4: STRENGTH & PRs ---
  function renderStrength(filtered, prBundle) {
    // Populate exercise dropdown cleanly
    const exSelect = document.getElementById("str-exercise-select");
    const exQuery = (document.getElementById("str-exercise-search").value || "").trim().toLowerCase();
    const exList = EX_NAMES.filter((e) => EX_SPECS[e].modality !== "non_exercise" && (!exQuery || e.toLowerCase().includes(exQuery)));
    if (exList.length && !exList.includes(state.strExercise)) {
      state.strExercise = exList[0];
    }
    exSelect.innerHTML = exList
      .map((e) => `<option value="${esc(e)}" ${e === state.strExercise ? "selected" : ""}>${esc(e)} (${EX_SPECS[e].modality.replace("_", " ")})</option>`)
      .join("");

    const ex = state.strExercise;
    const spec = EX_SPECS[ex];

    // Gather session-level progression for selected exercise across all time (and mark filtered range)
    const exSessions = [];
    const scatterPoints = [];
    for (const s of SESSIONS) {
      const rows = s.sets.filter((r) => EX_NAMES[r[0]] === ex);
      if (!rows.length) continue;
      const isRes = spec.modality === "weighted_resistance" || spec.modality === "weighted_bodyweight" || spec.modality === "bodyweight";
      const qualRes = rows.filter((r) => !isRes || r[3] > 0);
      const wRows = qualRes.filter((r) => r[2] > 0);
      const r1rm = wRows.filter((r) => r[3] >= 1 && r[3] <= state.epleyMaxReps);
      const maxW = wRows.length ? Math.max(...wRows.map((r) => r[2])) : 0;
      const max1RM = spec.modality === "weighted_resistance" && r1rm.length ? Math.max(...r1rm.map((r) => epley1RM(r[2], r[3]))) : 0;
      const bestSetVol = wRows.length ? Math.max(...wRows.map((r) => r[2] * r[3])) : 0;
      const sessVol = wRows.reduce((a, r) => a + r[2] * r[3], 0);
      const maxReps = qualRes.length ? Math.max(...qualRes.map((r) => r[3])) : 0;
      const totalReps = qualRes.reduce((a, r) => a + r[3], 0);
      const maxSec = rows.length ? Math.max(...rows.map((r) => r[5])) : 0;

      for (const r of qualRes) {
        if (r[2] > 0 || r[3] > 0) scatterPoints.push({ date: s.d, year: s.y, w: r[2], r: r[3], sec: r[5] });
      }

      exSessions.push({
        id: s.id,
        date: s.d,
        year: s.y,
        sets: qualRes.length || rows.length,
        maxW,
        max1RM: Math.round(max1RM * 100) / 100,
        bestSetVol: Math.round(bestSetVol * 100) / 100,
        sessVol: Math.round(sessVol * 100) / 100,
        maxReps,
        totalReps,
        maxSec,
        rows: qualRes,
        inRange: s.d >= state.dateStart && s.d <= state.dateEnd,
      });
    }

    const exPrs = prBundle.events.filter((e) => e.exercise === ex);
    const inRangeExSess = exSessions.filter((x) => x.inRange);
    const viewSess = inRangeExSess.length ? inRangeExSess : exSessions;

    // Added-load caveat for Pull Up / Triceps Dip
    const caveatEl = document.getElementById("str-exercise-caveat");
    if (spec.modality === "weighted_bodyweight") {
      caveatEl.style.display = "block";
      caveatEl.textContent = `${ex}: Logged weights represent added external load only, not total body+external lifted mass. Standard Epley 1RM is omitted.`;
    } else if (spec.modality === "timed_hold" || spec.modality === "cardio") {
      caveatEl.style.display = "block";
      caveatEl.textContent = `${ex}: Timed/cardio activity (${spec.notes || "tracked by duration/distance"}). Standard 1RM is omitted.`;
    } else {
      caveatEl.style.display = "none";
    }

    // Exercise KPIs
    const lastS = exSessions[exSessions.length - 1];
    const lastPr = exPrs[exPrs.length - 1];
    const daysSincePr = lastPr ? diffDays(lastPr.date, DATA.meta.maxDate) : null;
    const highW = Math.max(0, ...exSessions.map((x) => x.maxW));
    const high1RM = Math.max(0, ...exSessions.map((x) => x.max1RM));
    const highReps = Math.max(0, ...exSessions.map((x) => x.maxReps));
    const highVol = Math.max(0, ...exSessions.map((x) => x.sessVol));
    const recentPerf = lastS
      ? spec.modality === "timed_hold" || spec.modality === "cardio"
        ? `${lastS.maxSec}s`
        : `${lastS.maxW} ${state.unit} × ${lastS.maxReps}`
      : "—";

    const exKpis = [
      { label: "Sessions Logged", val: exSessions.length, foot: exSessions.length ? `${exSessions[0].date} .. ${lastS.date}` : "—" },
      { label: "Total Sets / Reps", val: `${exSessions.reduce((a, x) => a + x.sets, 0)} / ${fmtNum(exSessions.reduce((a, x) => a + x.totalReps, 0))}`, foot: "Qualifying sets" },
      { label: spec.modality === "weighted_bodyweight" ? `Max Added Load (${state.unit})` : `Highest Weight (${state.unit})`, val: highW > 0 ? fmtNum(highW, 1) : "BW", foot: `Min ${state.prMinReps} rep(s)` },
      { label: `Highest Est. 1RM (${state.unit})`, val: high1RM > 0 ? fmtNum(high1RM, 1) : "N/A", foot: spec.modality === "weighted_resistance" ? `Epley (1-${state.epleyMaxReps} reps)` : "Not applicable" },
      { label: "Max Reps / Set", val: highReps > 0 ? highReps : "—", foot: `Max sess vol: ${fmtNum(highVol)}` },
      { label: "Most Recent / PRs", val: recentPerf, foot: `${exPrs.length} PRs · ${daysSincePr !== null ? daysSincePr + "d since PR" : "Baseline only"}` },
    ];
    document.getElementById("str-ex-kpis").innerHTML = exKpis
      .map(
        (k) => `<div class="kpi-card">
          <div class="kpi-top"><span class="kpi-label">${esc(k.label)}</span></div>
          <div class="kpi-value" style="font-size:18px">${esc(k.val)}</div>
          <div class="kpi-foot">${esc(k.foot)}</div>
        </div>`
      )
      .join("");

    // B. Progression chart
    const metricDefs = {
      max_weight: { label: `Max Weight (${state.unit})`, key: "maxW", color: "#4f8ef7" },
      max_e1rm: { label: `Estimated 1RM (${state.unit})`, key: "max1RM", color: "#2cc4a6" },
      best_set_vol: { label: `Best Set Volume (${state.unit})`, key: "bestSetVol", color: "#8b7df8" },
      sess_vol: { label: `Session Volume (${state.unit})`, key: "sessVol", color: "#38bdf8" },
      max_reps: { label: "Max Reps / Set", key: "maxReps", color: "#e6a23c" },
      total_reps: { label: "Total Reps / Session", key: "totalReps", color: "#f59e0b" },
      sets: { label: "Sets / Session", key: "sets", color: "#94a3b8" },
      max_sec: { label: "Max Duration (s)", key: "maxSec", color: "#f472b6" },
    };
    const mDef = metricDefs[state.strMetric] || metricDefs.max_weight;
    const pts = viewSess.filter((x) => x[mDef.key] > 0);
    if (!pts.length) {
      showEmpty("str-prog-chart", `No qualifying ${mDef.label} observations for ${ex}`);
    } else {
      const ySeries = pts.map((x) => x[mDef.key]);
      const traces = [
        {
          type: "scatter",
          mode: "lines+markers",
          name: "Observed",
          x: pts.map((x) => x.date),
          y: ySeries,
          line: { color: mDef.color, width: 1.5 },
          marker: { size: 6, color: mDef.color },
          hovertemplate: `%{x}<br>${mDef.label}: %{y}<extra></extra>`,
        },
      ];
      if (state.strSmooth > 0 && pts.length >= 3) {
        const w = state.strSmooth;
        const sma = ySeries.map((_, i) => {
          const sl = ySeries.slice(Math.max(0, i - w + 1), i + 1);
          return Math.round((sl.reduce((a, b) => a + b, 0) / sl.length) * 100) / 100;
        });
        traces.push({
          type: "scatter",
          mode: "lines",
          name: `${w}-session rolling avg`,
          x: pts.map((x) => x.date),
          y: sma,
          line: { color: "#f8fafc", width: 2.2 },
        });
      }
      // Highlight PR markers matching metric
      const prMetricMatch = state.strMetric === "max_weight" ? "weight" : state.strMetric === "max_e1rm" ? "e1rm" : state.strMetric === "sess_vol" ? "volume" : state.strMetric === "max_sec" ? "duration" : null;
      if (prMetricMatch) {
        const matchPrs = exPrs.filter((p) => p.metric === prMetricMatch && pts.some((pt) => pt.sessionId === p.sessionId));
        if (matchPrs.length) {
          traces.push({
            type: "scatter",
            mode: "markers",
            name: "Recorded PR",
            x: matchPrs.map((p) => p.date),
            y: matchPrs.map((p) => p.val),
            marker: { symbol: "star", size: 11, color: "#fbbf24", line: { color: "#0a0e16", width: 1 } },
            hovertemplate: "PR on %{x}: %{y}<extra></extra>",
          });
        }
      }
      renderPlot("str-prog-chart", traces, { yaxis: { title: mDef.label } });
    }

    // Rep PR at Target Weight helper
    const distinctWeights = [...new Set(scatterPoints.filter((p) => p.w > 0).map((p) => p.w))].sort((a, b) => b - a);
    const twSelect = document.getElementById("str-target-weight");
    if (distinctWeights.length) {
      if (!distinctWeights.includes(Number(state.strTargetWeight))) state.strTargetWeight = distinctWeights[0];
      twSelect.innerHTML = distinctWeights.map((w) => `<option value="${w}" ${w === Number(state.strTargetWeight) ? "selected" : ""}>≥ ${w} ${state.unit}</option>`).join("");
      const qualAtW = scatterPoints.filter((p) => p.w >= Number(state.strTargetWeight) && p.r > 0);
      if (qualAtW.length) {
        const bestAtW = qualAtW.reduce((a, b) => (b.r > a.r ? b : a));
        document.getElementById("str-rep-pr-badge").textContent = `Best: ${bestAtW.r} reps @ ${bestAtW.w} ${state.unit} (${bestAtW.date})`;
      } else {
        document.getElementById("str-rep-pr-badge").textContent = "No sets at target weight";
      }
    } else {
      twSelect.innerHTML = `<option value="0">Bodyweight (0 ${state.unit})</option>`;
      const bestBw = scatterPoints.filter((p) => p.r > 0).sort((a, b) => b.r - a.r)[0];
      document.getElementById("str-rep-pr-badge").textContent = bestBw ? `Best BW: ${bestBw.r} reps (${bestBw.date})` : "—";
    }

    // F. Performance Curve (Load vs Reps colored by year)
    const curvePts = scatterPoints.filter((p) => p.w > 0 && p.r > 0);
    if (!curvePts.length) {
      showEmpty("str-curve-chart", "No weighted sets to plot Load vs Reps");
    } else {
      const yrs = [...new Set(curvePts.map((p) => p.year))].sort();
      const palette = ["#64748b", "#8b7df8", "#e6a23c", "#2cc4a6", "#4f8ef7"];
      const cTraces = yrs.map((yr, idx) => {
        const yp = curvePts.filter((p) => p.year === yr);
        return {
          type: "scatter",
          mode: "markers",
          name: String(yr),
          x: yp.map((p) => p.r),
          y: yp.map((p) => p.w),
          marker: { size: 7, opacity: 0.75, color: palette[idx % palette.length] },
          text: yp.map((p) => p.date),
          hovertemplate: "%{text}<br>%{x} reps × %{y} " + state.unit + "<extra></extra>",
        };
      });
      renderPlot("str-curve-chart", cTraces, {
        xaxis: { title: "Repetitions" },
        yaxis: { title: `Weight (${state.unit})` },
      });
    }

    // C & D. PR Timeline + Monthly PR counts (across filtered range)
    const rangePrs = prBundle.events.filter((e) => {
      if (e.date < state.dateStart || e.date > state.dateEnd) return false;
      if (state.year !== "all" && String(e.year) !== state.year) return false;
      if (state.strPrMetricFilter !== "all" && e.metric !== state.strPrMetricFilter) return false;
      return true;
    });
    if (!rangePrs.length) {
      showEmpty("str-pr-timeline-chart", "No PR events in selected filter");
      showEmpty("str-pr-monthly-chart", "No PR events in selected filter");
    } else {
      const prMColors = { weight: "#4f8ef7", e1rm: "#2cc4a6", volume: "#8b7df8", bw_reps: "#e6a23c", duration: "#f472b6" };
      const metrics = [...new Set(rangePrs.map((e) => e.metric))];
      renderPlot(
        "str-pr-timeline-chart",
        metrics.map((m) => {
          const items = rangePrs.filter((e) => e.metric === m);
          return {
            type: "scatter",
            mode: "markers",
            name: m,
            x: items.map((e) => e.date),
            y: items.map((e) => e.pctImp),
            text: items.map((e) => `${e.exercise}: ${e.prev} -> ${e.val} (+${e.absImp})`),
            marker: { size: 7, opacity: 0.8, color: prMColors[m] || "#94a3b8" },
            hovertemplate: "%{text}<br>%{x} (+%{y:.1f}%)<extra></extra>",
          };
        }),
        { yaxis: { title: "% Improvement Over Prior Best" } }
      );

      const moCounts = {};
      for (const e of rangePrs) moCounts[e.month] = (moCounts[e.month] || 0) + 1;
      const moKeys = Object.keys(moCounts).sort();
      renderPlot(
        "str-pr-monthly-chart",
        [
          {
            type: "bar",
            x: moKeys,
            y: moKeys.map((k) => moCounts[k]),
            marker: { color: "#2cc4a6" },
          },
        ],
        { yaxis: { title: "PR Events / Month" } }
      );
    }

    // Recent PRs table
    document.getElementById("str-pr-events-body").innerHTML = [...rangePrs]
      .reverse()
      .slice(0, 20)
      .map(
        (e) => `<tr class="clickable" data-session-id="${esc(e.sessionId)}">
          <td class="mono">${e.date}</td>
          <td><strong>${esc(e.exercise)}</strong></td>
          <td><span class="badge badge-blue">${esc(e.metric)}</span></td>
          <td class="num mono">${e.prev}</td>
          <td class="num mono"><strong>${e.val}</strong></td>
          <td class="num delta-pos">+${e.absImp} (+${e.pctImp.toFixed(1)}%)</td>
        </tr>`
      )
      .join("");
    document.querySelectorAll("#str-pr-events-body tr[data-session-id]").forEach((tr) => {
      tr.addEventListener("click", () => openSessionModal(tr.dataset.sessionId));
    });

    // E. Major Lift Milestones Timeline (dynamically pick top 4 weighted lifts with Weight PRs)
    const weightPrCounts = {};
    for (const e of prBundle.events) {
      if (e.metric === "weight") weightPrCounts[e.exercise] = (weightPrCounts[e.exercise] || 0) + 1;
    }
    const exSessFreq = {};
    for (const s of SESSIONS) {
      for (const exName of s._info.exercises) exSessFreq[exName] = (exSessFreq[exName] || 0) + 1;
    }
    const milestonePalette = ["#4f8ef7", "#8b7df8", "#ec6b6b", "#2cc4a6"];
    const topMilestoneNames = Object.keys(weightPrCounts)
      .filter((n) => EX_SPECS[n] && EX_SPECS[n].modality === "weighted_resistance")
      .sort((a, b) => (exSessFreq[b] || 0) - (exSessFreq[a] || 0))
      .slice(0, 4);
    if (!topMilestoneNames.length) {
      showEmpty("str-milestones-chart", "No Weight PR milestones recorded yet");
    } else {
      const mileTraces = topMilestoneNames.map((name, idx) => {
        const mPrs = prBundle.events.filter((e) => e.exercise === name && e.metric === "weight");
        return {
          type: "scatter",
          mode: "lines+markers",
          name,
          x: mPrs.map((p) => p.date),
          y: mPrs.map((p) => p.val),
          line: { width: 2, color: milestonePalette[idx % milestonePalette.length], shape: "hv" },
          marker: { size: 7 },
          text: mPrs.map((p) => `${p.meta.w} ${state.unit} × ${p.meta.r}`),
          hovertemplate: `${name}<br>%{x}: %{text}<extra></extra>`,
        };
      });
      renderPlot("str-milestones-chart", mileTraces, {
        yaxis: { title: `Weight PR Progression (${state.unit})` },
      });
    }

    // G. Leaderboards (Strongest & Most Improved with >= 10 sessions, grouped cleanly)
    const lbRows = [];
    for (const exName of EX_NAMES) {
      const sp = EX_SPECS[exName];
      if (sp.modality !== "weighted_resistance") continue;
      const exPr = prBundle.events.filter((e) => e.exercise === exName);
      const sessList = [];
      for (const s of SESSIONS) {
        const rs = s.sets.filter((r) => EX_NAMES[r[0]] === exName && r[2] > 0 && r[3] >= 1 && r[3] <= state.epleyMaxReps);
        if (rs.length) {
          sessList.push({
            date: s.d,
            maxW: Math.max(...rs.map((r) => r[2])),
            max1RM: Math.max(...rs.map((r) => epley1RM(r[2], r[3]))),
          });
        }
      }
      if (sessList.length < 10) continue;
      const earlyMed = sessList.slice(0, 3).map((x) => x.max1RM).sort((a, b) => a - b)[1];
      const recMed = sessList.slice(-3).map((x) => x.max1RM).sort((a, b) => a - b)[1];
      const pctGain = earlyMed > 0 ? ((recMed - earlyMed) / earlyMed) * 100 : 0;
      const lastPrDt = exPr.length ? exPr[exPr.length - 1].date : sessList[0].date;
      lbRows.push({
        ex: exName,
        equip: sp.equipment,
        sessions: sessList.length,
        peakW: Math.max(...sessList.map((x) => x.maxW)),
        peak1RM: Math.max(...sessList.map((x) => x.max1RM)),
        pctGain,
        daysNoPr: diffDays(lastPrDt, DATA.meta.maxDate),
      });
    }
    lbRows.sort((a, b) => b.pctGain - a.pctGain);
    document.getElementById("str-leaderboard-body").innerHTML = lbRows
      .slice(0, 15)
      .map(
        (r) => `<tr class="clickable" data-jump-ex="${esc(r.ex)}">
          <td><strong>${esc(r.ex)}</strong></td>
          <td><span class="badge">${esc(r.equip)}</span></td>
          <td class="num">${r.sessions}</td>
          <td class="num mono">${r.peakW.toFixed(1)}</td>
          <td class="num mono">${r.peak1RM.toFixed(1)}</td>
          <td class="num ${r.pctGain >= 0 ? "delta-pos" : "delta-neg"}">${r.pctGain >= 0 ? "+" : ""}${r.pctGain.toFixed(1)}%</td>
          <td class="num">${r.daysNoPr}d</td>
        </tr>`
      )
      .join("");
    document.querySelectorAll("#str-leaderboard-body tr[data-jump-ex]").forEach((tr) => {
      tr.addEventListener("click", () => {
        state.strExercise = tr.dataset.jumpEx;
        renderStrength(filtered, prBundle);
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    });
  }

  // --- SECTION 5: TRAINING PATTERNS & RATINGS ---
  function renderPatterns(filtered) {
    if (!filtered.length) {
      ["pat-split-chart", "pat-style-chart", "pat-rep-chart", "pat-div-chart", "pat-vol-chart", "pat-dur-chart", "pat-dur-scatter", "pat-rat-dist", "pat-rat-trend"].forEach((id) =>
        showEmpty(id, "No sessions in selected filter")
      );
      return;
    }

    // A. Workout Split Evolution across months
    const moCat = new Map();
    for (const s of filtered) {
      if (!moCat.has(s.m)) moCat.set(s.m, {});
      moCat.get(s.m)[s.cat] = (moCat.get(s.m)[s.cat] || 0) + 1;
    }
    const months = [...moCat.keys()].sort();
    const splitTraces = CONFIG.workoutCategories.map((cat) => ({
      type: "bar",
      name: cat,
      x: months,
      y: months.map((m) => {
        const tot = Object.values(moCat.get(m)).reduce((a, b) => a + b, 0) || 1;
        const c = moCat.get(m)[cat] || 0;
        return state.patSplitRel ? Math.round((c / tot) * 1000) / 10 : c;
      }),
      marker: { color: CONFIG.categoryColors[cat] },
    }));
    renderPlot("pat-split-chart", splitTraces, {
      barmode: "stack",
      yaxis: { title: state.patSplitRel ? "% of Sessions" : "Sessions" },
    });

    // B1. Named Workout Style (Zwaar vs Reps vs Standard...) by year
    const styles = ["Heavy (Zwaar)", "Repetition (Reps)", "Standard", "Home / Travel", "Light / Sick"];
    const styleColors = { "Heavy (Zwaar)": "#ec6b6b", "Repetition (Reps)": "#2cc4a6", Standard: "#4f8ef7", "Home / Travel": "#e6a23c", "Light / Sick": "#94a3b8" };
    const yrs = [...new Set(filtered.map((s) => s.y))].sort();
    renderPlot(
      "pat-style-chart",
      styles.map((st) => ({
        type: "bar",
        name: st,
        x: yrs.map(String),
        y: yrs.map((yr) => {
          const ys = filtered.filter((s) => s.y === yr);
          const cnt = ys.filter((s) => s.sty === st).length;
          return ys.length ? Math.round((cnt / ys.length) * 1000) / 10 : 0;
        }),
        marker: { color: styleColors[st] },
      })),
      { barmode: "stack", yaxis: { title: "% of Sessions" } }
    );

    // B2. Independent Rep Range Distribution by year
    const rBuckets = ["1-5", "6-8", "9-12", "13-20", "21+"];
    const rColors = { "1-5": "#ec6b6b", "6-8": "#e6a23c", "9-12": "#4f8ef7", "13-20": "#2cc4a6", "21+": "#8b7df8" };
    renderPlot(
      "pat-rep-chart",
      rBuckets.map((rb) => ({
        type: "bar",
        name: `${rb} reps`,
        x: yrs.map(String),
        y: yrs.map((yr) => {
          let tot = 0, match = 0;
          for (const s of filtered) {
            if (s.y !== yr) continue;
            for (const r of s._info.res) {
              if (r.r > 0) {
                tot++;
                if (repBucket(r.r) === rb) match++;
              }
            }
          }
          return state.patRepRel ? (tot ? Math.round((match / tot) * 1000) / 10 : 0) : match;
        }),
        marker: { color: rColors[rb] },
      })),
      { barmode: "stack", yaxis: { title: state.patRepRel ? "% of Resistance Sets" : "Sets" } }
    );

    // C. Exercise Selection Diversity by Month & Yearly top exercises
    const moEx = new Map();
    for (const s of filtered) {
      if (!moEx.has(s.m)) moEx.set(s.m, new Set());
      for (const ex of s._info.exercises) moEx.get(s.m).add(ex);
    }
    renderPlot(
      "pat-div-chart",
      [
        {
          type: "scatter",
          mode: "lines+markers",
          x: months,
          y: months.map((m) => moEx.get(m).size),
          line: { color: "#38bdf8", width: 2 },
          marker: { size: 5 },
          name: "Distinct exercises",
        },
      ],
      { yaxis: { title: "Distinct Exercises / Month", rangemode: "tozero" } }
    );

    // Top exercises for selected year
    const yrSel = document.getElementById("pat-year-select");
    const allYrs = [...new Set(SESSIONS.map((s) => s.y))].sort();
    yrSel.innerHTML = allYrs.map((y) => `<option value="${y}" ${String(y) === state.patYearFocus ? "selected" : ""}>${y}</option>`).join("");
    const yrExCounts = {};
    const priorExSet = new Set();
    for (const s of SESSIONS) {
      if (s.y < Number(state.patYearFocus)) {
        for (const e of s._info.exercises) priorExSet.add(e);
      } else if (String(s.y) === state.patYearFocus) {
        for (const e of s._info.exercises) yrExCounts[e] = (yrExCounts[e] || 0) + 1;
      }
    }
    const topYrEx = Object.entries(yrExCounts).sort((a, b) => b[1] - a[1]).slice(0, 10);
    const newInYr = Object.keys(yrExCounts).filter((e) => !priorExSet.has(e));
    document.getElementById("pat-ex-year-body").innerHTML = topYrEx
      .map(
        ([e, cnt]) => `<tr class="clickable" data-jump-ex="${esc(e)}">
          <td><strong>${esc(e)}</strong></td>
          <td class="num">${cnt}</td>
          <td>${!priorExSet.has(e) ? `<span class="badge badge-teal">New in ${state.patYearFocus}</span>` : `<span class="badge">Continuing</span>`}</td>
        </tr>`
      )
      .join("");
    document.getElementById("pat-new-ex-note").textContent = `${newInYr.length} newly introduced exercise(s) in ${state.patYearFocus}.`;
    document.querySelectorAll("#pat-ex-year-body tr[data-jump-ex]").forEach((tr) => {
      tr.addEventListener("click", () => {
        state.strExercise = tr.dataset.jumpEx;
        switchTab("strength");
      });
    });

    // D. Volume & Duration-adjusted Density over months
    const moStats = new Map();
    for (const s of filtered) {
      if (!moStats.has(s.m)) moStats.set(s.m, { sess: 0, sets: 0, reps: 0, validSets: 0, validMin: 0 });
      const b = moStats.get(s.m);
      b.sess++;
      b.sets += s._info.res.length;
      b.reps += s._info.totalReps;
      if (isDurValid(s)) {
        b.validSets += s._info.res.length;
        b.validMin += s.dMin;
      }
    }
    renderPlot(
      "pat-vol-chart",
      [
        {
          type: "scatter",
          mode: "lines",
          name: "Avg Sets / Session",
          x: months,
          y: months.map((m) => Math.round((moStats.get(m).sets / moStats.get(m).sess) * 10) / 10),
          line: { color: "#4f8ef7", width: 2 },
        },
        {
          type: "scatter",
          mode: "lines",
          name: "Set Density (sets/min, valid dur)",
          yaxis: "y2",
          x: months,
          y: months.map((m) => {
            const b = moStats.get(m);
            return b.validMin > 0 ? Math.round((b.validSets / b.validMin) * 100) / 100 : null;
          }),
          line: { color: "#2cc4a6", width: 2 },
        },
      ],
      {
        yaxis: { title: "Avg Sets / Session" },
        yaxis2: { title: "Sets / Minute", overlaying: "y", side: "right", showgrid: false },
      }
    );

    // E. Session Duration Distribution & Efficiency Scatter
    const validDur = filtered.filter(isDurValid);
    if (!validDur.length) {
      showEmpty("pat-dur-chart", "No valid-duration sessions in filter");
      showEmpty("pat-dur-scatter", "No valid-duration sessions in filter");
    } else {
      renderPlot(
        "pat-dur-chart",
        [
          {
            type: "box",
            x: validDur.map((s) => s.cat),
            y: validDur.map((s) => s.dMin),
            marker: { color: "#4f8ef7" },
            boxpoints: "outliers",
          },
        ],
        { yaxis: { title: "Valid Duration (min)" }, xaxis: { tickangle: -20 } }
      );
      renderPlot(
        "pat-dur-scatter",
        [
          {
            type: "scatter",
            mode: "markers",
            x: validDur.map((s) => s.dMin),
            y: validDur.map((s) => s._info.res.length),
            text: validDur.map((s) => `${s.d} · ${s.wn}`),
            marker: { size: 6, opacity: 0.65, color: validDur.map((s) => CONFIG.categoryColors[s.cat] || "#64748b") },
            hovertemplate: "%{text}<br>%{x:.0f} min · %{y} sets<extra></extra>",
          },
        ],
        { xaxis: { title: "Valid Duration (min)" }, yaxis: { title: "Resistance Sets" } }
      );
    }

    // F. Training Progression Around Gaps (>= 14 inactive days)
    const allDates = [...new Set(SESSIONS.filter((s) => s._hasActivity).map((s) => s.d))].sort();
    const bigGaps = [];
    for (let i = 1; i < allDates.length; i++) {
      const rest = diffDays(allDates[i - 1], allDates[i]) - 1;
      if (rest >= 14) bigGaps.push({ from: allDates[i - 1], to: allDates[i], rest });
    }
    bigGaps.sort((a, b) => b.rest - a.rest);
    const gapSel = document.getElementById("pat-gap-select");
    if (bigGaps.length) {
      gapSel.innerHTML = bigGaps.map((g, i) => `<option value="${i}" ${i === state.patGapIndex ? "selected" : ""}>${g.from} → ${g.to} (${g.rest}d gap)</option>`).join("");
      const g = bigGaps[Math.min(state.patGapIndex, bigGaps.length - 1)];
      const preStart = addDays(g.from, -29);
      const postEnd = addDays(g.to, 29);
      const preSess = SESSIONS.filter((s) => s.d >= preStart && s.d <= g.from);
      const postSess = SESSIONS.filter((s) => s.d >= g.to && s.d <= postEnd);
      // Dynamically find top shared weighted resistance exercise across both pre- and post-gap windows
      const preByEx = {}, postByEx = {};
      for (const s of preSess) {
        for (const r of s.sets) {
          const n = EX_NAMES[r[0]];
          if (EX_SPECS[n] && EX_SPECS[n].modality === "weighted_resistance" && r[2] > 0 && r[3] >= 1 && r[3] <= state.epleyMaxReps) {
            (preByEx[n] = preByEx[n] || []).push(epley1RM(r[2], r[3]));
          }
        }
      }
      for (const s of postSess) {
        for (const r of s.sets) {
          const n = EX_NAMES[r[0]];
          if (EX_SPECS[n] && EX_SPECS[n].modality === "weighted_resistance" && r[2] > 0 && r[3] >= 1 && r[3] <= state.epleyMaxReps) {
            (postByEx[n] = postByEx[n] || []).push(epley1RM(r[2], r[3]));
          }
        }
      }
      const sharedEx = Object.keys(preByEx).filter((n) => postByEx[n]).sort((a, b) => (preByEx[b].length + postByEx[b].length) - (preByEx[a].length + postByEx[a].length))[0];
      const preNote = sharedEx ? ` · ${sharedEx} max e1RM ${Math.max(...preByEx[sharedEx]).toFixed(1)} ${state.unit}` : "";
      const postNote = sharedEx ? ` · ${sharedEx} max e1RM ${Math.max(...postByEx[sharedEx]).toFixed(1)} ${state.unit}` : "";
      document.getElementById("pat-gap-summary").innerHTML = `
        <div class="info-box">
          <strong>30d Pre-Gap (${preStart}..${g.from}):</strong> ${preSess.length} sessions · ${preSess.reduce((a, s) => a + s._info.res.length, 0)} sets${preNote}<br>
          <strong>30d Post-Gap (${g.to}..${postEnd}):</strong> ${postSess.length} sessions · ${postSess.reduce((a, s) => a + s._info.res.length, 0)} sets${postNote}
        </div>`;
    } else {
      gapSel.innerHTML = `<option>No gaps ≥ 14 days</option>`;
      document.getElementById("pat-gap-summary").innerHTML = `<div class="info-box">No gaps ≥ 14 inactive days recorded in this dataset.</div>`;
    }

    // G. Workout Ratings
    const rated = filtered.filter((s) => s.rat !== null);
    if (!rated.length) {
      const emptyMsg = DATA.audit.rating_rows === 0
        ? "No 'Rating' exercise rows found in this CSV export"
        : "No workout ratings in selected date range";
      showEmpty("pat-rat-dist", emptyMsg);
      showEmpty("pat-rat-trend", emptyMsg);
      document.getElementById("pat-rat-meta").textContent = emptyMsg;
      document.getElementById("pat-rat-extremes").innerHTML = "";
    } else {
      const avgRat = rated.reduce((a, s) => a + s.rat, 0) / rated.length;
      document.getElementById("pat-rat-meta").textContent = `Sample size n = ${rated.length} rated workouts (mean ${avgRat.toFixed(2)}/5). Subjective session rating, not set RPE; associations are descriptive only.`;
      const rCounts = { 1: 0, 2: 0, 3: 0, 4: 0, 5: 0 };
      for (const s of rated) rCounts[s.rat] = (rCounts[s.rat] || 0) + 1;
      const rKeys = rCounts[1] > 0 ? [1, 2, 3, 4, 5] : [2, 3, 4, 5];
      const rColMap = { 1: "#ef4444", 2: "#ec6b6b", 3: "#e6a23c", 4: "#4f8ef7", 5: "#2cc4a6" };
      renderPlot(
        "pat-rat-dist",
        [
          {
            type: "bar",
            x: rKeys.map((k) => `Rating ${k}`),
            y: rKeys.map((k) => rCounts[k]),
            marker: { color: rKeys.map((k) => rColMap[k]) },
          },
        ],
        { yaxis: { title: "Rated Sessions" } }
      );

      const ratMo = new Map();
      for (const s of rated) {
        if (!ratMo.has(s.m)) ratMo.set(s.m, []);
        ratMo.get(s.m).push(s.rat);
      }
      const rMos = [...ratMo.keys()].sort();
      renderPlot(
        "pat-rat-trend",
        [
          {
            type: "scatter",
            mode: "lines+markers",
            x: rMos,
            y: rMos.map((m) => {
              const arr = ratMo.get(m);
              return Math.round((arr.reduce((a, b) => a + b, 0) / arr.length) * 100) / 100;
            }),
            text: rMos.map((m) => `n=${ratMo.get(m).length}`),
            line: { color: "#2cc4a6", width: 2 },
            hovertemplate: "%{x}<br>Mean Rating: %{y:.2f}/5 (%{text})<extra></extra>",
          },
        ],
        { yaxis: { title: "Mean Monthly Rating", range: [1.5, 5.2] } }
      );

      const lows = rated.filter((s) => s.rat <= 3).sort((a, b) => a.rat - b.rat || b.id.localeCompare(a.id)).slice(0, 6);
      const highs = rated.filter((s) => s.rat === 5).sort((a, b) => b.id.localeCompare(a.id)).slice(0, 6);
      document.getElementById("pat-rat-extremes").innerHTML = [...lows, ...highs]
        .map(
          (s) => `<tr class="clickable" data-session-id="${esc(s.id)}">
            <td class="mono">${s.d}</td>
            <td><strong>${esc(s.wn)}</strong></td>
            <td>${esc(s.cat)}</td>
            <td class="num"><span class="badge ${s.rat === 5 ? "badge-teal" : s.rat <= 2 ? "badge-red" : "badge-amber"}">${s.rat}/5</span></td>
            <td class="num">${isDurValid(s) ? Math.round(s.dMin) + "m" : esc(s.dRaw) + " ⚠"}</td>
            <td class="num">${s._info.res.length} sets</td>
          </tr>`
        )
        .join("");
      document.querySelectorAll("#pat-rat-extremes tr[data-session-id]").forEach((tr) => {
        tr.addEventListener("click", () => openSessionModal(tr.dataset.sessionId));
      });
    }
  }

  // --- SECTION 6: WORKOUT EXPLORER ---
  function getExplorerSessions(filtered) {
    const q = state.expSearch.trim().toLowerCase();
    let list = filtered.filter((s) => {
      if (state.expDurFilter === "valid" && !isDurValid(s)) return false;
      if (state.expDurFilter === "flagged" && isDurValid(s)) return false;
      if (!q) return true;
      return (
        s.wn.toLowerCase().includes(q) ||
        s.cat.toLowerCase().includes(q) ||
        s.d.includes(q) ||
        s._info.exercises.some((e) => e.toLowerCase().includes(q))
      );
    });

    const col = state.expSortCol;
    const dir = state.expSortDir === "asc" ? 1 : -1;
    list.sort((a, b) => {
      let va, vb;
      if (col === "id") { va = a.id; vb = b.id; }
      else if (col === "wn") { va = a.wn; vb = b.wn; }
      else if (col === "cat") { va = a.cat; vb = b.cat; }
      else if (col === "ex") { va = a._info.exercises.length; vb = b._info.exercises.length; }
      else if (col === "sets") { va = a._info.res.length; vb = b._info.res.length; }
      else if (col === "reps") { va = a._info.totalReps; vb = b._info.totalReps; }
      else if (col === "ton") { va = a._info.tonnage; vb = b._info.tonnage; }
      else if (col === "dur") { va = a.dMin; vb = b.dMin; }
      else if (col === "rat") { va = a.rat || 0; vb = b.rat || 0; }
      return va < vb ? -dir : va > vb ? dir : 0;
    });
    return list;
  }

  function renderExplorer(filtered) {
    const rows = getExplorerSessions(filtered);
    const totalPages = Math.max(1, Math.ceil(rows.length / state.expPageSize));
    if (state.expPage > totalPages) state.expPage = totalPages;
    const start = (state.expPage - 1) * state.expPageSize;
    const pageRows = rows.slice(start, start + state.expPageSize);

    document.getElementById("exp-count-label").textContent = `${rows.length} session(s) matching filters`;
    document.getElementById("exp-page-info").textContent = `Page ${state.expPage} of ${totalPages}`;
    document.getElementById("exp-body").innerHTML = pageRows.length
      ? pageRows
          .map((s) => {
            const muscles = Object.entries(s._info.muscleDirect)
              .filter(([m]) => m !== "Other / Unclassified")
              .sort((a, b) => b[1] - a[1])
              .slice(0, 2)
              .map(([m]) => `<span class="badge" style="border-left:3px solid ${CONFIG.muscleColors[m]}">${esc(m)}</span>`)
              .join(" ");
            const durHtml = isDurValid(s) ? `${Math.round(s.dMin)}m` : `<span class="badge badge-amber">${esc(s.dRaw)} ⚠</span>`;
            const ratHtml = s.rat ? `<span class="badge badge-teal">${s.rat}/5</span>` : "—";
            return `<tr class="clickable" data-session-id="${esc(s.id)}">
              <td class="mono">${s.d} <span style="color:var(--text-muted)">${s.t}</span></td>
              <td><strong>${esc(s.wn)}</strong></td>
              <td><span class="badge" style="background:${CONFIG.categoryColors[s.cat]}22;color:${CONFIG.categoryColors[s.cat]}">${esc(s.cat)}</span></td>
              <td>${muscles || "—"}</td>
              <td class="num">${s._info.exercises.length}</td>
              <td class="num">${s._info.res.length}</td>
              <td class="num">${fmtNum(s._info.totalReps)}</td>
              <td class="num mono">${fmtNum(s._info.tonnage, 0)}</td>
              <td class="num">${durHtml}</td>
              <td class="num">${ratHtml}</td>
            </tr>`;
          })
          .join("")
      : `<tr><td colspan="10" style="text-align:center;color:var(--text-muted);padding:24px">No workouts match your search/filters.</td></tr>`;

    document.querySelectorAll("#exp-body tr[data-session-id]").forEach((tr) => {
      tr.addEventListener("click", () => openSessionModal(tr.dataset.sessionId));
    });
  }

  function exportExplorerCsv(filtered) {
    const rows = getExplorerSessions(filtered);
    const headers = ["SessionTimestamp", "Date", "WorkoutName", "Category", "Style", "PrimaryMuscles", "Exercises", "ResistanceSets", "Reps", `Tonnage_${state.unit}`, "DurationRaw", "DurationMin", "DurationValid", "Rating"];
    const lines = [headers.join(",")];
    for (const s of rows) {
      const muscles = Object.entries(s._info.muscleDirect).sort((a, b) => b[1] - a[1]).slice(0, 3).map((x) => x[0]).join("; ");
      const vals = [
        s.id,
        s.d,
        `"${s.wn.replace(/"/g, '""')}"`,
        `"${s.cat}"`,
        `"${s.sty}"`,
        `"${muscles}"`,
        s._info.exercises.length,
        s._info.res.length,
        s._info.totalReps,
        s._info.tonnage.toFixed(1),
        `"${s.dRaw}"`,
        s.dMin.toFixed(1),
        isDurValid(s),
        s.rat ?? "",
      ];
      lines.push(vals.join(","));
    }
    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `strong-workouts-${state.dateStart}-to-${state.dateEnd}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  // --- SECTION 7: DATA QUALITY ---
  function renderQuality() {
    const au = DATA.audit;
    const curFlagged = SESSIONS.filter((s) => !isDurValid(s));

    const inferredCnt = (au.inferred_exercises || []).length;
    const ratSuffix = au.rating_rows > 0 ? " + 1 Rating" : "";
    const rpeFoot = au.rpe_non_empty_rows > 0 ? `${au.rating_rows} Rating rows; ${au.rpe_non_empty_rows} RPE sets` : `${au.rating_rows} Ratings; RPE column empty`;

    const qKpis = [
      { label: "CSV Rows Loaded", val: fmtNum(au.raw_rows), foot: "Exact set-level rows" },
      { label: "Reconstructed Sessions", val: fmtNum(au.sessions_loaded), foot: `${au.distinct_training_days} active training days / ${au.distinct_logged_dates} dates` },
      { label: "Mapped Exercises", val: `${au.distinct_exercises_mapped} / ${au.distinct_exercises_total}`, foot: `${inferredCnt ? inferredCnt + " keyword-inferred · " : ""}${au.unclassified_exercises.length} unclassified${ratSuffix}` },
      { label: "Duration Outliers", val: fmtNum(curFlagged.length), foot: `Outside ${state.minDurMin}m – ${state.maxDurMin}m` },
      { label: "Rating / RPE Rows", val: `${au.rating_rows} / ${au.rpe_non_empty_rows}`, foot: rpeFoot },
      { label: "Zero-Weight Resistance", val: fmtNum(au.zero_weight_resistance_sets), foot: "Bodyweight & unloaded sets" },
    ];
    document.getElementById("dq-kpis").innerHTML = qKpis
      .map((k) => `<div class="kpi-card"><div class="kpi-top"><span class="kpi-label">${esc(k.label)}</span></div><div class="kpi-value" style="font-size:20px">${esc(k.val)}</div><div class="kpi-foot">${esc(k.foot)}</div></div>`)
      .join("");

    document.getElementById("dq-dur-body").innerHTML = curFlagged
      .map(
        (s) => `<tr class="clickable" data-session-id="${esc(s.id)}">
          <td class="mono">${s.id}</td>
          <td><strong>${esc(s.wn)}</strong></td>
          <td class="mono">${esc(s.dRaw)}</td>
          <td class="num">${s.dMin.toFixed(1)}m</td>
          <td><span class="badge badge-amber">${s.dMin > state.maxDurMin ? "Exceeds max" : "Below min"}</span></td>
          <td class="num">${s._info.res.length + s._info.timed.length + s._info.cardio.length}</td>
        </tr>`
      )
      .join("");
    document.querySelectorAll("#dq-dur-body tr[data-session-id]").forEach((tr) => {
      tr.addEventListener("click", () => openSessionModal(tr.dataset.sessionId));
    });

    document.getElementById("dq-unclass-body").innerHTML = au.unclassified_exercises
      .map(
        (u) => `<tr>
          <td><strong>${esc(u.exercise)}</strong></td>
          <td><span class="badge">${esc(u.modality)}</span></td>
          <td class="num">${u.rows}</td>
          <td style="color:var(--text-secondary)">${esc(u.notes)}</td>
        </tr>`
      )
      .join("");

    const zeroIssues = [
      ...au.zero_rep_weighted_rows.map((z) => ({ ...z, kind: "Weight > 0, Reps = 0 (likely failed attempt)" })),
      ...au.zero_measurement_rows.map((z) => ({ ...z, weight: 0, reps: 0, kind: "All measurements zero" })),
    ];
    document.getElementById("dq-zero-body").innerHTML = zeroIssues
      .map(
        (z) => `<tr class="clickable" data-session-id="${esc(z.date)}">
          <td class="mono">${esc(z.date)}</td>
          <td>${esc(z.exercise)}</td>
          <td class="num mono">${z.weight}</td>
          <td class="num">${z.reps}</td>
          <td style="color:var(--text-secondary)">${esc(z.kind)}</td>
        </tr>`
      )
      .join("");
    document.querySelectorAll("#dq-zero-body tr[data-session-id]").forEach((tr) => {
      tr.addEventListener("click", () => openSessionModal(tr.dataset.sessionId));
    });

    document.getElementById("dq-dup-body").innerHTML = au.duplicate_rows
      .map(
        (d) => `<tr class="clickable" data-session-id="${esc(d.date)}">
          <td class="mono">${esc(d.date)}</td>
          <td>${esc(d.exercise)}</td>
          <td class="num">${d.set_order}</td>
          <td class="num mono">${d.weight} × ${d.reps} (${d.seconds}s)</td>
          <td class="num">${d.count}× (rows ${d.rows.join(", ")})</td>
        </tr>`
      )
      .join("");
    document.querySelectorAll("#dq-dup-body tr[data-session-id]").forEach((tr) => {
      tr.addEventListener("click", () => openSessionModal(tr.dataset.sessionId));
    });

    document.getElementById("dq-cov-body").innerHTML = au.coverage_by_year
      .map(
        (c) => `<tr>
          <td><strong>${c.year}</strong> ${c.is_partial ? `<span class="badge badge-amber">Incomplete</span>` : ""}</td>
          <td class="num">${c.sessions}</td>
          <td class="num">${c.training_days}</td>
          <td class="num">${fmtNum(c.resistance_sets)}</td>
          <td class="num">${c.timed_cardio_sets}</td>
          <td class="num">${c.ratings}</td>
          <td class="num">${c.invalid_durations}</td>
          <td class="mono">${c.min_date} .. ${c.max_date}</td>
        </tr>`
      )
      .join("");
  }

  // --- MODALS (Session Detail & Day Detail) ---
  function openSessionModal(sessionId) {
    const s = SESSIONS.find((x) => x.id === sessionId);
    if (!s) return;
    const prBundle = computeAllPrEvents();
    const sessPrs = prBundle.events.filter((e) => e.sessionId === s.id);
    const prByEx = {};
    for (const p of sessPrs) {
      if (!prByEx[p.exercise]) prByEx[p.exercise] = [];
      prByEx[p.exercise].push(p);
    }

    document.getElementById("modal-title").textContent = `${s.wn} — ${s.d} ${s.t}`;
    const durTag = isDurValid(s) ? `${Math.round(s.dMin)} min` : `${s.dRaw} (Flagged Duration Outlier)`;
    const ratTag = s.rat ? ` · Rating: ${s.rat}/5` : "";
    document.getElementById("modal-sub").textContent = `${s.cat} (${s.sty}) · ${durTag}${ratTag}`;

    // Group sets by exercise preserving order
    const exGroups = [];
    const exMap = new Map();
    for (const r of s.sets) {
      const ex = EX_NAMES[r[0]];
      if (!exMap.has(ex)) {
        const g = { ex, rows: [] };
        exMap.set(ex, g);
        exGroups.push(g);
      }
      exMap.get(ex).rows.push(r);
    }

    let bodyHtml = "";
    if (s.notes && s.notes.length) {
      bodyHtml += `<div class="info-box"><strong>Workout Note:</strong> ${s.notes.map(esc).join(" | ")}</div>`;
    }

    for (const grp of exGroups) {
      const spec = EX_SPECS[grp.ex];
      // Find previous occurrence of this exercise before s.id
      let prevInfo = "First recorded occurrence";
      for (let i = SESSIONS.indexOf(s) - 1; i >= 0; i--) {
        const prevS = SESSIONS[i];
        const pRows = prevS.sets.filter((r) => EX_NAMES[r[0]] === grp.ex);
        if (pRows.length) {
          const topR = pRows.reduce((a, b) => (b[2] > a[2] || (b[2] === a[2] && b[3] > a[3]) ? b : a));
          prevInfo = `Prev (${prevS.d}): ${pRows.length} sets, top ${topR[2] > 0 ? topR[2] + " " + state.unit + " × " + topR[3] : topR[3] ? topR[3] + " reps" : topR[5] + "s"}`;
          break;
        }
      }
      const prs = (prByEx[grp.ex] || [])
        .map((p) => `<span class="badge badge-teal">PR ${esc(p.metric)}: ${p.val} (+${p.absImp})</span>`)
        .join(" ");

      const setRowsHtml = grp.rows
        .map((r) => {
          const wLabel = r[2] > 0 ? `${r[2]} ${state.unit}${spec.modality === "weighted_bodyweight" ? " (added)" : ""}` : "BW / 0";
          const noteHtml = r[7] ? `<span style="color:var(--text-secondary)">${esc(r[7])}</span>` : "—";
          return `<tr>
            <td class="num">${r[1]}</td>
            <td class="num mono">${wLabel}</td>
            <td class="num">${r[3] || "—"}</td>
            <td class="num">${r[5] > 0 ? r[5] + "s" : "—"}</td>
            <td class="num">${r[6] > 0 ? r[6] : "—"}</td>
            <td>${noteHtml}</td>
          </tr>`;
        })
        .join("");

      bodyHtml += `<div class="exercise-block">
        <div class="exercise-block-head">
          <div>
            <strong>${esc(grp.ex)}</strong> <span class="badge">${esc(spec.modality.replace("_", " "))}</span> ${prs}
            <div style="font-size:11px;color:var(--text-muted);margin-top:2px">${esc(prevInfo)}</div>
          </div>
          <button class="btn btn-sm btn-primary modal-jump-ex" data-ex="${esc(grp.ex)}">View Progression →</button>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th class="num">Set</th><th class="num">Weight</th><th class="num">Reps</th><th class="num">Sec</th><th class="num">Dist</th><th>Note</th></tr></thead>
            <tbody>${setRowsHtml}</tbody>
          </table>
        </div>
      </div>`;
    }

    document.getElementById("modal-body").innerHTML = bodyHtml || `<div class="empty-state"><strong>No exercise rows</strong></div>`;
    document.getElementById("modal-backdrop").classList.add("open");

    document.querySelectorAll(".modal-jump-ex").forEach((btn) => {
      btn.addEventListener("click", () => {
        closeModal();
        state.strExercise = btn.dataset.ex;
        switchTab("strength");
      });
    });
  }

  function openDayModal(dateStr) {
    const daySess = SESSIONS.filter((s) => s.d === dateStr);
    if (!daySess.length) return;
    if (daySess.length === 1) {
      openSessionModal(daySess[0].id);
      return;
    }
    document.getElementById("modal-title").textContent = `Workouts on ${dateStr} (${daySess.length} sessions)`;
    document.getElementById("modal-sub").textContent = "Click any session below to inspect full sets and PRs";
    document.getElementById("modal-body").innerHTML = daySess
      .map(
        (s) => `<div class="exercise-block clickable" style="cursor:pointer" data-open-sess="${esc(s.id)}">
          <div class="exercise-block-head">
            <div><strong>${esc(s.wn)}</strong> · ${s.t} <span class="badge badge-blue">${esc(s.cat)}</span></div>
            <div class="mono">${s._info.res.length} sets · ${isDurValid(s) ? Math.round(s.dMin) + "m" : esc(s.dRaw) + " ⚠"}</div>
          </div>
          <div style="font-size:12px;color:var(--text-secondary)">${s._info.exercises.map(esc).join(" · ")}</div>
        </div>`
      )
      .join("");
    document.getElementById("modal-backdrop").classList.add("open");
    document.querySelectorAll("[data-open-sess]").forEach((el) => {
      el.addEventListener("click", () => openSessionModal(el.dataset.openSess));
    });
  }

  function closeModal() {
    document.getElementById("modal-backdrop").classList.remove("open");
  }

  // --- Navigation & Global Filter Wiring ---
  function switchTab(tab) {
    state.activeTab = tab;
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
    document.querySelectorAll(".section-view").forEach((v) => v.classList.toggle("active", v.id === `view-${tab}`));
    document.getElementById("sidebar").classList.remove("open");
    renderActiveSection();
    if (typeof requestAnimationFrame === "function") {
      requestAnimationFrame(() => {
        document.querySelectorAll(`#view-${tab} .chart-box`).forEach((box) => {
          if (box._fullLayout && Plotly.Plots && Plotly.Plots.resize) {
            try { Plotly.Plots.resize(box); } catch (_) {}
          }
        });
      });
    }
  }

  function applyPreset(preset) {
    state.preset = preset;
    const maxD = DATA.meta.maxDate;
    const minD = DATA.meta.minDate;
    state.dateEnd = maxD;
    if (preset === "all") state.dateStart = minD;
    else if (preset === "30d") state.dateStart = addDays(maxD, -29);
    else if (preset === "90d") state.dateStart = addDays(maxD, -89);
    else if (preset === "6m") state.dateStart = addDays(maxD, -179);
    else if (preset === "1y") state.dateStart = addDays(maxD, -364);
    else if (preset === "ytd") state.dateStart = maxD.slice(0, 4) + "-01-01";
    if (state.dateStart < minD) state.dateStart = minD;
  }

  function syncControlsFromState() {
    document.querySelectorAll(".preset-btn").forEach((b) => b.classList.toggle("active", b.dataset.preset === state.preset));
    document.getElementById("f-date-start").value = state.dateStart;
    document.getElementById("f-date-end").value = state.dateEnd;
    document.getElementById("f-year").value = state.year;
    document.getElementById("f-category").value = state.category;
    document.getElementById("f-muscle").value = state.muscle;
    document.getElementById("f-exercise").value = state.exerciseFilter;
    document.getElementById("f-unit").value = state.unit;
    document.getElementById("dq-max-dur").value = state.maxDurMin;
  }

  let cachedPrBundle = null;
  function getPrBundle() {
    if (!cachedPrBundle) cachedPrBundle = computeAllPrEvents();
    return cachedPrBundle;
  }

  function renderActiveSection() {
    const filtered = getFilteredSessions();
    const prBundle = getPrBundle();
    document.getElementById("filter-status-badge").textContent = `${filtered.length} / ${SESSIONS.length} sessions`;

    if (state.activeTab === "overview") renderOverview(filtered, prBundle);
    else if (state.activeTab === "calendar") renderCalendar(filtered);
    else if (state.activeTab === "muscles") renderMuscles(filtered);
    else if (state.activeTab === "strength") renderStrength(filtered, prBundle);
    else if (state.activeTab === "patterns") renderPatterns(filtered);
    else if (state.activeTab === "explorer") renderExplorer(filtered);
    else if (state.activeTab === "quality") renderQuality();
  }

  function renderAll() {
    renderActiveSection();
  }

  function initControls() {
    // Populate global dropdowns
    const years = [...new Set(SESSIONS.map((s) => s.y))].sort();
    document.getElementById("f-year").innerHTML =
      `<option value="all">All Years</option>` +
      years.map((y) => `<option value="${y}">${y}${COV_BY_YEAR[y] && COV_BY_YEAR[y].is_partial ? " (Partial)" : ""}</option>`).join("");

    document.getElementById("f-category").innerHTML =
      `<option value="all">All Categories</option>` +
      CONFIG.workoutCategories.map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join("");

    document.getElementById("f-muscle").innerHTML =
      `<option value="all">All Muscles</option>` +
      CONFIG.muscleGroups.filter((m) => m !== "Other / Unclassified").map((m) => `<option value="${esc(m)}">${esc(m)}</option>`).join("");

    // Sidebar nav
    document.querySelectorAll(".nav-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });
    document.getElementById("mobile-menu-btn").addEventListener("click", () => {
      document.getElementById("sidebar").classList.toggle("open");
    });

    // Presets
    document.querySelectorAll(".preset-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        applyPreset(btn.dataset.preset);
        syncControlsFromState();
        renderAll();
      });
    });

    document.getElementById("f-date-start").addEventListener("change", (e) => {
      state.preset = "custom";
      state.dateStart = e.target.value || DATA.meta.minDate;
      if (state.dateStart > state.dateEnd) state.dateEnd = state.dateStart;
      syncControlsFromState();
      renderAll();
    });
    document.getElementById("f-date-end").addEventListener("change", (e) => {
      state.preset = "custom";
      state.dateEnd = e.target.value || DATA.meta.maxDate;
      if (state.dateEnd < state.dateStart) state.dateStart = state.dateEnd;
      syncControlsFromState();
      renderAll();
    });
    document.getElementById("f-year").addEventListener("change", (e) => {
      state.year = e.target.value;
      if (state.year !== "all") {
        state.preset = "custom";
        state.dateStart = `${state.year}-01-01` < DATA.meta.minDate ? DATA.meta.minDate : `${state.year}-01-01`;
        state.dateEnd = `${state.year}-12-31` > DATA.meta.maxDate ? DATA.meta.maxDate : `${state.year}-12-31`;
      } else {
        applyPreset("all");
      }
      syncControlsFromState();
      renderAll();
    });
    document.getElementById("f-category").addEventListener("change", (e) => { state.category = e.target.value; renderAll(); });
    document.getElementById("f-muscle").addEventListener("change", (e) => { state.muscle = e.target.value; renderAll(); });
    document.getElementById("f-exercise").addEventListener("input", (e) => { state.exerciseFilter = e.target.value; renderAll(); });
    document.getElementById("f-unit").addEventListener("change", (e) => { state.unit = e.target.value; renderAll(); });

    document.getElementById("btn-reset-filters").addEventListener("click", () => {
      state.year = "all";
      state.category = "all";
      state.muscle = "all";
      state.exerciseFilter = "";
      applyPreset("all");
      syncControlsFromState();
      renderAll();
    });

    // Segmented button wiring helper
    function wireSeg(groupId, prop) {
      const grp = document.getElementById(groupId);
      if (!grp) return;
      grp.querySelectorAll(".seg-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          grp.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
          btn.classList.add("active");
          const val = btn.dataset.val;
          state[prop] = val === "true" ? true : val === "false" ? false : val;
          renderActiveSection();
        });
      });
    }

    wireSeg("ov-gran-seg", "ovActivityGran");
    document.getElementById("ov-metric-sel").addEventListener("change", (e) => { state.ovActivityMetric = e.target.value; renderActiveSection(); });
    document.getElementById("ov-smooth-chk").addEventListener("change", (e) => { state.ovActivitySmooth = e.target.checked; renderActiveSection(); });
    document.getElementById("ov-hm-metric").addEventListener("change", (e) => { state.ovHeatmapMetric = e.target.value; renderActiveSection(); });

    wireSeg("cal-dow-seg", "calDowMode");
    wireSeg("cal-mat-seg", "calMatrixMetric");
    document.getElementById("cal-mat-rel").addEventListener("change", (e) => { state.calMatrixRel = e.target.checked; renderActiveSection(); });
    wireSeg("cal-rhythm-seg", "calRhythmMode");

    document.getElementById("cal-prev-mo").addEventListener("click", () => {
      const [y, m] = state.calMonth.split("-").map(Number);
      const dt = new Date(Date.UTC(y, m - 2, 1));
      state.calMonth = dt.toISOString().slice(0, 7);
      renderMonthGrid(getFilteredSessions());
    });
    document.getElementById("cal-next-mo").addEventListener("click", () => {
      const [y, m] = state.calMonth.split("-").map(Number);
      const dt = new Date(Date.UTC(y, m, 1));
      state.calMonth = dt.toISOString().slice(0, 7);
      renderMonthGrid(getFilteredSessions());
    });
    document.getElementById("cal-latest-mo").addEventListener("click", () => {
      state.calMonth = DATA.meta.maxDate.slice(0, 7);
      renderMonthGrid(getFilteredSessions());
    });

    wireSeg("mus-svg-seg", "musSvgMode");
    wireSeg("mus-time-seg", "musTimeGran");
    wireSeg("mus-shift-seg", "musShiftMode");
    document.getElementById("mus-sec-chk").addEventListener("change", (e) => { state.musIncludeSecondary = e.target.checked; renderActiveSection(); });
    document.getElementById("mus-rel-chk").addEventListener("change", (e) => { state.musRelMode = e.target.checked; renderActiveSection(); });
    document.getElementById("mus-sec-weight").addEventListener("change", (e) => { state.secondaryWeight = Number(e.target.value); renderActiveSection(); });
    ["mus-a-start", "mus-a-end", "mus-b-start", "mus-b-end"].forEach((id) => {
      document.getElementById(id).addEventListener("change", () => {
        state.musShiftCustomAStart = document.getElementById("mus-a-start").value;
        state.musShiftCustomAEnd = document.getElementById("mus-a-end").value;
        state.musShiftCustomBStart = document.getElementById("mus-b-start").value;
        state.musShiftCustomBEnd = document.getElementById("mus-b-end").value;
        state.musShiftMode = "custom";
        renderActiveSection();
      });
    });

    // Strength controls
    document.getElementById("str-exercise-search").addEventListener("input", () => renderActiveSection());
    document.getElementById("str-exercise-select").addEventListener("change", (e) => { state.strExercise = e.target.value; renderActiveSection(); });
    document.getElementById("str-metric-select").addEventListener("change", (e) => { state.strMetric = e.target.value; renderActiveSection(); });
    document.getElementById("str-smooth-select").addEventListener("change", (e) => { state.strSmooth = Number(e.target.value); renderActiveSection(); });
    document.getElementById("str-target-weight").addEventListener("change", (e) => { state.strTargetWeight = Number(e.target.value); renderActiveSection(); });
    document.getElementById("str-epley-max").addEventListener("change", (e) => {
      state.epleyMaxReps = Number(e.target.value);
      cachedPrBundle = null;
      renderActiveSection();
    });
    document.getElementById("str-pr-min-reps").addEventListener("change", (e) => {
      state.prMinReps = Number(e.target.value);
      cachedPrBundle = null;
      renderActiveSection();
    });
    document.getElementById("str-pr-metric-filter").addEventListener("change", (e) => {
      state.strPrMetricFilter = e.target.value;
      renderActiveSection();
    });

    // Patterns controls
    wireSeg("pat-split-seg", "patSplitRel");
    wireSeg("pat-rep-seg", "patRepRel");
    document.getElementById("pat-year-select").addEventListener("change", (e) => { state.patYearFocus = e.target.value; renderActiveSection(); });
    document.getElementById("pat-gap-select").addEventListener("change", (e) => { state.patGapIndex = Number(e.target.value); renderActiveSection(); });

    // Explorer controls
    document.getElementById("exp-search").addEventListener("input", (e) => { state.expSearch = e.target.value; state.expPage = 1; renderActiveSection(); });
    document.getElementById("exp-dur-filter").addEventListener("change", (e) => { state.expDurFilter = e.target.value; state.expPage = 1; renderActiveSection(); });
    document.getElementById("exp-prev").addEventListener("click", () => { if (state.expPage > 1) { state.expPage--; renderActiveSection(); } });
    document.getElementById("exp-next").addEventListener("click", () => { state.expPage++; renderActiveSection(); });
    document.getElementById("exp-export-csv").addEventListener("click", () => exportExplorerCsv(getFilteredSessions()));
    document.querySelectorAll("th.sortable[data-sort]").forEach((th) => {
      th.addEventListener("click", () => {
        const col = th.dataset.sort;
        if (state.expSortCol === col) state.expSortDir = state.expSortDir === "asc" ? "desc" : "asc";
        else { state.expSortCol = col; state.expSortDir = "desc"; }
        renderActiveSection();
      });
    });

    // Quality duration threshold control
    document.getElementById("dq-max-dur").addEventListener("change", (e) => {
      const val = Number(e.target.value);
      if (val >= 10) {
        state.maxDurMin = val;
        renderActiveSection();
      }
    });

    // Modal closing
    document.getElementById("modal-close").addEventListener("click", closeModal);
    document.getElementById("modal-backdrop").addEventListener("click", (e) => {
      if (e.target.id === "modal-backdrop") closeModal();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeModal();
    });

    syncControlsFromState();
    renderAll();
  }

  document.addEventListener("DOMContentLoaded", initControls);
})();
