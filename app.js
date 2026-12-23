let DATA = null;
let selectedVideoId = "V01";
let selectedLayer = null;
let selectedCicdIdx = 1;

function badgeClass(label) {
  if (label === "Auto-Approve" || label === "Publish-Ready" || label === "PASS" || label === "pass") return "approve";
  if (label === "Human Review" || label === "Needs-Edit" || label === "warn") return "review";
  if (label === "BASELINE") return "base";
  return "reject";
}

function decisionLabel(d) {
  if (d === "Auto-Approve") return "Tự duyệt xuất bản";
  if (d === "Human Review") return "Chuyển người duyệt";
  if (d === "Auto-Reject") return "Tự loại";
  return d;
}

function esc(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function initTabs() {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
    });
  });
}

function renderHeaderPills() {
  const v = DATA.validation;
  const el = document.getElementById("header-pills");
  const credPill = DATA.summary.dream_credits_used != null
    ? `<span class="pill info">Dream: ${Number(DATA.summary.dream_credits_used).toLocaleString("vi-VN")} / 30.000 cr</span>`
    : "";
  el.innerHTML = `
    <span class="pill info">${DATA.summary.total_videos} video benchmark</span>
    ${credPill}
    <span class="pill pass">Perturbation ${v.perturbation_sanity.passed}/${v.perturbation_sanity.total} (${v.perturbation_sanity.rate_pct}%)</span>
    <span class="pill pass">FPR mặc định ${(v.default_confusion.fpr * 100).toFixed(1)}%</span>
    <span class="pill warn">Cần người ${v.default_confusion.human_review}/${DATA.summary.total_videos}</span>
  `;
}

function shortModelLabel(modelUsed) {
  if (!modelUsed) return "";
  const s = String(modelUsed);
  if (s.includes("Hybrid")) return "Hybrid (AI+Gốc)";
  if (s.includes("Veo 3.1 Lite")) return "Veo 3.1 Lite";
  if (s.includes("Seedance")) return "Seedance 2.5";
  if (s.includes("Hailuo")) return "Hailuo 3 Max";
  if (s.includes("Wan 3.0")) return "Wan 3.0";
  if (s.includes("HappyWan")) return "HappyWan";
  if (s.includes("Perturbation")) return "Perturbation";
  if (s.includes("Gốc") || s.includes("Clip gốc")) return "Clip gốc";
  return s.slice(0, 16);
}

function renderVideoList() {
  const list = document.getElementById("video-list");
  list.innerHTML = DATA.videos
    .map((v) => {
      const dec = v.tier1.decision_default;
      const mLabel = shortModelLabel(v.model_used);
      return `
        <button class="vid-item ${v.id === selectedVideoId ? "active" : ""}" data-id="${v.id}">
          <img src="${esc(v.thumb)}" alt="${esc(v.id)}">
          <div class="meta">
            <div class="vid-id">${esc(v.id)}${mLabel ? " · " + esc(mLabel) : ""} · ${esc(v.tier0.tech.aspect)} · ${v.tier0.tech.duration_sec}s</div>
            <div class="vid-title">${esc(v.title)}</div>
            <span class="badge ${badgeClass(dec)}">${esc(decisionLabel(dec))}</span>
          </div>
        </button>
      `;
    })
    .join("");

  list.querySelectorAll(".vid-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectedVideoId = btn.dataset.id;
      renderVideoList();
      renderVideoDetail();
    });
  });
}

