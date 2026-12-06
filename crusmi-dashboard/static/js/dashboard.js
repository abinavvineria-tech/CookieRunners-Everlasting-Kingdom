/* CRUSMI Training Dashboard — front-end controller (vanilla JS, no deps). */
(function () {
  "use strict";

  var AVATARS = {
    "Shadow Milk Cookie": "🥛",
    "Captain Abinav": "👑",
    "OG White Lily": "🌸",
    "Pure Vanilla Cookie": "🍦"
  };

  function $(id) { return document.getElementById(id); }

  function esc(value) {
    var amp = String.fromCharCode(38);
    var str = String(value === null || value === undefined ? "" : value);
    return str
      .split(String.fromCharCode(38)).join(amp + "amp;")
      .split(String.fromCharCode(60)).join(amp + "lt;")
      .split(String.fromCharCode(62)).join(amp + "gt;")
      .split(String.fromCharCode(34)).join(amp + "quot;")
      .split(String.fromCharCode(39)).join(amp + "#39;");
  }

  function bandClass(band) {
    switch (band) {
      case "Peak Condition": return "band-peak";
      case "Match Sharp": return "band-sharp";
      case "Training Hard": return "band-hard";
      case "Building Form": return "band-building";
      case "Needs Focus": return "band-focus";
      default: return "band-none";
    }
  }

  function avatarFor(name) {
    if (AVATARS[name]) return AVATARS[name];
    var initials = name.split(/\s+/).slice(0, 2)
      .map(function (w) { return w.charAt(0); }).join("").toUpperCase();
    return initials || "🍪";
  }

  function renderStats(dash) {
    var team = dash.team;
    var rec = team.record;
    var cards = [
      { label: "Squad", value: team.squad_size, sub: team.active_members + " active", cls: "" },
      { label: "Avg Readiness", value: team.avg_readiness + "%", sub: "across rated members", cls: "gold" },
      { label: "Sessions (7d)", value: team.sessions_7d, sub: team.minutes_7d + " training minutes", cls: "" },
      { label: "Best Form", value: team.best_form || "—", sub: team.best_form ? "highest readiness" : "no ratings yet", cls: "gold" },
      { label: "Record", value: rec.wins + "-" + rec.draws + "-" + rec.losses, sub: team.win_rate + "% win rate", cls: "" },
      {
        label: "Next Match",
        value: team.next_match ? team.next_match.opponent : "—",
        sub: team.next_match ? team.next_match.date + " · " + team.next_match.competition : "no fixture logged",
        cls: "gold"
      }
    ];
    $("stat-grid").innerHTML = cards.map(function (c) {
      return '<div class="stat ' + c.cls + '">' +
        '<div class="label">' + esc(c.label) + '</div>' +
        '<div class="value">' + esc(c.value) + '</div>' +
        '<div class="sub">' + esc(c.sub) + '</div>' +
        '</div>';
    }).join("");
  }

  function renderRoster(dash) {
    if (!dash.members.length) {
      $("roster").innerHTML = '<div class="empty">No squad members recorded yet. Add them with ' +
        '<code>python3 cli.py add-member --name "Name" --role "Role"</code>.</div>';
      $("squad-hint").textContent = "";
      return;
    }
    $("squad-hint").textContent = dash.members.length + " members · readiness out of 100";
    $("roster").innerHTML = dash.members.map(function (m) {
      var p = m.performance;
      var flags = p.flags.map(function (f) {
        return '<li class="' + (m.status === "active" ? "" : "info") + '">• ' + esc(f) + '</li>';
      }).join("");
      var position = m.position ? " · " + esc(m.position) : "";
      return '<article class="player">' +
        '<div class="player-top">' +
          '<div class="avatar">' + esc(avatarFor(m.name)) + '</div>' +
          '<div>' +
            '<div class="player-name">' + esc(m.name) + '</div>' +
            '<div class="player-role">' + esc(m.role) + '</div>' +
            '<div class="player-meta">' + esc(m.role_type === "staff" ? "Staff" : "Player") +
              position + ' · ' + esc(m.availability) + '</div>' +
          '</div>' +
        '</div>' +
        '<div class="readiness-line"><strong>' + p.readiness + '%</strong>' +
          '<span class="band ' + bandClass(p.band) + '">' + esc(p.band) + '</span></div>' +
        '<div class="meter"><span style="width:' + Math.max(2, Math.min(100, p.readiness)) + '%"></span></div>' +
        '<div class="mini-stats">' +
          '<div><div class="n">' + p.sessions_7d + '</div><div class="k">7d sess</div></div>' +
          '<div><div class="n">' + p.minutes_7d + '</div><div class="k">7d min</div></div>' +
          '<div><div class="n">' + p.avg_rating_14d + '</div><div class="k">rating</div></div>' +
          '<div><div class="n">' + (p.days_since_last === null ? "—" : p.days_since_last) + '</div><div class="k">days off</div></div>' +
        '</div>' +
        (flags ? '<ul class="flags">' + flags + '</ul>' : '') +
        '</article>';
    }).join("");
  }

  function renderTraining(dash) {
    var rows = dash.training_log;
    $("training-hint").textContent = rows.length + " sessions logged";
    if (!rows.length) {
      $("training-body").innerHTML = '<tr><td colspan="6" class="empty">No training sessions yet — log one with ' +
        '<code>python3 cli.py log-training --member "Shadow Milk Cookie" --session "Drills" --minutes 45 --rating 8</code></td></tr>';
      return;
    }
    $("training-body").innerHTML = rows.map(function (r) {
      var focus = (r.focus || []).map(function (f) {
        return '<span class="tag">' + esc(f) + '</span>';
      }).join("");
      var sim = r.simulated ? ' <span class="sim">sample</span>' : '';
      return '<tr><td>' + esc(r.date) + '</td>' +
        '<td>' + esc(r.member_name || r.member) + sim + '</td>' +
        '<td>' + esc(r.session) + '</td>' +
        '<td>' + (focus || "—") + '</td>' +
        '<td>' + esc(r.minutes) + '</td>' +
        '<td>' + esc(r.rating) + '</td></tr>';
    }).join("");
  }

  function renderMatches(dash) {
    var matches = dash.matches;
    $("matches-hint").textContent = matches.length + " matches recorded";
    if (!matches.length) {
      $("match-list").innerHTML = '<div class="empty">No matches recorded yet — add one with ' +
        '<code>python3 cli.py record-match --opponent "Team" --result W --score "3-1"</code></div>';
      return;
    }
    $("match-list").innerHTML = matches.map(function (m) {
      var sim = m.simulated ? ' <span class="sim">sample</span>' : "";
      return '<div class="match">' +
        '<div class="result result-' + esc(m.result) + '">' + esc(m.result) + '</div>' +
        '<div class="match-main">' +
          '<div class="match-opponent">' + esc(m.opponent) + sim + '</div>' +
          '<div class="match-sub">' + esc(m.date) + ' · ' + esc(m.competition) + ' · ' + esc(m.venue) + '</div>' +
        '</div>' +
        '<div class="match-score">' + esc(m.score || "—") + '</div>' +
        '</div>';
    }).join("");
  }

  function renderAlerts(dash) {
    var alerts = dash.alerts || [];
    if (!alerts.length) {
      $("alerts").innerHTML = '<li class="info">All clear — no readiness flags right now.</li>';
      return;
    }
    $("alerts").innerHTML = alerts.map(function (a) {
      return '<li class="' + (a.level === "info" ? "info" : "") + '"><strong>' + esc(a.member) + ':</strong> ' + esc(a.message) + '</li>';
    }).join("");
  }

  function renderFormula(dash) {
    var f = dash.formula;
    $("formula").innerHTML =
      '<div><b>Volume</b>' + esc(f.volume) + ' — weight ' + f.weights.volume + '</div>' +
      '<div><b>Performance</b>' + esc(f.performance) + ' — weight ' + f.weights.performance + '</div>' +
      '<div><b>Consistency</b>' + esc(f.consistency) + ' — weight ' + f.weights.consistency + '</div>' +
      '<div><b>Bands</b>' + Object.keys(f.bands).sort(function (a, b) { return b - a; })
        .map(function (k) { return k + '+ = ' + f.bands[k]; }).join(' · ') + '</div>';
  }

  function load() {
    fetch("/api/dashboard", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (payload) {
        if (!payload.ok) throw new Error(payload.error || "unknown error");
        var dash = payload.dashboard;
        renderStats(dash);
        renderRoster(dash);
        renderTraining(dash);
        renderMatches(dash);
        renderAlerts(dash);
        renderFormula(dash);
        $("stamp").textContent = "Updated " + dash.generated_at.replace("T", " ").slice(0, 19) + " · today " + dash.today;
      })
      .catch(function (err) {
        $("stamp").textContent = "Error: " + err.message;
        $("roster").innerHTML = '<div class="empty">Could not load dashboard data: ' + esc(err.message) + '</div>';
      });
  }

  document.addEventListener("DOMContentLoaded", function () {
    $("refresh-btn").addEventListener("click", load);
    $("theme-btn").addEventListener("click", function () {
      var root = document.documentElement;
      var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try { localStorage.setItem("crusmi-theme", next); } catch (e) { /* ignore */ }
    });
    try {
      var saved = localStorage.getItem("crusmi-theme");
      if (saved) document.documentElement.setAttribute("data-theme", saved);
    } catch (e) { /* ignore */ }
    load();
    setInterval(load, 60000);
  });
})();
