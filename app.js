let DATA = null;
let selectedVideoId = "V01";
let selectedLayer = null;
let selectedCicdIdx = 0;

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

function shortModelLabel(modelUsed) {
  if (!modelUsed) return "";
  const s = String(modelUsed);
  if (s.includes("Ghép") || s.includes("Hybrid")) return "AI + video/ảnh gốc";
  if (s.includes("Veo 3.1 Lite")) return "Veo 3.1 Lite";
  if (s.includes("Hailuo")) return "Hailuo 3 Max";
  if (s.includes("Thử") || s.includes("Perturbation")) return "Thử bắt lỗi";
  if (s.includes("Video gốc") || s.includes("Clip gốc")) return "Video gốc";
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
    .map(([_, g]) => {
      const st = g.passed ? "pass" : g.severity === "soft" ? "warn" : "fail";
      const txt = g.passed ? "Đạt" : g.severity === "soft" ? "Cảnh báo" : "Trượt cứng";
      return `
        <tr>
          <td>${esc(g.label)}</td>
          <td class="mono">${esc(g.value)}</td>
          <td style="color:var(--muted)">${esc(g.threshold)}</td>
          <td><span class="badge ${st}">${txt}</span></td>
        </tr>
      `;
    })
    .join("");

  const logoStrip = t0.details.logo.timeline
    .map((pt) => `<span>${pt.t}s: ${pt.passed ? "✓" : "✗"} match ${pt.match_score}, nét ${pt.sharpness_ratio}</span>`)
    .join("");

  const ocrObj = t0.details.packaging_ocr;
  const ocrHtml = ocrObj
    ? `<div class="ocr-line ${ocrObj.passed ? "pass" : "warn"}">
        <strong>OCR đọc trên bao bì (đã che logo, tiêu đề và CTA ghép ngoài):</strong> ${esc(ocrObj.reason)}<br>
        <span class="mono" style="font-size:0.8rem;">"${esc(ocrObj.ocr_snippet || "(không có chữ)")}"</span>
      </div>`
    : "";

  const dimRows = Object.values(t1.dimensions)
    .map((d) => {
      const detailTxt = d.checks.map((c) => `${c.pass ? "✓" : "✗"} ${esc(c.name)}`).join("<br>");
      return `
        <tr>
          <td><strong>${esc(d.label)}</strong></td>
          <td class="mono"><strong>${d.passed_count}/${d.total_count}</strong></td>
          <td>${detailTxt}</td>
        </tr>`;
    })
    .join("");

  const vetosHtml =
    t1.vetos.length > 0
      ? `<div class="note warn"><strong>Lý do phủ quyết (${t1.vetos.length}):</strong> ${t1.vetos.map((vt) => esc(vt)).join(" · ")}</div>`
      : "";

  const layerTxt =
    v.primary_layer && v.primary_layer !== "None"
      ? `<span class="badge fail">${esc(v.primary_layer)}</span>`
      : `<span class="badge pass">Không có lỗi cần sửa</span>`;

  document.getElementById("video-detail").innerHTML = `
    <div class="detail-head">
      <div>
        <h3>${esc(v.id)} — ${esc(v.title)}</h3>
        <div class="detail-meta">
          Nhãn chuẩn: <strong>${esc(v.gold_label)}</strong> · ${t0.tech.width}×${t0.tech.height} · ${t0.tech.fps} fps · ${t0.tech.file_size_kb} KB
        </div>
      </div>
      <div style="text-align:right;">
        <span class="badge ${badgeClass(dec)}" style="font-size:0.88rem; padding:3px 10px;">${esc(decisionLabel(dec))}</span>
        <div class="detail-meta">p = <strong>${t1.p_publish_ready.toFixed(2)}</strong> · lệch Judge = ${t1.judge_disagreement.toFixed(2)}</div>
      </div>
    </div>

    <div class="player-stage">
      <video src="${esc(v.src)}?v=6" poster="${esc(v.thumb)}" controls playsinline preload="metadata"></video>
    </div>

    <div class="keyframe-strip">
      ${v.frames.map((f) => `<div class="kf-box"><img src="${esc(f.src)}" alt="frame ${f.t}s"><span>${f.t}s</span></div>`).join("")}
    </div>

    <p><strong>Cách tạo video:</strong> ${esc(v.source_ref || v.model_used || "")}</p>
    <p><strong>Nhận xét:</strong> ${esc(v.notes)}</p>
    <p><strong>Tầng Agent liên quan:</strong> ${layerTxt}</p>
    ${vetosHtml}

    <h3>Kết quả đo Tầng 0 (FFmpeg, OpenCV, Windows OCR)</h3>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Cổng</th><th>Giá trị đo</th><th>Ngưỡng</th><th>Trạng thái</th></tr></thead>
        <tbody>${gateRows}</tbody>
      </table>
    </div>
    <div class="logo-strip"><strong>Logo theo thời gian:</strong> ${logoStrip}</div>
    ${ocrHtml}

    <h3>Bảng điểm Tầng 1 (12 tiêu chí)</h3>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Trục đánh giá</th><th>Điểm</th><th>Chi tiết</th></tr></thead>
        <tbody>${dimRows}</tbody>
      </table>
    </div>
    <p style="font-size:0.86rem; color:var(--muted); margin-top:6px;">
      Điểm từng Judge (kịch bản kiểm thử): VLM-A = ${t1.judge_panel_probs.vlm_a} · VLM-B = ${t1.judge_panel_probs.vlm_b} · Brief Judge = ${t1.judge_panel_probs.brief_judge}
    </p>

    <div class="prompt-card">
      <div class="prompt-header">
        <h3>Prompt tạo video (${esc(v.id)})</h3>
        <button class="copy-btn" type="button" id="copy-prompt-btn">Sao chép prompt</button>
      </div>
      <div class="prompt-meta">
        <span><strong>Nguồn:</strong> ${esc(v.source_ref || "Không ghi rõ")}</span>
        <span><strong>Model:</strong> ${esc(v.model_used || "Không ghi rõ")}</span>
        <span><strong>Chi phí:</strong> ${esc(v.credit_cost != null ? v.credit_cost : "0")}</span>
      </div>
      <pre class="prompt-box" id="active-prompt-text">${esc(v.generation_prompt || "(Không có prompt)")}</pre>
      <div class="prompt-notes">
        <div><strong>Hậu kỳ / chữ chèn:</strong> ${esc(v.post_spec || "Ghép lớp thương hiệu chuẩn.")}</div>
        <div><strong>Đối chiếu Prompt → Kết quả:</strong> ${esc(v.prompt_eval_note || v.notes)}</div>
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
      }, 1600);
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
    <div class="stat-item">
      <div class="stat-label">FPR (đăng nhầm lỗi)</div>
      <div class="stat-val">${(cm.fpr * 100).toFixed(1)}%</div>
      <div class="stat-note">Precision@Publish: ${(cm.precision_publish * 100).toFixed(0)}%</div>
    </div>
    <div class="stat-item">
      <div class="stat-label">Bắt lỗi cài sẵn</div>
      <div class="stat-val">${val.perturbation_sanity.passed}/${val.perturbation_sanity.total}</div>
      <div class="stat-note">${val.perturbation_sanity.rate_pct}% đúng cổng</div>
    </div>
    <div class="stat-item">
      <div class="stat-label">Đồng thuận (α / κ)</div>
      <div class="stat-val">${val.human_iaa.krippendorff_alpha} / ${val.ai_vs_human_kappa}</div>
      <div class="stat-note">Brier ${val.calibration.brier} · ECE ${val.calibration.ece}</div>
    </div>
    <div class="stat-item">
      <div class="stat-label">Chuyển người duyệt</div>
      <div class="stat-val">${cm.human_review}/${DATA.summary.total_videos}</div>
      <div class="stat-note">Tự xử lý ${cm.coverage_pct.toFixed(1)}%</div>
    </div>
  `;

  const negTotal = DATA.videos.filter((x) => x.gold_label !== "Publish-Ready").length;
  const leakedT0 = DATA.videos.filter((x) => x.tier0.passed && x.gold_label !== "Publish-Ready");
  const leakedIds = leakedT0.map((x) => `<code>${esc(x.id)}</code>`).join(", ");
  const rejectedT1 = leakedT0.filter((x) => x.tier1.decision_default === "Auto-Reject").map((x) => `<code>${esc(x.id)}</code>`).join(", ");
  const hitlT2 = leakedT0.filter((x) => x.tier1.decision_default === "Human Review").map((x) => `<code>${esc(x.id)}</code>`).join(", ");

  document.getElementById("val-comparison").innerHTML = `
    <div class="grid-2">
      <div class="note warn" style="margin:0;">
        <strong>Chỉ chạy Tầng 0 kỹ thuật cứng:</strong><br>
        Lọt <strong>${val.tier0_only_fp}/${negTotal}</strong> video lỗi (FPR = <strong>${(val.tier0_only_fpr * 100).toFixed(1)}%</strong>): ${leakedIds || "không có"}.
      </div>
      <div class="note" style="margin:0;">
        <strong>Chạy đủ phễu 3 tầng + OCR:</strong><br>
        Tầng 1 chặn ${rejectedT1 || "các ca vi phạm"}; Tầng 2 nhận ${hitlT2 || "các ca biên"}. FPR còn <strong>${(cm.fpr * 100).toFixed(1)}%</strong>.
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
        <div class="cm-cell head">Tự duyệt</div>
        <div class="cm-cell head">Loại / Chờ</div>
        <div class="cm-cell head">Đạt</div>
        <div class="cm-cell good"><div class="big">${c.tp}</div><div>TP</div></div>
        <div class="cm-cell"><div class="big">${c.fn}</div><div>FN</div></div>
        <div class="cm-cell head">Lỗi</div>
        <div class="cm-cell bad"><div class="big">${c.fp}</div><div>FP</div></div>
        <div class="cm-cell good"><div class="big">${c.tn}</div><div>TN</div></div>
      </div>
      <p style="font-size:0.86rem; color:var(--muted); margin:8px 0 0;">
        Đẩy người duyệt: <strong>${c.human}</strong>/${DATA.videos.length} video (${c.humanRatePct.toFixed(0)}%).
      </p>
    `;

    document.getElementById("live-metrics").innerHTML = `
      <div class="table-wrap">
        <table>
          <tbody>
            <tr><td>Tỷ lệ tự xử lý (Coverage)</td><td class="mono"><strong>${c.coveragePct.toFixed(1)}%</strong></td></tr>
            <tr><td>Precision@Publish</td><td class="mono"><strong>${(c.precision * 100).toFixed(1)}%</strong></td></tr>
            <tr><td>FPR (đăng nhầm lỗi)</td><td class="mono"><strong>${(c.fpr * 100).toFixed(1)}%</strong></td></tr>
            <tr><td>Recall (nhận đúng ca đạt)</td><td class="mono"><strong>${(c.recall * 100).toFixed(1)}%</strong></td></tr>
          </tbody>
        </table>
      </div>
    `;
  };

  ["thr-approve", "thr-reject", "thr-disagree"].forEach((id) => {
    document.getElementById(id).addEventListener("input", updateSliders);
  });
  updateSliders();

  const pts = val.risk_coverage_curve;
  const W = 760, H = 210, padL = 48, padR = 24, padT = 16, padB = 30;
  const xOf = (i) => padL + (i / (pts.length - 1)) * (W - padL - padR);
  const yCov = (v) => padT + (1 - v / 100) * (H - padT - padB);
  const covLine = pts.map((p, i) => `${i === 0 ? "M" : "L"} ${xOf(i).toFixed(1)} ${yCov(p.coverage_pct).toFixed(1)}`).join(" ");
  const fprLine = pts.map((p, i) => `${i === 0 ? "M" : "L"} ${xOf(i).toFixed(1)} ${yCov(p.fpr * 100).toFixed(1)}`).join(" ");

  document.getElementById("rc-chart").innerHTML = `
    <div style="overflow-x:auto; border:1px solid var(--border); border-radius:4px; padding:10px; background:#fff;">
      <svg viewBox="0 0 ${W} ${H}" style="width:100%; max-width:${W}px; display:block; margin:0 auto;">
        <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${H - padB}" stroke="#a1a1aa"/>
        <line x1="${padL}" y1="${H - padB}" x2="${W - padR}" y2="${H - padB}" stroke="#a1a1aa"/>
        ${[0, 50, 100].map((v) => `<line x1="${padL}" y1="${yCov(v)}" x2="${W - padR}" y2="${yCov(v)}" stroke="#f4f4f5"/><text x="${padL - 8}" y="${yCov(v) + 4}" text-anchor="end" font-size="11" fill="#52525b">${v}%</text>`).join("")}
        ${pts.map((p, i) => (i % 2 === 0 ? `<text x="${xOf(i)}" y="${H - 10}" text-anchor="middle" font-size="11" fill="#52525b">${p.approve_thr.toFixed(2)}</text>` : "")).join("")}
        <path d="${covLine}" fill="none" stroke="#0f766e" stroke-width="2"/>
        <path d="${fprLine}" fill="none" stroke="#b91c1c" stroke-width="2"/>
        ${pts.map((p, i) => `<circle cx="${xOf(i)}" cy="${yCov(p.coverage_pct)}" r="2.8" fill="#0f766e"/><circle cx="${xOf(i)}" cy="${yCov(p.fpr * 100)}" r="2.8" fill="#b91c1c"/>`).join("")}
        <rect x="${W - 210}" y="10" width="12" height="3" fill="#0f766e"/><text x="${W - 192}" y="15" font-size="11" fill="#18181b">Coverage (% tự xử lý)</text>
        <rect x="${W - 210}" y="25" width="12" height="3" fill="#b91c1c"/><text x="${W - 192}" y="30" font-size="11" fill="#18181b">FPR (% đăng nhầm lỗi)</text>
      </svg>
    </div>
  `;

  document.getElementById("sanity-table").innerHTML = `
    <table>
      <thead><tr><th>Video</th><th>Lỗi cài sẵn</th><th>Cổng kỳ vọng</th><th>Giá trị đo</th><th>Kết quả</th></tr></thead>
      <tbody>
        ${val.perturbation_sanity.cases
          .map(
            (c) => `
          <tr>
            <td class="mono"><strong>${esc(c.id)}</strong></td>
            <td>${esc(c.title)}</td>
            <td class="mono">${esc(c.expected_gate)}</td>
            <td class="mono">${esc(c.value)}</td>
            <td><span class="badge ${c.caught ? "pass" : "fail"}">${c.caught ? "Bắt đúng" : "Bỏ sót"}</span></td>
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
        <div class="mono" style="text-align:right;">${row.count} lỗi (${row.share_pct}%)</div>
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
      <div class="note" style="margin:0;">
        <strong>${esc(sel.layer)}</strong> (${sel.count}/${DATA.attribution.total_failures} lỗi, tích lũy ${sel.cumulative_pct}%) — ${esc(sel.fix)}
        <div style="margin-top:8px; display:flex; gap:6px; flex-wrap:wrap;">
          ${vids.map((v) => `<span class="badge fail">${esc(v.id)}: ${esc(v.title)}</span>`).join("")}
        </div>
      </div>
    `;
  }

  const runs = DATA.attribution.cicd_runs;
  document.getElementById("cicd-buttons").innerHTML = runs
    .map(
      (r, idx) => `
      <button class="cicd-btn ${idx === selectedCicdIdx ? "active" : ""}" data-idx="${idx}">
        ${esc(r.version)} · ${esc(r.gate_status)}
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
      <div class="rule-box">
        <div style="margin-bottom:6px;"><span class="badge ${badgeClass(cur.gate_status)}">${esc(cur.gate_status)}</span></div>
        <div><strong>Thay đổi:</strong> ${esc(cur.change)}</div>
        <p style="margin:8px 0 0; color:var(--muted); font-size:0.9rem;">${esc(cur.reason)}</p>
      </div>
      <div class="table-wrap">
        <table>
          <tbody>
            <tr><td>Tỷ lệ đạt xuất bản</td><td class="mono"><strong>${cur.publish_ready_rate}%</strong></td></tr>
            <tr><td>Trượt Tầng 0</td><td class="mono"><strong>${cur.hard_gate_fail_rate}%</strong></td></tr>
            <tr><td>FPR</td><td class="mono"><strong>${(cur.fpr * 100).toFixed(1)}%</strong></td></tr>
            <tr><td>Đạt Logo / Âm thanh</td><td class="mono"><strong>${cur.logo_pass_rate}% / ${cur.audio_pass_rate}%</strong></td></tr>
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
    const res = await fetch("data/eval_results.json?v=6");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    DATA = await res.json();
    renderVideoList();
    renderVideoDetail();
    renderValidationTab();
    renderLoopTab();
    renderCodeJson();
  } catch (err) {
    document.getElementById("video-detail").innerHTML = `<div class="note warn">Không tải được eval_results.json: ${esc(err.message)}</div>`;
  }
}

boot();