function renderVideoDetail() {
  const v = DATA.videos.find((x) => x.id === selectedVideoId) || DATA.videos[0];
  const t0 = v.tier0;
  const t1 = v.tier1;
  const dec = t1.decision_default;

  const gateRows = Object.entries(t0.gates)
    .map(([k, g]) => {
      const st = g.passed ? "pass" : g.severity === "soft" ? "warn" : "fail";
      const txt = g.passed ? "Đạt" : g.severity === "soft" ? "Cảnh báo" : "Trượt cứng";
      return `
        <tr>
          <td><strong>${esc(g.label)}</strong></td>
          <td class="mono">${esc(g.value)}</td>
          <td style="color:var(--muted)">${esc(g.threshold)}</td>
          <td><span class="badge ${st}">${txt}</span></td>
        </tr>
      `;
    })
    .join("");

  const logoTimeline = t0.details.logo.timeline
    .map(
      (pt) => `
      <span class="pill ${pt.passed ? "pass" : "fail"}" style="font-size:0.78rem;">
        ${pt.t}s: match ${pt.match_score} / nét ${pt.sharpness_ratio}
      </span>`
    )
    .join("");

  const dimBlocks = Object.values(t1.dimensions)
    .map(
      (d) => `
      <div class="kpi-card">
        <div class="kpi-label">${esc(d.label)}</div>
        <div class="kpi-val" style="font-size:1.25rem;">${d.passed_count}/${d.total_count}</div>
        <ul style="margin:6px 0 0; padding-left:18px; font-size:0.84rem;">
          ${d.checks.map((c) => `<li>${c.pass ? "✓" : "✗"} ${esc(c.name)}</li>`).join("")}
        </ul>
      </div>`
    )
    .join("");

  const vetosHtml =
    t1.vetos.length > 0
      ? `<div class="callout warn"><strong>Luật phủ quyết kích hoạt (${t1.vetos.length}):</strong><ul style="margin:4px 0 0; padding-left:20px;">${t1.vetos
          .map((vt) => `<li>${esc(vt)}</li>`)
          .join("")}</ul></div>`
      : `<div class="callout">Không có luật phủ quyết nào bị kích hoạt.</div>`;

  const layerHtml =
    v.primary_layer && v.primary_layer !== "None"
      ? `<p><strong>Quy lỗi về tầng Agent:</strong> <span class="badge fail">${esc(v.primary_layer)}</span></p>`
      : `<p><strong>Trạng thái Agent:</strong> <span class="badge pass">Không phát sinh lỗi cần sửa</span></p>`;

  document.getElementById("video-detail").innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:12px; flex-wrap:wrap; margin-bottom:10px;">
      <div>
        <h3 style="margin:0; font-size:1.25rem; color:#09090b;">${esc(v.id)} — ${esc(v.title)}</h3>
        <div style="font-size:0.9rem; color:var(--muted); margin-top:2px;">
          Nhãn chuẩn: <strong>${esc(v.gold_label)}</strong> · Nhóm: ${esc(v.category)} · ${t0.tech.width}×${t0.tech.height} · ${t0.tech.fps} fps · ${t0.tech.file_size_kb} KB
        </div>
      </div>
      <div style="text-align:right;">
        <span class="badge ${badgeClass(dec)}" style="font-size:0.9rem; padding:5px 12px;">Quyết định: ${esc(decisionLabel(dec))}</span>
        <div style="font-size:0.82rem; color:var(--muted); margin-top:4px;">
          p(Publish-Ready) = <strong>${t1.p_publish_ready.toFixed(2)}</strong> · Lệch Judge = ${t1.judge_disagreement.toFixed(2)} · Điểm TB ngây thơ = ${(t1.naive_weighted_score * 100).toFixed(0)}%
        </div>
      </div>
    </div>

    <div class="player-stage">
      <video src="${esc(v.src)}" poster="${esc(v.thumb)}" controls playsinline preload="metadata"></video>
    </div>

    <div class="keyframe-strip">
      ${v.frames.map((f) => `<div class="kf-box"><img src="${esc(f.src)}" alt="frame ${f.t}s"><span>Mốc ${f.t}s</span></div>`).join("")}
    </div>

    <p style="margin:12px 0;"><strong>Ghi chú ca kiểm thử:</strong> ${esc(v.notes)}</p>
    ${layerHtml}
    ${vetosHtml}

    <h3>Kết quả đo Tầng 0 (FFmpeg &amp; OpenCV thật)</h3>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Cổng kiểm tra</th><th>Giá trị đo được</th><th>Ngưỡng</th><th>Trạng thái</th></tr></thead>
        <tbody>${gateRows}</tbody>
      </table>
    </div>
    <div style="margin-top:10px; display:flex; gap:6px; flex-wrap:wrap; align-items:center;">
      <strong style="font-size:0.86rem;">Logo theo thời gian:</strong> ${logoTimeline}
    </div>
    ${
      t0.details.packaging_ocr
        ? `<div class="callout ${t0.details.packaging_ocr.passed ? "" : "warn"}" style="margin:10px 0 0; padding:9px 12px; font-size:0.86rem;">
            <strong>Windows OCR đọc trên bao bì (đã che logo/tiêu đề/CTA tự ghép):</strong>
            ${esc(t0.details.packaging_ocr.reason)}<br>
            <span class="mono" style="font-size:0.8rem; color:#27272a;">"${esc(t0.details.packaging_ocr.ocr_snippet || "(không có chữ)")}"</span>
          </div>`
        : ""
    }

    <h3>Bảng điểm Tầng 1 (12 tiêu chí neo hành vi, 3 Judge)</h3>
    <div class="grid-2">${dimBlocks}</div>
    <div style="margin-top:10px; font-size:0.88rem; color:var(--muted);">
      Xác suất từng Judge: VLM-A = <strong>${t1.judge_panel_probs.vlm_a}</strong> · VLM-B = <strong>${t1.judge_panel_probs.vlm_b}</strong> · Brief Judge = <strong>${t1.judge_panel_probs.brief_judge}</strong>
    </div>

    <div class="prompt-card">
      <div class="prompt-header">
        <h3>Prompt tạo video &amp; thông số để đánh giá (${esc(v.id)})</h3>
        <button class="copy-btn" type="button" id="copy-prompt-btn">Sao chép prompt</button>
      </div>
      <div class="prompt-meta">
        <span><strong>Nguồn tham chiếu:</strong> ${esc(v.source_ref || "Không ghi rõ")}</span>
        <span><strong>Model / Công cụ:</strong> ${esc(v.model_used || "Không ghi rõ")}</span>
        <span><strong>Chi phí credit:</strong> ${esc(v.credit_cost != null ? v.credit_cost : "0")}</span>
      </div>
      <pre class="prompt-box" id="active-prompt-text">${esc(v.generation_prompt || "(Chưa có prompt tạo)")}</pre>
      <div class="prompt-subgrid">
        <div class="prompt-note-box">
          <strong>Hậu kỳ / kịch bản chữ áp dụng:</strong><br>
          ${esc(v.post_spec || "Giữ nguyên clip đầu ra và ghép lớp thương hiệu chuẩn.")}
        </div>
        <div class="prompt-note-box">
          <strong>Đối chiếu Prompt → Kết quả Eval:</strong><br>
          ${esc(v.prompt_eval_note || v.notes)}
        </div>
      </div>
    </div>
  `;

  const copyBtn = document.getElementById("copy-prompt-btn");
  if (copyBtn) {
    copyBtn.addEventListener("click", async () => {
      const txt = v.generation_prompt || "";
      try {
        await navigator.clipboard.writeText(txt);
      } catch (_e) {
        const ta = document.createElement("textarea");
        ta.value = txt;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        document.body.removeChild(ta);
      }
      copyBtn.textContent = "Đã sao chép";
      copyBtn.classList.add("copied");
      setTimeout(() => {
        copyBtn.textContent = "Sao chép prompt";
        copyBtn.classList.remove("copied");
      }, 1800);
    });
  }
}

function calcConfusion(approveThr, rejectThr, maxDisagree) {
  let tp = 0, fp = 0, tn = 0, fn = 0, human = 0;
  let negTotal = 0, posTotal = 0;
  for (const it of DATA.videos) {
    const yTrue = it.gold_label === "Publish-Ready" ? 1 : 0;
    if (yTrue) posTotal++; else negTotal++;
    const hardFail = !it.tier0.passed || it.tier1.vetos.length > 0;
    const p = it.tier1.p_publish_ready;
    const dis = it.tier1.judge_disagreement;
    let pred;
    if (hardFail) pred = "Auto-Reject";
    else if (p >= approveThr && dis <= maxDisagree && !it.tier0.soft_warned.includes("flicker") && !it.tier0.soft_warned.includes("packaging_ocr")) pred = "Auto-Approve";
    else if (p < rejectThr) pred = "Auto-Reject";
    else pred = "Human Review";

    if (pred === "Human Review") human++;
    else if (pred === "Auto-Approve") { if (yTrue) tp++; else fp++; }
    else { if (!yTrue) tn++; else fn++; }
  }
  const n = DATA.videos.length;
  return {
    tp, fp, tn, fn, human,
    coveragePct: ((n - human) / n) * 100,
    humanRatePct: (human / n) * 100,
    precision: tp + fp > 0 ? tp / (tp + fp) : 1,
    fpr: negTotal > 0 ? fp / negTotal : 0,
    recall: posTotal > 0 ? tp / posTotal : 0,
  };
}

function renderValidationTab() {
  const val = DATA.validation;
  const cm = val.default_confusion;
  document.getElementById("val-kpis").innerHTML = `
    <div class="kpi-card"><div class="kpi-label">Precision@Publish</div><div class="kpi-val">${(cm.precision_publish * 100).toFixed(0)}%</div><div class="kpi-note">Trong video tự duyệt</div></div>
    <div class="kpi-card"><div class="kpi-label">FPR (đăng nhầm lỗi)</div><div class="kpi-val">${(cm.fpr * 100).toFixed(1)}%</div><div class="kpi-note">Mục tiêu càng gần 0%</div></div>
    <div class="kpi-card"><div class="kpi-label">Krippendorff's α</div><div class="kpi-val">${val.human_iaa.krippendorff_alpha}</div><div class="kpi-note">Giữa 3 người duyệt</div></div>
    <div class="kpi-card"><div class="kpi-label">Cohen's κ (AI vs Người)</div><div class="kpi-val">${val.ai_vs_human_kappa}</div><div class="kpi-note">Nhãn xuất bản</div></div>
    <div class="kpi-card"><div class="kpi-label">Brier / ECE</div><div class="kpi-val">${val.calibration.brier}</div><div class="kpi-note">ECE = ${val.calibration.ece}</div></div>
    <div class="kpi-card"><div class="kpi-label">Perturbation Suite</div><div class="kpi-val">${val.perturbation_sanity.rate_pct}%</div><div class="kpi-note">Bắt ${val.perturbation_sanity.passed}/${val.perturbation_sanity.total} lỗi cài sẵn</div></div>
  `;

  const negTotal = DATA.videos.filter((x) => x.gold_label !== "Publish-Ready").length;
  const leakedT0 = DATA.videos.filter((x) => x.tier0.passed && x.gold_label !== "Publish-Ready");
  const leakedIds = leakedT0.map((x) => `<code>${esc(x.id)}</code>`).join(", ");
  const rejectedT1 = leakedT0.filter((x) => x.tier1.decision_default === "Auto-Reject").map((x) => `<code>${esc(x.id)}</code>`).join(", ");
  const hitlT2 = leakedT0.filter((x) => x.tier1.decision_default === "Human Review").map((x) => `<code>${esc(x.id)}</code>`).join(", ");

  document.getElementById("val-comparison").innerHTML = `
    <div class="grid-2">
      <div class="callout warn" style="margin:0;">
        <strong>Nếu chỉ chạy Tầng 0 (kỹ thuật):</strong><br>
        Để lọt <strong>${val.tier0_only_fp}/${negTotal}</strong> video lỗi (FPR = <strong>${(val.tier0_only_fpr * 100).toFixed(1)}%</strong>), gồm ${leakedIds || "không có"} — các ca đẹp kỹ thuật nhưng vi phạm công dụng y tế, lỗi chữ nhãn AI hoặc bất đồng Judge.
      </div>
      <div class="callout" style="margin:0;">
        <strong>Khi chạy đủ phễu 3 tầng + veto:</strong><br>
        Chặn cứng ${rejectedT1 || "các ca vi phạm"} ở Tầng 1 và đẩy ${hitlT2 || "các ca biên"} sang người duyệt ở Tầng 2. FPR giảm còn <strong>${(cm.fpr * 100).toFixed(1)}%</strong> với ${cm.coverage_pct.toFixed(0)}% lưu lượng tự động.
      </div>
    </div>
  `;

  const updateSliders = () => {
    const a = parseFloat(document.getElementById("thr-approve").value);
    const r = parseFloat(document.getElementById("thr-reject").value);
    const d = parseFloat(document.getElementById("thr-disagree").value);
    document.getElementById("thr-approve-val").textContent = a.toFixed(2);
    document.getElementById("thr-reject-val").textContent = r.toFixed(2);
    document.getElementById("thr-disagree-val").textContent = d.toFixed(2);
    const c = calcConfusion(a, r, d);

    document.getElementById("live-cm").innerHTML = `
      <div class="cm-grid">
        <div class="cm-cell head"></div>
        <div class="cm-cell head">Eval: Tự duyệt</div>
        <div class="cm-cell head">Eval: Loại / Chờ</div>
        <div class="cm-cell head">Thật: Đạt</div>
        <div class="cm-cell good"><div class="big">${c.tp}</div><div>TP (đúng chuẩn)</div></div>
        <div class="cm-cell"><div class="big">${c.fn}</div><div>FN (bỏ sót ca tốt)</div></div>
        <div class="cm-cell head">Thật: Lỗi</div>
        <div class="cm-cell bad"><div class="big">${c.fp}</div><div>FP (đăng nhầm lỗi!)</div></div>
        <div class="cm-cell good"><div class="big">${c.tn}</div><div>TN (chặn đúng)</div></div>
      </div>
      <div style="font-size:0.86rem; color:var(--muted); margin-top:8px;">
        Hàng chờ người duyệt (Tầng 2): <strong>${c.human}</strong>/${DATA.videos.length} video (${c.humanRatePct.toFixed(0)}%).
      </div>
    `;

    document.getElementById("live-metrics").innerHTML = `
      <div class="table-wrap">
        <table>
          <tbody>
            <tr><td>Tỷ lệ tự xử lý (Coverage)</td><td class="mono"><strong>${c.coveragePct.toFixed(1)}%</strong></td></tr>
            <tr><td>Tỷ lệ đẩy người duyệt</td><td class="mono"><strong>${c.humanRatePct.toFixed(1)}%</strong></td></tr>
            <tr><td>Precision@Publish</td><td class="mono"><strong>${(c.precision * 100).toFixed(1)}%</strong></td></tr>
            <tr><td>False Positive Rate (FPR)</td><td class="mono"><strong>${(c.fpr * 100).toFixed(1)}%</strong></td></tr>
            <tr><td>Recall (nhận đúng ca tốt)</td><td class="mono"><strong>${(c.recall * 100).toFixed(1)}%</strong></td></tr>
          </tbody>
        </table>
      </div>
    `;
  };

  ["thr-approve", "thr-reject", "thr-disagree"].forEach((id) => {
    document.getElementById(id).addEventListener("input", updateSliders);
  });
  updateSliders();

  // Risk-Coverage SVG chart
  const pts = val.risk_coverage_curve;
  const W = 760, H = 220, padL = 52, padR = 24, padT = 18, padB = 34;
  const xOf = (i) => padL + (i / (pts.length - 1)) * (W - padL - padR);
  const yCov = (v) => padT + (1 - v / 100) * (H - padT - padB);
  const covLine = pts.map((p, i) => `${i === 0 ? "M" : "L"} ${xOf(i).toFixed(1)} ${yCov(p.coverage_pct).toFixed(1)}`).join(" ");
  const fprLine = pts.map((p, i) => `${i === 0 ? "M" : "L"} ${xOf(i).toFixed(1)} ${yCov(p.fpr * 100).toFixed(1)}`).join(" ");

  document.getElementById("rc-chart").innerHTML = `
    <div style="overflow-x:auto; border:1px solid var(--border); border-radius:10px; padding:10px; background:#fff;">
      <svg viewBox="0 0 ${W} ${H}" style="width:100%; max-width:${W}px; display:block; margin:0 auto;">
        <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${H - padB}" stroke="#a1a1aa"/>
        <line x1="${padL}" y1="${H - padB}" x2="${W - padR}" y2="${H - padB}" stroke="#a1a1aa"/>
        ${[0, 50, 100].map((v) => `<line x1="${padL}" y1="${yCov(v)}" x2="${W - padR}" y2="${yCov(v)}" stroke="#f1f5f9"/><text x="${padL - 8}" y="${yCov(v) + 4}" text-anchor="end" font-size="11" fill="#52525b">${v}%</text>`).join("")}
        ${pts.map((p, i) => (i % 2 === 0 ? `<text x="${xOf(i)}" y="${H - 12}" text-anchor="middle" font-size="11" fill="#52525b">${p.approve_thr.toFixed(2)}</text>` : "")).join("")}
        <path d="${covLine}" fill="none" stroke="#0f766e" stroke-width="2.5"/>
        <path d="${fprLine}" fill="none" stroke="#dc2626" stroke-width="2.5"/>
        ${pts.map((p, i) => `<circle cx="${xOf(i)}" cy="${yCov(p.coverage_pct)}" r="3" fill="#0f766e"/><circle cx="${xOf(i)}" cy="${yCov(p.fpr * 100)}" r="3" fill="#dc2626"/>`).join("")}
        <rect x="${W - 220}" y="12" width="12" height="4" fill="#0f766e"/><text x="${W - 202}" y="18" font-size="11" fill="#18181b">Coverage (% tự xử lý)</text>
        <rect x="${W - 220}" y="28" width="12" height="4" fill="#dc2626"/><text x="${W - 202}" y="34" font-size="11" fill="#18181b">FPR (% đăng nhầm lỗi)</text>
      </svg>
    </div>
  `;

  // Perturbation table
  document.getElementById("sanity-table").innerHTML = `
    <table>
      <thead><tr><th>Video</th><th>Lỗi cài sẵn</th><th>Cổng kỳ vọng</th><th>Giá trị đo thực tế</th><th>Kết quả</th></tr></thead>
      <tbody>
        ${val.perturbation_sanity.cases
          .map(
            (c) => `
          <tr>
            <td class="mono"><strong>${esc(c.id)}</strong></td>
            <td>${esc(c.title)}</td>
            <td class="mono">${esc(c.expected_gate)}</td>
            <td class="mono">${esc(c.value)}</td>
            <td><span class="badge ${c.caught ? "pass" : "fail"}">${c.caught ? "Bắt đúng lỗi" : "Bỏ sót"}</span></td>
          </tr>`
          )
          .join("")}
      </tbody>
    </table>
  `;
}

function renderLoopTab() {
  const pareto = DATA.attribution.pareto;
  if (!selectedLayer && pareto.length) selectedLayer = pareto[0].layer;

  const maxCount = Math.max(...pareto.map((p) => p.count), 1);
  document.getElementById("pareto-chart").innerHTML = pareto
    .map(
      (row) => `
      <div class="bar-row ${row.layer === selectedLayer ? "selected" : ""}" data-layer="${esc(row.layer)}">
        <div><strong>${esc(row.layer)}</strong><div style="font-size:0.78rem; color:var(--muted);">${esc(row.owner)}</div></div>
        <div class="bar-track"><div class="bar-fill" style="width:${(row.count / maxCount) * 100}%"></div></div>
        <div class="mono" style="text-align:right;"><strong>${row.count} lỗi</strong> (${row.share_pct}%)</div>
      </div>`
    )
    .join("");

  document.querySelectorAll(".bar-row").forEach((el) => {
    el.addEventListener("click", () => {
      selectedLayer = el.dataset.layer;
      renderLoopTab();
    });
  });

  const sel = pareto.find((p) => p.layer === selectedLayer);
  if (sel) {
    const vids = DATA.videos.filter((v) => sel.video_ids.includes(v.id));
    document.getElementById("pareto-detail").innerHTML = `
      <div class="callout">
        <strong>Tầng đang chọn: ${esc(sel.layer)}</strong> (${sel.count}/${DATA.attribution.total_failures} lỗi, tích lũy ${sel.cumulative_pct}%)<br>
        <strong>Hướng sửa kỹ thuật:</strong> ${esc(sel.fix)}
        <div style="margin-top:8px; display:flex; gap:8px; flex-wrap:wrap;">
          ${vids.map((v) => `<span class="pill fail">${esc(v.id)} · ${esc(v.title)}</span>`).join("")}
        </div>
      </div>
    `;
  }

  // CI/CD simulator
  const runs = DATA.attribution.cicd_runs;
  document.getElementById("cicd-buttons").innerHTML = runs
    .map(
      (r, idx) => `
      <button class="cicd-btn ${idx === selectedCicdIdx ? "active" : ""}" data-idx="${idx}">
        ${esc(r.version)} · <span class="badge ${badgeClass(r.gate_status)}">${esc(r.gate_status)}</span>
      </button>`
    )
    .join("");

  document.querySelectorAll(".cicd-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectedCicdIdx = parseInt(btn.dataset.idx, 10);
      renderLoopTab();
    });
  });

  const cur = runs[selectedCicdIdx];
  document.getElementById("cicd-detail").innerHTML = `
    <div class="grid-2">
      <div class="kpi-card">
        <div style="margin-bottom:6px;"><span class="badge ${badgeClass(cur.gate_status)}" style="font-size:0.86rem;">Cổng CI/CD: ${esc(cur.gate_status)}</span></div>
        <div><strong>Thay đổi thử nghiệm:</strong> ${esc(cur.change)}</div>
        <p style="margin:8px 0 0; color:var(--muted);">${esc(cur.reason)}</p>
      </div>
      <div class="table-wrap">
        <table>
          <tbody>
            <tr><td>Tỷ lệ Publish-Ready</td><td class="mono"><strong>${cur.publish_ready_rate}%</strong></td></tr>
            <tr><td>Trượt Hard Gate Tầng 0</td><td class="mono"><strong>${cur.hard_gate_fail_rate}%</strong></td></tr>
            <tr><td>FPR (đăng nhầm lỗi)</td><td class="mono"><strong>${(cur.fpr * 100).toFixed(1)}%</strong></td></tr>
            <tr><td>Tỷ lệ đạt Logo</td><td class="mono"><strong>${cur.logo_pass_rate}%</strong></td></tr>
            <tr><td>Tỷ lệ đạt Âm thanh</td><td class="mono"><strong>${cur.audio_pass_rate}%</strong></td></tr>
          </tbody>
        </table>
      </div>
    </div>
  `;
}

function renderCodeJson() {
  const sample = {
    summary: DATA.summary,
    validation: {
      human_iaa: DATA.validation.human_iaa,
      ai_vs_human_kappa: DATA.validation.ai_vs_human_kappa,
      calibration: DATA.validation.calibration,
      default_confusion: DATA.validation.default_confusion,
      perturbation_sanity_rate_pct: DATA.validation.perturbation_sanity.rate_pct,
    },
    attribution_pareto: DATA.attribution.pareto.map((p) => ({
      layer: p.layer,
      count: p.count,
      share_pct: p.share_pct,
      video_ids: p.video_ids,
    })),
  };
  document.getElementById("json-preview").textContent = JSON.stringify(sample, null, 2);
}

async function boot() {
  initTabs();
  try {
    const res = await fetch("data/eval_results.json?v=4");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    DATA = await res.json();
    renderHeaderPills();
    renderVideoList();
    renderVideoDetail();
    renderValidationTab();
    renderLoopTab();
    renderCodeJson();
  } catch (err) {
    document.getElementById("header-pills").innerHTML = `<span class="pill fail">Lỗi tải eval_results.json: ${esc(err.message)}</span>`;
  }
}

boot();
