/* Lightweight zero-dependency inline SVG Blood Pressure History Chart for ASHA Talk.
   Displays only recorded measurements (never interpolates missing BP or diagnoses trends). */
(function (root) {
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function renderBPChart(container, visits, detailEl) {
    if (!container) { return; }
    var list = (visits || []).slice().reverse(); // chronological oldest -> newest
    if (!list.length) {
      container.innerHTML = '<p class="muted">No recorded visits to chart yet.</p>';
      return;
    }

    var W = 520, H = 200, PAD_L = 42, PAD_R = 18, PAD_T = 18, PAD_B = 34;
    var plotW = W - PAD_L - PAD_R;
    var plotH = H - PAD_T - PAD_B;
    var minY = 40, maxY = 200;

    function yPos(val) {
      var clamped = Math.max(minY, Math.min(maxY, val));
      return PAD_T + plotH - ((clamped - minY) / (maxY - minY)) * plotH;
    }

    var n = list.length;
    function xPos(idx) {
      if (n === 1) { return PAD_L + plotW / 2; }
      return PAD_L + (idx / (n - 1)) * plotW;
    }

    // Horizontal reference grid lines (80, 120, 140, 160) — visual axis guides only
    var gridLines = [80, 120, 140, 160].map(function (v) {
      var y = yPos(v).toFixed(1);
      var stroke = v === 140 ? "#f59e0b" : "#dce5e2";
      var dash = v === 140 ? ' stroke-dasharray="4 3"' : "";
      return '<line x1="' + PAD_L + '" y1="' + y + '" x2="' + (W - PAD_R) + '" y2="' + y + '" stroke="' + stroke + '"' + dash + '/>' +
        '<text x="' + (PAD_L - 6) + '" y="' + (parseFloat(y) + 4) + '" text-anchor="end" font-size="11" fill="#4b5e5a">' + v + "</text>";
    }).join("");

    // Connect ONLY consecutive visits that actually have BP measurements (never interpolate across missing)
    var sysSegs = [], diaSegs = [];
    for (var i = 0; i < n - 1; i++) {
      var a = list[i], b = list[i + 1];
      if (!a.bp_not_taken && a.bp_systolic && !b.bp_not_taken && b.bp_systolic) {
        sysSegs.push('<line x1="' + xPos(i).toFixed(1) + '" y1="' + yPos(a.bp_systolic).toFixed(1) + '" x2="' + xPos(i + 1).toFixed(1) + '" y2="' + yPos(b.bp_systolic).toFixed(1) + '" stroke="#0f766e" stroke-width="2.5"/>');
        diaSegs.push('<line x1="' + xPos(i).toFixed(1) + '" y1="' + yPos(a.bp_diastolic).toFixed(1) + '" x2="' + xPos(i + 1).toFixed(1) + '" y2="' + yPos(b.bp_diastolic).toFixed(1) + '" stroke="#475569" stroke-width="2"/>');
      }
    }

    var points = list.map(function (v, idx) {
      var x = xPos(idx).toFixed(1);
      var dtLabel = String(v.created_at || "").slice(5, 10) || ("V" + (idx + 1));
      var xLbl = '<text x="' + x + '" y="' + (H - 8) + '" text-anchor="middle" font-size="10" fill="#4b5e5a">' + esc(dtLabel) + "</text>";
      if (v.bp_not_taken || !v.bp_systolic) {
        return xLbl + '<g class="bp-pt" data-vidx="' + idx + '" style="cursor:pointer">' +
          '<circle cx="' + x + '" cy="' + yPos(110).toFixed(1) + '" r="8" fill="#f1f5f9" stroke="#64748b" stroke-dasharray="2 2"/>' +
          '<text x="' + x + '" y="' + (yPos(110) + 4).toFixed(1) + '" text-anchor="middle" font-size="10" font-weight="700" fill="#475569">?</text></g>';
      }
      var ys = yPos(v.bp_systolic).toFixed(1);
      var yd = yPos(v.bp_diastolic).toFixed(1);
      var col = v.risk === "red" ? "#b91c1c" : (v.risk === "yellow" ? "#b45309" : "#0f766e");
      return xLbl + '<g class="bp-pt" data-vidx="' + idx + '" style="cursor:pointer">' +
        '<circle cx="' + x + '" cy="' + ys + '" r="6" fill="' + col + '" stroke="#fff" stroke-width="1.5"/>' +
        '<circle cx="' + x + '" cy="' + yd + '" r="5" fill="#475569" stroke="#fff" stroke-width="1.5"/></g>';
    }).join("");

    container.innerHTML =
      '<div class="small-note"><strong>Recorded patient measurements</strong> (tap any point for details; missing readings shown as ?)</div>' +
      '<svg viewBox="0 0 ' + W + " " + H + '" style="width:100%;max-width:560px;height:auto;display:block;background:#fff;border:1px solid var(--line);border-radius:10px;margin-top:6px" role="img" aria-label="Blood pressure history chart">' +
      gridLines + sysSegs.join("") + diaSegs.join("") + points + "</svg>";

    if (detailEl) {
      container.querySelectorAll(".bp-pt").forEach(function (pt) {
        pt.onclick = function () {
          var v = list[parseInt(pt.getAttribute("data-vidx"), 10)];
          if (!v) { return; }
          var bpStr = v.bp_not_taken ? "Not measured" : (v.bp_systolic + "/" + v.bp_diastolic + " mmHg");
          detailEl.hidden = false;
          detailEl.textContent = "Recorded " + (v.created_at || "") + " — Month " + (v.pregnancy_month || "—") + " · BP: " + bpStr + " · Risk: " + (v.risk || "").toUpperCase();
        };
      });
    }
  }

  root.AshaCharts = { renderBPChart: renderBPChart };
})(typeof window !== "undefined" ? window : global);
