/* Breaking Point web page, version 2: front-end logic.
 *
 * The data files of version 1 (written by analysis/07_make_web_data.py, since 2026-12-03 directly into web_v2/data; version 1 is archived in archive/web_v1/) plus those of analysis/11_web_v2_data.py.
 * New in this version (extra files from analysis/11_web_v2_data.py): terrain.webp/terrain.json (shaded relief of the valley), rivers.json, flood_gone.json.
 *
 * How the page works
 *   - One Leaflet map stays fixed on the screen (the "stage"). Text cards ("chapters") scroll over it. Each chapter has a scene (which network, which cutting method,
 *     what share is cut, what the map shows); the chapter in the middle of the screen sets the scene, and in "long" chapters the scroll position inside the chapter sets the share cut.
 *   - Everything on the map (rivers, road segments, village cells) is drawn on ONE canvas layer, so the before/after swipe is just two clipped passes over the same canvas.
 *   - The last chapter holds the controls (map, method, destination, slider), as in version 1.
 */
(function () {
  "use strict";

  /* =========================================================================================================
   * 1. Text in three languages (Korean, English, Nepali)
   * ======================================================================================================= */
  var n1 = function (x) { return Number(x).toFixed(1); };
  var thousands = function (x) { return Math.round(x).toLocaleString("en-US"); };
  var hl = function (s, c) { return "<span class=\"hl" + (c ? " " + c : "") + "\">" + s + "</span>"; };

  var TXT = {
    ko: {
      title: "Breaking Point: 길이 끊기면 마을은 병원·의원에 닿을 수 있을까요",
      desc: "네팔 Bhote Koshi–Trishuli 골짜기에서 길과 다리가 끊기는 비율에 따라 마을의 병원·의원과 학교 접근이 어떻게 변하는지 보여 주는 시뮬레이터입니다.",
      notice: "연구용 시뮬레이터 · 모델이 계산한 값이며 실제 이동·대피 판단용이 아닙니다",
      themeLight: "라이트", themeDark: "다크", themeAria: "화면 색상", cardHide: "글 접기 ▾", cardShow: "글 펼치기 ▴",
      kicker: "Bhote Koshi–Trishuli 골짜기, 네팔",
      h1: "길과 다리가 끊기면 마을은 병원·의원에 닿을 수 있을까요?",
      lead: function (m) { return "길 조각을 하나씩 끊어 가며 마을 " + thousands(m.people) + "명이 가장 가까운 병원·의원과 학교에 몇 분 안에 닿는지 계산했습니다. 스크롤하며 따라오세요."; },
      heroNote: "연구용 시뮬레이터입니다. 모델이 계산한 값이며 실제 이동·대피 판단용이 아닙니다.",
      scrollHint: "스크롤",
      stPeople: "마을 사람 수 (WorldPop 추정)",
      stCells: "1 km 격자 칸(마을)",
      stFac: "병원·의원 + 학교",
      stHealth: "병원·의원 60분 접근: 홍수 이전 → 이후 (모델)",
      loading: "자료를 불러오는 중입니다…",
      loadErr: function (why) {
        return "<b>자료 파일(<code>data/*.json</code>)을 불러오지 못했습니다.</b> 이 페이지를 파일 더블클릭(<code>file://</code>)으로 열었다면 브라우저가 파일 읽기를 막습니다. " +
          "이 폴더에서 터미널을 열고 <code>python -m http.server 8000</code>을 실행한 뒤 <code>http://localhost:8000</code>으로 여세요. <span class=\"muted\">(" + why + ")</span>";
      },
      libErr: "<b>지도·차트 라이브러리(Leaflet, Chart.js)를 불러오지 못했습니다.</b> 인터넷 연결을 확인한 뒤 새로 고쳐 보세요.",
      step: function (i, n) { return i + " / " + n; },
      ch: {
        network: {
          h: function (m) { return "길과 다리 " + thousands(m.segments.P) + "조각"; },
          p: function (m) {
            return ["OpenStreetMap의 길·오솔길·다리를 " + hl(thousands(m.segments.P) + "개의 조각") + "으로 나눈 네트워크입니다. 그중 다리는 " + n1(m.bridge_share.P) + "%입니다.",
              "빛나는 <b>+</b> 표시는 병원·의원 " + m.hospitals + "곳입니다.",
              "<span class=\"fine\">지도는 홍수 전날(2026년 8월 25일)의 OpenStreetMap 길입니다.</span>"];
          }
        },
        time: {
          h: "가장 가까운 병원·의원까지 몇 분일까요",
          p: function (m) {
            return ["마을 칸마다 가장 가까운 병원·의원까지 가는 시간을 계산해 색으로 칠했습니다. 시간은 가정한 속도(도로 25, 비포장 12, 오솔길 4 km/h)로 계산한 모델 값입니다.",
              "아직 아무것도 끊지 않은 지도에서 " + hl(n1(m.health60.P) + "%") + "가 60분 안에 닿고, " + n1(m.health_no_path.P) + "%는 닿는 길을 찾지 못했습니다(속이 빈 네모).",
              "<b>마을 칸을 눌러 보세요.</b> 그 마을에서 가장 가까운 병원·의원까지 가는 길이 그려집니다."];
          }
        },
        random: {
          h: "무작위로 끊어 보면",
          p: function (m) {
            return ["스크롤하면 길 조각이 하나씩 끊어집니다(자홍색 점선). 오른쪽 위 숫자는 60분 안에 병원·의원에 닿는 사람의 비율입니다.",
              "100번 평균으로 길 조각의 " + hl(n1(m.half_health.P_random) + "%", "amber") + "를 끊으면 절반이 되고, 곡선은 S자 모양으로 줄어듭니다.",
              "<span class=\"fine\">지도는 100번 중 평균 곡선(중앙값)에 가장 가까운 한 번입니다. 마을 칸 하나를 눌러 둔 채 스크롤하면, 길이 끊길 때 그 마을의 경로가 우회로로 바뀌거나 사라집니다.</span>"];
          }
        },
        where: {
          h: "어디를 끊느냐가 더 중요합니다",
          p: function (m) {
            var h = m.half_health;
            return ["이번에는 그 길 너머에 사는 사람이 많은 조각부터 끊습니다.",
              "겨우 " + hl(n1(h.P_important_first) + "%", "red") + "만 끊어도 절반이 됩니다. 무작위로 끊으면 " + n1(h.P_random) + "%였고, 홍수처럼 한 곳에 몰아서 끊으면 " + n1(h.P_cluster) + "%까지 버팁니다."];
          }
        },
        bridges: {
          h: "다리부터 끊어도 절반이 되는 때는 비슷합니다",
          p: function (m, x) {
            var h = m.half_health;
            return ["다리를 모두 먼저 끊어 봅니다(✕ 표시가 붙은 겹줄, 전체 조각의 " + n1(m.bridge_share.P) + "%). 2.5%를 끊은 시점에 닿는 사람은 100번 평균 " + hl(n1(x.bridges2) + "%") + "로, 같은 수를 무작위로 끊었을 때(" + n1(x.random2) + "%)보다 조금 더 낮습니다.",
              "그래도 접근이 절반이 되는 때는 " + n1(h.P_bridges_first) + "%로 무작위(" + n1(h.P_random) + "%)와 비슷합니다. 다리는 평균적인 길 조각보다 특별히 중요하지 않았습니다."];
          }
        },
        flood: {
          h: "2026년 8월 홍수",
          p: function (m, x) {
            var ev = m.event, mu = m.muni_health60, F = x.fl, lh = F && F.lost.health;
            return ["왼쪽은 홍수 이전, 오른쪽은 홍수 이후입니다. 스크롤하면 경계선이 움직입니다. " + hl("파란 띠", "blue") + "는 홍수 범위이고, 왼쪽의 " + hl("자홍 선", "mag") + "은 홍수 이후 지도에 없는 조각입니다(다리는 ✕).",
              F ? "범위 안에 사는 사람은 " + n1(F.insideShare) + "%뿐인데 사라진 길 조각의 " + Math.round(100 * F.goneIn / F.goneN) + "%가 범위 안에 있습니다. 병원·의원 60분 밖으로 밀려난 " + hl(thousands(lh.people) + "명", "amber") + " 중 대부분은 범위 밖에 삽니다(" + lh.cells.length + "개 칸 중 " + (lh.cells.length - lh.inside) + "개)." : "",
              "병원·의원 60분 접근은 " + hl(n1(m.health60.P) + "% → " + n1(m.health60.Q) + "%") + "로 줄었습니다. 같은 수의 조각(" + ev.segments_cut + "개)을 무작위로 끊으면 평균 " + n1(ev.health.random_mean) + "%(10~90% 범위 " + n1(ev.health.p10) + "~" + n1(ev.health.p90) + "%)라서, 홍수 결과는 그 범위 안입니다.",
              "손실은 위쪽 두 지자체에 몰렸습니다: Uttargaya " + n1(mu.P.Uttargaya) + "% → " + n1(mu.Q.Uttargaya) + "%, Gosaikunda " + n1(mu.P.Gosaikunda) + "% → " + n1(mu.Q.Gosaikunda) + "%.",
              "<span class=\"fine\">‘홍수 이전’은 2026년 8월 25일의 OpenStreetMap, ‘홍수 이후’는 거기서 HOT가 부서졌다고 기록한 길과 떠내려간 다리를 뺀 지도입니다.</span>"];
          }
        },
        watch: {
          h: "과거 재해로 본 ‘조심할 곳’",
          p: function () {
            return ["이 골짜기에서는 같은 길이 여러 번 끊겼습니다. 2015년 지진 때는 산사태가, 2025년 7월과 2026년 8월에는 상류에서 내려온 빙하호 홍수와 토석류가 본류를 따라 길과 다리를 쓸어 갔습니다.",
              "아래에서 현상을 고르면 지금(홍수 이후) 지도에서 그 현상이 있는 길이 " + hl("강조 선", "amber") + "으로, 병원·의원까지 가장 빠른 길이 그 구간을 지나는 마을이 같은 색 테두리로 표시됩니다. ‘모두’에서는 겹친 현상이 많을수록 선이 굵습니다.",
              "<span class=\"fine\">본류 300 m, 강 100 m, 경사 30°, 산사태 50 m는 우리가 정한 기준입니다. 가파른 비탈은 고도 자료(약 34 m 격자)로 계산한 대용 지표입니다. 실제로 그린 2015년 산사태 자리의 81%가 이 대용 지표에 걸립니다(전체 길은 17%).</span>"];
          }
        },
        lab: {
          h: "직접 시뮬레이션을 돌려 보세요",
          p: function () { return ["여기서는 시뮬레이션을 직접 돌릴 수 있습니다. 8월 홍수 사례로 바로 시작하거나, 아래 탭에서 설정을 고르세요. 마을 칸에 마우스를 올리면 자세히 보이고, 누르면 가장 가까운 시설까지의 경로가 그려집니다."]; }
        }
      },
      stateShort: { P: "홍수 이전 (8월 25일)", Q: "홍수 이후 (피해 반영)" },
      aBase: "기준", aTitle: "⚙ 가정 바꾸기", aSumBase: "기준값", aSumChanged: "바꿈",
      aNote: "이동 속도, 마을을 길에 붙이는 규칙, 경사는 측정값이 아니라 가정입니다. 바꾸면 이 장의 모든 계산을 다시 합니다. 위의 이야기는 기준 가정의 결과 그대로입니다.",
      aLabel: { road: "도로 (차)", track: "비포장 길", trail: "오솔길 (걷기)", walk: "길 밖을 걷는 속도", attach: "마을을 길에 붙이는 규칙", slope: "경사 (DEM)" },
      attachOpts: { 0: "가장 가까운 점 하나 (기준)", 500: "반경 500 m 안에서 가장 빨리 닿는 점", 1000: "반경 1 km 안에서 가장 빨리 닿는 점", 2000: "반경 2 km 안에서 가장 빨리 닿는 점" },
      slopeOpts: { flat: "평지로 가정 (기준)", trail: "오솔길만 경사 보정 (Tobler)", all: "모든 길 경사 보정 (상한)" },
      aPresetsCap: "7주차 묶음:", aPresets: { base: "기준값", pess: "비관적", opt: "낙관적" },
      aApply: "이 가정으로 다시 계산",
      aIdle: "지금은 기준 가정입니다.", aPending: "바꾼 값은 ‘다시 계산’을 눌러야 적용됩니다.",
      aRunning: function (pct) { return "바꾼 가정으로 다시 계산하는 중… " + pct + "% (지금 보는 설정부터)"; },
      aDone: function (bP, nP, bQ, nQ) { return "<b>바꾼 가정 적용됨</b> · 끊기 전 병원·의원 60분 접근: 홍수 이전 " + n1(bP) + "% → " + n1(nP) + "%, 이후 " + n1(bQ) + "% → " + n1(nQ) + "%"; },
      aLoadErr: "가정 자료(data/assume.json)를 불러오지 못했습니다.",
      altTag: "가정 바꿈",
      labTabs: { cut: "끊어 보기", repair: "홍수 복구", manual: "직접 끊기" },
      tabNote: {
        cut: function () { return "미리 계산한 예시를 보거나, ‘직접 돌리기’로 이 브라우저에서 새로 추첨해 계산합니다. 마을 칸을 누르면 경로가 그려집니다."; },
        repair: function (K) { return "2026년 8월 홍수로 사라진 길 조각 " + K + "개를 어떤 순서로 복구하면 접근이 빨리 돌아오는지 비교합니다. 출발점은 홍수 직후의 네트워크이고, 슬라이더가 복구한 비율입니다."; },
        manual: function () { return "지도의 길 조각을 눌러 끊거나 되살려 보세요. 누를 때마다 바로 다시 계산합니다."; }
      },
      presetsCap: "홍수 사례로 바로 해 보기:",
      presets: { flood: "홍수 그대로 보기", more: "홍수 뒤 더 끊긴다면", repair: "복구 순서 비교" },
      lblRepair: "복구 순서",
      repairMethod: { repair_random: "무작위 순서", repair_load: "많이 쓰는 길부터 (그 너머 사는 사람이 많은 조각 먼저)", repair_gain: "한 조각씩 따로 복구했을 때 늘어나는 접근이 큰 순" },
      repairHint: {
        repair_random: "사라진 조각을 무작위 순서로 복구합니다(추첨 횟수만큼 반복).",
        repair_load: "복구된 전체 네트워크에서 그 너머에 사는 사람이 많은 조각부터 복구합니다.",
        repair_gain: "각 조각을 홍수 직후 네트워크에 혼자 되돌렸을 때 60분 안에 닿는 사람이 가장 많이 느는 순서입니다. 여러 조각이 함께 있어야 이어지는 경우는 반영하지 못합니다."
      },
      lblRepairCut: "복구한 조각의 비율:",
      repairCount: function (a, b) { return "(사라진 " + thousands(b) + "개 중 " + thousands(a) + "개)"; },
      lblDraws: "추첨 횟수", lblSeed: "난수 시작값",
      run: "▶ 직접 돌리기", rerun: "↻ 다시 돌리기", stopRun: "■ 중지", runReset: "저장된 값으로 되돌리기",
      runStored: function (n) { return "미리 계산한 값 · " + n + "번 평균"; },
      runLive: function (n, seed, secs) { return "<b>직접 돌린 값</b> · " + n + "번 평균 (시작값 " + seed + ", " + secs + "초)"; },
      runRunning: function (pct) { return "계산하는 중… " + pct + "%"; },
      runRepairInfo: "복구 순서 3가지를 아직 계산하지 않았습니다. ‘직접 돌리기’를 누르세요.",
      runRepairLive: function (n, seed, secs) { return "<b>직접 돌린 값</b> · 무작위 순서는 " + n + "번 평균, 나머지 둘은 동점만 무작위로 가른 5번 (시작값 " + seed + ", " + secs + "초)"; },
      liveTag: function (n) { return "직접 계산 · " + n + "번"; }, manualTag: "직접 고른 조합",
      lblClick: "지도를 누르면",
      clickMode: { cut: "길 조각 끊기·되살리기", route: "마을 경로 보기" },
      manualCount: function (n) { return n + "<small>개 끊음</small>"; },
      mClear: "모두 되살리기", mBridges: "다리 모두 끊기", mFlood: "홍수로 사라진 조각 끊기",
      mFloodNote: "홍수 이전 지도에서 사라진 조각을 끊으면 홍수 이후 지도와 비슷해집니다.",
      deltaZeroU: "아직 복구하지 않았습니다(홍수 직후).",
      deltaUp: function (d) { return "복구 전보다 " + n1(d) + "%p 늘었습니다."; },
      deltaSameU: "복구 전과 같습니다.",
      avgOf: function (n) { return n + "번 평균"; },
      axisXRepair: "복구한 조각의 비율 (%)",
      chartAllTitleU: function (kind) { return "복구 순서에 따라 달라집니다 (" + kind + " 60분 안)"; },
      chartAllNoteU: "같은 수의 조각을 복구해도 어떤 조각부터 복구하느냐에 따라 회복 속도가 크게 다릅니다. 점선은 홍수 이전 수준입니다.",
      dsTarget: "홍수 이전 수준",
      legendBroken: "아직 복구되지 않은 조각", legendCutManual: "직접 끊은 조각",
      repairPending: "복구 순서를 계산하는 중…",
      lblState: "지도(네트워크)", lblMethod: "무엇부터 끊을까요", lblKind: "가는 곳",
      state: { P: "홍수 이전 (2026년 8월 25일 OpenStreetMap)", Q: "홍수 이후 (부서진 길·떠내려간 다리를 뺀 지도)" },
      method: { random: "무작위로 (곳곳의 작은 고장)", bridges_first: "다리부터 (다리가 약한 경우)", cluster: "한 곳에 몰아서 (홍수·산사태처럼)", important_first: "많이 쓰는 길부터 (핵심 도로가 먼저)", river_first: "강에 가까운 길부터 (홍수·강물이 먼저)" },
      methodShort: { random: "무작위", bridges_first: "다리부터", cluster: "몰아서", important_first: "많이 쓰는 길부터", river_first: "강에 가까운 길부터", repair_random: "무작위 순서", repair_load: "많이 쓰는 길부터", repair_gain: "효과 큰 순" },
      methodHint: {
        random: "모든 길 조각이 같은 확률로 끊깁니다.",
        bridges_first: "다리를 모두 먼저 끊고, 그 뒤에 나머지를 무작위로 끊습니다.",
        cluster: "무작위로 고른 한 지점에서 가까운 조각부터 끊습니다.",
        important_first: "그 길 너머에 사는 사람이 많은 조각부터 끊습니다.",
        river_first: "강(OSM 강 선)까지 거리가 가까운 조각부터 끊습니다. 50 m 단위로 묶어 같은 거리대 안에서는 무작위입니다."
      },
      kind: { health: function (n) { return "병원·의원 (" + n + "곳)"; }, school: function (n) { return "학교 (" + n + "곳)"; } },
      kindName: { health: "병원·의원", school: "학교" },
      lblCut: "끊은 길 조각의 비율:",
      cutCount: function (a, b) { return "(" + thousands(b) + "개 중 " + thousands(a) + "개)"; },
      play: "▶ 자동으로 끊기", pause: "⏸ 멈춤", reset: "처음으로",
      compareBtn: "홍수 전·후 나란히 보기",
      chipBefore: "홍수 이전", chipAfter: "홍수 이후",
      legendTitle: "범례",
      legendTime: "가장 가까운 시설까지(분)",
      timeClass: ["15분 이하", "30분 이하", "60분 이하", "120분 이하", "120분 초과", "닿지 못함"],
      legendCells: "한 칸 = 1 km 격자(마을), 크기는 인구",
      legendLines: "길",
      legendCut: "끊어진 조각", legendRoad: "길(차가 다니는 길)", legendTrail: "오솔길", legendRestored: "되살린 길(홍수 이전 지도)", legendBridge: "다리(겹줄)", legendBridgeCut: "끊긴·떠내려간 다리", legendGone: "홍수 이후 지도에 없는 조각",
      legendHosp: "병원·의원", legendSchool: "학교", legendImg: "위성사진으로 확인한 다리 2곳",
      overlays: { flood: "홍수 범위 (HOT)", bridges: "위성사진으로 확인한 다리 2곳" },
      bases: { terrain: "지형 (어둡게)", osm: "OpenStreetMap", esri: "위성사진 (Esri)" },
      hudLabel: function (kind) { return kind + "에 60분 안에 닿는 사람 · 지도의 예시"; },
      deltaZero: "아직 아무것도 끊지 않았습니다.",
      deltaDown: function (d) { return "끊기 전보다 " + n1(d) + "%p 줄었습니다."; },
      deltaSame: "끊기 전과 같습니다.",
      hudMean: function (mean, p10, p90, wide, n) { return n + "번 평균 <b>" + n1(mean) + "%</b>" + (wide ? " (10~90%: " + n1(p10) + "~" + n1(p90) + "%)" : ""); },
      bpText: "BREAKING POINT · 100번 평균이 절반 아래로",
      cls3: function (a, b, c) { return "정상 <b>" + n1(a) + "%</b> · 지연 <b>" + n1(b) + "%</b> · 고립 <b>" + n1(c) + "%</b>"; },
      cls3Note: "정상 = 60분 이하, 지연 = 60분 넘게 걸림, 고립 = 닿는 길이 없음",
      tipBand: "티핑 구간",
      tipNote: function (a, b, l) { return "옅은 주황 칸은 티핑 구간, 곧 평균 곡선이 가장 가파르게 떨어지는 10% 구간입니다. " + n1(a) + "~" + n1(b) + "%를 끊는 동안 끊기 전 접근의 " + Math.round(l) + "%를 잃습니다."; },
      dsFlood: "2026년 8월 홍수 (실제)",
      routeTitle: function (muni, pop) { return "<b>" + muni + "</b> · " + thousands(pop) + "명이 사는 칸"; },
      routeNow: function (kind, m) { return "가장 가까운 " + kind + "까지 약 " + m + "분"; },
      routeNone: function (kind) { return kind + "에 닿는 길이 없습니다"; },
      routeVs: function (b, d) { return d > 0 ? "끊기 전 " + b + "분 → <span class=\"up\">+" + d + "분</span>" : "끊기 전과 같은 시간입니다"; },
      routeVsNone: function (b) { return "끊기 전에는 약 " + b + "분이었습니다"; },
      routeTo: function (name) { return "→ " + name; },
      routeMin: function (m) { return m + "분"; },
      routeNoPath: "닿지 못함",
      routeCmpDelta: function (d) { return d > 0 ? "홍수로 <span class=\"up\">+" + d + "분</span>" : "홍수 전후 같은 시간입니다"; },
      routeClose: "닫기",
      legendRoute: "선택한 마을의 경로", legendWalk: "길 밖을 걷는 구간", legendGhost: "끊기 전의 경로",
      floodToggle: "홍수 범위 표시", legendFloodGrp: "2026년 8월 홍수", legendFlood: "홍수 범위", legendInFlood: "범위 안에 사는 마을",
      legendLost: function (kind) { return kind + " 60분 밖이 된 마을"; }, legendGoneQ: "홍수로 사라진 조각",
      homeTitle: "처음 보기로 돌아가기",
      floodCard: function (F, lost, kn) {
        return "<div class=\"fc-top\"><i></i>2026년 8월 홍수 범위<small>" + n1(F.area) + " km²</small></div>" +
          "<div class=\"fc-row\"><b>" + thousands(F.insidePop) + "명</b><span>이 범위 안 " + F.inside.length + "개 칸에 삽니다 (전체의 " + n1(F.insideShare) + "%)</span></div>" +
          "<div class=\"fc-row gone\"><b>" + Math.round(100 * F.goneIn / F.goneN) + "%</b><span>사라진 길 조각 " + F.goneN + "개 중 " + F.goneIn + "개가 범위 안</span></div>" +
          "<div class=\"fc-row lost\"><b>" + thousands(lost.people) + "명</b><span>이 " + kn + " 60분 안에서 밖으로 밀려남 (" + lost.cells.length + "개 칸, 그중 " + (lost.cells.length - lost.inside) + "개는 범위 밖)</span></div>";
      },
      thMuni: "지자체", thPeople: "사람 수", thBefore: "끊기 전", thNow: "지금",
      muniTitle: "지자체별 (지금 설정, 60분 안)",
      exampleNote: "지도와 ‘지금’ 숫자는 100번 중 <b>중앙값에 가장 가까운 한 번</b>입니다. 차트의 곡선은 100번의 평균입니다.",
      hz: { all: "모두 겹쳐 보기", past: "2026년 실제 피해", flood25: "2025년 홍수 자리 (레이더)", slides15: "2015년 산사태 자리", glof: "빙하호 홍수·토석류 길목", slide: "가파른 비탈 (산사태)", river: "강가 100 m", bridge: "다리" },
      hzHint: {
        all: "여섯 가지 현상(2026년 실제 피해, 2025년 홍수 자리, 2015년 산사태 자리, 본류 길목, 가파른 비탈, 강가) 중 하나라도 있는 길입니다. 굵을수록 여러 현상이 겹칩니다.",
        flood25: "2025년 7월 빙하호 홍수 직후 위성 레이더가 땅이 크게 바뀐 곳으로 잡은 점이 30 m 안에 2개 이상 있는, 본류 300 m 안의 길입니다(EOS-RS 피해 추정이며 확인된 피해는 아닙니다). 홍수 이전 지도에서 이런 길 33조각 중 15조각이 2026년 홍수에 다시 쓸려 갔습니다.",
        slides15: "2015년 지진 직후 위성사진으로 그린 산사태 자리(Rasuwa군 890곳, Bidur는 자료 없음)에서 50 m 안의 길입니다. 칠해진 면이 산사태 자리입니다.",
        past: "2026년 8월 홍수 범위에 닿았거나 HOT가 부서짐·손상으로 기록한 길입니다(홍수 이후 지도에 아직 남아 있는 것).",
        glof: "본류(Bhote Koshi–Trishuli)에서 300 m 안의 길입니다. 2025년 빙하호 홍수와 2026년 토석류가 이 길목을 따라 내려왔습니다.",
        slide: "길 주변 약 100 m의 지형 경사가 30° 이상인 길입니다. 산사태가 잘 나는 경사입니다(대용 지표).",
        river: "강(OSM 강 선)에서 100 m 안의 길입니다. 강물이 불면 먼저 잠기거나 깎일 수 있습니다.",
        bridge: "다리입니다. 2025년과 2026년 홍수 때 가장 먼저 떠내려간 곳입니다."
      },
      hzAria: "현상 고르기",
      hzStat: function (w) { return "표시된 길 <b>" + Math.round(w.km) + " km</b> (전체 " + Math.round(w.kmTot) + " km의 " + Math.round(100 * w.km / w.kmTot) + "%) · 병원·의원까지 가장 빠른 길이 이 구간을 지나는 사람 <b>" + thousands(w.people) + "명</b> (" + n1(w.share) + "%) · 이미 길이 없는 사람 " + n1(w.noPath) + "%<br>HOT 다리 평가(2026년 8월, 연구 지역): 떠내려감 " + w.washed + " · 손상 " + w.damaged + " · 멀쩡함 " + w.intact; },
      evTitle: "이 골짜기의 과거 재해",
      events: [
        ["2015년 4월 25일 · 지진과 산사태", "고르카 지진 뒤 Rasuwa에서 산사태 1,416곳이 확인되었고, 큰길(Pasang Lhamu 고속도로)과 강이 막혔습니다. 지도에는 Thapa 외(2025)가 그린 산사태 890곳을 표시합니다(‘2015년 산사태 자리’).", "Pokharel & Thapa (2019); 지도: Thapa 외 (2025)"],
        ["2025년 7월 8일 · 빙하호 홍수", "티베트 쪽에 새로 생긴 빙하 위 호수가 터져 Lhende 강을 따라 내려왔고, 국경의 Miteri(우정) 다리와 Rasuwagadhi 건조항·수력발전소가 부서졌습니다. 지도에는 위성 레이더 피해 추정을 표시합니다(‘2025년 홍수 자리’).", "네팔 수문기상국, ICIMOD; 지도: EOS-RS"],
        ["2026년 8월 26일 · 토석류와 홍수", "랑탕 국립공원 쪽 비탈 붕괴(얼음·암석 눈사태로 추정)가 일으킨 토석류가 약 100 km를 흘러 Trishuli까지 내려왔습니다. 연구 지역의 다리 수십 개가 떠내려갔고, 사망·실종자 수는 출처마다 다릅니다(잠정).", "USGS, HOT, 네팔 정부"],
        ["2026년 10월 11일 · 산사태 댐 홍수 (이웃 골짜기)", "서쪽 Gorkha의 Budhi Gandaki 강을 산사태가 막았다가 터졌습니다. 연구 지역 밖이라 지도에는 없습니다.", "Kathmandu Post"]
      ],
      lgHzGrp: "조심할 곳", lgSlides15: "2015년 산사태 자리", lgHz: "고른 현상이 있는 길", lgHzAll: "굵을수록 현상이 겹침", lgHzExp: "병원·의원 가는 길이 이 구간을 지나는 마을",
      lgHotGrp: "HOT 다리 평가 (2026년 8월)", lgWashed: "떠내려감", lgDamaged: "손상", lgIntact: "멀쩡함",
      methodLink: "방법", facType: { hospital: "병원", clinic: "의원", school: "학교", college: "대학", health: "병원·의원" },
      facNear: function (type, place) { return type + " (" + place + " 부근)"; }, cellNear: function (place) { return place + " 부근"; },
      wheelOff: "마우스 휠로 지도 확대·축소 켜기 (Ctrl·⌘ + 휠은 늘 됩니다)", wheelOn: "마우스 휠 확대 끄기 (휠이 다시 페이지를 넘깁니다)", tipPeople: "명", tipMin: function (m) { return "약 " + m + "분"; }, tipNoPath: "닿지 못함", tipNoName: "(이름 없음)", tipTo: "까지",
      curvesTitle: "곡선으로 보기",
      curvesIntro: "맨 위 지도의 마지막 장에서 고른 설정을 따라갑니다.",
      chartOneTitle: "이 설정의 곡선",
      chartOneNote: function (kind, n) { return "닿는 사람의 비율은 <b>60분 안</b>에 가장 가까운 " + kind + "에 닿는 사람 기준입니다. 띠는 " + (n || 100) + "번 중 10~90% 범위, 세로선은 지금 슬라이더 위치, 빨간 점은 지도의 예시 한 번입니다."; },
      floodNote: function () { return "파란 마름모는 실제 8월 홍수입니다. 홍수 이전 지도에서 길 조각의 " + n1(D.meta.event["share_of_P_%"]) + "%가 사라졌고, 그 결과는 홍수 이후 지도의 값입니다."; },
      chartAllTitle: function (kind) { return "방법에 따라 달라집니다 (" + kind + " 60분 안)"; },
      chartAllNote: "같은 비율을 끊어도 어디를 끊느냐에 따라 결과가 크게 다릅니다. 점선은 끊기 전의 절반입니다.",
      axisX: "끊은 길 조각의 비율 (%)",
      axisY: function () { return "60분 안에 닿는 사람 (%)"; },
      dsMean: function (n) { return n + "번 평균"; }, dsBand: "10~90% 범위", dsEx: "지도의 예시", dsHalf: "끊기 전의 절반", ds10: "10%", ds90: "90%",
      chartAria: "끊은 길 조각의 비율에 따라 60분 안에 시설에 닿는 사람의 비율이 어떻게 줄어드는지 보여 주는 선 그래프",
      sparkAria: "끊은 비율에 따라 병원·의원에 닿는 사람의 비율이 줄어드는 작은 곡선",
      findTitle: "무엇을 알게 되었나요",
      findings: function (m) {
        var h = m.half_health, ev = m.event, mu = m.muni_health60;
        return [
          "<b>서서히도, 끝에서 한꺼번에도 아니고 S자로 줄어듭니다.</b> 무작위로 끊으면 길 조각의 약 " + Math.round(100 / h.P_random) + "개 중 1개(홍수 이전 지도에서 " + n1(h.P_random) + "%)를 끊을 때 병원·의원에 60분 안에 닿는 사람이 절반으로 줄어듭니다.",
          "<b>어디를 끊느냐가 얼마나 끊느냐만큼 중요합니다.</b> 많이 쓰는 길부터 끊으면 " + n1(h.P_important_first) + "%만 끊어도 절반이 되고, 홍수처럼 한 곳에 몰아서 끊으면 " + n1(h.P_cluster) + "%까지는 버팁니다.",
          "<b>다리는 평균적인 길 조각보다 특별히 중요하지 않았습니다.</b> 다리를 모두 먼저 끊어도(길 조각의 " + n1(m.bridge_share.P) + "%) 접근이 절반이 되는 때(" + n1(h.P_bridges_first) + "%)가 무작위(" + n1(h.P_random) + "%)와 비슷합니다.",
          "<b>2026년 8월 홍수는 평균적인 무작위 끊김과 비슷한 수준의 손실이었습니다.</b> 모델에서 병원·의원 60분 접근은 " + n1(m.health60.P) + "%에서 " + n1(m.health60.Q) + "%로 줄었고, 같은 수(" + ev.segments_cut + "개, 홍수 이전 길 조각의 " + n1(ev["share_of_P_%"]) +
            "%)를 무작위로 끊으면 평균 " + n1(ev.health.random_mean) + "%(10~90% 범위 " + n1(ev.health.p10) + "~" + n1(ev.health.p90) + "%)라서 홍수 결과는 그 범위 안입니다. 손실은 위쪽 두 지자체에 몰렸습니다: Uttargaya " +
            n1(mu.P.Uttargaya) + "% → " + n1(mu.Q.Uttargaya) + "%, Gosaikunda " + n1(mu.P.Gosaikunda) + "% → " + n1(mu.Q.Gosaikunda) + "%. Bidur(" + n1(mu.P.Bidur) + "% → " + n1(mu.Q.Bidur) + "%)와 Kalika(" + n1(mu.P.Kalika) + "% → " + n1(mu.Q.Kalika) + "%)는 거의 그대로입니다."
        ];
      },
      callout: "<b>알아 두어야 할 발견.</b> 2주차에 10월 지도(OpenStreetMap, 2026-10-07)의 끊긴 틈을 메우려고 위성사진으로 더했던 두 다리(Betrawati, Syafru)는 <b>홍수 전날(8월 25일) 지도에는 실제로 있었습니다</b>. 홍수에 쓸려 간 뒤 지도에서 지워진 것입니다. 그래서 이 페이지는 홍수 전날 지도를 ‘홍수 이전’으로 쓰고, 거기서 HOT가 부서졌다고 기록한 길(OSM 길 번호로 맞춤)과 떠내려간 다리를 빼서 ‘홍수 이후’를 만듭니다.",
      careTitle: "한계",
      care: function (m) {
        return [
          "<b>병원·의원 접근성은 의료 서비스 접근성 전체가 아닙니다.</b> 목적지는 OpenStreetMap의 병원·의원 " + m.hospitals + "곳뿐입니다. 보건지소 같은 작은 시설(정부 목록에는 있지만 위치가 거칠어 넣지 않음), 지역 보건 요원, 의료진과 약품, 비용, 운영 시간, 구급차·헬기 이송은 반영하지 않았습니다. 학교도 가는 시간만 보며, 수업이 열리는지는 모릅니다.",
          "<b>계절과 교통수단을 보지 않습니다.</b> 우기의 진흙·낙석, 차량이 있는지, 요금, 날씨는 반영하지 않았고, 경사는 기본 모델에 넣지 않았습니다(방법 페이지의 민감도 참고).",
          "<b>모델의 숫자입니다.</b> 이동 시간은 가정한 속도(도로 25, 비포장 12, 오솔길 4 km/h)와 마을에서 가장 가까운 길까지 직선으로 걷는 구간(4 km/h)으로 계산했으며, 실제로 사람들이 길을 잃은 정도를 관측한 값이 아닙니다.",
          "<b>인구는 WorldPop의 모델 추정값(2025, 1 km 격자)</b>이고, 시설은 OpenStreetMap의 병원·의원 " + m.hospitals + "곳과 학교 " + m.schools + "곳입니다. OpenStreetMap에 빠진 길·시설이나 끊겨 그려진 길 끝이 있을 수 있습니다.",
          "<b>‘홍수 이후’ 지도는 기록된 피해만 반영합니다.</b> HOT가 부서졌다고 기록하지 않은 길은 멀쩡하다고 봅니다. 기록되지 않은 산사태·토석으로 막힌 길은 빠져 있고, 홍수 뒤 새로 놓인 임시 다리도 없습니다.",
          "<b>무작위 끊김은 현실의 홍수와 다릅니다.</b> 무작위는 모든 길 조각이 같은 확률로 끊긴다고 가정합니다. ‘몰아서’가 홍수·산사태에 더 가깝습니다.",
          "<b>어디에도 닿지 못하는 사람</b>(홍수 이전 " + n1(m.health_no_path.P) + "%, 이후 " + n1(m.health_no_path.Q) + "%)은 진짜 고립일 수도, 지도에서 길 끝이 이어지지 않은 탓일 수도 있습니다.",
          "지도와 ‘지금’ 숫자는 100번 중 <b>중앙값에 가장 가까운 한 번</b>이고, 곡선은 100번의 평균입니다.",
          "<b>연구·교육용입니다.</b> 실제 이동·대피·구호 결정에는 현장 정보와 함께 쓰세요. 더 자세한 한계는 방법 페이지에 있습니다."
        ];
      },
      aboutTitle: "자료와 출처",
      about: [
        "길과 시설: &copy; <a href=\"https://www.openstreetmap.org/copyright\">OpenStreetMap contributors</a> (ODbL), 2026-08-25 시점(홍수 전날). 시설은 HOT가 OSM에서 뽑아 HDX에 공개한 자료입니다.",
        "행정경계: OCHA FIS, HDX <i>cod-ab-npl</i> (CC BY-IGO). 인구: WorldPop R2025A (1 km).",
        "홍수 범위와 파괴 기록: HOT, HDX <i>hot_flood_npl</i> (ODbL). 자원봉사자가 계속 고치는 자료여서 날마다 바뀝니다.",
        "2015년 산사태: Thapa, Pradhan, Chamlagain, Jiang, Regmi (2025), Zenodo <i>10.5281/zenodo.17596537</i> (CC BY 4.0). 2025년 홍수 피해 추정: Earth Observatory of Singapore EOS-RS, Damage Proxy Map v0.9, Copernicus Sentinel-1 자료 가공 (CC BY).",
        "지형: <a href=\"https://registry.opendata.aws/terrain-tiles/\">AWS Terrain Tiles</a>(Terrarium)의 고도로 이 프로젝트가 음영기복도를 만들었습니다. 선택 배경 지도: &copy; OpenStreetMap contributors, Esri World Imagery. 지도와 차트: Leaflet, Chart.js.",
        "이 페이지의 모든 숫자는 프로젝트의 분석 스크립트(00~07번)가 만든 결과이고, 같은 난수 시작값(20261017)으로 다시 만들 수 있습니다."
      ],
      /* landing page, research and about sections (2026-12-11) */
      navExplore: "지도 탐색", navResearch: "연구", navAbout: "소개", navMenu: "메뉴",
      homeKicker: "네팔 Bhote Koshi–Trishuli 골짜기 · 연구용 시뮬레이터",
      homeH1: "길과 다리가 끊기면, 마을은 한 시간 안에 병원·의원에 닿을 수 있을까요?",
      homeLead: "네팔 산간에서는 다리 하나가 떠내려가거나 길 한 곳이 막히면 짧은 거리가 몇 시간 걷는 길이 됩니다. 2026년 8월 26일에는 토석류가 Bhote Koshi와 Trishuli 강을 따라 약 100 km를 내려오며 이 골짜기의 다리 수십 개를 쓸어 갔습니다.",
      homeWhy: function (m) { return "이 프로젝트는 길·오솔길·다리 네트워크가 끊겨 갈 때 마을 " + thousands(m.people) + "명의 접근성이 서서히 줄어드는지, 어느 순간 한꺼번에 무너지는지, 그리고 어느 마을이 먼저 잃는지를 계산합니다. 네트워크의 약한 곳을 알면 어떤 길과 다리를 먼저 지키고 고칠지, 재해 뒤 어느 마을에 도움이 먼저 필요한지 생각해 볼 수 있습니다."; },
      ctaExplore: "지도 탐색 시작 ↓", ctaResearch: "연구와 한계", ctaAbout: "프로젝트 소개",
      homeNote: "숫자는 연구·교육용 모델 추정값입니다. 실제 이동·대피·구호 판단에 쓰지 마세요.",
      scopeTitle: "여기서 ‘접근성’이란",
      scopeText: function (m) { return "길 네트워크를 따라 OpenStreetMap에 있는 <b>병원·의원 " + m.hospitals + "곳</b> 중 가장 가까운 곳(그리고 학교 " + m.schools + "곳 중 가장 가까운 곳)까지 걸리는 <b>이동 시간</b>입니다. <b>의료 서비스 전체에 대한 접근성이 아닙니다.</b> 보건지소(health post), 지역 보건 요원, 의료진과 약품, 비용, 운영 시간, 구급차·헬기 이송은 들어 있지 않습니다."; },
      keyTitle: "주요 결과",
      keys: function (m, x) {
        var h = m.half_health, ev = m.event, mu = m.muni_health60;
        return [
          [n1(m.health60.P) + "% → " + n1(m.health60.Q) + "%", "병원·의원에 60분 안에 닿는 사람, 2026년 8월 홍수 이전 → 이후 (모델)",
            "홍수로 길 조각 " + ev.segments_cut + "개(" + n1(ev["share_of_P_%"]) + "%)가 사라졌습니다. 같은 수를 무작위로 끊으면 평균 " + n1(ev.health.random_mean) + "%라서, 전체 손실은 평범한 무작위 끊김과 비슷한 수준입니다."],
          [n1(h.P_important_first) + "% vs " + n1(h.P_random) + "%", "접근이 절반으로 줄 때까지 끊은 길 조각: 많이 쓰는 길부터 vs 무작위",
            "얼마나 끊기느냐보다 어디가 끊기느냐가 중요합니다. 홍수처럼 한 곳에 몰아 끊으면 " + n1(h.P_cluster) + "%까지 버팁니다."],
          [n1(mu.P.Uttargaya) + "% → " + n1(mu.Q.Uttargaya) + "%", "Uttargaya의 병원·의원 60분 접근, 홍수 이전 → 이후",
            "손실은 고르지 않았습니다. 상류의 Uttargaya와 Gosaikunda(" + n1(mu.P.Gosaikunda) + "% → " + n1(mu.Q.Gosaikunda) + "%)에 몰렸고, 하류의 Bidur와 Kalika는 거의 그대로입니다."]
        ];
      },
      spotTitle: "현장 비교: 2026년 8월 홍수와 모델",
      spotIntro: "모델의 결과는 실제로 일어난 일과 얼마나 맞을까요?",
      spot: function (m, x) {
        return [
          ["무슨 일이 있었나", "Langtang 국립공원 근처의 비탈 붕괴가 일으킨 토석류가 약 100 km를 내려와 Trishuli에 닿았습니다. 인도주의 OpenStreetMap 팀(HOT) 자원봉사자들이 홍수 범위, 부서진 길, 다리 상태를 지도에 기록했습니다" + (x.bTot ? ". HOT가 점검한 이 지역 다리 " + x.bTot + "개 중 " + hl(x.washed + "개", "red") + "가 떠내려갔습니다." : ".")],
          ["모델과 기록이 맞는 곳", "모델에서 가장 많은 사람이 고립된 마을 6묶음을 위성사진, 피해 기록, 보도와 대조했습니다. " + hl("4묶음", "") + "은 실제로 강가 길이나 다리가 유실된 곳이었고, 나머지 2묶음은 홍수 전부터 지도에서 길이 이어지지 않은 곳이었습니다."],
          ["미리 보였던 신호", x.g ? "2025년 7월 빙하호 홍수 뒤 위성 레이더가 피해 흔적을 표시한 강가 길 조각 " + x.g + "개 중 " + hl(x.ga + "개(" + Math.round(100 * x.ga / x.g) + "%)", "amber") + "가 2026년에 다시 끊겼습니다. 전체 길 조각 중에는 " + n1(m.event["share_of_P_%"]) + "%만 끊겼습니다." : ""],
          ["모델이 보지 못하는 것", "기록된 피해만 반영합니다. 기록되지 않은 산사태로 막힌 길, 홍수 뒤 놓인 임시 다리, 사람들이 실제로 어떻게 이동했는지는 들어 있지 않습니다."]
        ];
      },
      spotCta: "지도에서 홍수 전후 비교하기 →",
      researchTitle: "연구",
      researchIntro: "곡선, 결과, 한계를 자세히 봅니다. 자료·방법·점검의 모든 숫자는 방법 페이지에 있습니다.",
      aboutPageTitle: "소개",
      projTitle: "프로젝트",
      projText: function (m) {
        return ["<p>Breaking Point는 네팔 Bhote Koshi–Trishuli 골짜기(Nuwakot·Rasuwa 군의 Bidur, Kalika, Uttargaya, Gosaikunda, 1,267.6 km²)에서 길과 다리가 끊길 때 마을의 병원·의원과 학교 접근이 어떻게 변하는지 계산하는 연구용 시뮬레이터입니다.</p>",
          "<p>모든 계산은 공개 자료(OpenStreetMap, WorldPop, HOT, OCHA)로 했고, 코드와 자료는 <a href=\"https://github.com/bychoi28/breakingpoint\">GitHub</a>에 공개되어 있습니다. 이 페이지에서 길을 끊는 계산은 여러분의 브라우저 안에서 돌아갑니다.</p>"].join("");
      },
      resTitle: "연구자 소개",
      resText: "<p class=\"draftnote\">[작성 예정: 이름, 소속·학년, 이 프로젝트에서 맡은 일, 관심 분야, 연락처(선택)]</p>",
      footer: "Breaking Point · 연구용 시뮬레이터입니다. 모델 결과이므로 정책 판단에는 현장 자료와 함께 쓰세요."
    },

    en: {
      title: "Breaking Point: if roads break, can villages still reach a hospital or clinic?",
      desc: "A simulator for the Bhote Koshi–Trishuli valley in Nepal showing how access to hospitals, clinics and schools changes as roads, trails and bridges fail.",
      notice: "Research simulator · model output, not for real travel or evacuation decisions",
      themeLight: "Light", themeDark: "Dark", themeAria: "Color theme", cardHide: "Hide text ▾", cardShow: "Show text ▴",
      kicker: "Bhote Koshi–Trishuli valley, Nepal",
      h1: "If roads and bridges break, can villages still reach a hospital or clinic?",
      lead: function (m) { return "We cut road, trail and bridge segments one by one and calculated how many of the " + thousands(m.people) + " people in the study area can reach the nearest hospital or clinic and the nearest school, and how fast. Scroll to follow along."; },
      heroNote: "A research simulator. These are model values, not for real travel or evacuation decisions.",
      scrollHint: "SCROLL",
      stPeople: "people in the study area (WorldPop estimate)",
      stCells: "1 km grid cells (villages)",
      stFac: "hospitals/clinics + schools",
      stHealth: "hospital/clinic within 60 min: pre-flood → post-flood (model)",
      loading: "Loading data…",
      loadErr: function (why) {
        return "<b>Could not load the data files (<code>data/*.json</code>).</b> If you opened this page by double-clicking the file (<code>file://</code>), the browser blocks reading local files. " +
          "Open a terminal in this folder, run <code>python -m http.server 8000</code>, and open <code>http://localhost:8000</code>. <span class=\"muted\">(" + why + ")</span>";
      },
      libErr: "<b>Could not load the map and chart libraries (Leaflet, Chart.js).</b> Check your internet connection and reload the page.",
      step: function (i, n) { return i + " / " + n; },
      ch: {
        network: {
          h: function (m) { return thousands(m.segments.P) + " pieces of road and bridge"; },
          p: function (m) {
            return ["The network is built from the roads, trails and bridges of OpenStreetMap, split into " + hl(thousands(m.segments.P) + " segments") + ". Bridges are " + n1(m.bridge_share.P) + "% of them.",
              "The glowing <b>+</b> marks are the " + m.hospitals + " hospitals and clinics.",
              "<span class=\"fine\">The map shows the OpenStreetMap roads of the day before the flood (25 August 2026).</span>"];
          }
        },
        time: {
          h: "How many minutes to the nearest hospital or clinic?",
          p: function (m) {
            return ["For every village cell we calculated the travel time to the nearest hospital or clinic and colored it. The times are model values from assumed speeds (road 25, track 12, trail 4 km/h).",
              "On the map with nothing cut, " + hl(n1(m.health60.P) + "%") + " of the people reach one within 60 minutes, and " + n1(m.health_no_path.P) + "% find no path (hollow squares).",
              "<b>Click a village cell.</b> The route to its nearest hospital or clinic is drawn."];
          }
        },
        random: {
          h: "Cutting at random",
          p: function (m) {
            return ["As you scroll, segments are cut one by one (magenta dashed lines). The number at the top right is the share of people who reach a hospital or clinic within 60 minutes.",
              "Averaged over 100 draws, access halves once " + hl(n1(m.half_health.P_random) + "%", "amber") + " of the segments are cut, and the curve falls in an S shape.",
              "<span class=\"fine\">The map shows the draw closest to the median of the 100 draws. Click a village cell and keep scrolling: when roads are cut, the route of that village turns into a detour or disappears.</span>"];
          }
        },
        where: {
          h: "Where you cut matters more",
          p: function (m) {
            var h = m.half_health;
            return ["Now the segments with the most people living beyond them are cut first.",
              "Cutting only " + hl(n1(h.P_important_first) + "%", "red") + " is enough to halve access. At random it took " + n1(h.P_random) + "%, and cutting one area, as a flood would, holds out until " + n1(h.P_cluster) + "%."];
          }
        },
        bridges: {
          h: "Bridges first: access halves at about the same point",
          p: function (m, x) {
            var h = m.half_health;
            return ["Now every bridge is cut first (double lines with a ✕, " + n1(m.bridge_share.P) + "% of the segments). After 2.5% has been cut, " + hl(n1(x.bridges2) + "%") + " of the people still reach a hospital or clinic on average over 100 draws, a little less than when the same number is cut at random (" + n1(x.random2) + "%).",
              "Still, access halves at " + n1(h.P_bridges_first) + "%, about the same as random cuts (" + n1(h.P_random) + "%). Bridges were not more important than an average segment."];
          }
        },
        flood: {
          h: "The August 2026 flood",
          p: function (m, x) {
            var ev = m.event, mu = m.muni_health60, F = x.fl, lh = F && F.lost.health;
            return ["Left is before the flood, right is after. Scroll to move the divider. The " + hl("blue band", "blue") + " is the flood extent and the " + hl("magenta lines", "mag") + " on the left are segments that are not in the post-flood map (bridges marked ✕).",
              F ? "Only " + n1(F.insideShare) + "% of the people live inside the extent, yet " + Math.round(100 * F.goneIn / F.goneN) + "% of the lost road pieces lie inside it. Most of the " + hl(thousands(lh.people), "amber") + " people pushed beyond 60 minutes of a hospital or clinic live outside it (" + (lh.cells.length - lh.inside) + " of " + lh.cells.length + " cells)." : "",
              "Hospital/clinic access within 60 minutes fell " + hl(n1(m.health60.P) + "% → " + n1(m.health60.Q) + "%") + ". Cutting the same number of segments (" + ev.segments_cut + ") at random gives " + n1(ev.health.random_mean) + "% on average (10–90% range " + n1(ev.health.p10) + "–" + n1(ev.health.p90) + "%), so the flood result lies inside that range.",
              "The loss concentrated in the two upstream municipalities: Uttargaya " + n1(mu.P.Uttargaya) + "% → " + n1(mu.Q.Uttargaya) + "%, Gosaikunda " + n1(mu.P.Gosaikunda) + "% → " + n1(mu.Q.Gosaikunda) + "%.",
              "<span class=\"fine\">‘Pre-flood’ is OpenStreetMap of 25 August 2026; ‘post-flood’ is the same map without the roads HOT recorded as destroyed and the washed-out bridges.</span>"];
          }
        },
        watch: {
          h: "Where to watch out, from the valley's past disasters",
          p: function () {
            return ["The same roads in this valley have been cut again and again: by landslides after the 2015 earthquake, and by the glacial-lake flood of July 2025 and the debris flood of August 2026, which both came down the main river and swept away roads and bridges.",
              "Pick a phenomenon below. On today's (post-flood) map the roads where it applies are drawn as " + hl("highlighted lines", "amber") + ", and villages whose fastest way to a hospital or clinic crosses such a stretch get an outline of the same color. Under ‘all together’, thicker lines have more phenomena.",
              "<span class=\"fine\">300 m from the main river, 100 m from a river, a 30° slope and 50 m from a landslide are our thresholds. The steep slopes come from elevation data on a ~34 m grid: a proxy. 81% of the mapped 2015 landslide sites carry it (17% of all roads).</span>"];
          }
        },
        lab: {
          h: "Run the simulation yourself",
          p: function () { return ["Here you can run the simulation yourself. Start with the August flood case or choose the settings in the tabs below. Hover over a village cell for details; click it to draw the route to its nearest facility."]; }
        }
      },
      stateShort: { P: "Pre-flood (25 Aug)", Q: "Post-flood (damage removed)" },
      aBase: "published", aTitle: "⚙ Change the assumptions", aSumBase: "as published", aSumChanged: "changed",
      aNote: "Travel speeds, the way villages are attached to the roads and the slope are assumptions, not measurements. Changing them recalculates everything in this chapter. The story above keeps the published assumptions.",
      aLabel: { road: "Road (vehicles)", track: "Track", trail: "Trail (walking)", walk: "Walking off the roads", attach: "How villages attach to the roads", slope: "Slope (DEM)" },
      attachOpts: { 0: "Nearest node only (published)", 500: "Fastest node within 500 m", 1000: "Fastest node within 1 km", 2000: "Fastest node within 2 km" },
      slopeOpts: { flat: "Flat (published)", trail: "Slope correction on trails (Tobler)", all: "Slope correction on all roads (upper bound)" },
      aPresetsCap: "Week-7 sets:", aPresets: { base: "Published", pess: "Pessimistic", opt: "Optimistic" },
      aApply: "Recalculate with these assumptions",
      aIdle: "The published assumptions are in use.", aPending: "Press ‘Recalculate’ to apply the changed values.",
      aRunning: function (pct) { return "Recalculating with your assumptions… " + pct + "% (the current view first)"; },
      aDone: function (bP, nP, bQ, nQ) { return "<b>Your assumptions are in use</b> · hospital/clinic access within 60 min before any cut: pre-flood " + n1(bP) + "% → " + n1(nP) + "%, post-flood " + n1(bQ) + "% → " + n1(nQ) + "%"; },
      aLoadErr: "Could not load the assumption data (data/assume.json).",
      altTag: "assumptions changed",
      labTabs: { cut: "Cut", repair: "Repair after flood", manual: "Cut by hand" },
      tabNote: {
        cut: function () { return "Look at the stored example, or press ‘Run it yourself’ to draw new random cuts and calculate them in this browser. Click a village cell to draw its route."; },
        repair: function (K) { return "Compares the order in which the " + K + " pieces that the August 2026 flood took away are put back. The start is the network right after the flood; the slider is the share restored."; },
        manual: function () { return "Click road pieces on the map to cut them or put them back. The numbers are recalculated at every click."; }
      },
      presetsCap: "Start with the flood case:",
      presets: { flood: "The flood as it was", more: "If more is cut after it", repair: "Compare repair orders" },
      lblRepair: "Repair order",
      repairMethod: { repair_random: "Random order", repair_load: "Most-used first (pieces with the most people beyond them)", repair_gain: "Largest gain when put back alone" },
      repairHint: {
        repair_random: "The lost pieces are put back in random order (repeated for the number of draws).",
        repair_load: "On the fully repaired network, the pieces with the most people living beyond them come first.",
        repair_gain: "The order of the gain in people within 60 minutes when each piece alone is put back on the post-flood network. Pieces that only work together are not captured."
      },
      lblRepairCut: "Share of lost pieces restored:",
      repairCount: function (a, b) { return "(" + thousands(a) + " of " + thousands(b) + " lost)"; },
      lblDraws: "Draws", lblSeed: "Random seed",
      run: "▶ Run it yourself", rerun: "↻ Run again", stopRun: "■ Stop", runReset: "Back to the stored values",
      runStored: function (n) { return "Stored values · average of " + n + " draws"; },
      runLive: function (n, seed, secs) { return "<b>Run in your browser</b> · average of " + n + " draws (seed " + seed + ", " + secs + " s)"; },
      runRunning: function (pct) { return "Calculating… " + pct + "%"; },
      runRepairInfo: "The three repair orders have not been calculated yet. Press ‘Run it yourself’.",
      runRepairLive: function (n, seed, secs) { return "<b>Run in your browser</b> · random order is the average of " + n + " draws, the other two use 5 draws that only break ties at random (seed " + seed + ", " + secs + " s)"; },
      liveTag: function (n) { return "calculated here · " + n + " draws"; }, manualTag: "your own selection",
      lblClick: "Clicking the map",
      clickMode: { cut: "cuts or restores a road piece", route: "shows a village's route" },
      manualCount: function (n) { return n + "<small> pieces cut</small>"; },
      mClear: "Restore all", mBridges: "Cut all bridges", mFlood: "Cut the pieces the flood took",
      mFloodNote: "Cutting the pieces that are missing after the flood from the pre-flood map gives something close to the post-flood map.",
      deltaZeroU: "Nothing restored yet (right after the flood).",
      deltaUp: function (d) { return n1(d) + " percentage points higher than before the repairs."; },
      deltaSameU: "Same as before the repairs.",
      avgOf: function (n) { return "Average of " + n + " draws"; },
      axisXRepair: "Share of lost pieces restored (%)",
      chartAllTitleU: function (kind) { return "It depends on the repair order (" + kind + ", 60 min)"; },
      chartAllNoteU: "Putting back the same number of pieces helps very differently depending on which pieces come first. The dotted line is the pre-flood level.",
      dsTarget: "Pre-flood level",
      legendBroken: "piece not yet restored", legendCutManual: "piece you cut",
      repairPending: "Calculating the repair orders…",
      lblState: "Map (network)", lblMethod: "What to cut first", lblKind: "Traveling to",
      state: { P: "Pre-flood (OpenStreetMap of 25 Aug 2026)", Q: "Post-flood (destroyed roads and bridges removed)" },
      method: { random: "At random (many small failures)", bridges_first: "Bridges first (weak bridges)", cluster: "In one place (like a flood or landslide)", important_first: "Most-used roads first (core roads)", river_first: "Nearest to a river first (floods and rising rivers)" },
      methodShort: { random: "Random", bridges_first: "Bridges first", cluster: "Clustered", important_first: "Most-used first", river_first: "Near a river first", repair_random: "Random order", repair_load: "Most-used first", repair_gain: "Largest gain" },
      methodHint: {
        random: "Every segment is equally likely to be cut.",
        bridges_first: "All bridges are cut first, then the rest at random.",
        cluster: "Segments nearest to a randomly chosen point are cut first.",
        important_first: "Segments with the most people living beyond them are cut first.",
        river_first: "Segments nearest to a river (OpenStreetMap river lines) are cut first, in 50 m bands, at random within a band."
      },
      kind: { health: function (n) { return "Hospitals/clinics (" + n + ")"; }, school: function (n) { return "Schools (" + n + ")"; } },
      kindName: { health: "hospital/clinic", school: "school" },
      lblCut: "Share of segments cut:",
      cutCount: function (a, b) { return "(" + thousands(a) + " of " + thousands(b) + ")"; },
      play: "▶ Cut automatically", pause: "⏸ Pause", reset: "Reset",
      compareBtn: "Compare before / after",
      chipBefore: "Before the flood", chipAfter: "After the flood",
      legendTitle: "Legend",
      legendTime: "Time to nearest facility (min)",
      timeClass: ["up to 15 min", "up to 30 min", "up to 60 min", "up to 120 min", "over 120 min", "no path"],
      legendCells: "one square = a 1 km village cell, size = population",
      legendLines: "Lines",
      legendCut: "cut segment", legendRoad: "road (motor vehicles)", legendTrail: "trail", legendRestored: "restored road (pre-flood map)", legendBridge: "bridge (double line)", legendBridgeCut: "cut or washed-out bridge", legendGone: "segment missing after the flood",
      legendHosp: "hospital/clinic", legendSchool: "school", legendImg: "2 bridges seen in satellite imagery",
      overlays: { flood: "Flood extent (HOT)", bridges: "2 bridges seen in satellite imagery" },
      bases: { terrain: "Terrain (dark)", osm: "OpenStreetMap", esri: "Satellite (Esri)" },
      hudLabel: function (kind) { return "People within 60 min of a " + kind + " · the map's example"; },
      deltaZero: "Nothing has been cut yet.",
      deltaDown: function (d) { return n1(d) + " percentage points lower than before the cut."; },
      deltaSame: "Same as before the cut.",
      hudMean: function (mean, p10, p90, wide, n) { return "Average of " + n + " draws <b>" + n1(mean) + "%</b>" + (wide ? " (10–90%: " + n1(p10) + "–" + n1(p90) + "%)" : ""); },
      bpText: "BREAKING POINT · the 100-draw average is below half",
      cls3: function (a, b, c) { return "normal <b>" + n1(a) + "%</b> · delayed <b>" + n1(b) + "%</b> · isolated <b>" + n1(c) + "%</b>"; },
      cls3Note: "normal = within 60 min, delayed = over 60 min, isolated = no path",
      tipBand: "tipping window",
      tipNote: function (a, b, l) { return "The pale orange box is the tipping window, the 10% of cutting over which the average falls most: between " + n1(a) + "% and " + n1(b) + "% cut, " + Math.round(l) + "% of the uncut access is lost."; },
      dsFlood: "August 2026 flood (actual)",
      routeTitle: function (muni, pop) { return "<b>" + muni + "</b> · cell with " + thousands(pop) + " people"; },
      routeNow: function (kind, m) { return "about " + m + " min to the nearest " + kind; },
      routeNone: function (kind) { return "no path to a " + kind; },
      routeVs: function (b, d) { return d > 0 ? b + " min before the cut → <span class=\"up\">+" + d + " min</span>" : "the same time as before the cut"; },
      routeVsNone: function (b) { return "it took about " + b + " min before the cut"; },
      routeTo: function (name) { return "→ " + name; },
      routeMin: function (m) { return m + " min"; },
      routeNoPath: "no path",
      routeCmpDelta: function (d) { return d > 0 ? "<span class=\"up\">+" + d + " min</span> because of the flood" : "the same time before and after the flood"; },
      routeClose: "Close",
      legendRoute: "route of the selected village", legendWalk: "walk off the roads", legendGhost: "route before the cut",
      floodToggle: "Show the flood extent", legendFloodGrp: "August 2026 flood", legendFlood: "flood extent", legendInFlood: "village inside the extent",
      legendLost: function (kind) { return "village pushed beyond 60 min of a " + kind; }, legendGoneQ: "segment lost in the flood",
      homeTitle: "Back to the first view",
      floodCard: function (F, lost, kn) {
        return "<div class=\"fc-top\"><i></i>August 2026 flood extent<small>" + n1(F.area) + " km²</small></div>" +
          "<div class=\"fc-row\"><b>" + thousands(F.insidePop) + "</b><span>people live inside it, in " + F.inside.length + " cells (" + n1(F.insideShare) + "% of all)</span></div>" +
          "<div class=\"fc-row gone\"><b>" + Math.round(100 * F.goneIn / F.goneN) + "%</b><span>of the " + F.goneN + " lost road pieces lie inside it (" + F.goneIn + ")</span></div>" +
          "<div class=\"fc-row lost\"><b>" + thousands(lost.people) + "</b><span>people fell from within to beyond 60 min of a " + kn + " (" + lost.cells.length + " cells, " + (lost.cells.length - lost.inside) + " of them outside the extent)</span></div>";
      },
      thMuni: "Municipality", thPeople: "People", thBefore: "Before", thNow: "Now",
      muniTitle: "By municipality (current setting, within 60 min)",
      exampleNote: "The map and the ‘Now’ numbers show <b>the draw closest to the median</b> of 100. The chart curves are the average of the 100 draws.",
      hz: { all: "All together", past: "Actual damage in 2026", flood25: "2025 flood sites (radar)", slides15: "2015 landslide sites", glof: "Glacial-lake / debris-flood path", slide: "Steep slopes (landslides)", river: "Within 100 m of a river", bridge: "Bridges" },
      hzHint: {
        all: "Roads with at least one of six phenomena (actual damage in 2026, 2025 flood sites, 2015 landslide sites, main-river path, steep slopes, near a river). Thicker lines have more of them.",
        flood25: "Roads within 300 m of the main river with at least two points within 30 m where satellite radar saw the ground change strongly right after the July 2025 glacial-lake flood (EOS-RS damage proxy: likely, not confirmed damage). On the pre-flood map, 15 of these 33 pieces were swept away again in 2026.",
        slides15: "Roads within 50 m of a landslide mapped on satellite images after the 2015 earthquake (890 landslides in Rasuwa district; none mapped for Bidur). The shaded areas are the landslides.",
        past: "Roads that touch the August 2026 flood extent or that HOT recorded as destroyed or damaged (those still on the post-flood map).",
        glof: "Roads within 300 m of the main river (Bhote Koshi–Trishuli). The 2025 glacial-lake flood and the 2026 debris flood both came down this path.",
        slide: "Roads where the terrain within about 100 m slopes 30° or more: the slopes where landslides are common (a proxy).",
        river: "Roads within 100 m of a river (OpenStreetMap river lines). They are the first to flood or be undercut when the river rises.",
        bridge: "Bridges: the first things the 2025 and 2026 floods swept away."
      },
      hzAria: "Choose a phenomenon",
      hzStat: function (w) { return "Highlighted roads <b>" + Math.round(w.km) + " km</b> (" + Math.round(100 * w.km / w.kmTot) + "% of " + Math.round(w.kmTot) + " km) · people whose fastest way to a hospital or clinic crosses them <b>" + thousands(w.people) + "</b> (" + n1(w.share) + "%) · already without a path " + n1(w.noPath) + "%<br>HOT bridge assessment (August 2026, study area): washed out " + w.washed + " · damaged " + w.damaged + " · intact " + w.intact; },
      evTitle: "Past disasters in this valley",
      events: [
        ["25 April 2015 · earthquake and landslides", "After the Gorkha earthquake 1,416 landslides were mapped in Rasuwa; they blocked the main road (Pasang Lhamu Highway) and the river. The map shows the 890 landslides mapped by Thapa et al. (2025) (“2015 landslide sites”).", "Pokharel & Thapa (2019); map: Thapa et al. (2025)"],
        ["8 July 2025 · glacial-lake flood", "A newly formed lake on a glacier in Tibet burst and came down the Lhende River; it destroyed the Miteri (Friendship) Bridge at the border, the Rasuwagadhi dry port and hydropower plants. The map shows a satellite-radar damage proxy (“2025 flood sites”).", "Nepal Department of Hydrology and Meteorology, ICIMOD; map: EOS-RS"],
        ["26 August 2026 · debris flood", "A slope failure near Langtang National Park (probably a rock-ice avalanche) set off a debris flood that ran about 100 km down to Trishuli. Dozens of bridges in the study area were swept away; death and missing counts differ between sources (provisional).", "USGS, HOT, Government of Nepal"],
        ["11 October 2026 · landslide-dam flood (neighboring valley)", "In Gorkha to the west a landslide blocked the Budhi Gandaki River, which then burst. It is outside the study area and not on the map.", "Kathmandu Post"]
      ],
      lgHzGrp: "Where to watch out", lgSlides15: "2015 landslide", lgHz: "road with the chosen phenomenon", lgHzAll: "thicker = more phenomena", lgHzExp: "village whose way to a hospital or clinic crosses it",
      lgHotGrp: "HOT bridge assessment (August 2026)", lgWashed: "washed out", lgDamaged: "damaged", lgIntact: "intact",
      methodLink: "Method", facType: { hospital: "Hospital", clinic: "Clinic", school: "School", college: "College", health: "Hospital/clinic" },
      facNear: function (type, place) { return type + " near " + place; }, cellNear: function (place) { return "near " + place; },
      wheelOff: "Zoom the map with the mouse wheel (Ctrl/⌘ + wheel always works)", wheelOn: "Stop wheel zoom (the wheel scrolls the page again)", tipPeople: "people", tipMin: function (m) { return "about " + m + " min"; }, tipNoPath: "no path", tipNoName: "(no name)", tipTo: "to the nearest",
      curvesTitle: "The curves",
      curvesIntro: "They follow the setting you chose in the last chapter of the map above.",
      chartOneTitle: "Curve for this setting",
      chartOneNote: function (kind, n) { return "The share is the people who reach the nearest " + kind + " <b>within 60 minutes</b>. The shaded band is the 10–90% range of " + (n || 100) + " draws, the vertical line is the slider, and the red dot is the map's example draw."; },
      floodNote: function () { return "The blue diamond is the actual August flood: it removed " + n1(D.meta.event["share_of_P_%"]) + "% of the pre-flood segments, and its result is the value on the post-flood map."; },
      chartAllTitle: function (kind) { return "It depends on the method (" + kind + ", 60 min)"; },
      chartAllNote: "Cutting the same share can do very different damage depending on where you cut. The dotted line is half of the uncut value.",
      axisX: "Share of segments cut (%)",
      axisY: function () { return "People within 60 min (%)"; },
      dsMean: function (n) { return "Average of " + n + " draws"; }, dsBand: "10–90% range", dsEx: "Map example", dsHalf: "Half of uncut", ds10: "10%", ds90: "90%",
      chartAria: "Line chart showing how the share of people who reach a facility within 60 minutes falls as more road segments are cut",
      sparkAria: "Small curve of the share of people who reach a hospital or clinic as more segments are cut",
      findTitle: "What we found",
      findings: function (m) {
        var h = m.half_health, ev = m.event, mu = m.muni_health60;
        return [
          "<b>Access falls in an S shape, neither gradually nor all at once.</b> Cutting at random, the share of people who reach a hospital or clinic within 60 minutes halves once about 1 in " + Math.round(100 / h.P_random) + " segments (" + n1(h.P_random) + "% on the pre-flood map) has been cut.",
          "<b>Where you cut matters as much as how much you cut.</b> Cutting the most-used roads first halves hospital/clinic access after only " + n1(h.P_important_first) + "% of the segments, while cutting one area, as a flood would, takes " + n1(h.P_cluster) + "%.",
          "<b>Bridges were not more important than an average segment.</b> Cutting every bridge first (" + n1(m.bridge_share.P) + "% of the segments) halves access at " + n1(h.P_bridges_first) + "%, about the same as random cuts (" + n1(h.P_random) + "%).",
          "<b>The August 2026 flood did about as much damage as average random cuts.</b> In the model, hospital/clinic access within 60 minutes fell from " + n1(m.health60.P) + "% to " + n1(m.health60.Q) + "%. Cutting the same number of segments (" + ev.segments_cut + ", " + n1(ev["share_of_P_%"]) +
            "% of the pre-flood segments) at random gives " + n1(ev.health.random_mean) + "% on average (10–90% range " + n1(ev.health.p10) + "–" + n1(ev.health.p90) + "%), so the flood result lies inside that range. The loss concentrated in the two upstream municipalities: Uttargaya " +
            n1(mu.P.Uttargaya) + "% → " + n1(mu.Q.Uttargaya) + "%, Gosaikunda " + n1(mu.P.Gosaikunda) + "% → " + n1(mu.Q.Gosaikunda) + "%. Bidur (" + n1(mu.P.Bidur) + "% → " + n1(mu.Q.Bidur) + "%) and Kalika (" + n1(mu.P.Kalika) + "% → " + n1(mu.Q.Kalika) + "%) hardly changed."
        ];
      },
      callout: "<b>A finding to keep in mind.</b> The two bridges we added in week 2 from satellite imagery, to close gaps in the October map (OpenStreetMap, 7 Oct 2026), <b>were on the map of the day before the flood</b> (25 August): the flood swept them away and they were then removed from the map. So this page uses the map of 25 August as ‘pre-flood’ and removes the roads that HOT recorded as destroyed (matched by OSM way id) and the washed-out bridges to get ‘post-flood’.",
      careTitle: "Limitations",
      care: function (m) {
        return [
          "<b>Access to hospitals and clinics is not access to health care as a whole.</b> The destinations are only the " + m.hospitals + " hospitals and clinics in OpenStreetMap. Smaller facilities such as health posts (on the government list, but with positions too rough to use), community health workers, staff and medicines, cost, opening hours, ambulances and helicopter evacuation are not included. For schools, too, only the travel time is known, not whether classes are held.",
          "<b>Seasons and means of transport are not modeled.</b> Monsoon mud and rockfall, whether a vehicle is available, fares and weather are not included, and slope is not in the main model (see the sensitivity checks on the Method page).",
          "<b>These are model numbers.</b> Travel times use assumed speeds (road 25, track 12, trail 4 km/h) and a straight walk (4 km/h) from the village to the nearest road; they are not observations of how many people were actually cut off.",
          "<b>Population is a WorldPop model estimate (2025, 1 km grid)</b>. Facilities are the " + m.hospitals + " hospitals/clinics and " + m.schools + " schools in OpenStreetMap. OpenStreetMap may miss roads and facilities, or draw road ends that do not connect.",
          "<b>The ‘post-flood’ map shows recorded damage only.</b> Roads that HOT did not record as destroyed count as intact: roads blocked by unrecorded landslides or debris are missing, and temporary bridges built after the flood are not included.",
          "<b>Random cuts are not like a real flood.</b> Random cutting assumes every segment is equally likely to fail. ‘Clustered’ is closer to a flood or landslide.",
          "<b>People who reach no facility</b> (" + n1(m.health_no_path.P) + "% pre-flood, " + n1(m.health_no_path.Q) + "% post-flood) may be truly isolated, or may be cut off only because road ends are not connected on the map.",
          "The map and the ‘Now’ numbers show <b>the draw closest to the median</b> of 100; the curves are the average of 100 draws.",
          "<b>For research and teaching.</b> Use field information together with these numbers for any real travel, evacuation or relief decision. More limitations are listed on the Method page."
        ];
      },
      aboutTitle: "Data and sources",
      about: [
        "Roads and facilities: &copy; <a href=\"https://www.openstreetmap.org/copyright\">OpenStreetMap contributors</a> (ODbL), state of 25 Aug 2026 (the day before the flood). Facilities come from the HOT extract published on HDX.",
        "Administrative boundaries: OCHA FIS, HDX <i>cod-ab-npl</i> (CC BY-IGO). Population: WorldPop R2025A (1 km).",
        "Flood extent and destruction records: HOT, HDX <i>hot_flood_npl</i> (ODbL). Volunteers keep editing these layers, so they change from day to day.",
        "2015 landslides: Thapa, Pradhan, Chamlagain, Jiang, Regmi (2025), Zenodo <i>10.5281/zenodo.17596537</i> (CC BY 4.0). 2025 flood damage proxy: Earth Observatory of Singapore EOS-RS, Damage Proxy Map v0.9, contains modified Copernicus Sentinel-1 data (CC BY).",
        "Terrain: shaded relief made by this project from the elevations of <a href=\"https://registry.opendata.aws/terrain-tiles/\">AWS Terrain Tiles</a> (Terrarium). Optional basemaps: &copy; OpenStreetMap contributors, Esri World Imagery. Map and charts: Leaflet, Chart.js.",
        "Every number on this page comes from the project's analysis scripts (00–07) and can be rebuilt with the same random seed (20261017)."
      ],
      /* landing page, research and about sections (2026-12-11) */
      navExplore: "Explore", navResearch: "Research", navAbout: "About", navMenu: "Menu",
      homeKicker: "Bhote Koshi–Trishuli valley, Nepal · research simulator",
      homeH1: "If roads and bridges break, can villages still reach a hospital or clinic within an hour?",
      homeLead: "In the mountains of Nepal, one washed-out bridge or blocked road can turn a short trip into a walk of several hours. On 26 August 2026, a debris flood ran about 100 km down the Bhote Koshi and Trishuli rivers and swept away dozens of bridges in this valley.",
      homeWhy: function (m) { return "This project calculates whether, as the network of roads, trails and bridges breaks, access for the " + thousands(m.people) + " people of the valley fades gradually or collapses at a tipping point, and which villages lose it first. Knowing where the network is fragile helps to think about which roads and bridges to protect or repair first, and which villages may need help first after a disaster."; },
      ctaExplore: "Explore the map ↓", ctaResearch: "Research and limitations", ctaAbout: "About the project",
      homeNote: "The numbers are model estimates for research and teaching. Do not use them for real travel, evacuation or relief decisions.",
      scopeTitle: "What “access” means here",
      scopeText: function (m) { return "The <b>travel time</b> along the road network to the nearest of the <b>" + m.hospitals + " hospitals and clinics</b> mapped in OpenStreetMap (and to the nearest of " + m.schools + " schools). <b>It is not a measure of access to health care as a whole.</b> Health posts, community health workers, staff and medicines, cost, opening hours, ambulances and helicopter evacuation are not included."; },
      keyTitle: "Key findings",
      keys: function (m, x) {
        var h = m.half_health, ev = m.event, mu = m.muni_health60;
        return [
          [n1(m.health60.P) + "% → " + n1(m.health60.Q) + "%", "of people within 60 minutes of a hospital or clinic, before → after the August 2026 flood (model)",
            "The flood removed " + ev.segments_cut + " road pieces (" + n1(ev["share_of_P_%"]) + "%). Cutting the same number at random gives " + n1(ev.health.random_mean) + "% on average, so the overall loss is about that of typical random damage."],
          [n1(h.P_important_first) + "% vs " + n1(h.P_random) + "%", "of road pieces cut before access halves: most-used first vs at random",
            "Where the network breaks matters more than how much of it breaks. Cut in one area, as a flood would, it holds until " + n1(h.P_cluster) + "%."],
          [n1(mu.P.Uttargaya) + "% → " + n1(mu.Q.Uttargaya) + "%", "hospital/clinic access within 60 minutes in Uttargaya, before → after the flood",
            "The loss was uneven. It fell on upstream Uttargaya and Gosaikunda (" + n1(mu.P.Gosaikunda) + "% → " + n1(mu.Q.Gosaikunda) + "%), while Bidur and Kalika downstream hardly changed."]
        ];
      },
      spotTitle: "Community spotlight: the August 2026 flood and the model",
      spotIntro: "How well do the model's results match what actually happened?",
      spot: function (m, x) {
        return [
          ["What happened", "A slope failure near Langtang National Park set off a debris flood that ran about 100 km down to Trishuli. Volunteers of the Humanitarian OpenStreetMap Team (HOT) mapped the flood extent, destroyed roads and the state of the bridges" + (x.bTot ? ". Of the " + x.bTot + " bridges HOT assessed in the area, " + hl(String(x.washed), "red") + " were washed out." : ".")],
          ["Where the model and the records agree", "We checked the six groups of villages where the model shows the most people cut off against satellite imagery, damage records and news reports. In " + hl("four", "") + ", riverside roads or bridges had indeed been lost; the other two were gaps in the map that existed before the flood."],
          ["Warning signs", x.g ? "After the July 2025 glacial-lake flood, satellite radar marked damage on " + x.g + " riverside road pieces. " + hl(x.ga + " of them (" + Math.round(100 * x.ga / x.g) + "%)", "amber") + " broke again in 2026, against " + n1(m.event["share_of_P_%"]) + "% of all road pieces." : ""],
          ["What the model cannot see", "Only recorded damage is removed. Roads blocked by unrecorded landslides, temporary bridges built after the flood and how people actually traveled are not in the model."]
        ];
      },
      spotCta: "Compare before and after the flood on the map →",
      researchTitle: "Research",
      researchIntro: "The curves, the findings and the limitations in detail. Every number on data, method and checks is on the Method page.",
      aboutPageTitle: "About",
      projTitle: "The project",
      projText: function (m) {
        return ["<p>Breaking Point is a research simulator for the Bhote Koshi–Trishuli valley in Nepal (Bidur, Kalika, Uttargaya and Gosaikunda in Nuwakot and Rasuwa districts, 1,267.6 km²). It calculates how access to hospitals, clinics and schools changes as roads, trails and bridges fail.</p>",
          "<p>All calculations use open data (OpenStreetMap, WorldPop, HOT, OCHA), and the code and data are public on <a href=\"https://github.com/bychoi28/breakingpoint\">GitHub</a>. When you cut roads on this page, the calculation runs in your own browser.</p>"].join("");
      },
      resTitle: "About the researcher",
      resText: "<p class=\"draftnote\">[To be written: name, school and grade, role in the project, interests, contact (optional)]</p>",
      footer: "Breaking Point · a research simulator. These are model results: use them together with field data for any policy decision."
    },
    /* Nepali: translated from the English text (2026-11-20); terms to be reviewed by a native speaker are listed in docs/method.md */
    ne: {
      title: "Breaking Point: सडक टुटे पनि गाउँहरू अस्पताल/क्लिनिक पुग्न सक्छन्?",
      desc: "नेपालको भोटेकोशी–त्रिशूली उपत्यकामा सडक, गोरेटो बाटो र पुल टुट्दै जाँदा अस्पताल/क्लिनिक र विद्यालयसम्मको पहुँच कसरी बदलिन्छ भनेर देखाउने सिमुलेटर।",
      notice: "अनुसन्धानका लागि बनाइएको सिमुलेटर · मोडेलले निकालेको मान, वास्तविक यात्रा वा सुरक्षित स्थानान्तरणको निर्णयका लागि होइन",
      themeLight: "उज्यालो", themeDark: "अँध्यारो", themeAria: "रङ थिम", cardHide: "पाठ लुकाउनुहोस् ▾", cardShow: "पाठ देखाउनुहोस् ▴",
      kicker: "भोटेकोशी–त्रिशूली उपत्यका, नेपाल",
      h1: "सडक र पुल टुटे भने गाउँहरू अझै अस्पताल/क्लिनिक पुग्न सक्छन्?",
      lead: function (m) { return "हामीले सडक, गोरेटो बाटो र पुलका टुक्रा एक-एक गरी काट्दै गयौं, र अध्ययन क्षेत्रका " + thousands(m.people) + " जनामध्ये कति जना नजिकको अस्पताल/क्लिनिक र विद्यालयसम्म पुग्न सक्छन्, र कति छिटो, भनेर हिसाब गरेका छौं। तल स्क्रोल गर्दै पढ्नुहोस्।"; },
      heroNote: "यो अनुसन्धानका लागि बनाइएको सिमुलेटर हो। यी मोडेलका मान हुन्, वास्तविक यात्रा वा सुरक्षित स्थानान्तरणको निर्णयका लागि होइनन्।",
      scrollHint: "स्क्रोल",
      stPeople: "अध्ययन क्षेत्रका मानिस (WorldPop अनुमान)",
      stCells: "गाउँका कोठा (1 किमी वर्ग)",
      stFac: "अस्पताल/क्लिनिक + विद्यालय",
      stHealth: "60 मिनेटभित्र अस्पताल/क्लिनिक: बाढी अघि → बाढी पछि (मोडेल)",
      loading: "तथ्यांक लोड हुँदैछ…",
      loadErr: function (why) {
        return "<b>तथ्यांक फाइलहरू (<code>data/*.json</code>) लोड गर्न सकिएन।</b> तपाईंले फाइलमा डबल-क्लिक गरेर (<code>file://</code>) यो पृष्ठ खोल्नुभएको हो भने ब्राउजरले स्थानीय फाइल पढ्न दिँदैन। " +
          "यही फोल्डरमा टर्मिनल खोल्नुहोस्, <code>python -m http.server 8000</code> चलाउनुहोस्, अनि <code>http://localhost:8000</code> खोल्नुहोस्। <span class=\"muted\">(" + why + ")</span>";
      },
      libErr: "<b>नक्सा र चार्टका लाइब्रेरी (Leaflet, Chart.js) लोड गर्न सकिएन।</b> इन्टरनेट जडान जाँच गरेर पृष्ठ फेरि लोड गर्नुहोस्।",
      step: function (i, n) { return i + " / " + n; },
      ch: {
        network: {
          h: function (m) { return "सडक र पुलका " + thousands(m.segments.P) + " टुक्रा"; },
          p: function (m) {
            return ["यो सञ्जाल OpenStreetMap का सडक, गोरेटो बाटो र पुलबाट बनाइएको हो, र यसलाई " + hl(thousands(m.segments.P) + " टुक्रा") + "मा बाँडिएको छ। तीमध्ये " + n1(m.bridge_share.P) + "% पुल हुन्।",
              "चम्किला <b>+</b> चिन्हहरू " + m.hospitals + " वटा अस्पताल र क्लिनिक हुन्।",
              "<span class=\"fine\">नक्साले बाढीको अघिल्लो दिन (2026 अगस्ट 25) को OpenStreetMap सडक देखाउँछ।</span>"];
          }
        },
        time: {
          h: "नजिकको अस्पताल/क्लिनिकसम्म कति मिनेट लाग्छ?",
          p: function (m) {
            return ["हरेक गाउँको कोठाबाट नजिकको अस्पताल वा क्लिनिकसम्म जान लाग्ने समय हिसाब गरेर रङ लगाइएको छ। यी समय मानिएको गति (सडक 25, कच्ची सडक 12, गोरेटो बाटो 4 किमी/घण्टा) बाट निकालिएका मोडेल मान हुन्।",
              "केही पनि नकाटिएको नक्सामा " + hl(n1(m.health60.P) + "%") + " मानिस 60 मिनेटभित्र अस्पताल/क्लिनिक पुग्छन्, र " + n1(m.health_no_path.P) + "% ले कुनै बाटो पाउँदैनन् (भित्र खाली वर्ग)।",
              "<b>कुनै गाउँको कोठामा क्लिक गर्नुहोस्।</b> त्यहाँबाट नजिकको अस्पताल/क्लिनिकसम्मको बाटो देखिन्छ।"];
          }
        },
        random: {
          h: "अनियमित रूपमा काट्दा",
          p: function (m) {
            return ["तल स्क्रोल गर्दा सडकका टुक्रा एक-एक गरी काटिन्छन् (गाढा गुलाबी टुक्रे-टुक्रे रेखा)। माथि दायाँको अंकले 60 मिनेटभित्र अस्पताल/क्लिनिक पुग्ने मानिसको हिस्सा देखाउँछ।",
              "100 पटकको औसतमा, सडकका टुक्राको " + hl(n1(m.half_health.P_random) + "%", "amber") + " काटिएपछि पहुँच आधा हुन्छ, र रेखा S आकारमा झर्छ।",
              "<span class=\"fine\">नक्साले 100 पटकमध्ये मध्यिका (median) वक्रसँग सबैभन्दा मिल्ने एउटा पटक देखाउँछ। कुनै गाउँको कोठामा क्लिक गरेर स्क्रोल गरिरहनुहोस्: सडक काटिँदा त्यो गाउँको बाटो घुमाउरो बाटोमा बदलिन्छ वा हराउँछ।</span>"];
          }
        },
        where: {
          h: "कहाँ काटिन्छ भन्ने कुरा बढी महत्त्वपूर्ण छ",
          p: function (m) {
            var h = m.half_health;
            return ["अब जुन टुक्राको पारि सबैभन्दा धेरै मानिस बस्छन्, ती पहिले काटिन्छन्।",
              "केवल " + hl(n1(h.P_important_first) + "%", "red") + " काट्दा नै पहुँच आधा हुन्छ। अनियमित रूपमा काट्दा " + n1(h.P_random) + "% लागेको थियो, र बाढीले जस्तै एकै ठाउँमा काट्दा " + n1(h.P_cluster) + "% सम्म टिक्छ।"];
          }
        },
        bridges: {
          h: "पहिले पुल काट्दा पनि पहुँच लगभग उही बिन्दुमा आधा हुन्छ",
          p: function (m, x) {
            var h = m.half_health;
            return ["अब सबै पुल पहिले काटिन्छन् (✕ चिन्ह भएका दोहोरो रेखा, सबै टुक्राको " + n1(m.bridge_share.P) + "%)। 2.5% काटिएपछि, 100 पटकको औसतमा " + hl(n1(x.bridges2) + "%") + " मानिस अझै अस्पताल/क्लिनिक पुग्छन्; यो उत्तिकै संख्याका टुक्रा अनियमित रूपमा काट्दाको (" + n1(x.random2) + "%) भन्दा अलि कम हो।",
              "तैपनि पहुँच " + n1(h.P_bridges_first) + "% मा आधा हुन्छ, जुन अनियमित काटाइ (" + n1(h.P_random) + "%) सँग लगभग उस्तै हो। पुलहरू औसत सडकको टुक्राभन्दा बढी महत्त्वपूर्ण थिएनन्।"];
          }
        },
        flood: {
          h: "2026 अगस्टको बाढी",
          p: function (m, x) {
            var ev = m.event, mu = m.muni_health60, F = x.fl, lh = F && F.lost.health;
            return ["बायाँ बाढी अघि, दायाँ बाढी पछि। स्क्रोल गर्दा बीचको विभाजक रेखा सर्छ। " + hl("नीलो पट्टी", "blue") + " बाढी क्षेत्र हो, र बायाँपट्टिका " + hl("गाढा गुलाबी रेखा", "mag") + " बाढी पछिको नक्सामा नभएका टुक्रा हुन् (पुलमा ✕ चिन्ह)।",
              F ? "बाढी क्षेत्रभित्र जम्मा " + n1(F.insideShare) + "% मानिस बस्छन्, तर हराएका सडकका टुक्राको " + Math.round(100 * F.goneIn / F.goneN) + "% त्यहीभित्र पर्छन्। अस्पताल/क्लिनिकबाट 60 मिनेटभन्दा टाढा पुगेका " + hl(thousands(lh.people), "amber") + " जनामध्ये धेरैजसो बाढी क्षेत्रबाहिर बस्छन् (" + lh.cells.length + " कोठामध्ये " + (lh.cells.length - lh.inside) + ")।" : "",
              "60 मिनेटभित्रको अस्पताल/क्लिनिक पहुँच घट्यो: " + hl(n1(m.health60.P) + "% → " + n1(m.health60.Q) + "%") + "। उत्तिकै संख्याका टुक्रा (" + ev.segments_cut + ") अनियमित रूपमा काट्दा औसत " + n1(ev.health.random_mean) + "% आउँछ (10–90% दायरा " + n1(ev.health.p10) + "–" + n1(ev.health.p90) + "%), त्यसैले बाढीको नतिजा त्यही दायराभित्र पर्छ।",
              "हानि माथिल्लो भेगका दुई पालिकामा केन्द्रित भयो: उत्तरगया " + n1(mu.P.Uttargaya) + "% → " + n1(mu.Q.Uttargaya) + "%, गोसाइँकुण्ड " + n1(mu.P.Gosaikunda) + "% → " + n1(mu.Q.Gosaikunda) + "%।",
              "<span class=\"fine\">‘बाढी अघि’ भनेको 2026 अगस्ट 25 को OpenStreetMap हो; ‘बाढी पछि’ भनेको त्यही नक्साबाट HOT ले नष्ट भनी दर्ता गरेका सडक र बगेका पुल हटाइएको नक्सा हो।</span>"];
          }
        },
        watch: {
          h: "विगतका विपद्ले देखाएका ‘होसियार हुनुपर्ने ठाउँ’",
          p: function () {
            return ["यो उपत्यकामा एउटै सडक पटक-पटक टुटेको छ: 2015 को भूकम्पपछि पहिरोले, अनि 2025 जुलाईको हिमताल बाढी र 2026 अगस्टको लेदोबाढीले, जुन दुवै मूल नदी हुँदै आएर सडक र पुल बगाए।",
              "तल एउटा घटना छान्नुहोस्। अहिलेको (बाढीपछिको) नक्सामा त्यो घटना भएका सडक " + hl("उज्यालो रेखा", "amber") + "ले देखिन्छन्, र अस्पताल/क्लिनिकसम्मको सबैभन्दा छिटो बाटो त्यस्तो खण्डबाट जाने गाउँ उही रङको घेराले देखिन्छन्। ‘सबै खप्टाएर’ मा धेरै घटना भएका सडक बाक्लो देखिन्छन्।",
              "<span class=\"fine\">मूल नदीबाट 300 मिटर, नदीबाट 100 मिटर, 30° भिरालोपन र पहिरोबाट 50 मिटर हामीले तय गरेका मापदण्ड हुन्। भिरालो ढलान करिब 34 मिटर ग्रिडको उचाइ तथ्यांकबाट निकालिएको अनुमान हो। नक्साङ्कन गरिएका 2015 का पहिरोका ठाउँमध्ये 81% यस अनुमानमा पर्छन् (सबै सडकको 17%)।</span>"];
          }
        },
        lab: {
          h: "सिमुलेसन आफैं चलाउनुहोस्",
          p: function () { return ["यहाँ तपाईं आफैं सिमुलेसन चलाउन सक्नुहुन्छ। अगस्टको बाढीको उदाहरणबाट सुरु गर्नुहोस्, वा तलका ट्याबमा सेटिङ छान्नुहोस्। विवरण हेर्न गाउँको कोठामाथि माउस राख्नुहोस्; नजिकको सुविधासम्मको बाटो हेर्न त्यसमा क्लिक गर्नुहोस्।"]; }
        }
      },
      stateShort: { P: "बाढी अघि (अगस्ट 25)", Q: "बाढी पछि (क्षति हटाइएको)" },
      aBase: "आधार", aTitle: "⚙ मान्यताहरू बदल्नुहोस्", aSumBase: "आधार मान्यता", aSumChanged: "बदलिएको",
      aNote: "यात्राको गति, गाउँलाई सडकसँग जोड्ने तरिका र भिरालोपन नापिएका होइनन्, मानिएका हुन्। यिनलाई बदल्दा यस अध्यायका सबै हिसाब फेरि गरिन्छ। माथिको कथा भने आधार मान्यतामै रहन्छ।",
      aLabel: { road: "सडक (सवारी साधन)", track: "कच्ची सडक", trail: "गोरेटो बाटो (पैदल)", walk: "सडकबाहिर हिँड्दा", attach: "गाउँलाई सडकसँग जोड्ने तरिका", slope: "भिरालोपन (DEM)" },
      attachOpts: { 0: "सबैभन्दा नजिकको एउटा बिन्दु मात्र (आधार)", 500: "500 मिटरभित्र सबैभन्दा छिटो पुगिने बिन्दु", 1000: "1 किमीभित्र सबैभन्दा छिटो पुगिने बिन्दु", 2000: "2 किमीभित्र सबैभन्दा छिटो पुगिने बिन्दु" },
      slopeOpts: { flat: "समतल मानिएको (आधार)", trail: "गोरेटो बाटोमा मात्र भिरालो सुधार (Tobler)", all: "सबै बाटोमा भिरालो सुधार (माथिल्लो सीमा)" },
      aPresetsCap: "सातौं हप्ताका सेट:", aPresets: { base: "आधार", pess: "निराशावादी", opt: "आशावादी" },
      aApply: "यी मान्यताले फेरि हिसाब गर्नुहोस्",
      aIdle: "अहिले आधार मान्यताहरू प्रयोगमा छन्।", aPending: "बदलिएका मान लागू गर्न ‘फेरि हिसाब गर्नुहोस्’ थिच्नुहोस्।",
      aRunning: function (pct) { return "तपाईंका मान्यताले फेरि हिसाब हुँदैछ… " + pct + "% (अहिलेको दृश्य पहिले)"; },
      aDone: function (bP, nP, bQ, nQ) { return "<b>तपाईंका मान्यता प्रयोगमा छन्</b> · केही नकाटिँदा 60 मिनेटभित्रको अस्पताल/क्लिनिक पहुँच: बाढी अघि " + n1(bP) + "% → " + n1(nP) + "%, बाढी पछि " + n1(bQ) + "% → " + n1(nQ) + "%"; },
      aLoadErr: "मान्यताको तथ्यांक (data/assume.json) लोड गर्न सकिएन।",
      altTag: "मान्यता बदलिएको",
      labTabs: { cut: "काट्नुहोस्", repair: "बाढीपछिको मर्मत", manual: "आफैं काट्नुहोस्" },
      tabNote: {
        cut: function () { return "राखिएको उदाहरण हेर्नुहोस्, वा यही ब्राउजरमा नयाँ अनियमित काटाइ गरेर हिसाब गर्न ‘आफैं चलाउनुहोस्’ थिच्नुहोस्। बाटो हेर्न गाउँको कोठामा क्लिक गर्नुहोस्।"; },
        repair: function (K) { return "2026 अगस्टको बाढीले लगेका " + K + " टुक्रा कुन क्रममा फेरि जोड्दा पहुँच छिटो फर्कन्छ भनेर तुलना गर्छ। सुरुमा बाढीलगत्तैको सञ्जाल हुन्छ; स्लाइडरले मर्मत भएको हिस्सा देखाउँछ।"; },
        manual: function () { return "नक्सामा सडकका टुक्रामा क्लिक गरेर काट्नुहोस् वा फेरि जोड्नुहोस्। हरेक क्लिकमा अंकहरू फेरि हिसाब हुन्छन्।"; }
      },
      presetsCap: "बाढीको उदाहरणबाट सुरु गर्नुहोस्:",
      presets: { flood: "बाढी जस्तो भएको थियो", more: "बाढीपछि अझै काटिए भने", repair: "मर्मतका क्रम तुलना गर्नुहोस्" },
      lblRepair: "मर्मतको क्रम",
      repairMethod: { repair_random: "अनियमित क्रम", repair_load: "धेरै प्रयोग हुने पहिले (पारि धेरै मानिस बस्ने टुक्रा)", repair_gain: "एक्लै जोड्दा सबैभन्दा धेरै फाइदा हुने पहिले" },
      repairHint: {
        repair_random: "हराएका टुक्रा अनियमित क्रममा फेरि जोडिन्छन् (छानिएको प्रयास संख्या जति पटक)।",
        repair_load: "पूरै मर्मत भएको सञ्जालमा जुन टुक्राको पारि सबैभन्दा धेरै मानिस बस्छन्, ती पहिले आउँछन्।",
        repair_gain: "बाढीपछिको सञ्जालमा हरेक टुक्रा एक्लै फेरि जोड्दा 60 मिनेटभित्र पुग्ने मानिस जति बढ्छन्, त्यही फाइदाको क्रम। सँगै हुँदा मात्र काम गर्ने टुक्राहरू यसमा समेटिँदैनन्।"
      },
      lblRepairCut: "हराएका टुक्रामध्ये मर्मत भएको हिस्सा:",
      repairCount: function (a, b) { return "(हराएका " + thousands(b) + " मध्ये " + thousands(a) + ")"; },
      lblDraws: "प्रयास संख्या", lblSeed: "सुरु मान (seed)",
      run: "▶ आफैं चलाउनुहोस्", rerun: "↻ फेरि चलाउनुहोस्", stopRun: "■ बन्द गर्नुहोस्", runReset: "राखिएका मानमा फर्कनुहोस्",
      runStored: function (n) { return "राखिएका मान · " + n + " पटकको औसत"; },
      runLive: function (n, seed, secs) { return "<b>तपाईंको ब्राउजरमा चलाइएको</b> · " + n + " पटकको औसत (सुरु मान " + seed + ", " + secs + " सेकेन्ड)"; },
      runRunning: function (pct) { return "हिसाब हुँदैछ… " + pct + "%"; },
      runRepairInfo: "मर्मतका तीन क्रमको हिसाब अझै गरिएको छैन। ‘आफैं चलाउनुहोस्’ थिच्नुहोस्।",
      runRepairLive: function (n, seed, secs) { return "<b>तपाईंको ब्राउजरमा चलाइएको</b> · अनियमित क्रम " + n + " पटकको औसत हो; बाँकी दुईमा 5 पटक चलाइन्छ, जसमा बराबरी भएका टुक्रा मात्र अनियमित रूपमा छुट्याइन्छन् (सुरु मान " + seed + ", " + secs + " सेकेन्ड)"; },
      liveTag: function (n) { return "यहीँ हिसाब गरिएको · " + n + " पटक"; }, manualTag: "तपाईंले आफैं छानेको",
      lblClick: "नक्सामा क्लिक गर्दा",
      clickMode: { cut: "सडकको टुक्रा काटिन्छ वा फेरि जोडिन्छ", route: "गाउँको बाटो देखिन्छ" },
      manualCount: function (n) { return n + "<small> टुक्रा काटिए</small>"; },
      mClear: "सबै फेरि जोड्नुहोस्", mBridges: "सबै पुल काट्नुहोस्", mFlood: "बाढीले लगेका टुक्रा काट्नुहोस्",
      mFloodNote: "बाढी अघिको नक्साबाट बाढीपछि हराएका टुक्रा काट्दा बाढी पछिको नक्सासँग मिल्दोजुल्दो नतिजा आउँछ।",
      deltaZeroU: "अहिलेसम्म केही मर्मत भएको छैन (बाढीलगत्तै)।",
      deltaUp: function (d) { return "मर्मतअघिभन्दा " + n1(d) + " प्रतिशत बिन्दु बढी।"; },
      deltaSameU: "मर्मतअघि जस्तै।",
      avgOf: function (n) { return n + " पटकको औसत"; },
      axisXRepair: "हराएका टुक्रामध्ये मर्मत भएको हिस्सा (%)",
      chartAllTitleU: function (kind) { return "मर्मतको क्रमअनुसार फरक पर्छ (" + kind + ", 60 मिनेट)"; },
      chartAllNoteU: "उत्तिकै संख्याका टुक्रा फेरि जोड्दा पनि कुन टुक्रा पहिले आउँछ भन्नेअनुसार फाइदा धेरै फरक हुन्छ। थोप्ले रेखा बाढी अघिको स्तर हो।",
      dsTarget: "बाढी अघिको स्तर",
      legendBroken: "अझै मर्मत नभएको टुक्रा", legendCutManual: "तपाईंले काटेको टुक्रा",
      repairPending: "मर्मतका क्रमको हिसाब हुँदैछ…",
      lblState: "नक्सा (सञ्जाल)", lblMethod: "पहिले के काट्ने", lblKind: "कहाँ जाने",
      state: { P: "बाढी अघि (2026 अगस्ट 25 को OpenStreetMap)", Q: "बाढी पछि (नष्ट सडक र बगेका पुल हटाइएको)" },
      method: { random: "अनियमित रूपमा (धेरै साना अवरोध)", bridges_first: "पहिले पुल (कमजोर पुल)", cluster: "एकै ठाउँमा (बाढी वा पहिरो जस्तै)", important_first: "धेरै प्रयोग हुने सडक पहिले (मुख्य सडक)", river_first: "नदीको नजिकका पहिले (बाढी र बढ्दो नदी)" },
      methodShort: { random: "अनियमित", bridges_first: "पहिले पुल", cluster: "एकै ठाउँमा", important_first: "धेरै प्रयोग हुने पहिले", river_first: "नदी नजिकका पहिले", repair_random: "अनियमित क्रम", repair_load: "धेरै प्रयोग हुने पहिले", repair_gain: "सबैभन्दा धेरै फाइदा" },
      methodHint: {
        random: "हरेक सडकको टुक्रा काटिने सम्भावना बराबर हुन्छ।",
        bridges_first: "पहिले सबै पुल काटिन्छन्, त्यसपछि बाँकी अनियमित रूपमा।",
        cluster: "अनियमित रूपमा छानिएको एउटा बिन्दुको सबैभन्दा नजिकका टुक्रा पहिले काटिन्छन्।",
        important_first: "जुन टुक्राको पारि सबैभन्दा धेरै मानिस बस्छन्, ती पहिले काटिन्छन्।",
        river_first: "नदी (OpenStreetMap नदी रेखा) को सबैभन्दा नजिकका टुक्रा पहिले काटिन्छन्; 50 मिटरका पट्टीमा, एउटै पट्टीभित्र अनियमित रूपमा।"
      },
      kind: { health: function (n) { return "अस्पताल/क्लिनिक (" + n + ")"; }, school: function (n) { return "विद्यालय (" + n + ")"; } },
      kindName: { health: "अस्पताल/क्लिनिक", school: "विद्यालय" },
      lblCut: "काटिएका टुक्राको हिस्सा:",
      cutCount: function (a, b) { return "(" + thousands(b) + " मध्ये " + thousands(a) + ")"; },
      play: "▶ स्वचालित रूपमा काट्नुहोस्", pause: "⏸ रोक्नुहोस्", reset: "सुरुमा फर्कनुहोस्",
      compareBtn: "बाढी अघि / पछि तुलना गर्नुहोस्",
      chipBefore: "बाढी अघि", chipAfter: "बाढी पछि",
      legendTitle: "संकेत",
      legendTime: "नजिकको सुविधासम्मको समय (मिनेट)",
      timeClass: ["15 मिनेटसम्म", "30 मिनेटसम्म", "60 मिनेटसम्म", "120 मिनेटसम्म", "120 मिनेटभन्दा बढी", "बाटो छैन"],
      legendCells: "एउटा वर्ग = 1 किमीको गाउँको कोठा, आकार = जनसंख्या",
      legendLines: "रेखाहरू",
      legendCut: "काटिएको टुक्रा", legendRoad: "सडक (सवारी साधन चल्ने)", legendTrail: "गोरेटो बाटो", legendRestored: "पुनर्स्थापित सडक (बाढी अघिको नक्सा)", legendBridge: "पुल (दोहोरो रेखा)", legendBridgeCut: "काटिएको वा बगेको पुल", legendGone: "बाढीपछि हराएको टुक्रा",
      legendHosp: "अस्पताल/क्लिनिक", legendSchool: "विद्यालय", legendImg: "उपग्रह तस्बिरमा देखिएका 2 पुल",
      overlays: { flood: "बाढी क्षेत्र (HOT)", bridges: "उपग्रह तस्बिरमा देखिएका 2 पुल" },
      bases: { terrain: "भू-बनोट (अँध्यारो)", osm: "OpenStreetMap", esri: "उपग्रह तस्बिर (Esri)" },
      hudLabel: function (kind) { return "60 मिनेटभित्र " + kind + " पुग्ने मानिस · नक्साको उदाहरण"; },
      deltaZero: "अहिलेसम्म केही काटिएको छैन।",
      deltaDown: function (d) { return "काट्नुअघिभन्दा " + n1(d) + " प्रतिशत बिन्दु कम।"; },
      deltaSame: "काट्नुअघि जस्तै।",
      hudMean: function (mean, p10, p90, wide, n) { return n + " पटकको औसत <b>" + n1(mean) + "%</b>" + (wide ? " (10–90%: " + n1(p10) + "–" + n1(p90) + "%)" : ""); },
      bpText: "BREAKING POINT · 100 पटकको औसत आधाभन्दा तल",
      cls3: function (a, b, c) { return "सामान्य <b>" + n1(a) + "%</b> · ढिलो <b>" + n1(b) + "%</b> · सम्पर्कविहीन <b>" + n1(c) + "%</b>"; },
      cls3Note: "सामान्य = 60 मिनेटभित्र, ढिलो = 60 मिनेटभन्दा बढी, सम्पर्कविहीन = बाटो छैन",
      tipBand: "टिपिङ अन्तराल",
      tipNote: function (a, b, l) { return "हल्का सुन्तला बाकस टिपिङ अन्तराल हो, अर्थात् काटाइको त्यो 10% भाग जहाँ औसत सबैभन्दा धेरै झर्छ: " + n1(a) + "% देखि " + n1(b) + "% सम्म काट्दा नकाटिएको अवस्थाको पहुँचको " + Math.round(l) + "% गुम्छ।"; },
      dsFlood: "2026 अगस्टको बाढी (वास्तविक)",
      routeTitle: function (muni, pop) { return "<b>" + muni + "</b> · " + thousands(pop) + " जना बस्ने कोठा"; },
      routeNow: function (kind, m) { return "नजिकको " + kind + "सम्म लगभग " + m + " मिनेट"; },
      routeNone: function (kind) { return kind + "सम्म बाटो छैन"; },
      routeVs: function (b, d) { return d > 0 ? "काट्नुअघि " + b + " मिनेट → <span class=\"up\">+" + d + " मिनेट</span>" : "काट्नुअघि जत्तिकै समय"; },
      routeVsNone: function (b) { return "काट्नुअघि लगभग " + b + " मिनेट लाग्थ्यो"; },
      routeTo: function (name) { return "→ " + name; },
      routeMin: function (m) { return m + " मिनेट"; },
      routeNoPath: "बाटो छैन",
      routeCmpDelta: function (d) { return d > 0 ? "बाढीका कारण <span class=\"up\">+" + d + " मिनेट</span>" : "बाढी अघि र पछि उही समय"; },
      routeClose: "बन्द गर्नुहोस्",
      legendRoute: "छानिएको गाउँको बाटो", legendWalk: "सडकबाहिर हिँड्ने भाग", legendGhost: "काट्नुअघिको बाटो",
      floodToggle: "बाढी क्षेत्र देखाउनुहोस्", legendFloodGrp: "2026 अगस्टको बाढी", legendFlood: "बाढी क्षेत्र", legendInFlood: "बाढी क्षेत्रभित्रको गाउँ",
      legendLost: function (kind) { return kind + " पुग्न 60 मिनेटभन्दा बढी लाग्न थालेको गाउँ"; }, legendGoneQ: "बाढीमा हराएको टुक्रा",
      homeTitle: "पहिलो दृश्यमा फर्कनुहोस्",
      floodCard: function (F, lost, kn) {
        return "<div class=\"fc-top\"><i></i>2026 अगस्टको बाढी क्षेत्र<small>" + n1(F.area) + " वर्ग किमी</small></div>" +
          "<div class=\"fc-row\"><b>" + thousands(F.insidePop) + "</b><span>जना यसभित्रका " + F.inside.length + " कोठामा बस्छन् (सबैको " + n1(F.insideShare) + "%)</span></div>" +
          "<div class=\"fc-row gone\"><b>" + Math.round(100 * F.goneIn / F.goneN) + "%</b><span>हराएका " + F.goneN + " सडकका टुक्रामध्ये यसभित्र पर्छन् (" + F.goneIn + ")</span></div>" +
          "<div class=\"fc-row lost\"><b>" + thousands(lost.people) + "</b><span>जनालाई अब " + kn + " पुग्न 60 मिनेटभन्दा बढी लाग्छ (" + lost.cells.length + " कोठा, तीमध्ये " + (lost.cells.length - lost.inside) + " बाढी क्षेत्रबाहिर)</span></div>";
      },
      thMuni: "पालिका", thPeople: "मानिस", thBefore: "अघि", thNow: "अहिले",
      muniTitle: "पालिकाअनुसार (हालको सेटिङ, 60 मिनेटभित्र)",
      exampleNote: "नक्सा र ‘अहिले’ का अंकहरूले 100 पटकमध्ये <b>मध्यिकासँग सबैभन्दा मिल्ने एउटा पटक</b> देखाउँछन्। चार्टका रेखा 100 पटकको औसत हुन्।",
      hz: { all: "सबै खप्टाएर", past: "2026 को वास्तविक क्षति", flood25: "2025 बाढीका ठाउँ (राडार)", slides15: "2015 का पहिरोका ठाउँ", glof: "हिमताल बाढी/लेदोबाढीको बाटो", slide: "भिरालो ढलान (पहिरो)", river: "नदी किनार 100 मि", bridge: "पुल" },
      hzHint: {
        all: "छ घटनामध्ये (2026 को वास्तविक क्षति, 2025 बाढीका ठाउँ, 2015 का पहिरोका ठाउँ, मूल नदीको बाटो, भिरालो ढलान, नदी किनार) कम्तीमा एक भएका सडक। जति बाक्लो, उति धेरै घटना खप्टिएका।",
        flood25: "2025 जुलाईको हिमताल बाढीपछि उपग्रह राडारले जमिन धेरै फेरिएको देखाएका कम्तीमा 2 बिन्दु 30 मिटरभित्र भएका, मूल नदीबाट 300 मिटरभित्रका सडक (EOS-RS क्षति अनुमान; पुष्टि भएको क्षति होइन)। बाढी अघिको नक्सामा यस्ता 33 मध्ये 15 खण्ड 2026 मा फेरि बगे।",
        slides15: "2015 को भूकम्पपछि उपग्रह तस्बिरबाट नक्साङ्कन गरिएका पहिरो (रसुवा जिल्लाका 890; बिदुरको तथ्यांक छैन) बाट 50 मिटरभित्रका सडक। रङ लगाइएका क्षेत्र पहिरो हुन्।",
        past: "2026 अगस्टको बाढी क्षेत्र छोएका वा HOT ले भत्किएको/क्षतिग्रस्त भनी दर्ता गरेका सडक (बाढीपछिको नक्सामा अझै भएका)।",
        glof: "मूल नदी (भोटेकोशी–त्रिशूली) बाट 300 मिटरभित्रका सडक। 2025 को हिमताल बाढी र 2026 को लेदोबाढी दुवै यही बाटो हुँदै तल आए।",
        slide: "सडक वरिपरि करिब 100 मिटरको भूभागको भिरालोपन 30° वा बढी भएका सडक। पहिरो धेरै जाने भिरालोपन हो (अनुमान)।",
        river: "नदी (OpenStreetMap नदी रेखा) बाट 100 मिटरभित्रका सडक। नदी बढ्दा यी पहिले डुब्न वा कटान हुन सक्छन्।",
        bridge: "पुल: 2025 र 2026 का बाढीमा सबैभन्दा पहिले बगेका संरचना।"
      },
      hzAria: "घटना छान्नुहोस्",
      hzStat: function (w) { return "देखाइएका सडक <b>" + Math.round(w.km) + " किमी</b> (जम्मा " + Math.round(w.kmTot) + " किमीको " + Math.round(100 * w.km / w.kmTot) + "%) · अस्पताल/क्लिनिकसम्मको सबैभन्दा छिटो बाटो यी खण्डबाट जाने मानिस <b>" + thousands(w.people) + " जना</b> (" + n1(w.share) + "%) · पहिले नै बाटो नभएका " + n1(w.noPath) + "%<br>HOT पुल मूल्यांकन (2026 अगस्ट, अध्ययन क्षेत्र): बगेको " + w.washed + " · क्षतिग्रस्त " + w.damaged + " · सुरक्षित " + w.intact; },
      evTitle: "यो उपत्यकाका विगतका विपद्",
      events: [
        ["2015 अप्रिल 25 · भूकम्प र पहिरो", "गोरखा भूकम्पपछि रसुवामा 1,416 पहिरो पहिचान भए; तिनले मुख्य सडक (पासाङ ल्हामु राजमार्ग) र नदी थुने। नक्सामा Thapa र अरू (2025) ले नक्साङ्कन गरेका 890 पहिरो देखाइएका छन्।", "Pokharel & Thapa (2019); नक्सा: Thapa र अरू (2025)"],
        ["2025 जुलाई 8 · हिमताल बाढी", "तिब्बततर्फ हिमनदीमाथि नयाँ बनेको ताल फुटेर लेन्दे खोला हुँदै बाढी आयो; सीमाको मितेरी पुल, रसुवागढी सुक्खा बन्दरगाह र जलविद्युत् आयोजना क्षतिग्रस्त भए। नक्सामा उपग्रह राडारको क्षति अनुमान देखाइएको छ।", "जल तथा मौसम विज्ञान विभाग, ICIMOD; नक्सा: EOS-RS"],
        ["2026 अगस्ट 26 · लेदोबाढी", "लाङटाङ राष्ट्रिय निकुञ्जनजिकको ढलान खस्दा (हिउँ-चट्टानको हिमपहिरो भएको अनुमान) आएको लेदोबाढी करिब 100 किमी बगेर त्रिशूलीसम्म पुग्यो। अध्ययन क्षेत्रका दर्जनौं पुल बगे; मृत्यु र बेपत्ताको संख्या स्रोतअनुसार फरक छ (प्रारम्भिक)।", "USGS, HOT, नेपाल सरकार"],
        ["2026 अक्टोबर 11 · पहिरोले थुनेको नदीको बाढी (छिमेकी उपत्यका)", "पश्चिमको गोरखामा पहिरोले बुढीगण्डकी नदी थुनेर फुट्यो। यो अध्ययन क्षेत्रबाहिर भएकाले नक्सामा छैन।", "Kathmandu Post"]
      ],
      lgHzGrp: "होसियार हुनुपर्ने ठाउँ", lgSlides15: "2015 को पहिरो", lgHz: "छानिएको घटना भएको सडक", lgHzAll: "जति बाक्लो, उति धेरै घटना", lgHzExp: "अस्पताल/क्लिनिक जाने बाटो यो खण्डबाट जाने गाउँ",
      lgHotGrp: "HOT पुल मूल्यांकन (2026 अगस्ट)", lgWashed: "बगेको", lgDamaged: "क्षतिग्रस्त", lgIntact: "सुरक्षित",
      methodLink: "विधि", facType: { hospital: "अस्पताल", clinic: "क्लिनिक", school: "विद्यालय", college: "कलेज", health: "अस्पताल/क्लिनिक" },
      facNear: function (type, place) { return place + " नजिकको " + type; }, cellNear: function (place) { return place + " नजिक"; },
      muniName: { Bidur: "बिदुर", Kalika: "कालिका", Uttargaya: "उत्तरगया", Gosaikunda: "गोसाइँकुण्ड" },
      wheelOff: "माउस ह्विलले नक्सा ठूलो-सानो गर्नुहोस् (Ctrl/⌘ + ह्विल सधैं चल्छ)", wheelOn: "ह्विलले ठूलो-सानो गर्न बन्द गर्नुहोस् (ह्विलले फेरि पृष्ठ स्क्रोल गर्छ)", tipPeople: "जना", tipMin: function (m) { return "लगभग " + m + " मिनेट"; }, tipNoPath: "बाटो छैन", tipNoName: "(नाम छैन)", tipTo: "→ नजिकको",
      curvesTitle: "वक्ररेखाहरू",
      curvesIntro: "यी रेखाले माथिको नक्साको अन्तिम अध्यायमा तपाईंले छानेको सेटिङ पछ्याउँछन्।",
      chartOneTitle: "यस सेटिङको वक्ररेखा",
      chartOneNote: function (kind, n) { return "हिस्सा भनेको <b>60 मिनेटभित्र</b> नजिकको " + kind + " पुग्ने मानिस हो। छायांकित पट्टी " + (n || 100) + " पटकको 10–90% दायरा हो, ठाडो रेखा स्लाइडरको स्थान हो, र रातो थोप्लो नक्साको उदाहरण हो।"; },
      floodNote: function () { return "नीलो हीरा आकारको चिन्ह वास्तविक अगस्टको बाढी हो: यसले बाढी अघिका टुक्राको " + n1(D.meta.event["share_of_P_%"]) + "% हटायो, र यसको नतिजा बाढी पछिको नक्साको मान हो।"; },
      chartAllTitle: function (kind) { return "विधिअनुसार फरक पर्छ (" + kind + ", 60 मिनेट)"; },
      chartAllNote: "उत्तिकै हिस्सा काट्दा पनि कहाँ काटिन्छ भन्नेअनुसार क्षति धेरै फरक हुन सक्छ। थोप्ले रेखा नकाटिएको मानको आधा हो।",
      axisX: "काटिएका टुक्राको हिस्सा (%)",
      axisY: function () { return "60 मिनेटभित्र पुग्ने मानिस (%)"; },
      dsMean: function (n) { return n + " पटकको औसत"; }, dsBand: "10–90% दायरा", dsEx: "नक्साको उदाहरण", dsHalf: "नकाटिएको मानको आधा", ds10: "10%", ds90: "90%",
      chartAria: "धेरै सडकका टुक्रा काटिँदै जाँदा 60 मिनेटभित्र सुविधासम्म पुग्ने मानिसको हिस्सा कसरी घट्छ भनेर देखाउने रेखाचित्र",
      sparkAria: "धेरै टुक्रा काटिँदै जाँदा अस्पताल/क्लिनिक पुग्ने मानिसको हिस्सा देखाउने सानो वक्ररेखा",
      findTitle: "मुख्य निष्कर्ष",
      findings: function (m) {
        var h = m.half_health, ev = m.event, mu = m.muni_health60;
        return [
          "<b>पहुँच S आकारमा घट्छ, न बिस्तारै न एकैचोटि।</b> अनियमित रूपमा काट्दा, लगभग " + Math.round(100 / h.P_random) + " टुक्रामा 1 (बाढी अघिको नक्सामा " + n1(h.P_random) + "%) काटिएपछि 60 मिनेटभित्र अस्पताल/क्लिनिक पुग्ने मानिसको हिस्सा आधा हुन्छ।",
          "<b>कति काटियो भन्ने जत्तिकै कहाँ काटियो भन्ने पनि महत्त्वपूर्ण छ।</b> धेरै प्रयोग हुने सडक पहिले काट्दा टुक्राको " + n1(h.P_important_first) + "% मात्र काटिएपछि अस्पताल/क्लिनिक पहुँच आधा हुन्छ, तर बाढीले जस्तै एकै ठाउँमा काट्दा " + n1(h.P_cluster) + "% लाग्छ।",
          "<b>पुलहरू औसत सडकको टुक्राभन्दा बढी महत्त्वपूर्ण थिएनन्।</b> सबै पुल पहिले काट्दा (टुक्राको " + n1(m.bridge_share.P) + "%) पहुँच " + n1(h.P_bridges_first) + "% मा आधा हुन्छ, जुन अनियमित काटाइ (" + n1(h.P_random) + "%) सँग लगभग उस्तै हो।",
          "<b>2026 अगस्टको बाढीबाट भएको क्षति औसत अनियमित काटाइ जत्तिकै थियो।</b> मोडेलमा 60 मिनेटभित्रको अस्पताल/क्लिनिक पहुँच " + n1(m.health60.P) + "% बाट " + n1(m.health60.Q) + "% मा घट्यो। उत्तिकै संख्याका टुक्रा (" + ev.segments_cut + ", बाढी अघिका टुक्राको " + n1(ev["share_of_P_%"]) +
            "%) अनियमित रूपमा काट्दा औसत " + n1(ev.health.random_mean) + "% आउँछ (10–90% दायरा " + n1(ev.health.p10) + "–" + n1(ev.health.p90) + "%), त्यसैले बाढीको नतिजा त्यही दायराभित्र पर्छ। हानि माथिल्लो भेगका दुई पालिकामा केन्द्रित भयो: उत्तरगया " +
            n1(mu.P.Uttargaya) + "% → " + n1(mu.Q.Uttargaya) + "%, गोसाइँकुण्ड " + n1(mu.P.Gosaikunda) + "% → " + n1(mu.Q.Gosaikunda) + "%। बिदुर (" + n1(mu.P.Bidur) + "% → " + n1(mu.Q.Bidur) + "%) र कालिका (" + n1(mu.P.Kalika) + "% → " + n1(mu.Q.Kalika) + "%) मा खासै फरक परेन।"
        ];
      },
      callout: "<b>ध्यान दिनुपर्ने एउटा कुरा।</b> हामीले दोस्रो हप्तामा अक्टोबरको नक्सा (OpenStreetMap, 7 अक्टोबर 2026) का खाली ठाउँ जोड्न उपग्रह तस्बिर हेरेर थपेका दुई पुल (बेत्रावती, स्याफ्रु) <b>बाढीको अघिल्लो दिन (अगस्ट 25) को नक्सामा साँच्चै थिए</b>; बाढीले बगाएपछि ती नक्साबाट हटाइए। त्यसैले यो पृष्ठले अगस्ट 25 को नक्सालाई ‘बाढी अघि’ मान्छ, र HOT ले नष्ट भनी दर्ता गरेका सडक (OSM बाटो नम्बरले मिलाएर) र बगेका पुल हटाएर ‘बाढी पछि’ बनाउँछ।",
      careTitle: "सीमाहरू",
      care: function (m) {
        return [
          "<b>अस्पताल र क्लिनिकको पहुँच समग्र स्वास्थ्य सेवाको पहुँच होइन।</b> गन्तव्य OpenStreetMap का " + m.hospitals + " अस्पताल र क्लिनिक मात्र हुन्। स्वास्थ्य चौकीजस्ता साना सुविधा (सरकारी सूचीमा छन्, तर स्थान धेरै अनुमानित भएकाले राखिएनन्), सामुदायिक स्वास्थ्यकर्मी, कर्मचारी र औषधि, खर्च, खुल्ने समय, एम्बुलेन्स र हेलिकप्टर उद्धार समावेश छैनन्। विद्यालयका लागि पनि यात्राको समय मात्र थाहा छ, कक्षा चल्छ कि चल्दैन भन्ने होइन।",
          "<b>ऋतु र यातायातका साधन मोडेलमा छैनन्।</b> वर्षायामको हिलो र ढुंगा खस्ने, गाडी उपलब्ध छ कि छैन, भाडा र मौसम समावेश छैनन्, र भिरालोपन मुख्य मोडेलमा छैन (विधि पृष्ठको संवेदनशीलता जाँच हेर्नुहोस्)।",
          "<b>यी मोडेलका अंक हुन्।</b> यात्राको समय मानिएको गति (सडक 25, कच्ची सडक 12, गोरेटो बाटो 4 किमी/घण्टा) र गाउँबाट नजिकको सडकसम्म सीधा हिँडाइ (4 किमी/घण्टा) बाट निकालिएको हो; वास्तवमा कति मानिसको सम्पर्क टुट्यो भन्ने अवलोकन होइन।",
          "<b>जनसंख्या WorldPop को मोडेल अनुमान हो (2025, 1 किमी ग्रिड)</b>। सुविधाहरू OpenStreetMap मा भएका " + m.hospitals + " अस्पताल/क्लिनिक र " + m.schools + " विद्यालय हुन्। OpenStreetMap मा केही सडक र सुविधा छुटेका, वा सडकका छेउ नजोडिएका हुन सक्छन्।",
          "<b>‘बाढी पछि’ को नक्साले दर्ता भएको क्षति मात्र देखाउँछ।</b> HOT ले नष्ट भनी दर्ता नगरेका सडकलाई ठीक मानिएको छ: दर्ता नभएका पहिरो वा लेदोले थुनेका सडक यसमा छैनन्, र बाढीपछि बनाइएका अस्थायी पुल पनि समावेश छैनन्।",
          "<b>अनियमित काटाइ वास्तविक बाढी जस्तो होइन।</b> अनियमित काटाइमा हरेक टुक्रा टुट्ने सम्भावना बराबर मानिन्छ। ‘एकै ठाउँमा’ विधि बाढी वा पहिरोसँग बढी मिल्छ।",
          "<b>कुनै सुविधासम्म नपुग्ने मानिसहरू</b> (बाढी अघि " + n1(m.health_no_path.P) + "%, बाढी पछि " + n1(m.health_no_path.Q) + "%) साँच्चै सम्पर्कविहीन हुन सक्छन्, वा नक्सामा सडकका छेउ नजोडिएकाले मात्र अलग देखिएका हुन सक्छन्।",
          "नक्सा र ‘अहिले’ का अंकहरूले 100 पटकमध्ये <b>मध्यिकासँग सबैभन्दा मिल्ने एउटा पटक</b> देखाउँछन्; वक्ररेखाहरू 100 पटकको औसत हुन्।",
          "<b>अनुसन्धान र शिक्षणका लागि।</b> वास्तविक यात्रा, सुरक्षित स्थानान्तरण वा राहतको निर्णयमा यी अंकसँगै स्थलगत जानकारी प्रयोग गर्नुहोस्। थप सीमाहरू विधि पृष्ठमा छन्।"
        ];
      },
      aboutTitle: "तथ्यांक र स्रोत",
      about: [
        "सडक र सुविधा: &copy; <a href=\"https://www.openstreetmap.org/copyright\">OpenStreetMap contributors</a> (ODbL), 2026 अगस्ट 25 (बाढीको अघिल्लो दिन) को अवस्था। सुविधाहरू HOT ले निकालेर HDX मा प्रकाशित गरेको तथ्यांकबाट लिइएका हुन्।",
        "प्रशासनिक सीमा: OCHA FIS, HDX <i>cod-ab-npl</i> (CC BY-IGO)। जनसंख्या: WorldPop R2025A (1 किमी)।",
        "बाढी क्षेत्र र विनाशका अभिलेख: HOT, HDX <i>hot_flood_npl</i> (ODbL)। स्वयंसेवकहरूले यी तहहरू निरन्तर सम्पादन गरिरहन्छन्, त्यसैले यी दिनदिनै बदलिन्छन्।",
        "2015 का पहिरो: Thapa, Pradhan, Chamlagain, Jiang, Regmi (2025), Zenodo <i>10.5281/zenodo.17596537</i> (CC BY 4.0)। 2025 को बाढी क्षति अनुमान: Earth Observatory of Singapore EOS-RS, Damage Proxy Map v0.9, Copernicus Sentinel-1 तथ्यांक परिमार्जित (CC BY)।",
        "भू-बनोट: <a href=\"https://registry.opendata.aws/terrain-tiles/\">AWS Terrain Tiles</a> (Terrarium) को उचाइबाट यस परियोजनाले बनाएको छायांकित भू-बनोट नक्सा। वैकल्पिक आधार नक्सा: &copy; OpenStreetMap contributors, Esri World Imagery। नक्सा र चार्ट: Leaflet, Chart.js।",
        "यस पृष्ठका सबै अंक परियोजनाका विश्लेषण स्क्रिप्ट (00–07) बाट आएका हुन्, र उही सुरु मान (20261017) प्रयोग गरेर फेरि बनाउन सकिन्छ।"
      ],
      /* landing page, research and about sections (2026-12-11) */
      navExplore: "नक्सा हेर्नुहोस्", navResearch: "अनुसन्धान", navAbout: "परिचय", navMenu: "मेनु",
      homeKicker: "भोटेकोशी–त्रिशूली उपत्यका, नेपाल · अनुसन्धान सिमुलेटर",
      homeH1: "सडक र पुल टुटे भने गाउँहरू एक घण्टाभित्र अस्पताल वा क्लिनिक पुग्न सक्छन्?",
      homeLead: "नेपालका पहाडमा एउटा पुल बग्दा वा एउटा सडक थुनिँदा छोटो यात्रा पनि धेरै घण्टाको पैदल यात्रा बन्न सक्छ। 26 अगस्ट 2026 मा लेदो बाढी भोटेकोशी र त्रिशूली नदी हुँदै करिब 100 किमी तल झर्‍यो र यो उपत्यकाका दर्जनौं पुल बगायो।",
      homeWhy: function (m) { return "सडक, गोरेटो बाटो र पुलको सञ्जाल टुट्दै जाँदा उपत्यकाका " + thousands(m.people) + " जनाको पहुँच बिस्तारै घट्छ कि कुनै बिन्दुमा एकैचोटि भत्किन्छ, र कुन गाउँले पहिले पहुँच गुमाउँछ भनेर यो परियोजनाले हिसाब गर्छ। सञ्जाल कहाँ कमजोर छ भन्ने थाहा भए कुन सडक र पुल पहिले जोगाउने वा मर्मत गर्ने, र विपद्पछि कुन गाउँलाई पहिले सहयोग चाहिन्छ भनेर सोच्न मद्दत मिल्छ।"; },
      ctaExplore: "नक्सा हेर्न सुरु गर्नुहोस् ↓", ctaResearch: "अनुसन्धान र सीमा", ctaAbout: "परियोजनाको परिचय",
      homeNote: "यी अंक अनुसन्धान र शिक्षणका लागि मोडेलका अनुमान हुन्। वास्तविक यात्रा, सुरक्षित स्थानान्तरण वा राहतको निर्णयमा प्रयोग नगर्नुहोस्।",
      scopeTitle: "यहाँ ‘पहुँच’ भनेको के हो",
      scopeText: function (m) { return "OpenStreetMap मा भएका <b>" + m.hospitals + " अस्पताल र क्लिनिक</b> मध्ये नजिकको (र " + m.schools + " विद्यालयमध्ये नजिकको) सम्म सडक सञ्जाल हुँदै पुग्न लाग्ने <b>यात्राको समय</b>। <b>यो समग्र स्वास्थ्य सेवाको पहुँचको मापन होइन।</b> स्वास्थ्य चौकी, सामुदायिक स्वास्थ्यकर्मी, कर्मचारी र औषधि, खर्च, खुल्ने समय, एम्बुलेन्स र हेलिकप्टर उद्धार यसमा समावेश छैनन्।"; },
      keyTitle: "मुख्य नतिजा",
      keys: function (m, x) {
        var h = m.half_health, ev = m.event, mu = m.muni_health60;
        return [
          [n1(m.health60.P) + "% → " + n1(m.health60.Q) + "%", "60 मिनेटभित्र अस्पताल/क्लिनिक पुग्ने मानिस, अगस्ट 2026 को बाढी अघि → पछि (मोडेल)",
            "बाढीले सडकका " + ev.segments_cut + " टुक्रा (" + n1(ev["share_of_P_%"]) + "%) हटायो। त्यत्तिकै संख्या अनियमित रूपमा काट्दा औसत " + n1(ev.health.random_mean) + "% आउँछ, त्यसैले समग्र क्षति सामान्य अनियमित क्षतिजस्तै हो।"],
          [n1(h.P_important_first) + "% vs " + n1(h.P_random) + "%", "पहुँच आधा हुँदासम्म काटिएका सडक टुक्रा: धेरै प्रयोग हुने पहिले vs अनियमित",
            "सञ्जाल कति टुट्छ भन्दा कहाँ टुट्छ भन्ने कुरा बढी महत्त्वपूर्ण छ। बाढीले जस्तै एकै ठाउँमा काट्दा " + n1(h.P_cluster) + "% सम्म टिक्छ।"],
          [n1(mu.P.Uttargaya) + "% → " + n1(mu.Q.Uttargaya) + "%", "उत्तरगयामा 60 मिनेटभित्रको अस्पताल/क्लिनिक पहुँच, बाढी अघि → पछि",
            "क्षति बराबर थिएन। माथिल्लो भेगका उत्तरगया र गोसाइँकुण्ड (" + n1(mu.P.Gosaikunda) + "% → " + n1(mu.Q.Gosaikunda) + "%) मा केन्द्रित भयो, तल्लो भेगका विदुर र कालिकामा खासै फरक परेन।"]
        ];
      },
      spotTitle: "समुदायमा के भयो: अगस्ट 2026 को बाढी र मोडेल",
      spotIntro: "मोडेलका नतिजा वास्तवमा भएको घटनासँग कति मिल्छन्?",
      spot: function (m, x) {
        return [
          ["के भयो", "लाङटाङ राष्ट्रिय निकुञ्ज नजिकको भिरालो भत्किँदा आएको लेदो बाढी करिब 100 किमी तल त्रिशूलीसम्म पुग्यो। मानवीय OpenStreetMap टोली (HOT) का स्वयंसेवकले बाढीको क्षेत्र, नष्ट सडक र पुलहरूको अवस्था नक्सामा दर्ता गरे" + (x.bTot ? "। HOT ले जाँचेका यस क्षेत्रका " + x.bTot + " पुलमध्ये " + hl(x.washed + " वटा", "red") + " बगे।" : "।")],
          ["मोडेल र अभिलेख मिल्ने ठाउँ", "मोडेलमा सबैभन्दा धेरै मानिसको सम्पर्क टुटेका छ वटा गाउँ-समूहलाई उपग्रह तस्बिर, क्षतिको अभिलेख र समाचारसँग दाँजियो। " + hl("चार", "") + " वटामा साँच्चै नदी किनारका सडक वा पुल बगेका थिए; बाँकी दुई बाढीअघि नै नक्सामा बाटो नजोडिएका ठाउँ थिए।"],
          ["पहिले नै देखिएका संकेत", x.g ? "जुलाई 2025 को हिमताल बाढीपछि उपग्रह राडारले नदी किनारका " + x.g + " सडक टुक्रामा क्षति देखाएको थियो। तीमध्ये " + hl(x.ga + " (" + Math.round(100 * x.ga / x.g) + "%)", "amber") + " 2026 मा फेरि टुटे, जबकि सबै सडक टुक्रामध्ये " + n1(m.event["share_of_P_%"]) + "% मात्र टुटेका थिए।" : ""],
          ["मोडेलले नदेख्ने कुरा", "दर्ता भएको क्षति मात्र हटाइएको छ। दर्ता नभएका पहिरोले थुनेका सडक, बाढीपछि बनाइएका अस्थायी पुल र मानिसहरू वास्तवमा कसरी आवतजावत गरे भन्ने कुरा मोडेलमा छैनन्।"]
        ];
      },
      spotCta: "नक्सामा बाढी अघि र पछि तुलना गर्नुहोस् →",
      researchTitle: "अनुसन्धान",
      researchIntro: "वक्ररेखा, नतिजा र सीमाहरू विस्तारमा। तथ्यांक, विधि र जाँचका सबै अंक विधि पृष्ठमा छन्।",
      aboutPageTitle: "परिचय",
      projTitle: "परियोजना",
      projText: function (m) {
        return ["<p>Breaking Point नेपालको भोटेकोशी–त्रिशूली उपत्यका (नुवाकोट र रसुवा जिल्लाका विदुर, कालिका, उत्तरगया र गोसाइँकुण्ड, 1,267.6 वर्ग किमी) का लागि बनाइएको अनुसन्धान सिमुलेटर हो। सडक, गोरेटो बाटो र पुल टुट्दै जाँदा अस्पताल, क्लिनिक र विद्यालयसम्मको पहुँच कसरी बदलिन्छ भनेर यसले हिसाब गर्छ।</p>",
          "<p>सबै हिसाब खुला तथ्यांक (OpenStreetMap, WorldPop, HOT, OCHA) बाट गरिएको छ, र कोड तथा तथ्यांक <a href=\"https://github.com/bychoi28/breakingpoint\">GitHub</a> मा सार्वजनिक छन्। यस पृष्ठमा सडक काट्दा हिसाब तपाईंकै ब्राउजरभित्र चल्छ।</p>"].join("");
      },
      resTitle: "अनुसन्धानकर्ताको परिचय",
      resText: "<p class=\"draftnote\">[लेख्न बाँकी: नाम, विद्यालय र कक्षा, परियोजनामा भूमिका, रुचि, सम्पर्क (ऐच्छिक)]</p>",
      footer: "Breaking Point · अनुसन्धानका लागि बनाइएको सिमुलेटर। यी मोडेलका नतिजा हुन्: कुनै पनि नीतिगत निर्णयमा स्थलगत तथ्यांकसँगै प्रयोग गर्नुहोस्।"
    }
  };

  /* =========================================================================================================
   * 2. State, scenes and data
   * ======================================================================================================= */
  var METHODS = ["random", "bridges_first", "cluster", "important_first", "river_first"];
  var MUNIS = ["Bidur", "Kalika", "Uttargaya", "Gosaikunda"];
  var METHOD_COLOR = function (m) { return { random: PAL.m[0], bridges_first: PAL.m[1], cluster: PAL.m[2], important_first: PAL.m[3], river_first: PAL.m[4], repair_random: PAL.m[0], repair_load: PAL.m[1], repair_gain: PAL.m[2] }[m]; };   // --m1..--m4: validated for color-blind readers together with the flood blue
  var METHOD_DASH = { random: [], bridges_first: [7, 4], cluster: [2, 4], important_first: [9, 3, 2, 3], river_first: [12, 4], repair_random: [], repair_load: [9, 3, 2, 3], repair_gain: [7, 4] };
  /* All colors come from the CSS tokens of the current theme (style.css), read into PAL by readPalette(); the map canvases are redrawn when the theme changes. */
  var PAL = { time: [] }, THEME = "dark";
  function readPalette() {
    var cs = getComputedStyle(document.documentElement), v = function (n) { return cs.getPropertyValue(n).trim(); };
    PAL.time = [1, 2, 3, 4, 5, 6].map(function (i) { return v("--t" + i); });
    ["accent", "warn", "amber", "violet", "muted", "ink", "strong", "line", "bg"].forEach(function (n) { PAL[n] = v("--" + n); });
    PAL.river = v("--cv-river"); PAL.trail = v("--cv-trail"); PAL.road = v("--cv-road"); PAL.restored = v("--cv-restored"); PAL.bridge = v("--cv-bridge"); PAL.gone = v("--cv-gone");
    PAL.cut = v("--cv-cut"); PAL.flash = v("--cv-flash"); PAL.pop = v("--cv-pop"); PAL.routeHalo = v("--cv-route-halo"); PAL.route = v("--cv-route"); PAL.routeLeg = v("--cv-route-leg");
    PAL.ghost = v("--cv-ghost"); PAL.ring = v("--cv-ring"); PAL.band = v("--cv-band"); PAL.glow = parseFloat(v("--cv-glow")) || 1;
    PAL.flood = v("--flood"); PAL.floodFill = v("--flood-fill"); PAL.lost = v("--cv-lost"); PAL.inFlood = v("--cv-inflood");
    PAL.bridgeCase = v("--cv-bridge-case"); PAL.hz = v("--cv-hz"); PAL.m = [1, 2, 3, 4, 5].map(function (i) { return v("--m" + i); });
  }
  function themeNow() {
    var a = document.documentElement.getAttribute("data-theme");
    if (a === "light" || a === "dark") return a;
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
  }
  var CELL_DEG = 1 / 120;                           // the WorldPop grid is 30 arc-seconds
  var FLASH_MS = 800;
  var REDUCED = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  var MOBILE = !!(window.matchMedia && window.matchMedia("(max-width: 900px)").matches);

  /* What the map shows in each chapter. Missing keys fall back to DEFAULT. `prog` = [first, last] step index driven by the scroll position inside a long chapter;
   * `split: true` = the scroll position drives the before/after divider; `lab` = the user's own settings stay in force. */
  var DEFAULT = { st: "P", method: "random", kind: "health", idx: 0, net: 1, cells: "time", fac: false, hud: true, compare: false, flood: false, bridgesHi: false, hazard: false };
  var CHAPTERS = [
    { id: "intro", cls: "hero", scene: { net: 0, cells: "pop", hud: false } },
    { id: "network", scene: { net: 1, cells: "pop", fac: true, hud: false } },
    { id: "time", scene: { fac: true } },
    { id: "random", cls: "long", scene: { fac: true, prog: [0, 16] } },
    { id: "where", cls: "long", scene: { fac: true, method: "important_first", prog: [0, 8] } },
    { id: "bridges", scene: { fac: true, method: "bridges_first", idx: 1, bridgesHi: true } },
    { id: "flood", cls: "long", scene: { compare: true, flood: true, split: true, hud: false } },
    { id: "watch", cls: "watch", scene: { st: "Q", hazard: true, flood: true, fac: true, hud: false, cells: "watch" } },
    { id: "lab", cls: "lab", scene: { lab: true, fac: true } }
  ];

  var D = {};                                       // loaded data
  var S = { wheel: false, hazard: false, hz: "all", lang: "ko", st: "P", method: "random", kind: "health", idx: 0, net: 1, netTarget: 1, cells: "time", fac: false, hud: false, compare: false, flood: false, bridgesHi: false, split: 0.5, flash: null, sel: null, routes: null, prevView: null,
    tab: "cut", rmethod: "repair_load", click: "cut", draws: 30, seed: 1, inLab: false, floodUser: null,
    assume: null, apend: null, assumeOpen: false };
  var map, scene, routeLayer, RT = null, floodLayer, FL = null, bridgeGroup, facGroups = {}, layersControl, chartOne, chartAll, playTimer = null, hoverTip;
  var chapEls = [], activeCh = -1, labTouched = false, ticking = false, extra = {};

  function tx() { return TXT[S.lang]; }
  /* names: a facility without an OSM name, and a village cell, are called after the nearest named place (data/names.json, within 1.5 km) */
  function placeName(j) { var p = D.names && j >= 0 ? D.names.places[j] : null; return p ? (S.lang === "ne" ? p.ne : p.en) : ""; }
  function facName(i) {
    var T = tx(), f = D.fac[i];
    if (f && f.name) return f.name;
    var nf = D.names && D.names.facilities, pl = nf ? placeName(nf.place[i]) : "";
    var ty = T.facType[(nf && nf.type[i]) || ""] || T.facType[f && f.kind === "school" ? "school" : "health"];
    return pl ? T.facNear(ty, pl) : T.tipNoName;
  }
  function cellName(i) { var pl = D.names ? placeName(D.names.cells.place[i]) : ""; return pl ? tx().cellNear(pl) : ""; }
  function muniLabel(m) { var T = tx(); return (T.muniName && T.muniName[m]) || m; }

  /* ---- where to watch out (data/caution.json): flags of every road piece, bits 0 within the August 2026 flood extent, 1 recorded destroyed/damaged in 2026,
   * 2 within 300 m of the main river (the path of the 2025 glacial-lake flood and the 2026 debris flood), 3 within 100 m of a river, 4 hillside slope of 30 degrees or more
   * (landslide-prone; a proxy), 5 bridge, 6 within 50 m of a landslide of the 2015 earthquake, 7 damage of the July 2025 glacial-lake flood (radar proxy, main river)
   * (bits 6-7 since 2026-12-03, analysis/17_past_events.py). A phenomenon is a mask; "all" counts the phenomena a piece has (thicker line = more; capped at 4). */
  var HZ = null;
  var HZ_MASK = { all: 223, past: 3, flood25: 128, slides15: 64, glof: 4, river: 8, slide: 16, bridge: 32 };
  var HZ_ORDER = ["all", "past", "flood25", "slides15", "glof", "slide", "river", "bridge"];
  function hzLevel(b) { return Math.min(4, (b & 3 ? 1 : 0) + (b & 4 ? 1 : 0) + (b & 8 ? 1 : 0) + (b & 16 ? 1 : 0) + (b & 64 ? 1 : 0) + (b & 128 ? 1 : 0)); }
  function loadCaution(j) {
    HZ = { bits: { P: b64ToBytes(j.P), Q: b64ToBytes(j.Q) }, bridges: j.bridges || [], meta: j, km: {}, exp: null, cache: {}, slides: j.landslides2015 || [],
      river: { P: u16(j.river_dist_m.P), Q: u16(j.river_dist_m.Q) } };               // distance of every segment to the nearest river (m), for "nearest to a river first"
  }
  function segKm(st) {                                   // length of every piece in km, from its drawn line (equirectangular, good to <1% here)
    if (HZ.km[st]) return HZ.km[st];
    var lines = D.net[st].lines, kx = 111.32 * Math.cos(28.1 * Math.PI / 180), ky = 110.57, out = new Float64Array(lines.length);
    for (var i = 0; i < lines.length; i++) { var a = lines[i], L = 0; for (var k = 2; k < a.length; k += 2) L += Math.hypot((a[k] - a[k - 2]) * kx, (a[k + 1] - a[k - 1]) * ky); out[i] = L; }
    return (HZ.km[st] = out);
  }
  /* for the post-flood map (published assumptions): which villages' fastest way to a hospital crosses a piece with the chosen phenomenon */
  function watchStats(mask) {
    var st = "Q";
    if (HZ.cache[mask]) return HZ.cache[mask];
    if (!HZ.routes) HZ.routes = D.cells.map(function (c, i) { return baseRoute(st, i, "health"); });
    var bits = HZ.bits[st], km = segKm(st), exp = new Uint8Array(D.cells.length), pe = 0, pn = 0, tot = 0, kmH = 0, kmT = 0, nb = 0;
    for (var e = 0; e < bits.length; e++) { kmT += km[e]; if (bits[e] & mask) kmH += km[e]; }
    D.cells.forEach(function (c, i) {
      tot += c.pop; var r = HZ.routes[i];
      if (!r) { pn += c.pop; return; }
      for (var k = 0; k < r.edges.length; k++) if (bits[r.edges[k]] & mask) { exp[i] = 1; pe += c.pop; return; }
    });
    HZ.bridges.forEach(function (b) { if (/washed/i.test(b.status)) nb++; });
    return (HZ.cache[mask] = { exp: exp, km: kmH, kmTot: kmT, people: pe, share: 100 * pe / tot, noPath: 100 * pn / tot, washed: nb, damaged: HZ.bridges.filter(function (b) { return /damag/i.test(b.status); }).length, intact: HZ.bridges.filter(function (b) { return /intact/i.test(b.status); }).length });
  }
  function updateWatch() {
    if (!HZ || !RT) return;
    var w = watchStats(HZ_MASK[S.hz]), T = tx();
    HZ.exp = w.exp;
    var el = $("hzStat");
    if (el) el.innerHTML = T.hzStat(w);
    Array.prototype.forEach.call(document.querySelectorAll("[data-hz]"), function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-hz") === S.hz)); });
    var hint = $("hzHint"); if (hint) hint.textContent = T.hzHint[S.hz];
  }
  function watchHtml() {
    var T = tx();
    return "<div class=\"hzbox\"><div class=\"hzbtns\" role=\"group\" aria-label=\"" + T.hzAria + "\">" +
      HZ_ORDER.map(function (k) { return "<button type=\"button\" class=\"preset\" data-hz=\"" + k + "\" aria-pressed=\"" + (S.hz === k) + "\">" + T.hz[k] + "</button>"; }).join("") +
      "</div><p class=\"hzhint\" id=\"hzHint\">" + T.hzHint[S.hz] + "</p><p class=\"hzstat\" id=\"hzStat\"></p>" +
      "<div class=\"grp\">" + T.evTitle + "</div><ol class=\"events\">" + T.events.map(function (e) { return "<li><b>" + e[0] + "</b> · " + e[1] + " <span class=\"src\">" + e[2] + "</span></li>"; }).join("") + "</ol></div>";
  }
  function $(id) { return document.getElementById(id); }
  function clamp(x, a, b) { return Math.max(a, Math.min(b, x)); }

  /* Python's round() rounds halves to even; the cutting steps were computed with it, so the page must too (it matters at 50% of the P network). */
  function pyRound(x) {
    var f = Math.floor(x), d = x - f;
    if (d < 0.5) return f;
    if (d > 0.5) return f + 1;
    return f % 2 === 0 ? f : f + 1;
  }
  function b64ToBytes(b64) {
    var bin = atob(b64), out = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }
  function simOf(st) { return D.sim[st]; }
  /* number of segments that are out of service at a step. In the repair state "U" the step counts the pieces already restored (n) and the number returned is the rank limit K - n + 1:
   * a piece is in service when its rank is at least that number, so the same test (rank < cut = out of service) serves cutting and repairing. */
  function nCut(st, idx) { var s = simOf(st), n = pyRound(s.steps[idx] / 100 * s.E); return st === "U" ? s.E - n + 1 : n; }

  /* travel times (bytes) of all cells for every step: one Uint8Array per state/method/kind, decoded on first use */
  function bytesOf(st, method, kind) {
    var m = simOf(st).methods[method];
    if (!m["_" + kind]) m["_" + kind] = b64ToBytes(m[kind]);
    return m["_" + kind];
  }
  function timeClass(t) { return t === 255 ? 5 : t <= 15 ? 0 : t <= 30 ? 1 : t <= 60 ? 2 : t <= 120 ? 3 : 4; }

  /* shares of people (and per municipality) for one state/method/kind/step */
  function compute(st, method, kind, idx) {
    var bytes = bytesOf(st, method, kind), nC = D.cells.length, off = idx * nC;
    var tot = 0, w60 = 0, reach = 0, per = {};
    MUNIS.forEach(function (m) { per[m] = { pop: 0, w60: 0 }; });
    for (var c = 0; c < nC; c++) {
      var p = D.cells[c].pop, t = bytes[off + c], pm = per[D.cells[c].muni];
      tot += p; pm.pop += p;
      if (t !== 255) reach += p;
      if (t <= 60) { w60 += p; pm.w60 += p; }
    }
    var out = { w60: 100 * w60 / tot, reach: 100 * reach / tot, per: {} };
    MUNIS.forEach(function (m) { out.per[m] = { pop: per[m].pop, w60: per[m].pop ? 100 * per[m].w60 / per[m].pop : 0 }; });
    return out;
  }

  /* =========================================================================================================
   * 2b. Routes in the browser: shortest path from a village cell to the nearest facility over the segments that are not cut
   *     (same graph and minutes as analysis/04 and 07, exported by analysis/11_web_v2_data.py; checked against the simulation files by __bp.routeCheck())
   * ======================================================================================================= */
  var f32 = function (b64) { var u = b64ToBytes(b64); return new Float32Array(u.buffer, 0, u.length / 4); };
  var u16 = function (b64) { var u = b64ToBytes(b64); return new Uint16Array(u.buffer, 0, u.length / 2); };
  var f64 = function (b64) { var u = b64ToBytes(b64); return new Float64Array(u.buffer, 0, u.length / 8); };
  var i32 = function (b64) { var u = b64ToBytes(b64); return new Int32Array(u.buffer, 0, u.length / 4); };

  /* the graph of one network as arrays (end nodes a, b and minutes t of every segment): adjacency lists plus work space for the shortest-path runs */
  function buildGraph(a, b, t, n) {
    var E = a.length, start = new Int32Array(n + 2), e, k;
    for (e = 0; e < E; e++) { start[a[e] + 2]++; start[b[e] + 2]++; }
    for (k = 2; k < n + 2; k++) start[k] += start[k - 1];                  // start[u + 1] = first slot of node u
    var adjTo = new Int32Array(2 * E), adjE = new Int32Array(2 * E);
    for (e = 0; e < E; e++) {
      adjTo[start[a[e] + 1]] = b[e]; adjE[start[a[e] + 1]++] = e;
      adjTo[start[b[e] + 1]] = a[e]; adjE[start[b[e] + 1]++] = e;
    }
    return { a: a, b: b, t: t, E: E, start: start, adjTo: adjTo, adjE: adjE, dist: new Float64Array(n), prevE: new Int32Array(n), hk: new Float64Array(2 * E + 512), hv: new Int32Array(2 * E + 512) };
  }

  function buildRouting(rg) {
    var n = rg.n, R = { n: n, xy: f32(rg.xy), cellNode: i32(rg.cell.node), cellLeg: f64(rg.cell.leg), g: {}, fac: {}, base: {} };
    ["P", "Q"].forEach(function (st) { R.g[st] = buildGraph(i32(rg[st].a), i32(rg[st].b), f64(rg[st].t), n); });
    ["health", "school"].forEach(function (k) {
      var f = rg.fac[k], leg = f64(f.leg), legAt = new Float64Array(n).fill(Infinity), fiAt = new Int32Array(n).fill(-1);
      for (var j = 0; j < f.node.length; j++) if (leg[j] < legAt[f.node[j]]) { legAt[f.node[j]] = leg[j]; fiAt[f.node[j]] = f.fi[j]; }
      R.fac[k] = { node: f.node, leg: leg, legAt: legAt, fiAt: fiAt };
    });
    return R;
  }

  /* Dijkstra over the segments with rank >= cut. With `fac` it stops at the nearest facility (walking leg included) and returns {best, node}; without it, it fills the distances of all nodes. */
  function sssp(st, rank, cut, srcNodes, srcDist, fac) {
    var g = RT.g[st], dist = g.dist, prev = g.prevE, hk = g.hk, hv = g.hv, start = g.start, adjTo = g.adjTo, adjE = g.adjE, t = g.t, hn = 0, i, p, c, k, v;
    dist.fill(Infinity); prev.fill(-1);
    var push = function (key, val) {
      i = hn++;
      while (i > 0) { p = (i - 1) >> 1; if (hk[p] <= key) break; hk[i] = hk[p]; hv[i] = hv[p]; i = p; }
      hk[i] = key; hv[i] = val;
    };
    for (var q = 0; q < srcNodes.length; q++) if (srcDist[q] < dist[srcNodes[q]]) { dist[srcNodes[q]] = srcDist[q]; push(srcDist[q], srcNodes[q]); }
    var best = Infinity, bestNode = -1;
    while (hn > 0) {
      var d = hk[0], u = hv[0];
      hn--;
      if (hn > 0) {                                                  // move the last element to the root and sift it down
        k = hk[hn]; v = hv[hn]; i = 0;
        for (;;) {
          c = 2 * i + 1;
          if (c >= hn) break;
          if (c + 1 < hn && hk[c + 1] < hk[c]) c++;
          if (hk[c] >= k) break;
          hk[i] = hk[c]; hv[i] = hv[c]; i = c;
        }
        hk[i] = k; hv[i] = v;
      }
      if (d > dist[u]) continue;
      if (fac) {
        if (d >= best) break;                                         // no later node can give a shorter total
        var tot = d + fac.legAt[u];
        if (tot < best) { best = tot; bestNode = u; }
      }
      for (var j = start[u]; j < start[u + 1]; j++) {
        var e = adjE[j];
        if (rank[e] < cut) continue;
        var w = adjTo[j], nd = d + t[e];
        if (nd < dist[w]) { dist[w] = nd; prev[w] = e; push(nd, w); }
      }
    }
    return { best: best, node: bestNode };
  }

  /* Minutes of a village cell from the distances of a run from the facilities. Normally the cell walks to its nearest node (week 3);
   * with a larger attachment radius (the reader's assumption) it may walk to any original node within the radius and uses the fastest (as in 08_sensitivity.py). */
  function cellTime(dist, c) {
    var cd = RT.cand;
    if (!cd) return dist[RT.cellNode[c]] + RT.cellLeg[c];
    var best = Infinity;
    for (var j = cd.off[c]; j < cd.off[c + 1]; j++) { var v = dist[cd.node[j]] + cd.leg[j]; if (v < best) best = v; }
    return best;
  }
  function cellSources(c) {
    var cd = RT.cand, n = [], l = [];
    if (!cd) return [[RT.cellNode[c]], [RT.cellLeg[c]]];
    for (var j = cd.off[c]; j < cd.off[c + 1]; j++) { n.push(cd.node[j]); l.push(cd.leg[j]); }
    return [n, l];
  }

  /* the route of one village cell to the nearest facility of a kind: minutes, the segments and nodes in order, the facility (index in D.fac) */
  function findRoute(st, cell, kind, method, cut) {
    var rank = simOf(st).methods[method].rank, fac = RT.fac[kind], g = RT.g[st], src = cellSources(cell);
    var r = sssp(st, rank, cut, src[0], src[1], fac);                       // the walk to the node is the starting distance
    if (r.node < 0 || !isFinite(r.best)) return null;
    var edges = [], nodes = [r.node], node = r.node;
    while (g.prevE[node] >= 0) { var e = g.prevE[node]; edges.push(e); node = g.a[e] === node ? g.b[e] : g.a[e]; nodes.push(node); }
    edges.reverse(); nodes.reverse();
    return { t: r.best, edges: edges, nodes: nodes, fi: fac.fiAt[r.node], start: node, end: r.node, legOut: fac.legAt[r.node] };
  }

  function baseRoute(st, cell, kind) {
    var key = st + "|" + kind + "|" + cell;                       // before the cut (or before the repairs: the flood-damaged network)
    if (RT.base[key] === undefined) RT.base[key] = st === "U" ? findRoute("U", cell, kind, S.method, nCut("U", 0)) : findRoute(st, cell, kind, "random", 0);
    return RT.base[key];
  }

  /* all routes that the screen needs for the selected cell */
  function refreshRoute() {
    var panel = $("route");
    S.routes = null;
    if (!RT || S.sel === null || S.cells !== "time") { panel.hidden = true; if (routeLayer) routeLayer.redraw(); return; }
    var out = {};
    (S.compare ? ["P", "Q"] : [S.st]).forEach(function (st) { out[st] = { now: findRoute(st, S.sel, S.kind, S.method, nCut(st, S.idx)), before: baseRoute(st, S.sel, S.kind) }; });
    S.routes = out;
    renderRoutePanel();
    showRoute(false);
    routeLayer.redraw();
  }

  function renderRoutePanel() {
    var T = tx(), panel = $("route"), c = D.cells[S.sel], kn = T.kindName[S.kind], r = S.routes, h;
    var mins = function (x) { return x ? Math.ceil(x.t) : null; };
    var cn = cellName(S.sel);
    h = "<div class=\"rt-top\"><span>" + (cn ? "<b>" + cn + "</b> · " : "") + T.routeTitle(muniLabel(c.muni), c.pop) + "</span><button type=\"button\" class=\"rt-x\" id=\"rtClose\" aria-label=\"" + T.routeClose + "\">✕</button></div>";
    if (S.compare) {
      var p = mins(r.P.now), q = mins(r.Q.now);
      h += "<div class=\"rt-cmp\"><div><span>" + T.chipBefore + "</span><b>" + (p === null ? T.routeNoPath : T.routeMin(p)) + "</b></div><div><span>" + T.chipAfter + "</span><b>" + (q === null ? T.routeNoPath : T.routeMin(q)) + "</b></div></div>";
      if (p !== null && q !== null) h += "<div class=\"rt-sub\">" + T.routeCmpDelta(q - p) + "</div>";
    } else {
      var now = r[S.st].now, b = mins(r[S.st].before);
      if (now) {
        var m = mins(now), fname = facName(now.fi);
        h += "<div class=\"rt-big\">" + T.routeMin(m) + "</div><div class=\"rt-sub\">" + T.routeVs(b, m - b) + "</div><div class=\"rt-to\">" + T.routeTo(fname) + "</div>";
      } else {
        h += "<div class=\"rt-big none\">" + T.routeNone(kn) + "</div>" + (b !== null ? "<div class=\"rt-sub\">" + T.routeVsNone(b) + "</div>" : "");
      }
    }
    panel.innerHTML = h; panel.hidden = false;
  }

  /* the part of the map that no card or panel covers (in container pixels); the same rule as in fitAll() */
  function freeArea() {
    var W = window.innerWidth, H = window.innerHeight, col = MOBILE ? 0 : Math.min(430, 0.38 * W) + 0.05 * W + 24;
    if (!MOBILE) return { tl: [col, 80], br: [310, 40] };
    var rc = document.querySelector(".rightcol").getBoundingClientRect();     // on a phone the number panel and the route panel sit on top of the map
    return { tl: [10, Math.max(132, Math.round(rc.bottom) + 10)], br: [10, Math.round(H * 0.46) + 8] };
  }
  /* bounds of everything of the selected village's route(s) that is drawn */
  function routeBounds() {
    if (!S.routes) return null;
    var b = null, add = function (lon, lat) { if (!b) b = L.latLngBounds([lat, lon], [lat, lon]); else b.extend([lat, lon]); };
    var c = D.cells[S.sel]; add(c.lon, c.lat);
    Object.keys(S.routes).forEach(function (st) {
      [S.routes[st].now, S.routes[st].before].forEach(function (rt) {
        if (!rt) return;
        var f = D.fac[rt.fi]; add(f.lon, f.lat);
        rt.edges.forEach(function (e) { var l = D.net[st].lines[e]; for (var j = 0; j < l.length; j += 2) add(l[j], l[j + 1]); });
      });
    });
    return b;
  }
  /* bring the route into the free part of the map: always when a village is chosen, later only if a detour has left the view */
  function showRoute(force) {
    var b = routeBounds();
    if (!b) return;
    var fa = freeArea(), sz = map.getSize(), nw = map.latLngToContainerPoint(b.getNorthWest()), se = map.latLngToContainerPoint(b.getSouthEast());
    var inside = nw.x >= fa.tl[0] && nw.y >= fa.tl[1] && se.x <= sz.x - fa.br[0] && se.y <= sz.y - fa.br[1];
    if (!force && inside) return;
    map.fitBounds(b, { paddingTopLeft: fa.tl, paddingBottomRight: fa.br, maxZoom: 14, animate: false });
  }
  function clearSel() {
    if (S.sel === null) return;
    S.sel = null; refreshRoute(); legendHtml();
    if (S.prevView) { map.setView(S.prevView.c, S.prevView.z, { animate: false }); S.prevView = null; }
  }
  function selectCell(i) {
    if (S.sel === i) { clearSel(); return; }
    if (S.sel === null) S.prevView = { c: map.getCenter(), z: map.getZoom() };
    S.sel = i; refreshRoute(); legendHtml(); showRoute(true);
    map.closeTooltip(hoverTip);
  }

  /* =========================================================================================================
   * 2c. Simulations that run in the browser: random cutting orders, many draws, curves; repair orders for the flood case; pieces cut by hand
   *     Same definitions as analysis/06_simulation_pre_event.py and 07_make_web_data.py (orders, steps of 2.5%, minutes rounded up, people within 60 minutes).
   *     The random numbers are not those of the Python runs (another generator), so a run here is a fresh sample of the same kind, not a copy of the stored one.
   * ======================================================================================================= */
  var REPAIR = ["repair_random", "repair_load", "repair_gain"];
  var BIG = 1000000000;
  var SIMC = {};                                                     // caches that do not depend on the draw: midpoints, loads, gains (one per set of assumptions)

  function rngOf(seed) {                                             // mulberry32
    var a = (seed >>> 0) || 1;
    return function () { a = (a + 0x6D2B79F5) | 0; var t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }
  function methodSeed(seed, m, i) { var h = 2166136261; for (var k = 0; k < m.length; k++) h = Math.imul(h ^ m.charCodeAt(k), 16777619); return (Math.imul(seed | 0, 1000003) + h + i * 7919) | 0; }
  function shuffled(n, rng) {
    var a = new Int32Array(n), i, j, t;
    for (i = 0; i < n; i++) a[i] = i;
    for (i = n - 1; i > 0; i--) { j = Math.floor(rng() * (i + 1)); t = a[i]; a[i] = a[j]; a[j] = t; }
    return a;
  }
  function argsort(keys, n) { var idx = new Array(n), i; for (i = 0; i < n; i++) idx[i] = i; idx.sort(function (a, b) { return keys[a] - keys[b]; }); return Int32Array.from(idx); }
  function rankOf(order) { var r = new Int32Array(order.length); for (var j = 0; j < order.length; j++) r[order[j]] = j; return r; }
  function pctl(sorted, q) { var pos = (sorted.length - 1) * q, lo = Math.floor(pos), hi = Math.ceil(pos); return sorted[lo] + (sorted[hi] - sorted[lo]) * (pos - lo); }

  function ringHas(r, x, y) {
    var c = false;
    for (var i = 0, j = r.length - 1; i < r.length; j = i++) {
      var xi = r[i][0], yi = r[i][1], xj = r[j][0], yj = r[j][1];
      if (((yi > y) !== (yj > y)) && (x < (xj - xi) * (y - yi) / (yj - yi) + xi)) c = !c;
    }
    return c;
  }
  function inGeom(g, x, y) {
    var polys = g.type === "Polygon" ? [g.coordinates] : g.coordinates;
    for (var p = 0; p < polys.length; p++) {
      if (!ringHas(polys[p][0], x, y)) continue;
      var hole = false;
      for (var h = 1; h < polys[p].length; h++) if (ringHas(polys[p][h], x, y)) hole = true;
      if (!hole) return true;
    }
    return false;
  }
  function inBoundary(x, y) { return inGeom(D.boundary.features[0].geometry, x, y); }
  function inFlood(x, y) { return inGeom(D.flood.features[0].geometry, x, y); }

  /* the point halfway along every segment: in km (for distances) and the segments whose midpoint is inside the study area (centres of clustered cuts) */
  function midpoints(st) {
    if (SIMC["mid" + st]) return SIMC["mid" + st];
    var lines = D.net[st].lines, E = lines.length, km = new Float64Array(2 * E), ll = new Float64Array(2 * E), inside = [], kx = 111.32 * Math.cos(28.1 * Math.PI / 180), ky = 110.57;
    for (var i = 0; i < E; i++) {
      var L0 = lines[i], tot = 0, j, x = L0[0], y = L0[1];
      for (j = 2; j < L0.length; j += 2) tot += Math.hypot((L0[j] - L0[j - 2]) * kx, (L0[j + 1] - L0[j - 1]) * ky);
      var half = tot / 2, acc = 0;
      for (j = 2; j < L0.length; j += 2) {
        var seg = Math.hypot((L0[j] - L0[j - 2]) * kx, (L0[j + 1] - L0[j - 1]) * ky);
        if (seg > 0 && acc + seg >= half) { var f = (half - acc) / seg; x = L0[j - 2] + f * (L0[j] - L0[j - 2]); y = L0[j - 1] + f * (L0[j + 1] - L0[j - 1]); break; }
        acc += seg; x = L0[j]; y = L0[j + 1];
      }
      km[2 * i] = x * kx; km[2 * i + 1] = y * ky; ll[2 * i] = x; ll[2 * i + 1] = y;
      if (inBoundary(x, y)) inside.push(i);
    }
    return (SIMC["mid" + st] = { km: km, ll: ll, inside: inside });
  }

  /* "most used": the number of people living beyond each segment on the shortest-path tree from the hospitals (as in 06_simulation_pre_event.py; also used for schools) */
  function loadsOf(st) {
    var key = "load" + st;
    if (SIMC[key]) return SIMC[key];
    var g = RT.g[st], fac = RT.fac.health, n = RT.n, sub = new Float64Array(n), load = new Float64Array(g.E), c, u;
    sssp(st, new Int32Array(g.E), 0, fac.node, fac.leg, null);
    var dist = g.dist, prev = g.prevE, nodes = [];
    for (c = 0; c < D.cells.length; c++) { u = RT.cellNode[c]; if (isFinite(dist[u])) sub[u] += D.cells[c].pop; }
    for (u = 0; u < n; u++) if (isFinite(dist[u]) && prev[u] >= 0) nodes.push(u);
    nodes.sort(function (a, b) { return dist[b] - dist[a]; });             // the farthest nodes first: their people are passed up to the parent
    for (var q = 0; q < nodes.length; q++) { u = nodes[q]; var e = prev[u], par = g.a[e] === u ? g.b[e] : g.a[e]; sub[par] += sub[u]; load[e] = sub[u]; }
    return (SIMC[key] = load);
  }

  /* one cutting order as ranks (rank[segment] = position in the order; the first `cut` positions are out of service) */
  function makeRank(st, method, rng) {
    var E = RT.g[st].E, net = D.net[st], order, i;
    if (method === "random") order = shuffled(E, rng);
    else if (method === "bridges_first") {
      var sh = shuffled(E, rng), br = [], rest = [];
      for (i = 0; i < E; i++) (net.bridge[sh[i]] ? br : rest).push(sh[i]);
      order = Int32Array.from(br.concat(rest));
    } else if (method === "cluster") {                                       // the segments nearest to a randomly chosen segment inside the study area go first
      var mp = midpoints(st), c = mp.inside[Math.floor(rng() * mp.inside.length)], d = new Float64Array(E);
      for (i = 0; i < E; i++) d[i] = Math.hypot(mp.km[2 * i] - mp.km[2 * c], mp.km[2 * i + 1] - mp.km[2 * c + 1]);
      order = argsort(d, E);
    } else if (method === "river_first") {                                   // nearest to a river first, in 50 m bands, at random within a band (06_simulation_pre_event.py)
      var rd = HZ.river[st], kr = new Float64Array(E);
      for (i = 0; i < E; i++) kr[i] = Math.floor(rd[i] / 50) + rng() * 0.999;
      order = argsort(kr, E);
    } else {                                                                  // important_first
      var ld = loadsOf(st), k = new Float64Array(E);
      for (i = 0; i < E; i++) k[i] = -(ld[i] + rng() * 1e-6);
      order = argsort(k, E);
    }
    return rankOf(order);
  }

  /* percentage of people within 60 minutes of the nearest facility of a kind, for a network and a set of segments in service */
  function w60Of(st, rank, cut, kind) {
    var fac = RT.fac[kind];
    sssp(st, rank, cut, fac.node, fac.leg, null);
    var dist = RT.g[st].dist, w = 0, c;
    for (c = 0; c < D.cells.length; c++) if (cellTime(dist, c) <= 60) w += D.cells[c].pop;
    return 100 * w / totalPop();
  }
  function totalPop() { return SIMC.pop || (SIMC.pop = D.cells.reduce(function (a, c) { return a + c.pop; }, 0)); }

  /* repair state "U": the post-flood network Q plus the pieces of the pre-flood network that Q does not have (the pieces the flood took away) */
  function buildUnion(rg) {
    if (!D.gone) return;
    var aP = i32(rg.P.a), bP = i32(rg.P.b), tP = f64(rg.P.t), gq = RT.g.Q, EQ = gq.E, rows = [], i;
    for (i = 0; i < aP.length; i++) if (D.gone[i]) rows.push(i);
    var K = rows.length, a = new Int32Array(EQ + K), b = new Int32Array(EQ + K), t = new Float64Array(EQ + K);
    a.set(gq.a); b.set(gq.b); t.set(gq.t);
    for (i = 0; i < K; i++) { a[EQ + i] = aP[rows[i]]; b[EQ + i] = bP[rows[i]]; t[EQ + i] = tP[rows[i]]; }
    RT.g.U = buildGraph(a, b, t, RT.n); RT.EQ = EQ; RT.K = K; RT.goneRows = rows;
    var nq = D.net.Q, np = D.net.P, pick = function (key) { return nq[key].concat(rows.map(function (r) { return np[key][r]; })); };
    D.net.U = { lines: nq.lines.concat(rows.map(function (r) { return np.lines[r]; })), trail: pick("trail"), bridge: pick("bridge"), restored: pick("restored") };
    D.sim.U = { steps: D.sim.P.steps, E: K, methods: {}, curves: {} };
  }

  /* The August 2026 flood in numbers: the area, who lives inside it, how many of the lost segments lie inside it, and who lost access within 60 minutes (before vs after, stored uncut values).
   * "Inside" = the centre of the cell or the midpoint of the segment is inside the flood extent polygon (HOT extract, simplified). */
  function computeFlood() {
    var g = D.flood.features[0].geometry, polys = g.type === "Polygon" ? [g.coordinates] : g.coordinates, kx = 111.32 * Math.cos(28.1 * Math.PI / 180), ky = 110.57, area = 0, i, j;
    polys.forEach(function (p) { var r = p[0], a = 0; for (j = 0; j < r.length - 1; j++) a += r[j][0] * kx * r[j + 1][1] * ky - r[j + 1][0] * kx * r[j][1] * ky; area += Math.abs(a) / 2; });
    var nC = D.cells.length, inside = [], insideSet = new Uint8Array(nC), insidePop = 0;
    D.cells.forEach(function (c, k) { if (inFlood(c.lon, c.lat)) { inside.push(k); insideSet[k] = 1; insidePop += c.pop; } });
    var mp = midpoints("P"), goneIn = 0, goneN = 0;
    if (D.gone) for (i = 0; i < D.gone.length; i++) if (D.gone[i]) { goneN++; if (inFlood(mp.ll[2 * i], mp.ll[2 * i + 1])) goneIn++; }
    var lost = {};
    ["health", "school"].forEach(function (k) {
      var bp = bytesOf("P", "random", k), bq = bytesOf("Q", "random", k), set = new Uint8Array(nC), cells = [], people = 0, within = 0;
      for (var c = 0; c < nC; c++) if (bp[c] <= 60 && bq[c] > 60) { set[c] = 1; cells.push(c); people += D.cells[c].pop; if (insideSet[c]) within++; }
      lost[k] = { set: set, cells: cells, people: people, inside: within };
    });
    FL = { area: area, inside: inside, insideSet: insideSet, insidePop: insidePop, insideShare: 100 * insidePop / totalPop(), goneIn: goneIn, goneN: goneN, lost: lost };
  }
  /* is the flood extent shown? the reader's own choice wins; otherwise in the flood chapter, in the before/after view, and in the lab on the post-flood and repair networks */
  function floodWanted() { return S.floodUser !== null ? S.floodUser : !!(S.flood || S.compare || (S.inLab && (S.st === "Q" || S.st === "U"))); }

  /* the gain of each lost piece when it alone is put back on the flood-damaged network (hospital access within 60 minutes, percentage points) */
  function gainsOf() {
    if (SIMC.gain) return SIMC.gain;
    var g = RT.g.U, EQ = RT.EQ, K = RT.K, R = new Int32Array(g.E), gains = new Float64Array(K), j;
    for (j = 0; j < EQ; j++) R[j] = BIG;
    for (j = EQ; j < g.E; j++) R[j] = -1;
    var base = w60Of("U", R, 0, "health");
    for (j = 0; j < K; j++) { R[EQ + j] = 0; gains[j] = w60Of("U", R, 0, "health") - base; R[EQ + j] = -1; }
    return (SIMC.gain = gains);
  }
  /* a repair order as ranks on the union network: the pieces of Q never fail (BIG), the lost piece at position p gets rank K - p, so that restoring n pieces means cut = K - n + 1 */
  function makeRepairRank(method, rng) {
    var K = RT.K, EQ = RT.EQ, rank = new Int32Array(RT.g.U.E), keys = new Float64Array(K), order, j, ld;
    if (method === "repair_random") order = shuffled(K, rng);
    else if (method === "repair_load") { ld = loadsOf("U"); for (j = 0; j < K; j++) keys[j] = -(ld[EQ + j] + rng() * 1e-6); order = argsort(keys, K); }
    else { var gn = gainsOf(); ld = loadsOf("U"); for (j = 0; j < K; j++) keys[j] = -(gn[j] + 1e-9 * ld[EQ + j] + rng() * 1e-12); order = argsort(keys, K); }
    for (j = 0; j < EQ; j++) rank[j] = BIG;
    for (var p = 0; p < K; p++) rank[EQ + order[p]] = K - p;
    return rank;
  }

  /* one draw: the minutes of every village cell and the share within 60 minutes at every step, for both destinations */
  function evalSteps(st, rank, wantBytes) {
    var steps = simOf(st).steps, ns = steps.length, nC = D.cells.length, tot = totalPop();
    var out = { health: new Float32Array(ns), school: new Float32Array(ns) }, by = wantBytes ? { health: new Uint8Array(ns * nC), school: new Uint8Array(ns * nC) } : null;
    for (var idx = 0; idx < ns; idx++) {
      var cut = nCut(st, idx);
      for (var ki = 0; ki < 2; ki++) {
        var k = ki ? "school" : "health", fac = RT.fac[k], w = 0, c, d, t;
        sssp(st, rank, cut, fac.node, fac.leg, null);
        var dist = RT.g[st].dist;
        for (c = 0; c < nC; c++) {
          d = cellTime(dist, c); t = isFinite(d) ? Math.min(Math.ceil(d), 250) : 255;
          if (t <= 60) w += D.cells[c].pop;
          if (by) by[k][idx * nC + c] = t;
        }
        out[k][idx] = 100 * w / tot;
      }
    }
    return { w: out, bytes: by };
  }

  /* Many draws for one or more methods on one network. Work is done in slices of about 30 ms so that the page stays usable; `sync` runs everything at once (tests).
   * job = { st, methods: [...], nFor(method), seed }. The first draw of each method is the example that the map shows; all draws make the mean and the 10-90% band. */
  function runJob(job, onProgress, onDone, sync) {
    var st = job.st, units = [], acc = {}, u = 0, t00 = performance.now(), handle = { cancelled: false, cancel: function () { this.cancelled = true; } };
    job.methods.forEach(function (m) { var n = job.nFor(m); acc[m] = { n: n, w: { health: [], school: [] }, ex: null }; for (var i = 0; i < n; i++) units.push([m, i]); });
    function doUnit(un) {
      var m = un[0], i = un[1], rng = rngOf(methodSeed(job.seed, m, i)), rank = st === "U" ? makeRepairRank(m, rng) : makeRank(st, m, rng), r = evalSteps(st, rank, i === 0);
      acc[m].w.health.push(r.w.health); acc[m].w.school.push(r.w.school);
      if (i === 0) acc[m].ex = { rank: rank, bytes: r.bytes };
    }
    function finish() {
      var ns = simOf(st).steps.length, secs = (performance.now() - t00) / 1000, res = {};
      job.methods.forEach(function (m) {
        var a = acc[m], cur = { n: a.n, seed: job.seed, live: true, secs: secs };
        ["health", "school"].forEach(function (k) {
          var mean = [], p10 = [], p90 = [];
          for (var j = 0; j < ns; j++) {
            var v = [], sum = 0, i;
            for (i = 0; i < a.n; i++) { v.push(a.w[k][i][j]); sum += a.w[k][i][j]; }
            v.sort(function (x, y) { return x - y; });
            mean.push(sum / a.n); p10.push(pctl(v, 0.1)); p90.push(pctl(v, 0.9));
          }
          cur[k] = { mean: mean, p10: p10, p90: p90 };
        });
        if (a.n > 1) {                                                  // the example = the draw whose hospital curve is closest to the median curve (as 06_simulation_pre_event.py)
          var med = [], best = 0, bestD = Infinity, j2, i2;
          for (j2 = 0; j2 < ns; j2++) { var col = []; for (i2 = 0; i2 < a.n; i2++) col.push(a.w.health[i2][j2]); col.sort(function (x, y) { return x - y; }); med.push(pctl(col, 0.5)); }
          for (i2 = 0; i2 < a.n; i2++) { var dd = 0; for (j2 = 0; j2 < ns; j2++) dd += Math.abs(a.w.health[i2][j2] - med[j2]); if (dd < bestD - 1e-9) { bestD = dd; best = i2; } }
          if (best !== 0) {
            var rng2 = rngOf(methodSeed(job.seed, m, best)), rk = st === "U" ? makeRepairRank(m, rng2) : makeRank(st, m, rng2), r2 = evalSteps(st, rk, true);
            a.ex = { rank: rk, bytes: r2.bytes };
          }
          cur.example = best;
        }
        res[m] = { method: { rank: a.ex.rank, _health: a.ex.bytes.health, _school: a.ex.bytes.school }, curves: cur };
      });
      onDone(res);
    }
    function tick() {
      if (handle.cancelled) { onDone(null); return; }
      var t0 = performance.now();
      while (u < units.length && (sync || performance.now() - t0 < 30)) { doUnit(units[u]); u++; }
      if (onProgress) onProgress(u / units.length);
      if (u < units.length) setTimeout(tick, 0); else finish();
    }
    if (sync) tick(); else setTimeout(tick, 0);
    return handle;
  }

  /* ---- the reader's own assumptions ----
   * Two "worlds": the base world holds the published model (week 3-5b assumptions) and is what the story chapters show; the alt world holds the reader's assumptions
   * and is used only in the last chapter. A world is the minutes of every segment, the walking legs, the cells' candidate nodes and every result computed with them. */
  var A0 = { road: 25, track: 12, trail: 4, walk: 4, attach: 0, slope: "flat" }, ASM = null, WORLD = { base: null, alt: null }, CURW = "base";
  function copyA(a) { return { road: +a.road, track: +a.track, trail: +a.trail, walk: +a.walk, attach: +a.attach, slope: a.slope }; }
  function sameA(a, b) { return ["road", "track", "trail", "walk", "attach", "slope"].every(function (k) { return a[k] === b[k]; }); }
  function captureBase() {
    WORLD.base = { t: { P: RT.g.P.t, Q: RT.g.Q.t, U: RT.g.U ? RT.g.U.t : null }, cellLeg: RT.cellLeg, cand: null,
      fac: { health: { leg: RT.fac.health.leg, legAt: RT.fac.health.legAt }, school: { leg: RT.fac.school.leg, legAt: RT.fac.school.legAt } },
      sim: D.sim, simOrig: D.simOrig, simc: SIMC, rbase: RT.base, fl: FL };
    WORLD.base.uncut = { P: uncutW60("P", "health"), Q: uncutW60("Q", "health") };
  }
  function useWorld(name) {
    var w = WORLD[name];
    if (!w || CURW === name) return;
    if (RUNH) RUNH.cancel();                                           // a run belongs to the world it started in
    ["P", "Q", "U"].forEach(function (st) { if (RT.g[st] && w.t[st]) RT.g[st].t = w.t[st]; });
    RT.cellLeg = w.cellLeg; RT.cand = w.cand;
    ["health", "school"].forEach(function (k) { RT.fac[k].leg = w.fac[k].leg; RT.fac[k].legAt = w.fac[k].legAt; });
    D.sim = w.sim; D.simOrig = w.simOrig; SIMC = w.simc; RT.base = w.rbase; FL = w.fl;
    CURW = name;
  }
  function loadAssume(cb) {
    if (ASM) { cb(); return; }
    getJSON("assume").then(function (j) {
      ASM = { cls: { P: b64ToBytes(j.P.cls), Q: b64ToBytes(j.Q.cls) }, sf: { P: f64(j.P.sf), Q: f64(j.Q.sf) }, rmax: j.r_max_m,
        cand: { off: i32(j.cand.off), node: u16(j.cand.node), dist: f32(j.cand.dist) } };
      cb();
    }).catch(function () { $("aStat").textContent = tx().aLoadErr; });
  }
  /* minutes of every segment, walking legs and candidate nodes under assumptions A (same arithmetic as 08_sensitivity.py and 10_river_slope.py) */
  function buildAlt(A) {
    var B = WORLD.base, V = [25 / A.road, 12 / A.track, 4 / A.trail], w = { t: {}, simOrig: {}, simc: {}, rbase: {}, fl: null }, wf = 4 / A.walk;
    ["P", "Q"].forEach(function (st) {
      var t0 = B.t[st], cls = ASM.cls[st], sf = ASM.sf[st], t = new Float64Array(t0.length);
      for (var e = 0; e < t0.length; e++) {
        var c = cls[e], f = A.slope === "all" || (A.slope === "trail" && c === 2) ? sf[e] : 1;   // the slope factor is 1 on bridges
        t[e] = Math.max(t0[e] * V[c] * f, 1e-9);
      }
      w.t[st] = t;
    });
    if (RT.g.U) { var u = new Float64Array(RT.EQ + RT.K); u.set(w.t.Q); RT.goneRows.forEach(function (r, j) { u[RT.EQ + j] = w.t.P[r]; }); w.t.U = u; }
    w.cellLeg = Float64Array.from(B.cellLeg, function (x) { return x * wf; });
    w.fac = {};
    ["health", "school"].forEach(function (k) { w.fac[k] = { leg: Float64Array.from(B.fac[k].leg, function (x) { return x * wf; }), legAt: Float64Array.from(B.fac[k].legAt, function (x) { return x * wf; }) }; });
    w.cand = null;
    if (A.attach > 0) {                                                // the original node first (its own walk), then every original node within the radius
      var ca = ASM.cand, nC = D.cells.length, off = [0], node = [], leg = [];
      for (var c = 0; c < nC; c++) {
        node.push(RT.cellNode[c]); leg.push(w.cellLeg[c]);
        for (var j = ca.off[c]; j < ca.off[c + 1]; j++) if (ca.dist[j] <= A.attach) { node.push(ca.node[j]); leg.push(ca.dist[j] / 1000 / A.walk * 60); }
        off.push(node.length);
      }
      w.cand = { off: Int32Array.from(off), node: Int32Array.from(node), leg: Float64Array.from(leg) };
    }
    var st0 = D.sim.P.steps;
    w.sim = { P: { steps: st0, E: RT.g.P.E, methods: {}, curves: {} }, Q: { steps: st0, E: RT.g.Q.E, methods: {}, curves: {} } };
    if (RT.g.U) w.sim.U = { steps: st0, E: RT.K, methods: {}, curves: {} };
    return w;
  }
  /* in the alt world: the example of every method recalculated with the same cutting order (most-used first gets its own order, the loads change with the times) */
  function altExamples() {
    var B = WORLD.base.sim;
    ["P", "Q"].forEach(function (st) {
      METHODS.forEach(function (m) {
        var rank = m === "important_first" ? makeRank(st, m, rngOf(methodSeed(S.seed, m, 0))) : B[st].methods[m].rank, r = evalSteps(st, rank, true);
        D.sim[st].methods[m] = { rank: rank, _health: r.bytes.health, _school: r.bytes.school };
      });
      if (B[st].methods.manual) { D.sim[st].methods.manual = { rank: Int32Array.from(B[st].methods.manual.rank), _health: new Uint8Array(D.cells.length), _school: new Uint8Array(D.cells.length) }; recomputeManual(st); }
    });
  }
  /* percentages before any cut under assumptions A, for the check against the Python tables (week 7 and 6b) */
  function uncutMetrics(A, cb) {
    loadAssume(function () {
      var back = CURW; useWorld("base");
      WORLD.tmp = sameA(A, A0) ? WORLD.base : buildAlt(A); useWorld("tmp");
      var out = {}, tot = totalPop();
      ["P", "Q"].forEach(function (st) {
        ["health", "school"].forEach(function (k) {
          var fac = RT.fac[k], m = { within_30: 0, within_60: 0, within_120: 0, reachable: 0 };
          sssp(st, new Int32Array(RT.g[st].E), 0, fac.node, fac.leg, null);
          for (var c = 0; c < D.cells.length; c++) {
            var t = cellTime(RT.g[st].dist, c), p = D.cells[c].pop;
            if (t <= 30) m.within_30 += p; if (t <= 60) m.within_60 += p; if (t <= 120) m.within_120 += p; if (isFinite(t)) m.reachable += p;
          }
          Object.keys(m).forEach(function (q) { m[q] = 100 * m[q] / tot; });
          out[st + "|" + k] = m;
        });
      });
      useWorld("base"); delete WORLD.tmp; if (back === "alt") useWorld("alt");
      cb(out);
    });
  }

  /* put a finished run in the place of the stored example of that network and method (the stored ones are kept so that they can be brought back) */
  function storeRun(st, res) {
    Object.keys(res).forEach(function (m) {
      var s0 = D.sim[st];
      if (st !== "U" && !D.simOrig[st + "|" + m]) D.simOrig[st + "|" + m] = { method: s0.methods[m], curves: s0.curves[m] };
      s0.methods[m] = res[m].method; s0.curves[m] = res[m].curves;
    });
  }
  function restoreStored(st, m) {
    var o = D.simOrig[st + "|" + m];
    if (!o) return false;
    D.sim[st].methods[m] = o.method; D.sim[st].curves[m] = o.curves; delete D.simOrig[st + "|" + m];
    return true;
  }
  function liveOf(st, m) { var c = D.sim[st] && D.sim[st].curves[m]; return c && c.live ? c : null; }
  function nDraws(st, m) { var c = D.sim[st] && D.sim[st].curves[m]; return c && c.n ? c.n : D.meta.n_rep; }

  /* pieces cut by hand: a pseudo method "manual" whose rank is -1 for a piece the reader cut and 0 otherwise (the cut limit of step 0 is 0) */
  function ensureManual(st) {
    var s0 = D.sim[st], nC = D.cells.length;
    if (!s0.methods.manual) s0.methods.manual = { rank: new Int32Array(RT.g[st].E), _health: new Uint8Array(nC), _school: new Uint8Array(nC) };
    recomputeManual(st);
  }
  function recomputeManual(st) {
    var m = D.sim[st].methods.manual, nC = D.cells.length;
    ["health", "school"].forEach(function (k) {
      var fac = RT.fac[k], by = m["_" + k], c, d;
      sssp(st, m.rank, 0, fac.node, fac.leg, null);
      for (c = 0; c < nC; c++) { d = cellTime(RT.g[st].dist, c); by[c] = isFinite(d) ? Math.min(Math.ceil(d), 250) : 255; }
    });
  }
  function manualCount(st) { var r = D.sim[st].methods.manual.rank, n = 0; for (var i = 0; i < r.length; i++) if (r[i] < 0) n++; return n; }
  function distSeg(px, py, ax, ay, bx, by) {
    var dx = bx - ax, dy = by - ay, l2 = dx * dx + dy * dy, t = l2 ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / l2)) : 0;
    return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
  }
  /* the segment of a network nearest to a point of the map container, within 10 pixels (or -1) */
  function segmentAt(pt, st) {
    var world = map.project(map.containerPointToLatLng(pt), map.getZoom()), px = scene._project("net" + st, D.net[st].lines), best = -1, bd = 10;
    for (var i = 0; i < px.length; i++) {
      var a = px[i];
      for (var k = 0; k + 3 < a.length; k += 2) { var d = distSeg(world.x, world.y, a[k], a[k + 1], a[k + 2], a[k + 3]); if (d < bd) { bd = d; best = i; } }
    }
    return best;
  }

  /* =========================================================================================================
   * 3. The map: terrain, one canvas layer for rivers + network + village cells, facilities, flood
   * ======================================================================================================= */
  function mercX(lon, scale) { return (lon + 180) / 360 * scale; }
  function mercY(lat, scale) {
    var s = Math.sin(lat * Math.PI / 180);
    return (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * scale;
  }

  var SceneLayer = L.Layer.extend({
    onAdd: function (m) {
      this._map = m;
      this._canvas = L.DomUtil.create("canvas");
      this._canvas.style.pointerEvents = "none";
      m.getPane("scene").appendChild(this._canvas);
      this._proj = {};
      this._queued = false;
      m.on("moveend zoomend resize", this.redraw, this);
      this.redraw();
    },
    onRemove: function (m) { L.DomUtil.remove(this._canvas); m.off("moveend zoomend resize", this.redraw, this); },
    /* draw at the next animation frame (several calls in one frame cost one draw) */
    redraw: function () {
      if (this._queued) return;
      this._queued = true;
      var self = this;
      requestAnimationFrame(function () { self._queued = false; self._draw(); });
    },
    /* a list of lines (flat [x, y, x, y, ...] arrays) projected to world pixels at the current zoom, cached per key and zoom */
    _project: function (key, lines) {
      var z = this._map.getZoom(), k = key + "@" + z;
      if (this._proj[k]) return this._proj[k];
      var scale = 256 * Math.pow(2, z), out = new Array(lines.length);
      for (var i = 0; i < lines.length; i++) {
        var a = lines[i], b = new Float64Array(a.length);
        for (var j = 0; j < a.length; j += 2) { b[j] = mercX(a[j], scale); b[j + 1] = mercY(a[j + 1], scale); }
        out[i] = b;
      }
      Object.keys(this._proj).forEach(function (q) { if (q.split("@")[0] === key) delete this._proj[q]; }, this);
      this._proj[k] = out;
      return out;
    },
    _draw: function () {
      if (!this._map || !D.net) return;
      var m = this._map, size = m.getSize(), pad = 0.35, dpr = Math.min(2, window.devicePixelRatio || 1);
      var w = Math.round(size.x * (1 + 2 * pad)), h = Math.round(size.y * (1 + 2 * pad));
      var c = this._canvas;
      if (c.width !== Math.round(w * dpr) || c.height !== Math.round(h * dpr)) { c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); c.style.width = w + "px"; c.style.height = h + "px"; }
      L.DomUtil.setPosition(c, m.containerPointToLayerPoint([-size.x * pad, -size.y * pad]).round());
      var tl = m.getPixelBounds().min.subtract([size.x * pad, size.y * pad]);
      var ctx = c.getContext("2d");
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);
      this._ox = tl.x; this._oy = tl.y; this._w = w; this._h = h; this._pad = pad;
      var splitC = S.split * size.x + size.x * pad;
      var passes = S.compare ? [{ st: "P", x0: 0, x1: splitC }, { st: "Q", x0: splitC, x1: w }] : [{ st: S.st, x0: 0, x1: w }];
      for (var p = 0; p < passes.length; p++) {
        ctx.save();
        ctx.beginPath(); ctx.rect(passes[p].x0, 0, passes[p].x1 - passes[p].x0, h); ctx.clip();
        this._rivers(ctx);
        this._slides15(ctx);
        this._network(ctx, passes[p].st, S.compare && passes[p].st === "P");
        this._ghost(ctx, passes[p].st);
        this._cells(ctx, passes[p].st);
        this._hotBridges(ctx);
        ctx.restore();
      }
      this._labels(ctx);
      if (S.flash && !REDUCED && performance.now() - S.flash.t0 < FLASH_MS) this.redraw(); else S.flash = null;
    },
    _rivers: function (ctx) {
      if (!D.rivers) return;
      var px = this._project("rivers", D.rivers.lines), ox = this._ox, oy = this._oy;
      ctx.save();
      if (D.terrain) {                                           // the rivers file is wider than the terrain picture: draw only where there is terrain
        var sc = 256 * Math.pow(2, this._map.getZoom()), b = D.terrain.bounds;
        var x0 = mercX(b[0][1], sc) - ox, x1 = mercX(b[1][1], sc) - ox, y0 = mercY(b[1][0], sc) - oy, y1 = mercY(b[0][0], sc) - oy;
        ctx.beginPath(); ctx.rect(x0, y0, x1 - x0, y1 - y0); ctx.clip();
      }
      ctx.lineCap = "round"; ctx.lineJoin = "round";
      ctx.strokeStyle = PAL.river; ctx.lineWidth = 1.2; ctx.beginPath();
      for (var i = 0; i < px.length; i++) {
        var a = px[i];
        ctx.moveTo(a[0] - ox, a[1] - oy);
        for (var k = 2; k < a.length; k += 2) ctx.lineTo(a[k] - ox, a[k + 1] - oy);
      }
      ctx.stroke();
      ctx.restore();
    },
    /* the road segments of one state; cut ones (rank < number cut) are magenta dashes, the ones cut by the last move flash white.
     * Bridges are double lines (a casing under a light core); a cut bridge, or a bridge the flood took away, also gets a crossed circle at its middle. */
    _network: function (ctx, st, showGone) {
      var net = D.net[st];
      if (S.net <= 0.01) return;
      var rank = simOf(st).methods[S.method].rank, cut = nCut(st, S.idx), px = this._project("net" + st, net.lines), ox = this._ox, oy = this._oy;
      var gone = showGone && D.gone ? D.gone : null, hi = S.bridgesHi;
      var fl = S.flash && S.st === st && !S.compare ? S.flash : null, fa = fl ? Math.max(0, 1 - (performance.now() - fl.t0) / FLASH_MS) : 0;
      ctx.lineCap = "round"; ctx.lineJoin = "round";
      var isGone = function (i) { return gone && gone[i]; };
      var groups = [
        // [color, width, dash, glow, test(segment index)] in drawing order; cut segments last
        [PAL.trail, 1.2, null, 0, function (i) { return rank[i] >= cut && net.trail[i] && !net.bridge[i] && !net.restored[i] && !isGone(i); }],
        [PAL.road, 1.9, null, 0, function (i) { return rank[i] >= cut && !net.trail[i] && !net.bridge[i] && !net.restored[i] && !isGone(i); }],
        [PAL.restored, 2.1, null, 0, function (i) { return rank[i] >= cut && net.restored[i] && !net.bridge[i] && !isGone(i); }],
        [PAL.bridgeCase, hi ? 7.4 : 5.6, null, 0, function (i) { return net.bridge[i] && (rank[i] < cut || !isGone(i)); }],
        [PAL.bridge, hi ? 3.4 : 2.4, null, (hi ? 14 : 5) * PAL.glow, function (i) { return rank[i] >= cut && net.bridge[i] && !isGone(i); }],
        [PAL.gone, 2.8, null, 10 * PAL.glow, function (i) { return isGone(i) && rank[i] >= cut; }],
        [PAL.cut, 2.6, [5, 4], 6 * PAL.glow, function (i) { return rank[i] < cut && !net.bridge[i]; }],
        [PAL.cut, 3.2, [6, 4], 9 * PAL.glow, function (i) { return rank[i] < cut && net.bridge[i]; }]
      ];
      ctx.globalAlpha = S.net * (S.hazard ? 0.35 : 1);
      for (var g = 0; g < groups.length; g++) {
        var G = groups[g];
        ctx.strokeStyle = G[0]; ctx.lineWidth = G[1]; ctx.setLineDash(G[2] || []);
        ctx.shadowColor = G[0]; ctx.shadowBlur = G[3];
        ctx.beginPath();
        for (var i = 0; i < px.length; i++) {
          if (!G[4](i)) continue;
          var a = px[i];
          ctx.moveTo(a[0] - ox, a[1] - oy);
          for (var k = 2; k < a.length; k += 2) ctx.lineTo(a[k] - ox, a[k + 1] - oy);
        }
        ctx.stroke();
      }
      ctx.setLineDash([]); ctx.shadowBlur = 0;
      if (S.hazard && HZ && HZ.bits[st]) {                     // where to watch out: the pieces with the chosen phenomenon (all: thicker = more phenomena)
        var hbits = HZ.bits[st], mk = HZ_MASK[S.hz];
        ctx.globalAlpha = S.net; ctx.strokeStyle = PAL.hz; ctx.shadowColor = PAL.hz;
        for (var lv = 1; lv <= 4; lv++) {
          ctx.lineWidth = S.hz === "all" ? [0, 1.6, 2.8, 4, 5.4][lv] : 2.8; ctx.shadowBlur = (S.hz === "all" ? lv * 3 : 6) * PAL.glow; ctx.beginPath();
          for (var hi2 = 0; hi2 < px.length; hi2++) {
            if (!(hbits[hi2] & mk)) continue;
            if ((S.hz === "all" ? hzLevel(hbits[hi2]) : 1) !== lv) continue;
            var ha = px[hi2];
            ctx.moveTo(ha[0] - ox, ha[1] - oy);
            for (var hk = 2; hk < ha.length; hk += 2) ctx.lineTo(ha[hk] - ox, ha[hk + 1] - oy);
          }
          ctx.stroke();
          if (S.hz !== "all") break;
        }
        ctx.shadowBlur = 0; ctx.globalAlpha = S.net;
      }
      var zb = this._map.getZoom(), rb = clamp(3 + 1.3 * (zb - 10), 3, 7.5), self = this;
      for (var m = 0; m < px.length; m++) {                    // crossed circles: cut bridges, and bridges the flood took away
        if (net.bridge[m] && (rank[m] < cut || isGone(m))) self._cross(ctx, px[m], ox, oy, rb);
      }
      if (fl && fa > 0) {                                     // the segments cut by the last move: white-hot, fading to the magenta dashes
        ctx.globalAlpha = fa * S.net; ctx.strokeStyle = PAL.flash; ctx.lineWidth = 5; ctx.shadowColor = PAL.cut; ctx.shadowBlur = 20 * PAL.glow; ctx.beginPath();
        for (var j = 0; j < px.length; j++) {
          if (!(rank[j] >= fl.from && rank[j] < fl.to)) continue;
          var b = px[j];
          ctx.moveTo(b[0] - ox, b[1] - oy);
          for (var q = 2; q < b.length; q += 2) ctx.lineTo(b[q] - ox, b[q + 1] - oy);
        }
        ctx.stroke();
      }
      ctx.globalAlpha = 1; ctx.shadowBlur = 0;
    },
    /* the road bridges of the HOT damage assessment of August 2026: washed out = crossed circle, damaged = "!", intact = small ring.
     * Shown with the flood and in the watch chapter. */
    _hotBridges: function (ctx) {
      if (!HZ || !HZ.bridges || !(S.hazard || (FL && floodWanted()))) return;
      var sc = 256 * Math.pow(2, this._map.getZoom()), r = clamp(3.5 + 1.3 * (this._map.getZoom() - 10), 3.5, 8), ox = this._ox, oy = this._oy;
      ctx.save(); ctx.setLineDash([]); ctx.shadowBlur = 0; ctx.globalAlpha = 1;
      for (var i = 0; i < HZ.bridges.length; i++) {
        var b = HZ.bridges[i], x = mercX(b.lon, sc) - ox, y = mercY(b.lat, sc) - oy, st = b.status.toLowerCase();
        if (x < -20 || y < -20 || x > this._w + 20 || y > this._h + 20) continue;
        if (st.indexOf("washed") >= 0) { this._crossXY(ctx, x, y, r + 1); continue; }
        ctx.fillStyle = PAL.bridgeCase; ctx.strokeStyle = st.indexOf("damag") >= 0 ? PAL.cut : PAL.bridge; ctx.lineWidth = 1.8;
        ctx.beginPath(); ctx.arc(x, y, st.indexOf("damag") >= 0 ? r + 1 : r * 0.7, 0, 6.2832); ctx.fill(); ctx.stroke();
        if (st.indexOf("damag") >= 0) { ctx.fillStyle = PAL.cut; ctx.font = "700 " + Math.round(r * 1.5) + "px system-ui, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText("!", x, y + 0.5); }
      }
      ctx.restore();
    },
    /* the landslides of the 2015 earthquake (outlines, Thapa et al. 2025), shown when that phenomenon is chosen in the watch chapter */
    _slides15: function (ctx) {
      if (!S.hazard || !HZ || S.hz !== "slides15" || !HZ.slides.length) return;
      var sc = 256 * Math.pow(2, this._map.getZoom()), ox = this._ox, oy = this._oy;
      ctx.save(); ctx.setLineDash([]); ctx.shadowBlur = 0; ctx.fillStyle = PAL.hz; ctx.strokeStyle = PAL.hz; ctx.lineWidth = 1;
      for (var i = 0; i < HZ.slides.length; i++) {
        var a = HZ.slides[i];
        ctx.beginPath(); ctx.moveTo(mercX(a[0], sc) - ox, mercY(a[1], sc) - oy);
        for (var k = 2; k < a.length; k += 2) ctx.lineTo(mercX(a[k], sc) - ox, mercY(a[k + 1], sc) - oy);
        ctx.closePath(); ctx.globalAlpha = 0.28 * S.net; ctx.fill(); ctx.globalAlpha = 0.8 * S.net; ctx.stroke();
      }
      ctx.restore();
    },
    _crossXY: function (ctx, x, y, r) {
      var d = r * 0.5;
      ctx.save(); ctx.setLineDash([]); ctx.shadowBlur = 0;
      ctx.fillStyle = PAL.bridgeCase; ctx.strokeStyle = PAL.cut; ctx.lineWidth = Math.max(1.4, r * 0.28);
      ctx.beginPath(); ctx.arc(x, y, r, 0, 6.2832); ctx.fill(); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(x - d, y - d); ctx.lineTo(x + d, y + d); ctx.moveTo(x + d, y - d); ctx.lineTo(x - d, y + d); ctx.stroke();
      ctx.restore();
    },
    /* a crossed circle at the middle of a segment's line (a broken bridge) */
    _cross: function (ctx, a, ox, oy, r) {
      var k = 2 * Math.floor(a.length / 4);
      ctx.save(); ctx.globalAlpha = S.net; this._crossXY(ctx, a[k] - ox, a[k + 1] - oy, r); ctx.restore();
    },
    /* the village cells: 1 km squares, colored by the time to the nearest facility (or by population only, in the first chapters) */
    _cells: function (ctx, st) {
      var z = this._map.getZoom(), scale = 256 * Math.pow(2, z), nC = D.cells.length, ox = this._ox, oy = this._oy;
      var bytes = S.cells === "time" ? bytesOf(st, S.method, S.kind) : null, off = S.idx * nC;
      var cw = scale * CELL_DEG / 360, ch = cw / Math.cos(28.1 * Math.PI / 180), zf = clamp((cw - 26) / 70, 0, 1);
      for (var i = 0; i < nC; i++) {
        var c = D.cells[i], x = mercX(c.lon, scale) - ox, y = mercY(c.lat, scale) - oy;
        var f = 0.5 + 0.5 * Math.min(1, Math.sqrt(c.pop) / 20), ww = Math.max(4.2, cw * (0.92 - 0.1 * zf) * f), hh = Math.max(4.2, ch * (0.92 - 0.1 * zf) * f);
        var cls = bytes ? timeClass(bytes[off + i]) : -1, col = cls < 0 ? (S.cells === "watch" ? PAL.muted : PAL.pop) : PAL.time[cls];
        if (x < -20 || y < -20 || x > this._w + 20 || y > this._h + 20) continue;
        if (cls === 5) {                                       // no path: a hollow ring, so that these cells do not dominate the map
          ctx.shadowBlur = 0; ctx.fillStyle = col; ctx.strokeStyle = col; ctx.lineWidth = 1.4;
          ctx.beginPath(); rrect(ctx, x - ww / 2, y - hh / 2, ww, hh, 2); ctx.globalAlpha = 0.12; ctx.fill(); ctx.globalAlpha = 1; ctx.stroke();
        } else {
          // zoomed in, the squares become see-through with an outline, so that the roads and the terrain below stay visible
          ctx.shadowColor = col; ctx.shadowBlur = Math.min(11, ww * 0.9) * (1 - 0.7 * zf) * PAL.glow;
          ctx.fillStyle = col; ctx.globalAlpha = (c.pop < 1 ? 0.4 : 0.94) * (1 - 0.66 * zf);
          ctx.beginPath(); rrect(ctx, x - ww / 2, y - hh / 2, ww, hh, 2 + 4 * zf); ctx.fill();
          if (zf > 0.1) { ctx.shadowBlur = 0; ctx.globalAlpha = 0.9 * Math.min(1, zf * 2); ctx.strokeStyle = col; ctx.lineWidth = 1.6; ctx.stroke(); }
          ctx.globalAlpha = 1; ctx.shadowBlur = 0;
        }
        if (S.cells === "watch" && HZ && HZ.exp && HZ.exp[i]) {  // its fastest way to a hospital crosses a piece with the chosen phenomenon
          ctx.strokeStyle = PAL.hz; ctx.lineWidth = 2; ctx.shadowColor = PAL.hz; ctx.shadowBlur = 6 * PAL.glow; ctx.beginPath(); rrect(ctx, x - ww / 2 - 3, y - hh / 2 - 3, ww + 6, hh + 6, 3); ctx.stroke(); ctx.shadowBlur = 0;
        }
        if (FL && bytes && floodWanted()) {                     // flood marks: blue ring = the cell lies inside the flood extent; magenta ring = it fell out of the 60-minute range because of the flood
          var inF = FL.insideSet[i], lostF = (st === "Q" || st === "U") && FL.lost[S.kind].set[i];
          if (inF) { ctx.strokeStyle = PAL.inFlood; ctx.lineWidth = 1.8; ctx.beginPath(); rrect(ctx, x - ww / 2 - 2.5, y - hh / 2 - 2.5, ww + 5, hh + 5, 3); ctx.stroke(); }
          if (lostF) { ctx.strokeStyle = PAL.lost; ctx.lineWidth = 2.2; ctx.shadowColor = PAL.lost; ctx.shadowBlur = 8 * PAL.glow; ctx.beginPath(); rrect(ctx, x - ww / 2 - 4.5, y - hh / 2 - 4.5, ww + 9, hh + 9, 4); ctx.stroke(); ctx.shadowBlur = 0; }
        }
      }
    },
    /* on the post-flood map the pieces that the flood took away stay visible as a faint dotted magenta trace, bridges with a crossed circle */
    _ghost: function (ctx, st) {
      if (st !== "Q" || S.compare || !D.gone || S.net <= 0.01 || !floodWanted()) return;
      var px = this._project("netP", D.net.P.lines), ox = this._ox, oy = this._oy;
      ctx.save(); ctx.globalAlpha = 0.75 * S.net; ctx.strokeStyle = PAL.gone; ctx.lineWidth = 2; ctx.setLineDash([2, 5]); ctx.lineCap = "round"; ctx.beginPath();
      for (var i = 0; i < px.length; i++) {
        if (!D.gone[i]) continue;
        var a = px[i];
        ctx.moveTo(a[0] - ox, a[1] - oy);
        for (var k = 2; k < a.length; k += 2) ctx.lineTo(a[k] - ox, a[k + 1] - oy);
      }
      ctx.stroke(); ctx.restore();
      var rb = clamp(3 + 1.3 * (this._map.getZoom() - 10), 3, 7.5);
      for (var j = 0; j < px.length; j++) if (D.gone[j] && D.net.P.bridge[j]) this._cross(ctx, px[j], ox, oy, rb);
    },
    /* the names of the four municipalities, so that "Uttargaya" or "Gosaikunda" in the text can be found on the map */
    _labels: function (ctx) {
      if (S.net < 0.5 || !D.muniPos) return;
      var scale = 256 * Math.pow(2, this._map.getZoom()), ox = this._ox, oy = this._oy;
      ctx.save(); ctx.font = "700 " + (MOBILE ? 11 : 12.5) + "px -apple-system, \"Segoe UI\", \"Noto Sans KR\", sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.lineJoin = "round";
      Object.keys(D.muniPos).forEach(function (name) {
        var q = D.muniPos[name], x = mercX(q.lon, scale) - ox, y = mercY(q.lat, scale) - oy, txt = muniLabel(name).toUpperCase();
        ctx.lineWidth = 4; ctx.strokeStyle = PAL.bg; ctx.globalAlpha = 0.85; ctx.strokeText(txt, x, y);
        ctx.globalAlpha = 0.92; ctx.fillStyle = PAL.strong; ctx.fillText(txt, x, y);
      });
      ctx.restore();
    },
    /* the cell under a point of the map container (or -1) */
    cellAt: function (pt) {
      var best = -1, bd = 1e9, z = this._map.getZoom(), cw = 256 * Math.pow(2, z) * CELL_DEG / 360;
      var rad = Math.max(8, cw * 0.65);
      for (var i = 0; i < D.cells.length; i++) {
        var q = this._map.latLngToContainerPoint([D.cells[i].lat, D.cells[i].lon]), d = Math.hypot(q.x - pt.x, q.y - pt.y);
        if (d < rad && d < bd) { bd = d; best = i; }
      }
      return best;
    }
  });

  function rrect(ctx, x, y, w, h, r) {
    if (ctx.roundRect) { ctx.roundRect(x, y, w, h, r); return; }
    ctx.rect(x, y, w, h);
  }

  /* The route of the selected village on its own canvas (so that the marching dashes do not redraw the whole network). */
  var RouteLayer = L.Layer.extend({
    onAdd: function (m) {
      this._map = m; this._looping = false; this._queued = false;
      this._canvas = L.DomUtil.create("canvas");
      this._canvas.style.pointerEvents = "none";
      m.getPane("route").appendChild(this._canvas);
      m.on("moveend zoomend resize", this.redraw, this);
      this.redraw();
    },
    onRemove: function (m) { L.DomUtil.remove(this._canvas); m.off("moveend zoomend resize", this.redraw, this); },
    redraw: function () {
      if (this._queued || this._looping) return;
      this._queued = true;
      var self = this;
      requestAnimationFrame(function () { self._queued = false; self._draw(); });
    },
    _draw: function () {
      var m = this._map, size = m.getSize(), pad = 0.35, dpr = Math.min(2, window.devicePixelRatio || 1);
      var w = Math.round(size.x * (1 + 2 * pad)), h = Math.round(size.y * (1 + 2 * pad)), c = this._canvas;
      if (c.width !== Math.round(w * dpr) || c.height !== Math.round(h * dpr)) { c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); c.style.width = w + "px"; c.style.height = h + "px"; }
      L.DomUtil.setPosition(c, m.containerPointToLayerPoint([-size.x * pad, -size.y * pad]).round());
      var ctx = c.getContext("2d");
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, w, h);
      var routes = S.routes;
      if (!routes || S.sel === null || S.cells !== "time") { this._looping = false; return; }
      var tl = m.getPixelBounds().min.subtract([size.x * pad, size.y * pad]), scale = 256 * Math.pow(2, m.getZoom()), ox = tl.x, oy = tl.y;
      var X = function (lon) { return mercX(lon, scale) - ox; }, Y = function (lat) { return mercY(lat, scale) - oy; };
      var now = performance.now(), splitC = S.split * size.x + size.x * pad, cell = D.cells[S.sel];
      var cx = X(cell.lon), cy = Y(cell.lat);
      var states = Object.keys(routes);
      for (var si = 0; si < states.length; si++) {
        var st = states[si], r = routes[st], net = D.net[st], g = RT.g[st];
        ctx.save();
        if (S.compare) { ctx.beginPath(); if (st === "P") ctx.rect(0, 0, splitC, h); else ctx.rect(splitC, 0, w - splitC, h); ctx.clip(); }
        var path = function (rt) {                               // the route as one continuous list of points, oriented along the walk
          var pts = [[cx, cy]], xy = RT.xy, k, j, L0, ptsE;
          pts.push([X(xy[2 * rt.start]), Y(xy[2 * rt.start + 1])]);
          for (k = 0; k < rt.edges.length; k++) {
            L0 = net.lines[rt.edges[k]]; ptsE = [];
            for (j = 0; j < L0.length; j += 2) ptsE.push([X(L0[j]), Y(L0[j + 1])]);
            if (g.b[rt.edges[k]] !== rt.nodes[k]) ptsE.reverse();   // the first point of a line is its node b
            for (j = 0; j < ptsE.length; j++) pts.push(ptsE[j]);
          }
          pts.push([X(xy[2 * rt.end]), Y(xy[2 * rt.end + 1])]);
          var f = D.fac[rt.fi]; pts.push([X(f.lon), Y(f.lat)]);
          return pts;
        };
        var stroke = function (pts, from, to) { ctx.beginPath(); ctx.moveTo(pts[from][0], pts[from][1]); for (var i = from + 1; i <= to; i++) ctx.lineTo(pts[i][0], pts[i][1]); ctx.stroke(); };
        ctx.lineCap = "round"; ctx.lineJoin = "round";
        if (!S.compare && r.before && (!r.now || r.before.edges.join() !== r.now.edges.join())) {   // the route before the cut, faint, so that a detour can be seen
          var gp = path(r.before);
          ctx.strokeStyle = PAL.ghost; ctx.lineWidth = 2; ctx.setLineDash([2, 5]); stroke(gp, 1, gp.length - 2); ctx.setLineDash([]);
        }
        if (r.now) {
          var pts = path(r.now), last = pts.length - 1;
          ctx.strokeStyle = PAL.routeHalo; ctx.lineWidth = 11; ctx.shadowColor = PAL.accent; ctx.shadowBlur = 20 * PAL.glow; stroke(pts, 1, last - 1); ctx.shadowBlur = 0;
          ctx.strokeStyle = PAL.route; ctx.lineWidth = 3.6; ctx.setLineDash([12, 8]); ctx.lineDashOffset = REDUCED ? 0 : -(now / 45) % 18; stroke(pts, 1, last - 1);
          ctx.setLineDash([2, 3]); ctx.lineDashOffset = 0; ctx.lineWidth = 2; ctx.strokeStyle = PAL.routeLeg; stroke(pts, 0, 1); stroke(pts, last - 1, last); ctx.setLineDash([]);
          var f = pts[last], pr = REDUCED ? 0 : (Math.sin(now / 280) + 1) / 2;       // the destination: a ring that pulses
          ctx.strokeStyle = PAL.accent; ctx.lineWidth = 2.2; ctx.shadowColor = PAL.accent; ctx.shadowBlur = 12 * PAL.glow;
          ctx.beginPath(); ctx.arc(f[0], f[1], 15 + 4 * pr, 0, 6.2832); ctx.stroke(); ctx.shadowBlur = 0;
        }
        ctx.restore();
      }
      // the selected cell: a ring (in the "no path" color when no path is left in the current state of a single map)
      var none = !S.compare && !routes[S.st].now, cw = scale * CELL_DEG / 360;
      ctx.strokeStyle = none ? PAL.time[5] : PAL.ring; ctx.lineWidth = 2; ctx.shadowColor = ctx.strokeStyle; ctx.shadowBlur = 10 * PAL.glow;
      var sz = Math.max(8, cw * 0.92 + 5);
      ctx.beginPath(); rrect(ctx, cx - sz / 2, cy - sz / 2, sz, sz, 3); ctx.stroke(); ctx.shadowBlur = 0;
      if (!REDUCED) { this._looping = true; var self = this; requestAnimationFrame(function () { self._looping = false; self._draw(); }); } else this._looping = false;
    }
  });

  function cellTip(i, st) {
    var T = tx(), c = D.cells[i], t = bytesOf(st, S.method, S.kind)[S.idx * D.cells.length + i];
    var cn = cellName(i);
    return (cn ? "<b>" + cn + "</b><br>" : "") + muniLabel(c.muni) + " · " + thousands(c.pop) + " " + T.tipPeople + "<br>" +
      (S.cells === "pop" ? "" : (t === 255 ? T.tipNoPath : T.tipMin(t) + " " + (S.lang === "ko" ? T.kindName[S.kind] + T.tipTo : T.tipTo + " " + T.kindName[S.kind])));
  }

  /* the area of the map that is not covered by a card: the study area is fitted into it */
  function fitAll() {
    var W = window.innerWidth, H = window.innerHeight;
    var col = MOBILE ? 0 : Math.min(430, 0.38 * W) + 0.05 * W + 24;
    var tl = MOBILE ? [10, 122] : [col, 74], br = MOBILE ? [10, Math.round(H * 0.47) + 6] : [36, 28];
    map.fitBounds(D.boundaryLayer.getBounds(), { paddingTopLeft: tl, paddingBottomRight: br, animate: false });
  }

  function terrainFile() { return THEME === "light" && D.terrain.file_light ? D.terrain.file_light : D.terrain.file; }

  /* Zooming with the mouse wheel. The page scrolls the story with the wheel, so a plain wheel turn over the map scrolls the page; Ctrl or ⌘ with the wheel
   * (and a trackpad pinch, which browsers send as Ctrl + wheel) zooms the map around the pointer. The magnifier button under the zoom buttons lets the plain wheel zoom too. */
  function initWheelZoom() {
    var acc = 0, pend = null, el = map.getContainer();
    el.addEventListener("wheel", function (e) {
      if (!(e.ctrlKey || e.metaKey || S.wheel)) return;
      e.preventDefault();
      acc -= e.deltaY * (e.deltaMode === 1 ? 0.15 : 0.0045);          // lines (Firefox) or pixels
      pend = map.mouseEventToContainerPoint(e);
      if (Math.abs(acc) < 0.25) return;
      var step = Math.round(acc / 0.25) * 0.25, z = clamp(map.getZoom() + step, map.getMinZoom(), map.getMaxZoom());
      acc -= step;
      if (z !== map.getZoom()) map.setZoomAround(pend, z, { animate: false });
    }, { passive: false });
  }
  function syncWheelBtn() {
    if (!D.wheelBtn) return;
    var T = tx();
    D.wheelBtn.setAttribute("aria-pressed", String(!!S.wheel)); D.wheelBtn.classList.toggle("on", !!S.wheel);
    D.wheelBtn.title = S.wheel ? T.wheelOn : T.wheelOff; D.wheelBtn.setAttribute("aria-label", D.wheelBtn.title);
  }

  function buildMap() {
    map = L.map("map", {
      zoomControl: false, zoomAnimation: false, zoomSnap: 0.25, zoomDelta: 0.5, minZoom: 8, maxZoom: 16,
      scrollWheelZoom: false, dragging: !MOBILE, touchZoom: !MOBILE, doubleClickZoom: !MOBILE, boxZoom: !MOBILE, keyboard: false
    });
    if (!MOBILE) {
      L.control.scale({ position: "bottomleft", imperial: false, maxWidth: 110 }).addTo(map);
      L.control.zoom({ position: "bottomleft" }).addTo(map);
      var Home = L.Control.extend({
        options: { position: "bottomleft" },
        onAdd: function () {
          var box = L.DomUtil.create("div", "leaflet-bar"), a = L.DomUtil.create("a", "home-btn", box);
          a.href = "#"; a.setAttribute("role", "button"); a.textContent = "⌂"; D.homeBtn = a;
          L.DomEvent.on(a, "click", function (e) { L.DomEvent.preventDefault(e); if (S.sel !== null) clearSel(); fitAll(); });
          var w = L.DomUtil.create("a", "wheel-btn", box);               // mouse-wheel zoom on/off (Ctrl/⌘ + wheel and trackpad pinch always zoom)
          w.href = "#"; w.setAttribute("role", "button"); w.setAttribute("aria-pressed", "false"); D.wheelBtn = w;
          w.innerHTML = "<svg viewBox=\"0 0 16 16\" width=\"15\" height=\"15\" aria-hidden=\"true\"><circle cx=\"6.5\" cy=\"6.5\" r=\"4.6\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.6\"/><path d=\"M10 10l4 4M4.6 6.5h3.8M6.5 4.6v3.8\" stroke=\"currentColor\" stroke-width=\"1.6\" stroke-linecap=\"round\"/></svg>";
          L.DomEvent.on(w, "click", function (e) { L.DomEvent.preventDefault(e); S.wheel = !S.wheel; syncWheelBtn(); });
          L.DomEvent.disableClickPropagation(box);
          return box;
        }
      });
      new Home().addTo(map);
    }
    initWheelZoom();
    map.createPane("flood").style.zIndex = 410;
    map.createPane("scene").style.zIndex = 420;
    map.createPane("route").style.zIndex = 430;
    map.getPane("route").style.pointerEvents = "none";
    map.getPane("flood").style.pointerEvents = "none";

    var base = {};
    if (D.terrain) {
      D.terrainOverlay = L.imageOverlay("data/" + terrainFile(), D.terrain.bounds, { className: "terrain", interactive: false, attribution: "Terrain: <a href=\"https://registry.opendata.aws/terrain-tiles/\">AWS Terrain Tiles</a>" });
      base.terrain = L.layerGroup([D.terrainOverlay]);
    }
    base.osm = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "&copy; OpenStreetMap contributors" });
    base.esri = L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", { maxZoom: 18, attribution: "Tiles &copy; Esri — Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community" });
    var allowed = window.BP_BASEMAPS;                          // a host that blocks other sites' tiles can restrict the choice, e.g. ["terrain"]
    if (allowed) Object.keys(base).forEach(function (k) { if (allowed.indexOf(k) < 0) delete base[k]; });
    D.baseLayers = base;
    (base.terrain || base.osm || base.esri).addTo(map);

    D.boundaryLayer = L.geoJSON(D.boundary, { pane: "flood", style: { color: PAL.accent, weight: 1.5, opacity: 0.5, dashArray: "6 6", fill: false }, interactive: false }).addTo(map);
    D.floodHalo = L.geoJSON(D.flood, { pane: "flood", style: { color: PAL.flood, weight: 16, opacity: 0.4, fill: false, lineCap: "round", className: "flood-halo" }, interactive: false });
    D.floodMain = L.geoJSON(D.flood, { pane: "flood", style: { color: PAL.flood, weight: 2.6, opacity: 1, fillColor: PAL.floodFill, fillOpacity: 0.85, className: "flood-main" }, interactive: false });
    floodLayer = L.layerGroup([D.floodHalo, D.floodMain]);
    scene = new SceneLayer().addTo(map);
    routeLayer = new RouteLayer().addTo(map);

    D.hospLabels = [];
    D.syncLabels = function () { var on = map.getZoom() >= 11.5; D.hospLabels.forEach(function (mk) { var t = mk.getTooltip(); if (t) t.setOpacity(on ? 1 : 0); }); };
    map.on("zoomend", D.syncLabels);
    ["health", "school"].forEach(function (k) {
      var g = L.layerGroup();
      D.fac.filter(function (f) { return f.kind === k; }).forEach(function (f) {
        var icon = L.divIcon({ className: "", html: "<div class=\"" + (k === "health" ? "hosp-icon\">+" : "school-icon\">") + "</div>", iconSize: k === "health" ? [24, 24] : [8, 8] });
        var mk = L.marker([f.lat, f.lon], { icon: icon, keyboard: false, zIndexOffset: k === "health" ? 500 : 0 });
        if (k === "health" && f.name) { mk.bindTooltip(f.name, { permanent: true, direction: "top", offset: [0, -14], className: "fac-label", opacity: 0 }); D.hospLabels.push(mk); }
        else { var fi0 = D.fac.indexOf(f); mk.bindTooltip(function () { return facName(fi0); }, { direction: "top" }); }
        mk.addTo(g);
      });
      facGroups[k] = g;
    });
    bridgeGroup = L.layerGroup();
    D.bridges.forEach(function (b) {
      L.marker([b.lat, b.lon], { icon: L.divIcon({ className: "", html: "<div class=\"bridge-icon\"></div>", iconSize: [13, 13] }), keyboard: false }).bindTooltip(b.name, { direction: "top" }).addTo(bridgeGroup);
    });

    // a cell under the pointer shows its details (hover on a computer, tap on a phone)
    hoverTip = L.tooltip({ direction: "top", offset: [0, -6], permanent: false, className: "celltip" });
    var show = function (e) {
      var i = scene.cellAt(e.containerPoint);
      if (i < 0) { map.closeTooltip(hoverTip); map.getContainer().style.cursor = ""; return; }
      var st = S.compare && e.containerPoint.x >= S.split * map.getSize().x ? "Q" : S.compare ? "P" : S.st;
      hoverTip.setLatLng([D.cells[i].lat, D.cells[i].lon]).setContent(cellTip(i, st)); map.openTooltip(hoverTip);
      map.getContainer().style.cursor = S.inLab && S.tab === "manual" && S.click === "cut" ? "" : "pointer";
    };
    map.on("mousemove", show);
    map.on("click", function (e) {
      if (S.inLab && S.tab === "manual" && S.click === "cut") {          // cutting by hand: the piece under the pointer is cut, or put back if it was cut
        var seg = segmentAt(e.containerPoint, S.st);
        if (seg >= 0) { labTouched = true; manualEdit(function (r) { r[seg] = r[seg] < 0 ? 0 : -1; }); }
        return;
      }
      show(e); var i = scene.cellAt(e.containerPoint); if (i >= 0 && RT && S.cells === "time") selectCell(i);
    });
    map.on("mouseout", function () { map.closeTooltip(hoverTip); });
    fitAll();
  }

  function buildLayerControl() {
    var T = tx();
    if (layersControl) map.removeControl(layersControl);
    var base = {}, over = {};
    Object.keys(D.baseLayers).forEach(function (k) { base[T.bases[k]] = D.baseLayers[k]; });
    over[T.overlays.bridges] = bridgeGroup;
    layersControl = L.control.layers(base, over, { collapsed: true, position: "bottomleft" }).addTo(map);
  }

  function syncOverlays() {
    ["health", "school"].forEach(function (k) {
      var want = S.fac && k === S.kind;
      if (want && !map.hasLayer(facGroups[k])) facGroups[k].addTo(map);
      if (!want && map.hasLayer(facGroups[k])) map.removeLayer(facGroups[k]);
    });
    var wantB = S.fac;
    if (wantB && !map.hasLayer(bridgeGroup)) bridgeGroup.addTo(map);
    if (!wantB && map.hasLayer(bridgeGroup)) map.removeLayer(bridgeGroup);
    var wantF = floodWanted();
    if (wantF && !map.hasLayer(floodLayer)) floodLayer.addTo(map);
    if (!wantF && map.hasLayer(floodLayer)) map.removeLayer(floodLayer);
    if (D.syncLabels) D.syncLabels();
  }

  /* =========================================================================================================
   * 4. Scenes, scroll, HUD
   * ======================================================================================================= */
  var tweenRaf = null;
  function tweenNet(to) {
    S.netTarget = to;
    if (REDUCED) { S.net = to; scene.redraw(); return; }
    var from = S.net, t0 = performance.now();
    cancelAnimationFrame(tweenRaf);
    (function step(now) {
      var k = clamp((now - t0) / 600, 0, 1);
      S.net = from + (to - from) * k; scene.redraw();
      if (k < 1) tweenRaf = requestAnimationFrame(step);
    })(t0);
  }

  function setIdx(i, fromScroll) {
    var max = D.sim[S.st].steps.length - 1;
    var ni = clamp(i, 0, max);
    if (ni === S.idx) return;
    var c0 = nCut(S.st, S.idx), c1 = nCut(S.st, ni);
    if (!REDUCED) {
      if (S.st === "U") { if (ni > S.idx && c0 > c1 && c0 - c1 < 900) S.flash = { from: c1, to: c0, t0: performance.now() }; }      // the pieces put back by this move
      else if (ni > S.idx && c1 > c0 && c1 - c0 < 900) S.flash = { from: c0, to: c1, t0: performance.now() };
    }
    S.idx = ni;
    var sl = $("cut"); if (sl) sl.value = ni;
    update();
  }

  /* the lab keeps the reader's own settings while other chapters are shown in between */
  var LABSAVE = null;
  function saveLab() { LABSAVE = { st: S.st, method: S.method, kind: S.kind, idx: S.idx, compare: S.compare, tab: S.tab, rmethod: S.rmethod, click: S.click, split: S.split }; }

  /* make the scene of a chapter current */
  function applyScene(sc) {
    var keep = sc.lab && labTouched;
    S.inLab = !!sc.lab;
    if (RT) useWorld(sc.lab && WORLD.alt ? "alt" : "base");
    var s = {};
    Object.keys(DEFAULT).forEach(function (k) { s[k] = sc[k] !== undefined ? sc[k] : DEFAULT[k]; });
    if (sc.lab) {                                      // the last chapter starts like chapter 3 and then follows the user's own choices
      s.st = "P"; s.method = "random"; s.kind = "health"; s.idx = 0; s.compare = false; s.hud = true; s.cells = "time";
    }
    if (!keep) { S.st = s.st; S.method = s.method; S.kind = s.kind; S.idx = s.idx; S.compare = s.compare; S.tab = "cut"; }
    if (keep && LABSAVE) Object.keys(LABSAVE).forEach(function (k) { S[k] = LABSAVE[k]; });
    S.cells = s.cells; S.fac = s.fac; S.hud = s.hud; S.flood = s.flood; S.bridgesHi = s.bridgesHi; S.hazard = s.hazard;
    if (S.hazard) updateWatch();
    if (sc.lab && keep) { S.hud = !S.compare; S.cells = "time"; }
    S.flash = null;
    tweenNet(s.net);
    if (sc.split) S.split = 0.9;
    $("compare").hidden = !S.compare;
    if (sc.lab) syncLabControls();
    syncOverlays();
    update();
    if (sc.lab) resumeAlt();
  }

  function setProgress(sc, p) {
    if (sc.prog) { setIdx(Math.round(sc.prog[0] + (sc.prog[1] - sc.prog[0]) * p), true); }
    if (sc.split) { S.split = 0.9 - 0.8 * p; updateCompare(); scene.redraw(); }
  }

  function evalScroll() {
    if (!chapEls.length) return;
    var vh = window.innerHeight, mid = vh * 0.5, found = -1;
    for (var i = 0; i < chapEls.length; i++) {
      var r = chapEls[i].getBoundingClientRect();
      if (r.top <= mid && r.bottom > mid) { found = i; break; }
    }
    if (found < 0) {
      var first = chapEls[0].getBoundingClientRect();
      if (first.top > mid) found = 0; else return;     // past the end of the story: leave the last scene as it is
    }
    if (found !== activeCh) {
      activeCh = found;
      chapEls.forEach(function (e, k) { e.classList.toggle("active", k === found); });
      applyScene(CHAPTERS[found].scene);
    }
    var sc = CHAPTERS[found].scene;
    if (sc.prog || sc.split) {
      var rr = chapEls[found].getBoundingClientRect();
      setProgress(sc, clamp(-rr.top / Math.max(1, rr.height - vh), 0, 1));
    }
    $("scrollhint").classList.toggle("gone", window.scrollY > 40);
  }
  function onScroll() {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(function () { ticking = false; evalScroll(); });
  }

  /* ---- the number in the HUD counts up/down ---- */
  var bigVal = null, bigRaf = null;
  function setBig(v) {
    var el = $("hudBig");
    var paint = function (x) { el.innerHTML = n1(x) + "<small>%</small>"; };
    if (bigVal === null || REDUCED) { bigVal = v; paint(v); return; }
    var from = bigVal, t0 = performance.now();
    cancelAnimationFrame(bigRaf);
    (function step(now) {
      var k = clamp((now - t0) / 350, 0, 1), e = 1 - Math.pow(1 - k, 3);
      bigVal = from + (v - from) * e; paint(bigVal);
      if (k < 1) bigRaf = requestAnimationFrame(step);
    })(t0);
  }

  /* ---- the small curve in the HUD ---- */
  function drawSpark(now) {
    var cv = $("spark"), dpr = Math.min(2, window.devicePixelRatio || 1), W = 240, H = 75;
    if (cv.width !== W * dpr) { cv.width = W * dpr; cv.height = H * dpr; }
    var ctx = cv.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    var isU = S.st === "U", s = simOf(S.st), cur = s.curves[S.method][S.kind], steps = s.steps, XM = isU ? 100 : 60, L0 = 26, R0 = 6, T0 = 6, B0 = 16;
    var yr = isU ? yRangeU() : { lo: 0, hi: 100 }, yMid = (yr.lo + yr.hi) / 2;
    var X = function (v) { return L0 + (W - L0 - R0) * Math.min(v, XM) / XM; }, Y = function (v) { return T0 + (H - T0 - B0) * (1 - (v - yr.lo) / (yr.hi - yr.lo)); };
    ctx.font = "10px system-ui, sans-serif"; ctx.fillStyle = PAL.muted; ctx.textAlign = "right";
    [yr.lo, yMid, yr.hi].forEach(function (v) { ctx.fillText(String(Math.round(v)), L0 - 4, Y(v) + 3); });
    (isU ? [0, 50, 100] : [0, 20, 40, 60]).forEach(function (v) { ctx.textAlign = v === 0 ? "left" : v === XM ? "right" : "center"; ctx.fillText(v + "%", X(v), H - 3); });
    ctx.strokeStyle = PAL.line; ctx.lineWidth = 1; ctx.beginPath();
    [yr.lo, yMid, yr.hi].forEach(function (v) { ctx.moveTo(L0, Y(v)); ctx.lineTo(W - R0, Y(v)); }); ctx.stroke();
    var upto = 0; while (upto < steps.length && steps[upto] <= XM) upto++;
    if (!isU) { var tw = tipWindow(cur.mean, steps); ctx.fillStyle = PAL.amber; ctx.globalAlpha = 0.14; ctx.fillRect(X(tw.a), T0, X(tw.b) - X(tw.a), H - T0 - B0); ctx.globalAlpha = 1; }
    ctx.fillStyle = PAL.band; ctx.beginPath();
    for (var i = 0; i < upto; i++) ctx.lineTo(X(steps[i]), Y(cur.p90[i]));
    for (var j = upto - 1; j >= 0; j--) ctx.lineTo(X(steps[j]), Y(cur.p10[j]));
    ctx.closePath(); ctx.fill();
    var half = isU ? uncutW60("P", S.kind) : cur.mean[0] / 2;       // the half-point, or the pre-flood level that the repairs aim at
    ctx.setLineDash([3, 3]); ctx.strokeStyle = isU ? PAL.accent : PAL.amber; ctx.beginPath(); ctx.moveTo(L0, Y(half)); ctx.lineTo(W - R0, Y(half)); ctx.stroke(); ctx.setLineDash([]);
    ctx.strokeStyle = PAL.accent; ctx.lineWidth = 2; ctx.shadowColor = PAL.accent; ctx.shadowBlur = 6 * PAL.glow; ctx.beginPath();
    for (var k = 0; k < upto; k++) { if (k === 0) ctx.moveTo(X(steps[k]), Y(cur.mean[k])); else ctx.lineTo(X(steps[k]), Y(cur.mean[k])); }
    ctx.stroke(); ctx.shadowBlur = 0;
    var cx = X(steps[S.idx]);
    ctx.globalAlpha = 0.6; ctx.strokeStyle = PAL.strong; ctx.lineWidth = 1; ctx.setLineDash([2, 3]); ctx.beginPath(); ctx.moveTo(cx, T0); ctx.lineTo(cx, H - B0); ctx.stroke(); ctx.setLineDash([]); ctx.globalAlpha = 1;
    var fp = floodPoint(S.kind);
    if (fp.length) { var fx = X(fp[0].x), fy = Y(fp[0].y); ctx.fillStyle = PAL.flood; ctx.beginPath(); ctx.moveTo(fx, fy - 4.5); ctx.lineTo(fx + 4.5, fy); ctx.lineTo(fx, fy + 4.5); ctx.lineTo(fx - 4.5, fy); ctx.closePath(); ctx.fill(); }
    ctx.fillStyle = PAL.strong; ctx.shadowColor = PAL.accent; ctx.shadowBlur = 10 * PAL.glow; ctx.beginPath(); ctx.arc(cx, Y(now), 3.6, 0, 6.2832); ctx.fill(); ctx.shadowBlur = 0;
  }

  function updateHud() {
    var T = tx(), hud = $("hud"), isU = S.st === "U", man = S.method === "manual";
    var on = S.hud && !S.compare;
    hud.classList.toggle("on", on);
    var now = compute(S.st, S.method, S.kind, S.idx), base = compute(S.st, man ? "random" : S.method, S.kind, 0), idx = S.idx;
    var cc = simOf(S.st).curves[S.method], cur = cc ? cc[S.kind] : null;                 // no curves for the pieces cut by hand
    $("hudLabel").textContent = T.hudLabel(T.kindName[S.kind]);
    setBig(now.w60);
    var ratio = base.w60 > 0 ? now.w60 / base.w60 : 1;
    $("hudBig").className = "hud-big" + (isU ? "" : ratio <= 0.5 ? " bad" : ratio <= 0.72 ? " warn" : "");
    var d = base.w60 - now.w60, dl = $("hudDelta");
    if (isU) {
      var up = now.w60 - base.w60;
      dl.className = "hud-delta" + (up > 0.05 ? " up" : "");
      dl.textContent = idx === 0 ? T.deltaZeroU : up > 0.05 ? T.deltaUp(up) : T.deltaSameU;
    } else {
      var cutAny = man ? manualCount(S.st) > 0 : idx > 0;
      dl.className = "hud-delta" + (cutAny && d > 0.05 ? " down" : "");
      dl.textContent = !cutAny ? T.deltaZero : d > 0.05 ? T.deltaDown(d) : T.deltaSame;
    }
    $("hudMean").hidden = !cur; $("spark").hidden = !cur;
    var nrm = now.w60, del = Math.max(0, now.reach - now.w60), iso = Math.max(0, 100 - now.reach);
    $("hudCls").innerHTML = "<div class=\"c3bar\"><i style=\"width:" + nrm + "%;background:var(--t1)\"></i><i style=\"width:" + del + "%;background:var(--t4)\"></i><i style=\"width:" + iso + "%;background:var(--t6)\"></i></div>" +
      "<div class=\"c3txt\" title=\"" + T.cls3Note + "\">" + T.cls3(nrm, del, iso) + "</div>";
    if (cur) $("hudMean").innerHTML = T.hudMean(cur.mean[idx], cur.p10[idx], cur.p90[idx], cur.p90[idx] - cur.p10[idx] >= 0.05, nDraws(S.st, S.method));
    var bp = $("bp"), crossed = !isU && !!cur && idx > 0 && cur.mean[idx] <= cur.mean[0] / 2;
    bp.hidden = !crossed; bp.textContent = T.bpText;
    var lt = $("liveTag"), live = !man && liveOf(S.st, S.method);
    var alt = CURW === "alt";
    lt.hidden = !(live || man || alt); lt.textContent = (alt ? T.altTag + (man || live ? " · " : "") : "") + (man ? T.manualTag : live ? T.liveTag(live.n) : "");
    $("spark").setAttribute("aria-label", T.sparkAria);
    if (on && cur) drawSpark(now.w60);
    return now;
  }

  function updateCompare() {
    if (!S.compare) return;
    var T = tx(), box = $("stage").getBoundingClientRect(), W = box.width, sx = S.split * W;
    $("handle").style.left = sx + "px"; $("handle").setAttribute("aria-valuenow", String(Math.round(S.split * 100)));
    var l = compute("P", S.method, S.kind, S.idx).w60, r = compute("Q", S.method, S.kind, S.idx).w60;
    var cl = $("chipL"), cr = $("chipR");
    cl.className = "chip l"; cr.className = "chip r";
    cl.innerHTML = T.chipBefore + "<b>" + n1(l) + "%</b>"; cr.innerHTML = T.chipAfter + "<b>" + n1(r) + "%</b>";
    if (MOBILE) { var rcb = document.querySelector(".rightcol").getBoundingClientRect().bottom - box.top + 8; cl.style.top = cr.style.top = Math.max(128, rcb) + "px"; }
    // keep the two chips apart and out of the column of panels on the right (on a phone the panels are above them)
    var edge = MOBILE ? W - 10 : W - 296, rl = Math.min(edge - cr.offsetWidth, sx + 16), ll = Math.max(10, Math.min(sx - 16 - cl.offsetWidth, rl - cl.offsetWidth - 10));
    cl.style.left = ll + "px"; cr.style.left = Math.max(ll + cl.offsetWidth + 10, rl) + "px";
  }

  function updateTable() {
    var T = tx(), now = compute(S.st, S.method, S.kind, S.idx), base = compute(S.st, S.method === "manual" ? "random" : S.method, S.kind, 0);
    var rows = "<tr><th>" + T.thMuni + "</th><th>" + T.thPeople + "</th><th>" + T.thBefore + "</th><th>" + T.thNow + "</th></tr>";
    MUNIS.forEach(function (m) {
      rows += "<tr><td>" + m + "</td><td>" + thousands(now.per[m].pop) + "</td><td>" + n1(base.per[m].w60) + "%</td><td><b>" + n1(now.per[m].w60) + "%</b><span class=\"bar\" style=\"width:" + Math.round(now.per[m].w60 * 0.4) + "px\"></span></td></tr>";
    });
    $("muniTable").innerHTML = rows;
  }

  var RUNH = null, RUNPCT = 0;                                        // the running job and its progress (0..1)
  function liveCurrent() { return S.tab === "repair" ? !!liveOf("U", "repair_random") : !!liveOf(S.st, S.method); }
  function refreshRunStat() {
    var T = tx(), el = $("runstat");
    if (!el) return;
    var run = $("run"), rr = $("runReset"), bar = $("runbar");
    run.textContent = RUNH ? T.stopRun : (liveCurrent() ? T.rerun : T.run);
    run.classList.toggle("stop", !!RUNH);
    if (RUNH) el.innerHTML = T.runRunning(Math.round(RUNPCT * 100));
    else if (S.tab === "repair") { var lv = liveOf("U", "repair_random"); el.innerHTML = lv ? T.runRepairLive(lv.n, lv.seed, lv.secs.toFixed(1)) : T.runRepairInfo; }
    else { var l = liveOf(S.st, S.method); el.innerHTML = l ? T.runLive(l.n, l.seed, l.secs.toFixed(1)) : T.runStored(nDraws(S.st, S.method)); }
    rr.hidden = RUNH || S.tab !== "cut" || !liveOf(S.st, S.method) || CURW === "alt";
    rr.textContent = T.runReset;
    bar.style.width = RUNH ? Math.round(RUNPCT * 100) + "%" : "0";
  }

  function updateLabReadout() {
    var lab = document.getElementById("cutLabel"), T = tx();
    if (!lab) return;
    var isU = S.st === "U", U = D.sim.U;
    lab.textContent = D.sim[S.st].steps[S.idx] + "%";
    $("lblCutT").textContent = isU ? T.lblRepairCut : T.lblCut;
    $("cutCount").textContent = isU ? T.repairCount(pyRound(U.steps[S.idx] / 100 * U.E), U.E) : S.method === "manual" ? "" : T.cutCount(nCut(S.st, S.idx), simOf(S.st).E);
    $("mCount").innerHTML = T.manualCount(D.sim[S.st].methods.manual ? manualCount(S.st) : 0);
    $("cut").classList.toggle("rep", isU);
    refreshRunStat();
  }

  function renderFloodCard() {
    var T = tx(), el = $("floodCard"), show = !!FL && (S.flood || S.compare) && S.cells === "time";
    el.hidden = !show;
    if (show) el.innerHTML = T.floodCard(FL, FL.lost[S.kind], T.kindName[S.kind]);
  }

  function update() {
    syncOverlays();
    scene.redraw();
    refreshRoute();
    updateHud(); updateCompare(); updateTable(); updateLabReadout(); updateCharts();
    renderFloodCard();
    legendHtml();
    document.body.classList.toggle("manual-mode", S.inLab && S.tab === "manual" && S.click === "cut");
    if (S.inLab) saveLab();
  }

  /* =========================================================================================================
   * 5. Charts (below the story)
   * ======================================================================================================= */
  /* Tipping window: the 10%-wide stretch of cutting (4 steps of 2.5%) over which the mean curve loses most, as in the C1 test of 08_sensitivity.py.
   * Returns its start and end (% cut) and the loss as a % of the uncut value. */
  function tipWindow(mean, steps) {
    var best = -1, j = 0;
    for (var i = 0; i + 4 < mean.length; i++) { var d = (mean[i] - mean[i + 4]) / mean[0] * 100; if (d > best) { best = d; j = i; } }
    return { a: steps[j], b: steps[j + 4], loss: best };
  }
  var tipPlugin = {
    id: "tipBand",
    beforeDatasetsDraw: function (chart) {
      var o = chart.options.plugins.tipBand;
      if (!o || o.a == null) return;
      var xs = chart.scales.x, ys = chart.scales.y, ctx = chart.ctx, x0 = xs.getPixelForValue(o.a), x1 = xs.getPixelForValue(o.b);
      ctx.save(); ctx.fillStyle = PAL.amber; ctx.globalAlpha = 0.12; ctx.fillRect(x0, ys.top, x1 - x0, ys.bottom - ys.top);
      ctx.globalAlpha = 0.9; ctx.fillStyle = PAL.amber; ctx.font = "600 11px system-ui, sans-serif"; ctx.textAlign = "left"; ctx.fillText(o.label, x0 + 4, ys.top + 12); ctx.restore();
    }
  };
  function floodPoint(kind) { return S.st === "P" && METHODS.indexOf(S.method) >= 0 ? [{ x: D.meta.event["share_of_P_%"], y: uncutW60("Q", kind) }] : []; }

  var cutLinePlugin = {
    id: "cutLine",
    afterDatasetsDraw: function (chart) {
      var x = chart.options.plugins.cutLine && chart.options.plugins.cutLine.x;
      if (x == null) return;
      var xs = chart.scales.x, ys = chart.scales.y, ctx = chart.ctx, px = xs.getPixelForValue(x);
      ctx.save(); ctx.globalAlpha = 0.75; ctx.strokeStyle = PAL.strong; ctx.lineWidth = 1.5; ctx.setLineDash([5, 4]);
      ctx.beginPath(); ctx.moveTo(px, ys.top); ctx.lineTo(px, ys.bottom); ctx.stroke(); ctx.restore();
    }
  };

  function chartCommon(yTitle, xTitle) {
    return {
      responsive: true, maintainAspectRatio: false, animation: false, parsing: false,
      interaction: { mode: "nearest", axis: "x", intersect: false },
      scales: {
        x: { type: "linear", min: 0, max: 100, title: { display: true, text: xTitle, color: PAL.muted }, ticks: { stepSize: 10, color: PAL.muted }, grid: { color: PAL.line } },
        y: { min: 0, max: 100, title: { display: true, text: yTitle, color: PAL.muted }, ticks: { color: PAL.muted }, grid: { color: PAL.line } }
      },
      plugins: { cutLine: { x: 0 }, legend: { position: "bottom", labels: { boxWidth: 12, boxHeight: 12, usePointStyle: true, color: PAL.muted } },
        tooltip: { callbacks: { title: function (items) { return items.length ? n1(items[0].parsed.x) + "%" : ""; }, label: function (item) { return item.dataset.label + ": " + n1(item.parsed.y) + "%"; } } } }
    };
  }
  function pts(steps, arr) { return steps.map(function (s, i) { return { x: s, y: arr[i] }; }); }

  function buildCharts() {
    chartOne = new Chart($("chartOne"), {
      type: "line",
      data: { datasets: [
        { label: "", data: [], borderWidth: 0, pointRadius: 0, fill: false, order: 4 },
        { label: "", data: [], borderWidth: 0, pointRadius: 0, pointStyle: "rect", fill: "-1", backgroundColor: PAL.band, order: 4 },
        { label: "", data: [], borderColor: PAL.accent, backgroundColor: PAL.accent, borderWidth: 2.6, pointRadius: 0, pointStyle: "rectRounded", order: 3 },
        { label: "", data: [], showLine: false, pointRadius: 6, pointHoverRadius: 7, pointStyle: "circle", backgroundColor: PAL.warn, pointBackgroundColor: PAL.warn, pointBorderColor: "#fff", order: 1 },
        { label: "", data: [], showLine: false, pointRadius: 8, pointHoverRadius: 9, pointStyle: "rectRot", backgroundColor: PAL.flood, pointBackgroundColor: PAL.flood, pointBorderColor: "#fff", order: 0 }
      ] },
      options: chartCommon("", ""),
      plugins: [cutLinePlugin, tipPlugin]
    });
    chartOne.options.plugins.legend.labels.generateLabels = function (chart) {
      return Chart.defaults.plugins.legend.labels.generateLabels(chart).filter(function (l) { return l.datasetIndex !== 0 && chart.data.datasets[l.datasetIndex].data.length; }).map(function (l) { if (l.datasetIndex === 1) l.text = tx().dsBand; return l; });
    };
    chartAll = new Chart($("chartAll"), {
      type: "line",
      data: { datasets: METHODS.map(function (m) {
        return { label: "", data: [], borderColor: METHOD_COLOR(m), backgroundColor: METHOD_COLOR(m), borderDash: METHOD_DASH[m], borderWidth: 2, pointRadius: 0, pointStyle: "rectRounded", order: 2 };
      }).concat([{ label: "", data: [], borderColor: PAL.muted, backgroundColor: PAL.muted, borderDash: [2, 3], borderWidth: 1.5, pointRadius: 0, pointStyle: "rect", order: 5 },
        { label: "", data: [], showLine: false, pointRadius: 8, pointHoverRadius: 9, pointStyle: "rectRot", backgroundColor: PAL.flood, pointBackgroundColor: PAL.flood, pointBorderColor: "#fff", order: 0 }]) },
      options: chartCommon("", ""),
      plugins: [cutLinePlugin]
    });
    chartAll.options.plugins.legend.labels.filter = function (item, data) { var d = data.datasets[item.datasetIndex]; return !d._off && d.data.length > 0; };
  }

  /* chart colors follow the theme */
  function themeCharts() {
    [chartOne, chartAll].forEach(function (c) {
      var o = c.options;
      o.scales.x.ticks.color = o.scales.y.ticks.color = o.scales.x.title.color = o.scales.y.title.color = PAL.muted;
      o.scales.x.grid.color = o.scales.y.grid.color = PAL.line;
      o.plugins.legend.labels.color = PAL.muted;
    });
    var d = chartOne.data.datasets;
    d[1].backgroundColor = PAL.band; d[2].borderColor = d[2].backgroundColor = PAL.accent; d[3].backgroundColor = d[3].pointBackgroundColor = PAL.warn;
    chartAll.data.datasets[METHODS.length].borderColor = chartAll.data.datasets[METHODS.length].backgroundColor = PAL.muted;
  }

  function uncutW60(st, kind) { return compute(st, "random", kind, 0).w60; }
  function yRangeU() {
    var lo = 100, hi = 0, kind = S.kind;
    REPAIR.forEach(function (m) { var c = D.sim.U.curves[m]; if (!c) return; c[kind].p10.forEach(function (v) { lo = Math.min(lo, v); }); c[kind].p90.forEach(function (v) { hi = Math.max(hi, v); }); });
    hi = Math.max(hi, uncutW60("P", kind));
    return { lo: Math.max(0, Math.floor((lo - 2) / 5) * 5), hi: Math.min(100, Math.ceil((hi + 2) / 5) * 5) };
  }

  function updateCharts() {
    if (!chartOne) return;
    themeCharts();
    var T = tx(), s = simOf(S.st), steps = s.steps, kn = T.kindName[S.kind], pct = steps[S.idx], isU = S.st === "U";
    var cc = s.curves[S.method];
    if (!cc) {                                                           // pieces cut by hand: there is no curve to draw
      chartOne.data.datasets.forEach(function (d) { d.data = []; }); chartAll.data.datasets.forEach(function (d) { d.data = []; }); chartOne.options.plugins.tipBand = {};
      chartOne.update("none"); chartAll.update("none");
      return;
    }
    var cur = cc[S.kind], n = nDraws(S.st, S.method);
    var cm = compute(S.st, S.method, S.kind, S.idx).w60;
    chartOne.data.datasets[0].data = pts(steps, cur.p10);
    chartOne.data.datasets[1].data = pts(steps, cur.p90);
    chartOne.data.datasets[2].data = pts(steps, cur.mean);
    chartOne.data.datasets[3].data = [{ x: pct, y: cm }];
    chartOne.data.datasets[0].label = T.ds10; chartOne.data.datasets[1].label = T.ds90; chartOne.data.datasets[2].label = T.dsMean(n); chartOne.data.datasets[3].label = T.dsEx;
    chartOne.data.datasets[4].data = floodPoint(S.kind); chartOne.data.datasets[4].label = T.dsFlood;
    chartOne.data.datasets[4].backgroundColor = chartOne.data.datasets[4].pointBackgroundColor = PAL.flood;
    var tw = isU ? null : tipWindow(cur.mean, steps);
    chartOne.options.plugins.tipBand = tw ? { a: tw.a, b: tw.b, label: T.tipBand } : {};
    chartOne.options.scales.x.title.text = isU ? T.axisXRepair : T.axisX; chartOne.options.scales.y.title.text = T.axisY(kn);
    chartOne.options.plugins.cutLine.x = pct;
    var yr = isU ? yRangeU() : { lo: 0, hi: 100 };                           // the repair curves live in the upper part of the scale
    chartOne.options.scales.y.min = chartAll.options.scales.y.min = yr.lo; chartOne.options.scales.y.max = chartAll.options.scales.y.max = yr.hi;
    chartOne.options.scales.y.ticks.stepSize = chartAll.options.scales.y.ticks.stepSize = isU ? 5 : undefined;
    $("chartOneNote").innerHTML = T.chartOneNote(kn, n) + (tw ? " " + T.tipNote(tw.a, tw.b, tw.loss) : "") + (floodPoint(S.kind).length ? " " + T.floodNote() : "");
    $("chartOne").setAttribute("aria-label", T.chartAria);
    chartOne.update("none");
    var ms = isU ? REPAIR : METHODS;
    chartAll.data.datasets.forEach(function (d, i) {
      if (i >= METHODS.length) return;                                  // after the methods: the reference line, then the actual flood
      if (i < ms.length && s.curves[ms[i]]) {
        var m = ms[i];
        d._off = false; d.borderColor = d.backgroundColor = METHOD_COLOR(m); d.borderDash = METHOD_DASH[m];
        d.data = pts(steps, s.curves[m][S.kind].mean); d.label = T.methodShort[m]; d.borderWidth = m === S.method ? 3.6 : 1.8;
      } else { d._off = true; d.data = []; d.label = ""; }
    });
    var ref = isU ? uncutW60("P", S.kind) : uncutW60(S.st, S.kind) / 2;   // the pre-flood level (repairs) or half of the uncut level (cuts)
    var NM = METHODS.length;
    chartAll.data.datasets[NM].data = [{ x: 0, y: ref }, { x: 100, y: ref }]; chartAll.data.datasets[NM].label = isU ? T.dsTarget : T.dsHalf;
    chartAll.data.datasets[NM + 1].data = floodPoint(S.kind); chartAll.data.datasets[NM + 1].label = T.dsFlood;
    chartAll.data.datasets[NM + 1].backgroundColor = chartAll.data.datasets[NM + 1].pointBackgroundColor = PAL.flood;
    chartAll.options.scales.x.title.text = isU ? T.axisXRepair : T.axisX; chartAll.options.scales.y.title.text = T.axisY(kn);
    chartAll.options.plugins.cutLine.x = pct;
    $("chartAllTitle").textContent = isU ? T.chartAllTitleU(kn) : T.chartAllTitle(kn);
    $("chartAllNote").textContent = isU ? T.chartAllNoteU : T.chartAllNote;
    $("chartAll").setAttribute("aria-label", T.chartAria);
    chartAll.update("none");
  }

  /* =========================================================================================================
   * 6. Text, chapters, controls
   * ======================================================================================================= */
  function legendHtml() {
    var T = tx(), h = "";
    $("legendTitle").textContent = T.legendTitle;
    if (FL) h += "<label class=\"ftoggle\"><input type=\"checkbox\" id=\"floodToggle\"" + (floodWanted() ? " checked" : "") + "> " + T.floodToggle + "</label>";
    if (S.cells === "time") {
      h += "<div class=\"grp\">" + T.legendTime + "</div><div class=\"row\">";
      T.timeClass.forEach(function (n, i) { h += "<span class=\"k\"><i class=\"sw" + (i === 5 ? " ring" : "") + "\" style=\"" + (i === 5 ? "" : "background:var(--t" + (i + 1) + ")") + "\"></i>" + n + "</span>"; });
      h += "</div>";
    } else {
      h += "<div class=\"grp\">" + T.legendCells + "</div>";
    }
    if (FL && floodWanted()) {
      h += "<div class=\"grp\">" + T.legendFloodGrp + "</div><div class=\"row\"><span class=\"k\"><i class=\"sw fl\"></i>" + T.legendFlood + "</span>" +
        (S.cells === "time" ? "<span class=\"k\"><i class=\"sw sqr\" style=\"border-color:var(--cv-inflood)\"></i>" + T.legendInFlood + "</span>" +
          (S.st === "Q" || S.st === "U" ? "<span class=\"k\"><i class=\"sw sqr\" style=\"border-color:var(--cv-lost)\"></i>" + T.legendLost(T.kindName[S.kind]) + "</span>" +
            (S.compare ? "" : "<span class=\"k\"><i class=\"sw dash\" style=\"border-color:var(--cv-gone)\"></i>" + T.legendGoneQ + "</span>") : "") : "") + "</div>";
    }
    if (S.hazard) {
      h += "<div class=\"grp\">" + T.lgHzGrp + "</div><div class=\"row\"><span class=\"k\"><i class=\"sw line\" style=\"border-color:var(--cv-hz)\"></i>" + (S.hz === "all" ? T.lgHz + " (" + T.lgHzAll + ")" : T.lgHz) + "</span>" +
        "<span class=\"k\"><i class=\"sw sqr\" style=\"border-color:var(--cv-hz)\"></i>" + T.lgHzExp + "</span>" +
        (S.hz === "slides15" ? "<span class=\"k\"><i class=\"sw sqr\" style=\"border-color:var(--cv-hz);background:color-mix(in srgb, var(--cv-hz) 30%, transparent)\"></i>" + T.lgSlides15 + "</span>" : "") + "</div>";
    }
    if (HZ && HZ.bridges.length && (S.hazard || (FL && floodWanted()))) {
      h += "<div class=\"grp\">" + T.lgHotGrp + "</div><div class=\"row\"><span class=\"k\"><i class=\"sw xbr\"></i>" + T.lgWashed + "</span>" +
        "<span class=\"k\"><i class=\"sw dmg\">!</i>" + T.lgDamaged + "</span><span class=\"k\"><i class=\"sw okb\"></i>" + T.lgIntact + "</span></div>";
    }
    if (S.netTarget < 0.5) { $("legend").innerHTML = h; return; }
    h += "<div class=\"grp\">" + T.legendLines + "</div><div class=\"row\">" +
      "<span class=\"k\"><i class=\"sw dash\" style=\"border-color:var(--cv-cut)\"></i>" + (S.st === "U" ? T.legendBroken : S.method === "manual" ? T.legendCutManual : T.legendCut) + "</span>" +
      "<span class=\"k\"><i class=\"sw line\" style=\"border-color:var(--cv-road)\"></i>" + T.legendRoad + "</span>" +
      "<span class=\"k\"><i class=\"sw line\" style=\"border-color:var(--cv-trail)\"></i>" + T.legendTrail + "</span>" +
      ((S.st === "P" || S.st === "U") && D.net.P.restored.indexOf(1) >= 0 ? "<span class=\"k\"><i class=\"sw line\" style=\"border-color:var(--cv-restored)\"></i>" + T.legendRestored + "</span>" : "") +
      "<span class=\"k\"><i class=\"sw bridge\"></i>" + T.legendBridge + "</span>" +
      "<span class=\"k\"><i class=\"sw xbr\"></i>" + T.legendBridgeCut + "</span>" +
      (S.compare ? "<span class=\"k\"><i class=\"sw line\" style=\"border-color:var(--cv-gone)\"></i>" + T.legendGone + "</span>" : "") +
      "</div><div class=\"row\" style=\"margin-top:6px\">" +
      (S.sel !== null && S.cells === "time" ? "<span class=\"k\"><i class=\"sw dash\" style=\"border-color:var(--cv-route)\"></i>" + T.legendRoute + "</span>" + (S.compare ? "" : "<span class=\"k\"><i class=\"sw dash\" style=\"border-color:var(--cv-ghost)\"></i>" + T.legendGhost + "</span>") : "") +
      "<span class=\"k\"><i class=\"sw\" style=\"background:var(--hosp-bg);box-shadow:0 0 6px var(--accent)\"></i>" + T.legendHosp + "</span>" +
      (S.kind === "school" ? "<span class=\"k\"><i class=\"sw\" style=\"background:var(--violet);border-radius:50%\"></i>" + T.legendSchool + "</span>" : "") +
      (D.bridges && D.bridges.length ? "<span class=\"k\"><i class=\"sw dia\" style=\"background:var(--violet)\"></i>" + T.legendImg + "</span>" : "") + "</div>";
    $("legend").innerHTML = h;
  }

  function fillSelect(id, entries, value) {
    var sel = $(id);
    if (!sel) return;
    sel.innerHTML = entries.map(function (e) { return "<option value=\"" + e[0] + "\">" + e[1] + "</option>"; }).join("");
    sel.value = value;
  }

  /* the controls of the last chapter: flood-case shortcuts, three tabs (cut, repair after the flood, cut by hand), the run box and the slider. Which parts show depends on the tab (data-for). */
  function labHtml() {
    var T = tx(), h = "";
    h += "<div class=\"presets\"><span class=\"cap\">" + T.presetsCap + "</span>" + ["flood", "more", "repair"].map(function (k) { return "<button type=\"button\" class=\"preset\" data-preset=\"" + k + "\">" + T.presets[k] + "</button>"; }).join("") + "</div>";
    h += "<details class=\"assume\" id=\"assumeBox\"" + (S.assumeOpen ? " open" : "") + "><summary><span>" + T.aTitle + "</span><em id=\"assumeSum\"></em></summary>" +
      "<p class=\"anote\">" + T.aNote + "</p><div class=\"agrid\">" +
      [["road", 10, 50, 5], ["track", 4, 24, 2], ["trail", 2, 8, 0.5], ["walk", 2, 6, 0.5]].map(function (r) {
        return "<label for=\"a_" + r[0] + "\">" + T.aLabel[r[0]] + " <b><span id=\"aV_" + r[0] + "\"></span> km/h <small>(" + T.aBase + " " + A0[r[0]] + ")</small></b><input type=\"range\" id=\"a_" + r[0] + "\" min=\"" + r[1] + "\" max=\"" + r[2] + "\" step=\"" + r[3] + "\"></label>";
      }).join("") + "</div>" +
      "<div class=\"controls\"><label class=\"full\">" + T.aLabel.attach + "<select id=\"a_attach\"></select></label><label class=\"full\">" + T.aLabel.slope + "<select id=\"a_slope\"></select></label></div>" +
      "<div class=\"presets\"><span class=\"cap\">" + T.aPresetsCap + "</span>" + ["base", "pess", "opt"].map(function (k) { return "<button type=\"button\" class=\"preset\" data-apreset=\"" + k + "\">" + T.aPresets[k] + "</button>"; }).join("") + "</div>" +
      "<div class=\"btns\"><button type=\"button\" class=\"primary\" id=\"aApply\">" + T.aApply + "</button></div><div class=\"runstat\" id=\"aStat\"></div></details>";
    h += "<div class=\"tabs\" role=\"tablist\">" + ["cut", "repair", "manual"].map(function (k) { return "<button type=\"button\" role=\"tab\" data-tab=\"" + k + "\" aria-selected=\"" + (S.tab === k) + "\">" + T.labTabs[k] + "</button>"; }).join("") + "</div>";
    h += "<p class=\"tabnote\" id=\"tabNote\"></p>";
    h += "<div class=\"controls\">" +
      "<label data-for=\"cut manual\">" + T.lblState + "<select id=\"state\"></select></label>" +
      "<label data-for=\"cut repair manual\">" + T.lblKind + "<select id=\"kind\"></select></label>" +
      "<label class=\"full\" data-for=\"cut\">" + T.lblMethod + "<select id=\"method\"></select><span class=\"hint\" id=\"methodHint\"></span></label>" +
      "<label class=\"full\" data-for=\"repair\">" + T.lblRepair + "<select id=\"rmethod\"></select><span class=\"hint\" id=\"rmethodHint\"></span></label>" +
      "<label class=\"full\" data-for=\"manual\">" + T.lblClick + "<select id=\"clickmode\"></select></label></div>";
    h += "<div class=\"slider\" data-for=\"cut repair\"><div class=\"row\"><label for=\"cut\" id=\"lblCutT\"></label> <b id=\"cutLabel\">0%</b><span class=\"muted\" id=\"cutCount\"></span></div>" +
      "<input id=\"cut\" type=\"range\" min=\"0\" max=\"" + (D.sim.P.steps.length - 1) + "\" step=\"1\" value=\"" + S.idx + "\"></div>";
    h += "<div class=\"btns\" data-for=\"cut repair\"><button type=\"button\" id=\"play\" class=\"primary\">" + (playTimer ? T.pause : T.play) + "</button><button type=\"button\" id=\"reset\">" + T.reset + "</button>" +
      "<button type=\"button\" id=\"cmp\" class=\"toggle\" data-for=\"cut\" aria-pressed=\"" + S.compare + "\">" + T.compareBtn + "</button></div>";
    h += "<div class=\"runbox\" data-for=\"cut repair\"><div class=\"rrow\">" +
      "<label>" + T.lblDraws + "<select id=\"draws\"><option value=\"30\">30</option><option value=\"100\">100</option><option value=\"300\">300</option></select></label>" +
      "<label>" + T.lblSeed + "<input id=\"seed\" type=\"number\" min=\"0\" step=\"1\" value=\"" + S.seed + "\"></label>" +
      "<button type=\"button\" id=\"run\"></button></div><div class=\"progress\"><i id=\"runbar\"></i></div><div class=\"runstat\" id=\"runstat\"></div>" +
      "<div class=\"btns\"><button type=\"button\" id=\"runReset\" hidden></button></div></div>";
    h += "<div class=\"runbox\" data-for=\"manual\"><div class=\"manual-count\" id=\"mCount\"></div><div class=\"btns\">" +
      "<button type=\"button\" id=\"mClear\">" + T.mClear + "</button><button type=\"button\" id=\"mBridges\">" + T.mBridges + "</button><button type=\"button\" id=\"mFlood\">" + T.mFlood + "</button></div>" +
      "<span class=\"hint\">" + T.mFloodNote + "</span></div>";
    return h;
  }

  function chapterHtml(c, i, n) {
    var T = tx(), m = D.meta, h = "";
    var col = !!(S.collapsed && S.collapsed[c.id]);
    var open = "<section class=\"chapter " + (c.cls || "") + "\" data-id=\"" + c.id + "\"><div class=\"card" + (col ? " collapsed" : "") + "\">" +
      "<button type=\"button\" class=\"cardtoggle\" data-card=\"" + c.id + "\" aria-expanded=\"" + !col + "\">" + (col ? T.cardShow : T.cardHide) + "</button>";
    if (c.id === "intro") {
      h = open + "<div class=\"step\">" + T.kicker.toUpperCase() + "</div><h1>" + T.h1 + "</h1><p class=\"lead\">" + T.lead(m) + "</p><div class=\"stats\">" +
        "<div class=\"stat\"><div class=\"num\">" + thousands(m.people) + "</div><div class=\"lbl\">" + T.stPeople + "</div></div>" +
        "<div class=\"stat\"><div class=\"num\">" + m.cells + "</div><div class=\"lbl\">" + T.stCells + "</div></div>" +
        "<div class=\"stat\"><div class=\"num\">" + m.hospitals + " + " + m.schools + "</div><div class=\"lbl\">" + T.stFac + "</div></div>" +
        "<div class=\"stat\"><div class=\"num\">" + n1(m.health60.P) + "% → " + n1(m.health60.Q) + "%</div><div class=\"lbl\">" + T.stHealth + "</div></div></div>" +
        "<p class=\"fine\">" + T.heroNote + "</p></div></section>";
      return h;
    }
    var t = T.ch[c.id], paras = t.p(m, extra);
    h = open + "<div class=\"step\">" + T.step(i, n) + "</div><h2>" + (typeof t.h === "function" ? t.h(m) : t.h) + "</h2>" +
      paras.filter(function (p) { return p; }).map(function (p) { return "<p" + (/^<span class="fine">/.test(p) ? " class=\"finep\"" : "") + ">" + p + "</p>"; }).join("");
    if (c.id === "lab") h += labHtml();
    if (c.id === "watch") h += watchHtml();
    return h + "</div></section>";
  }

  function syncLabControls() {
    var T = tx(), m = D.meta;
    if (!$("state")) return;
    var cutM = METHODS.indexOf(S.method) >= 0 ? S.method : "random";
    fillSelect("state", [["P", T.stateShort.P], ["Q", T.stateShort.Q]], S.st === "U" ? "Q" : S.st);
    fillSelect("method", METHODS.map(function (k) { return [k, T.method[k]]; }), cutM);
    fillSelect("rmethod", REPAIR.map(function (k) { return [k, T.repairMethod[k]]; }), S.rmethod);
    fillSelect("kind", [["health", T.kind.health(m.hospitals)], ["school", T.kind.school(m.schools)]], S.kind);
    fillSelect("clickmode", [["cut", T.clickMode.cut], ["route", T.clickMode.route]], S.click);
    $("methodHint").textContent = T.methodHint[cutM]; $("rmethodHint").textContent = T.repairHint[S.rmethod];
    $("tabNote").textContent = T.tabNote[S.tab](RT ? RT.K : 0);
    Array.prototype.forEach.call(document.querySelectorAll(".tabs [data-tab]"), function (b) { b.setAttribute("aria-selected", String(b.getAttribute("data-tab") === S.tab)); });
    Array.prototype.forEach.call(document.querySelectorAll("#chapters [data-for]"), function (el) { el.hidden = el.getAttribute("data-for").split(" ").indexOf(S.tab) < 0; });
    $("draws").value = String(S.draws); $("seed").value = String(S.seed);
    $("cut").value = S.idx;
    $("cmp").setAttribute("aria-pressed", String(S.compare));
    $("play").textContent = playTimer ? T.pause : T.play;
    syncAssumeInputs(); refreshAssumeStat();
    updateLabReadout();
  }

  function renderChapters() {
    var n = CHAPTERS.length - 1;
    $("chapters").innerHTML = CHAPTERS.map(function (c, i) { return chapterHtml(c, i, n); }).join("");
    chapEls = Array.prototype.slice.call(document.querySelectorAll(".chapter"));
    chapEls.forEach(function (e, k) { e.classList.toggle("active", k === activeCh); });
    syncLabControls();
  }

  function applyLang() {
    syncWheelBtn();
    if ($("methodLink")) $("methodLink").href = "method.html?lang=" + S.lang;
    if (S.hazard) setTimeout(updateWatch, 0);
    var T = tx(), m = D.meta;
    document.documentElement.lang = S.lang;
    document.title = T.title;
    document.querySelector("meta[name=description]").setAttribute("content", T.desc);
    Array.prototype.forEach.call(document.querySelectorAll("[data-i18n]"), function (el) { var v = T[el.getAttribute("data-i18n")]; if (typeof v === "string") el.textContent = v; });
    Array.prototype.forEach.call(document.querySelectorAll(".lang button"), function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-lang") === S.lang)); });
    $("notice").textContent = T.notice;
    document.querySelector(".themes").setAttribute("aria-label", T.themeAria);
    if (D.homeBtn) { D.homeBtn.title = T.homeTitle; D.homeBtn.setAttribute("aria-label", T.homeTitle); }
    $("scrollhint").setAttribute("data-label", T.scrollHint);
    $("curvesTitle").textContent = T.curvesTitle; $("curvesIntro").textContent = T.curvesIntro;
    $("chartOneTitle").textContent = T.chartOneTitle;
    $("chartOneNote").innerHTML = T.chartOneNote(T.kindName[S.kind]);
    $("chartAllTitle").textContent = T.chartAllTitle(T.kindName[S.kind]);
    $("chartAllNote").textContent = T.chartAllNote;
    $("exampleNote").innerHTML = T.exampleNote;
    $("findingsList").innerHTML = T.findings(m).map(function (s) { return "<li>" + s + "</li>"; }).join("");
    $("callout").innerHTML = T.callout;
    $("careList").innerHTML = T.care(m).map(function (s) { return "<li>" + s + "</li>"; }).join("");
    $("aboutList").innerHTML = T.about.map(function (s) { return "<li>" + s + "</li>"; }).join("");
    renderHome();
    renderChapters();
    if (map) buildLayerControl();
    if (chartOne) update();
    try { localStorage.setItem("bp-lang", S.lang); } catch (e) { /* storage may be blocked: the page works without it */ }
  }

  /* ---- landing page (key findings, the flood compared with the model), research and about sections ---- */
  function spotNums() {
    if (D.spotX) return D.spotX;
    var x = { bTot: 0, washed: 0, g: 0, ga: 0 };
    if (HZ) {
      x.bTot = HZ.bridges.length;
      HZ.bridges.forEach(function (b) { if (/washed/i.test(b.status)) x.washed++; });
      var bits = HZ.bits.P;
      for (var e = 0; e < bits.length; e++) if (bits[e] & 128) { x.g++; if (D.gone && D.gone[e]) x.ga++; }    // bit 7: damage of the July 2025 flood (radar proxy)
    }
    return (D.spotX = x);
  }
  function renderHome() {
    var T = tx(), m = D.meta, x = spotNums();
    $("homeKicker").textContent = T.homeKicker; $("homeH1").textContent = T.homeH1;
    $("homeLead").textContent = T.homeLead; $("homeWhy").textContent = T.homeWhy(m);
    $("ctaExplore").textContent = T.ctaExplore; $("ctaResearch").textContent = T.ctaResearch; $("ctaAbout").textContent = T.ctaAbout;
    $("homeNote").textContent = T.homeNote;
    $("scopeTitle").textContent = T.scopeTitle; $("scopeText").innerHTML = T.scopeText(m);
    $("keyTitle").textContent = T.keyTitle;
    $("keys").innerHTML = T.keys(m, x).map(function (k) {
      return "<div class=\"key\"><div class=\"knum\">" + k[0] + "</div><div class=\"klbl\">" + k[1] + "</div><p>" + k[2] + "</p></div>";
    }).join("");
    $("spotTitle").textContent = T.spotTitle; $("spotIntro").textContent = T.spotIntro;
    $("spot").innerHTML = T.spot(m, x).filter(function (c) { return c[1]; }).map(function (c, i) {
      return "<div class=\"spotcard\"><div class=\"snum\">" + (i + 1) + "</div><h3>" + c[0] + "</h3><p>" + c[1] + "</p></div>";
    }).join("");
    $("spotCta").textContent = T.spotCta;
    $("researchTitle").textContent = T.researchTitle;
    $("researchIntro").innerHTML = T.researchIntro.replace(/(방법 페이지|Method page|विधि पृष्ठ)/, "<a href=\"method.html?lang=" + S.lang + "\">$1</a>");
    $("aboutPageTitle").textContent = T.aboutPageTitle;
    $("projTitle").textContent = T.projTitle; $("projText").innerHTML = T.projText(m);
    $("resTitle").textContent = T.resTitle; $("resText").innerHTML = T.resText;
    var draft = /draftnote/.test(T.resText);                       // the researcher card stays hidden until its text is written
    $("resCard").hidden = draft; $("resCard").parentNode.classList.toggle("one", draft);
  }
  function gotoChapter(id) {
    var el = document.querySelector(".chapter[data-id=\"" + id + "\"]");
    if (!el) return;
    window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY, behavior: "smooth" });
  }
  function wireTopbar() {
    var bar = $("topbar"), btn = $("menuBtn");
    var close = function () { bar.classList.remove("open"); btn.setAttribute("aria-expanded", "false"); };
    btn.addEventListener("click", function () { var o = !bar.classList.contains("open"); bar.classList.toggle("open", o); btn.setAttribute("aria-expanded", String(o)); });
    Array.prototype.forEach.call(document.querySelectorAll("#nav a, .brand"), function (a) { a.addEventListener("click", close); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") close(); });
    $("spotCta").addEventListener("click", function () { gotoChapter("flood"); });
  }

  function stopPlay() { if (playTimer) { clearInterval(playTimer); playTimer = null; var b = $("play"); if (b) b.textContent = tx().play; } }

  /* ---- the lab: tabs, flood-case shortcuts, running simulations, cutting by hand ---- */
  function enterRepair() {
    S.st = "U"; S.method = S.rmethod; S.idx = 0; S.compare = false; S.hud = true; S.cells = "time"; $("compare").hidden = true;
  }

  /* run jobs one after the other; `after` of a job runs when that job is stored (to show it at once), `before` when all are done */
  function runChain(jobs, before, done) {
    var k = 0;
    var finish = function (ok) { RUNH = null; if (before) before(ok); S.flash = null; syncLabControls(); update(); refreshAssumeStat(); if (done) done(ok); };
    var next = function () {
      var job = jobs[k];
      RUNH = runJob(job, function (p) { RUNPCT = (k + p) / jobs.length; refreshRunStat(); refreshAssumeStat(); }, function (res) {
        if (!res) { finish(false); return; }
        storeRun(job.st, res); k++;
        if (job.after) job.after();
        if (k < jobs.length) next(); else finish(true);
      });
    };
    RUNPCT = 0; next(); refreshRunStat(); refreshAssumeStat();
  }
  function repairJob() { return { st: "U", methods: REPAIR, nFor: function (m) { return m === "repair_random" ? S.draws : 5; }, seed: S.seed }; }

  /* run many draws for what the current tab shows (a cutting method on P or Q, on both when the before/after view is on, or the three repair orders on the flood-damaged network) */
  function startLabRun(done) {
    if (RUNH) { RUNH.cancel(); return; }
    var jobs = [];
    if (S.tab === "repair") jobs.push(repairJob());
    else if (S.tab === "cut" && METHODS.indexOf(S.method) >= 0) (S.compare ? ["Q", "P"] : [S.st]).forEach(function (st) { jobs.push({ st: st, methods: [S.method], nFor: function () { return S.draws; }, seed: S.seed }); });
    else return;
    runChain(jobs, function (ok) { if (ok && jobs[0].st === "U" && S.tab === "repair") enterRepair(); }, done);
  }

  /* apply the assumptions of the panel: build the alt world, recalculate the examples at once, then the curves (the view in front first) */
  function applyAssume() {
    var A = copyA(S.apend);
    labTouched = true;
    if (RUNH) RUNH.cancel();
    loadAssume(function () {
      useWorld("base");
      if (sameA(A, A0)) { WORLD.alt = null; S.assume = A; if (S.st === "U" && !D.sim.U.methods.repair_random) { S.st = "Q"; S.method = "random"; } S.flash = null; syncLabControls(); update(); refreshAssumeStat(); return; }
      WORLD.alt = buildAlt(A); useWorld("alt"); S.assume = A;
      altExamples(); computeFlood(); WORLD.alt.fl = FL;
      if (S.st === "U") { S.st = "Q"; S.method = "random"; S.idx = 0; }      // the repair orders are recalculated below
      S.flash = null; syncLabControls(); update();
      var jobs = [], first = [S.st, METHODS.indexOf(S.method) >= 0 ? S.method : "random"];
      if (S.tab === "repair") { var rj = repairJob(); rj.after = function () { if (S.tab === "repair") { enterRepair(); syncLabControls(); update(); } }; jobs.push(rj); }
      jobs.push({ st: first[0], methods: [first[1]], nFor: function () { return S.draws; }, seed: S.seed, after: update });
      ["P", "Q"].forEach(function (st) { METHODS.forEach(function (m) { if (st !== first[0] || m !== first[1]) jobs.push({ st: st, methods: [m], nFor: function () { return S.draws; }, seed: S.seed, after: function () { updateCharts(); } }); }); });
      runChain(jobs);
    });
  }

  /* curves of the alt world that a scroll away from the lab interrupted: calculate them when the reader comes back */
  function resumeAlt() {
    if (!WORLD.alt || CURW !== "alt" || RUNH) return;
    var jobs = [];
    ["P", "Q"].forEach(function (st) { METHODS.forEach(function (m) { if (!D.sim[st].curves[m]) jobs.push({ st: st, methods: [m], nFor: function () { return S.draws; }, seed: S.seed, after: function () { updateCharts(); updateHud(); } }); }); });
    if (jobs.length) runChain(jobs);
  }

  /* the summary line of the panel: what is applied, and what it does to the uncut access (compared with the published model) */
  function refreshAssumeStat() {
    var el = $("aStat"), T = tx();
    if (!el) return;
    $("assumeSum").textContent = sameA(S.assume, A0) ? T.aSumBase : T.aSumChanged;
    $("assumeSum").className = sameA(S.assume, A0) ? "" : "on";
    if (RUNH && CURW === "alt") { el.innerHTML = T.aRunning(Math.round(RUNPCT * 100)); return; }
    if (!WORLD.alt || CURW !== "alt") { el.innerHTML = sameA(S.apend, S.assume) ? T.aIdle : T.aPending; return; }
    var b = WORLD.base.uncut, now = { P: uncutW60("P", "health"), Q: uncutW60("Q", "health") };
    el.innerHTML = T.aDone(b.P, now.P, b.Q, now.Q) + (sameA(S.apend, S.assume) ? "" : " " + T.aPending);
  }
  function setPending(k, v) {
    S.apend[k] = k === "slope" ? v : +v;
    var lab = $("aV_" + k); if (lab) lab.textContent = String(S.apend[k]).replace(/\.0$/, "");
    refreshAssumeStat();
  }
  function assumePreset(name) {
    var P = { base: A0, pess: { road: 15, track: 8, trail: 2.5, walk: 3, attach: 0, slope: "flat" }, opt: { road: 40, track: 20, trail: 5.5, walk: 5, attach: 0, slope: "flat" } }[name];
    S.apend = copyA(P); syncAssumeInputs(); refreshAssumeStat();
  }
  function syncAssumeInputs() {
    ["road", "track", "trail", "walk"].forEach(function (k) { var el = $("a_" + k); if (el) el.value = S.apend[k]; var lab = $("aV_" + k); if (lab) lab.textContent = String(S.apend[k]); });
    var T = tx();
    fillSelect("a_attach", [[0, T.attachOpts[0]], [500, T.attachOpts[500]], [1000, T.attachOpts[1000]], [2000, T.attachOpts[2000]]], S.apend.attach);
    fillSelect("a_slope", [["flat", T.slopeOpts.flat], ["trail", T.slopeOpts.trail], ["all", T.slopeOpts.all]], S.apend.slope);
  }

  function setTab(tab) {
    labTouched = true; stopPlay(); S.flash = null; S.tab = tab;
    if (tab === "cut") { if (S.st === "U") S.st = "Q"; if (METHODS.indexOf(S.method) < 0) S.method = "random"; S.idx = 0; S.hud = !S.compare; }
    else if (tab === "manual") { if (S.st === "U") S.st = "Q"; S.compare = false; $("compare").hidden = true; ensureManual(S.st); S.method = "manual"; S.idx = 0; S.hud = true; }
    else if (D.sim.U.methods.repair_random) enterRepair();           // repair: the three orders are calculated on the first visit
    else { S.compare = false; $("compare").hidden = true; startLabRun(); }
    S.cells = "time";
    syncLabControls(); update();
  }

  /* the flood case in one click */
  function applyPreset(k) {
    labTouched = true; stopPlay();
    if (RUNH) RUNH.cancel();
    if (k === "repair") { S.rmethod = "repair_load"; setTab("repair"); if (!RUNH && !D.sim.U.methods.repair_random) startLabRun(); return; }
    setTab("cut"); S.st = "Q"; S.idx = 0; S.kind = "health";
    if (k === "flood") { S.method = "random"; S.compare = true; S.split = 0.5; S.hud = false; $("compare").hidden = false; syncLabControls(); update(); }
    else { S.method = "cluster"; S.compare = false; S.hud = true; $("compare").hidden = true; syncLabControls(); update(); setTimeout(function () { startLabRun(); }, 60); }
  }

  function manualEdit(fn) { var st = S.st; ensureManual(st); fn(D.sim[st].methods.manual.rank, st); recomputeManual(st); update(); }

  function wire() {
    var ch = $("chapters");
    // the controls live in the last chapter, which is rebuilt when the language changes: listen on the container
    ch.addEventListener("input", function (e) {
      if (e.target.id === "cut") { labTouched = true; stopPlay(); setIdx(parseInt(e.target.value, 10)); }
      if (/^a_(road|track|trail|walk)$/.test(e.target.id)) setPending(e.target.id.slice(2), e.target.value);
    });
    ch.addEventListener("toggle", function (e) { if (e.target.id === "assumeBox") S.assumeOpen = e.target.open; }, true);
    ch.addEventListener("change", function (e) {
      var id = e.target.id;
      if (id === "draws") { S.draws = parseInt(e.target.value, 10) || 30; return; }
      if (id === "seed") { S.seed = Math.max(0, parseInt(e.target.value, 10) || 0); e.target.value = String(S.seed); return; }
      if (id === "clickmode") { S.click = e.target.value; update(); return; }
      if (id === "a_attach" || id === "a_slope") { setPending(id.slice(2), e.target.value); return; }
      if (id === "rmethod") { labTouched = true; S.rmethod = e.target.value; if (S.st === "U") { S.method = S.rmethod; S.flash = null; update(); } syncLabControls(); return; }
      if (id !== "state" && id !== "method" && id !== "kind") return;
      labTouched = true;
      if (id === "state") { S.st = e.target.value; if (S.tab === "manual") ensureManual(S.st); }
      if (id === "method") { S.method = e.target.value; $("methodHint").textContent = tx().methodHint[S.method]; }
      if (id === "kind") { S.kind = e.target.value; var T = tx(); $("chartOneNote").innerHTML = T.chartOneNote(T.kindName[S.kind]); }
      S.flash = null; update();
    });
    ch.addEventListener("click", function (e) {
      var b = e.target.closest ? e.target.closest("button") : null;
      if (!b) return;
      var steps = D.sim.P.steps;
      if (b.getAttribute("data-card")) {
        var id = b.getAttribute("data-card"), card = b.parentNode, T = tx();
        S.collapsed = S.collapsed || {}; S.collapsed[id] = !S.collapsed[id];
        card.classList.toggle("collapsed", S.collapsed[id]); b.setAttribute("aria-expanded", String(!S.collapsed[id])); b.textContent = S.collapsed[id] ? T.cardShow : T.cardHide;
        return;
      }
      if (b.getAttribute("data-tab")) { setTab(b.getAttribute("data-tab")); return; }
      if (b.getAttribute("data-preset")) { applyPreset(b.getAttribute("data-preset")); return; }
      if (b.getAttribute("data-hz")) { S.hz = b.getAttribute("data-hz"); updateWatch(); scene.redraw(); legendHtml(); return; }
      if (b.id === "run") { labTouched = true; startLabRun(); return; }
      if (b.id === "aApply") { applyAssume(); return; }
      if (b.getAttribute("data-apreset")) { assumePreset(b.getAttribute("data-apreset")); return; }
      if (b.id === "runReset") { labTouched = true; (S.compare ? ["P", "Q"] : [S.st]).forEach(function (st) { restoreStored(st, S.method); }); S.flash = null; update(); return; }
      if (b.id === "mClear") { labTouched = true; manualEdit(function (r) { r.fill(0); }); return; }
      if (b.id === "mBridges") { labTouched = true; manualEdit(function (r, st) { for (var i = 0; i < r.length; i++) if (D.net[st].bridge[i]) r[i] = -1; }); return; }
      if (b.id === "mFlood") {
        labTouched = true; S.st = "P"; ensureManual("P");
        manualEdit(function (r) { r.fill(0); for (var i = 0; i < r.length; i++) if (D.gone && D.gone[i]) r[i] = -1; });
        syncLabControls(); return;
      }
      if (b.id === "play") {
        labTouched = true;
        if (playTimer) { stopPlay(); return; }
        if (S.idx >= steps.length - 1) setIdx(0);
        b.textContent = tx().pause;
        playTimer = setInterval(function () { if (S.idx >= steps.length - 1) { stopPlay(); return; } setIdx(S.idx + 1); }, 450);
      } else if (b.id === "reset") { labTouched = true; stopPlay(); S.flash = null; setIdx(0); }
      else if (b.id === "cmp") {
        labTouched = true; S.compare = !S.compare; b.setAttribute("aria-pressed", String(S.compare));
        if (S.compare) S.split = 0.5;
        S.hud = !S.compare; $("compare").hidden = !S.compare; update();
      }
    });

    $("route").addEventListener("click", function (e) { if (e.target.id === "rtClose") clearSel(); });
    $("legend").addEventListener("change", function (e) { if (e.target.id === "floodToggle") { S.floodUser = e.target.checked; update(); } });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") clearSel(); });

    // the before/after divider
    var hd = $("handle"), dragging = false;
    var move = function (clientX) { var box = $("stage").getBoundingClientRect(); S.split = clamp((clientX - box.left) / box.width, 0.04, 0.96); updateCompare(); scene.redraw(); };
    hd.addEventListener("pointerdown", function (e) { dragging = true; hd.setPointerCapture(e.pointerId); e.preventDefault(); });
    hd.addEventListener("pointermove", function (e) { if (dragging) move(e.clientX); });
    hd.addEventListener("pointerup", function () { dragging = false; });
    hd.addEventListener("pointercancel", function () { dragging = false; });
    hd.addEventListener("keydown", function (e) {
      if (e.key === "ArrowLeft" || e.key === "ArrowRight") { S.split = clamp(S.split + (e.key === "ArrowLeft" ? -0.03 : 0.03), 0.04, 0.96); updateCompare(); scene.redraw(); e.preventDefault(); }
    });

    window.addEventListener("scroll", onScroll, { passive: true });
    var rt = null;
    window.addEventListener("resize", function () {
      clearTimeout(rt);
      rt = setTimeout(function () { map.invalidateSize(); if (S.sel === null) fitAll(); else showRoute(true); updateCompare(); scene.redraw(); evalScroll(); }, 150);
    });
  }

  /* =========================================================================================================
   * 7. Start
   * ======================================================================================================= */
  /* Check of the routing against the simulation files: for every state, method, destination and step, the minutes of every cell from one run from all facilities,
   * and the routes of a sample of cells from one run from the cell, must equal the (rounded-up) minutes in sim_P/sim_Q.json. Returns the counts of cells that differ. */
  function routeCheck() {
    var out = { all: { cells: 0, differ: 0, maxDiff: 0 }, single: { routes: 0, differ: 0 } }, nC = D.cells.length;
    ["P", "Q"].forEach(function (st) {
      METHODS.forEach(function (m) {
        ["health", "school"].forEach(function (k) {
          var rank = simOf(st).methods[m].rank, bytes = bytesOf(st, m, k), fac = RT.fac[k], steps = simOf(st).steps.length;
          for (var idx = 0; idx < steps; idx++) {
            var cut = nCut(st, idx);
            sssp(st, rank, cut, fac.node, fac.leg, null);
            var dist = RT.g[st].dist;
            for (var c = 0; c < nC; c++) {
              var d = dist[RT.cellNode[c]] + RT.cellLeg[c], got = isFinite(d) ? Math.min(Math.ceil(d), 250) : 255, want = bytes[idx * nC + c];
              out.all.cells++;
              if (got !== want) { out.all.differ++; if (got !== 255 && want !== 255) out.all.maxDiff = Math.max(out.all.maxDiff, Math.abs(got - want)); }
            }
          }
          if (m === "random" || m === "important_first") {
            [0, 3, 6, 10, 16, 30].forEach(function (idx2) {
              for (var c2 = 0; c2 < nC; c2 += 9) {
                var r = findRoute(st, c2, k, m, nCut(st, idx2)), got2 = r ? Math.min(Math.ceil(r.t), 250) : 255;
                out.single.routes++;
                if (got2 !== bytes[idx2 * nC + c2]) out.single.differ++;
              }
            });
          }
        });
      });
    });
    return out;
  }

  /* ---- theme: explicit choice (data-theme on <html>, kept in localStorage) or the system setting ---- */
  function applyTheme() {
    THEME = themeNow(); readPalette();
    Array.prototype.forEach.call(document.querySelectorAll(".themes button"), function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-theme-set") === THEME)); });
    if (!map) return;
    if (D.terrainOverlay) D.terrainOverlay.setUrl("data/" + terrainFile());
    D.boundaryLayer.setStyle({ color: PAL.accent });
    D.floodHalo.setStyle({ color: PAL.flood }); D.floodMain.setStyle({ color: PAL.flood, fillColor: PAL.floodFill });
    update();
  }
  function setTheme(t) {
    document.documentElement.setAttribute("data-theme", t);
    try { localStorage.setItem("bp-theme", t); } catch (e) { /* storage may be blocked: the choice then lasts until the page is closed */ }
    applyTheme();
  }
  function initTheme() {
    try { var st = localStorage.getItem("bp-theme"); if (st === "light" || st === "dark") document.documentElement.setAttribute("data-theme", st); } catch (e) { /* ignore */ }
    THEME = themeNow(); readPalette();
    Array.prototype.forEach.call(document.querySelectorAll(".themes button"), function (b) {
      b.setAttribute("aria-pressed", String(b.getAttribute("data-theme-set") === THEME));
      b.addEventListener("click", function () { setTheme(this.getAttribute("data-theme-set")); });
    });
    if (window.MutationObserver) new MutationObserver(function () { if (themeNow() !== THEME) applyTheme(); }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    if (window.matchMedia) { var mq = window.matchMedia("(prefers-color-scheme: light)"); var ch = function () { if (themeNow() !== THEME) applyTheme(); }; if (mq.addEventListener) mq.addEventListener("change", ch); else if (mq.addListener) mq.addListener(ch); }
  }

  function detectLang() {
    var q = /[?&]lang=(ko|en|ne)/.exec(location.search);
    if (q) return q[1];
    try { var s = localStorage.getItem("bp-lang"); if (s === "ko" || s === "en" || s === "ne") return s; } catch (e) { /* ignore */ }
    return /^ko/i.test(navigator.language || "") ? "ko" : "en";
  }

  function getJSON(name, optional) {
    var p = fetch("data/" + name + ".json").then(function (r) { if (!r.ok) throw new Error("data/" + name + ".json: HTTP " + r.status); return r.json(); });
    return optional ? p.catch(function () { return null; }) : p;
  }

  function start() {
    initTheme();
    S.assume = copyA(A0); S.apend = copyA(A0);
    S.lang = detectLang();
    document.documentElement.lang = S.lang;
    document.title = tx().title;
    Array.prototype.forEach.call(document.querySelectorAll("[data-i18n]"), function (el) { var v = tx()[el.getAttribute("data-i18n")]; if (typeof v === "string") el.textContent = v; });
    Array.prototype.forEach.call(document.querySelectorAll(".lang button"), function (b) {
      b.setAttribute("aria-pressed", String(b.getAttribute("data-lang") === S.lang));
      b.addEventListener("click", function () { S.lang = this.getAttribute("data-lang"); if (D.meta) applyLang(); });
    });
    if (typeof L === "undefined" || typeof Chart === "undefined") {
      $("loading").hidden = true; var e = $("loaderror"); e.hidden = false; e.innerHTML = tx().libErr; return;
    }
    Promise.all([getJSON("meta"), getJSON("places"), getJSON("boundary"), getJSON("flood"), getJSON("bridges"), getJSON("network_P"), getJSON("network_Q"), getJSON("sim_P"), getJSON("sim_Q"),
      getJSON("terrain", true), getJSON("rivers", true), getJSON("flood_gone", true), getJSON("route_graph", true), getJSON("names", true), getJSON("caution", true)]).then(function (r) {
      D.meta = r[0]; D.cells = r[1].cells; D.fac = r[1].facilities; D.boundary = r[2]; D.flood = r[3]; D.bridges = r[4]; D.net = { P: r[5], Q: r[6] }; D.sim = { P: r[7], Q: r[8] };
      D.terrain = r[9]; D.rivers = r[10]; D.names = r[13]; if (r[14]) loadCaution(r[14]);
      if (r[11]) { D.gone = new Uint8Array(D.net.P.lines.length); r[11].P.forEach(function (i) { D.gone[i] = 1; }); }
      D.simOrig = {};
      D.muniPos = {};
      MUNIS.forEach(function (mn) {
        var lo = [], la = [];
        D.cells.forEach(function (c) { if (c.muni === mn) { lo.push(c.lon); la.push(c.lat); } });
        lo.sort(function (a, b) { return a - b; }); la.sort(function (a, b) { return a - b; });
        if (lo.length) D.muniPos[mn] = { lon: lo[lo.length >> 1], lat: la[la.length >> 1] };
      });
      if (r[12]) { RT = buildRouting(r[12]); buildUnion(r[12]); }
      if (RT && D.gone) computeFlood();
      if (RT) captureBase();
      // numbers that the chapter text quotes from the curves (step 1 = 2.5% cut)
      extra = { bridges2: D.sim.P.curves.bridges_first.health.mean[1], random2: D.sim.P.curves.random.health.mean[1], fl: FL };
      $("loading").hidden = true;
      $("home").hidden = false; $("story").hidden = false; $("after").hidden = false;
      buildMap(); buildCharts(); applyLang(); wire(); wireTopbar();
      map.invalidateSize(); fitAll();
      if (MOBILE || window.innerHeight < 820) $("legendBox").open = false;
      evalScroll();
      window.__bp = { uncutMetrics: uncutMetrics, applyAssume: applyAssume, world: function () { return CURW; }, setPending: setPending, A0: A0, floodLayer: function () { return floodLayer; }, get FL() { return FL; }, setTab: setTab, applyPreset: applyPreset, startLabRun: startLabRun, ensureManual: ensureManual, manualEdit: manualEdit, segmentAt: segmentAt, manualCount: manualCount, S: S, D: D, R: RT, findRoute: findRoute, runJob: runJob, storeRun: storeRun, makeRank: makeRank, loadsOf: loadsOf, rngOf: rngOf, evalSteps: evalSteps, w60Of: w60Of, gainsOf: gainsOf, makeRepairRank: makeRepairRank, sssp: sssp, selectCell: selectCell, routeCheck: routeCheck, nCut: nCut, compute: compute, pyRound: pyRound, setIdx: setIdx, applyLang: applyLang, map: map, scene: scene, evalScroll: evalScroll, chapters: CHAPTERS,
        goto: function (id, p) {                                // handle for automated tests: scroll to a chapter (and to a fraction p of it)
          var el = document.querySelector(".chapter[data-id=\"" + id + "\"]"), top = el.getBoundingClientRect().top + window.scrollY;
          window.scrollTo({ top: top + (p || 0) * Math.max(0, el.offsetHeight - window.innerHeight), behavior: "instant" }); evalScroll();
        } };
    }).catch(function (err) {
      $("loading").hidden = true; var e = $("loaderror"); e.hidden = false; e.innerHTML = tx().loadErr(String(err && err.message || err));
    });
  }

  start();
})();
