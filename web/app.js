(function () {
  "use strict";

  const DATA = window.AERO_DATA;
  const USD_TO_PHP = DATA.metadata.usd_to_php || 58.0;

  // ---------- Application State ----------
  const state = {
    partId: "uav_motor_mount",
    matA: "bambu_pet_cf",
    matB: "formlabs_rigid_10k",
    ambientWet: true,
    currency: "PHP",
    loadN: 36,
    tempC: 68,
    slicePct: 100,
    viewMode: "material", // material | stress | wire
    volKgYr: 6,
    tableFilter: "ALL",
    search: "",
    sortKey: "youngs_modulus_xy_mpa",
    sortDir: -1,
    activeMission: "motor_mount",
    weights: { ...DATA.mission_profiles.motor_mount.weights },
    // Shared synced orbit camera
    yaw: 0.58,
    pitch: 0.42,
    zoom: 1.55,
  };

  const AXIS_META = [
    ["specific_stiffness", "Specific Stiffness (Wet)"],
    ["z_isotropy", "Z-Axis Isotropy"],
    ["hardness_wear", "Shore Hardness"],
    ["thermal_humidity", "Heat & PH Humidity"],
    ["printability", "Printability"],
    ["accessibility_cost", "PH Access & Cost"],
    ["surface_precision", "Surface Ra & Precision"],
  ];

  // ---------- Mechanics Solver (matches src/mechanics_solver.py) ----------
  function thermalKnockdown(tempC, hdt045, hdt180) {
    const tOnset = Math.max(25, 0.70 * hdt180);
    if (tempC <= tOnset) return 1.0;
    const tRef = Math.max(tOnset + 8, hdt045);
    if (tempC >= tRef) return 0.25;
    const u = (tempC - tOnset) / (tRef - tOnset);
    return Math.max(0.25, 1.0 - 0.75 * (3 * u * u - 2 * u * u * u));
  }

  function getMat(id) {
    return DATA.materials.find((m) => m.id === id) || DATA.materials[0];
  }
  function getPart(id) {
    return DATA.parts.find((p) => p.id === id) || DATA.parts[0];
  }

  function evaluatePart(mat, part, loadN, tempC, ambientWet) {
    const axis = (part.dominant_stress_axis || "XY").toUpperCase();
    const eBase = axis === "Z" ? mat.youngs_modulus_z_mpa : mat.youngs_modulus_xy_mpa;
    const sfBase = axis === "Z" ? mat.flex_strength_z_mpa : mat.flex_strength_xy_mpa;
    const wetE = ambientWet ? 1 - mat.wet_modulus_loss_pct / 100 : 1;
    const wetS = ambientWet ? 1 - mat.wet_strength_loss_pct / 100 : 1;
    const therm = thermalKnockdown(tempC, mat.hdt_045_c, mat.hdt_180_c);

    const eEff = eBase * wetE * therm;
    const sfEff = sfBase * wetS * therm;

    const L = part.beam_length_mm;
    const b = part.beam_width_mm;
    const t = part.beam_thickness_mm;
    const I = (b * t * t * t) / 12;
    const sigma = (loadN * L * (t / 2)) / I;
    const defl = (loadN * L * L * L) / (3 * eEff * I);
    const fos = sigma > 1e-6 ? sfEff / sigma : 99.9;
    const stressRatio = sfEff > 1e-6 ? sigma / sfEff : 2.0;

    const waste = mat.process === "FDM" ? 1.08 : 1.18;
    const massG = part.solid_volume_cm3 * mat.density_g_cm3;
    const costUsd = ((massG * waste) / 1000) * mat.ph_usd_per_kg;
    const costPhp = costUsd * USD_TO_PHP;
    const printMin = (part.solid_volume_cm3 / Math.max(1, mat.volumetric_rate_cm3_hr)) * 60;
    const totalMin = printMin + mat.post_cure_minutes + (mat.process === "FDM" ? 5 : 15);

    const passDef = defl <= part.max_allowable_deflection_mm;
    const passFos = fos >= part.required_fos;
    const passTherm = mat.hdt_045_c >= tempC + 10;

    return {
      eEff,
      sfEff,
      therm,
      wetE,
      sigma,
      defl,
      fos,
      stressRatio,
      massG,
      costUsd,
      costPhp,
      totalMin,
      passDef,
      passFos,
      passTherm,
      passAll: passDef && passFos && passTherm,
    };
  }

  function fmtCost(usd, php) {
    return state.currency === "PHP"
      ? `₱${Math.round(php).toLocaleString()}`
      : `$${usd < 10 ? usd.toFixed(2) : usd.toFixed(0)}`;
  }

  // ---------- Minimal Matrix Math for WebGL ----------
  function mat4Perspective(fov, aspect, near, far) {
    const f = 1 / Math.tan(fov / 2);
    const nf = 1 / (near - far);
    return new Float32Array([
      f / aspect, 0, 0, 0,
      0, f, 0, 0,
      0, 0, (far + near) * nf, -1,
      0, 0, 2 * far * near * nf, 0,
    ]);
  }
  function mat4Multiply(a, b) {
    const out = new Float32Array(16);
    for (let i = 0; i < 4; i++) {
      const b0 = b[i * 4], b1 = b[i * 4 + 1], b2 = b[i * 4 + 2], b3 = b[i * 4 + 3];
      out[i * 4] = a[0] * b0 + a[4] * b1 + a[8] * b2 + a[12] * b3;
      out[i * 4 + 1] = a[1] * b0 + a[5] * b1 + a[9] * b2 + a[13] * b3;
      out[i * 4 + 2] = a[2] * b0 + a[6] * b1 + a[10] * b2 + a[14] * b3;
      out[i * 4 + 3] = a[3] * b0 + a[7] * b1 + a[11] * b2 + a[15] * b3;
    }
    return out;
  }
  function mat4Orbit(yaw, pitch, dist) {
    const cy = Math.cos(yaw), sy = Math.sin(yaw);
    const cp = Math.cos(pitch), sp = Math.sin(pitch);
    // R = Rx(pitch) * Ry(yaw), translated by -dist along Z
    return new Float32Array([
      cy, sy * sp, -sy * cp, 0,
      0, cp, sp, 0,
      sy, -cy * sp, cy * cp, 0,
      0, 0, -dist, 1,
    ]);
  }
  function hexToRgb(hex) {
    const clean = hex.replace("#", "");
    return [
      parseInt(clean.slice(0, 2), 16) / 255,
      parseInt(clean.slice(2, 4), 16) / 255,
      parseInt(clean.slice(4, 6), 16) / 255,
    ];
  }

  // ---------- WebGL Dual Viewport Renderer ----------
  const VERT_SRC = `
    attribute vec3 aPos;
    attribute vec3 aNorm;
    uniform mat4 uProj;
    uniform mat4 uView;
    uniform float uBend;
    varying vec3 vNorm;
    varying vec3 vLocal;
    varying float vStress;
    varying vec3 vWorldPos;
    void main() {
      // Normalize X span [-0.5, 0.5] -> cantilevered deflection u = clamp(x + 0.5, 0, 1)
      float u = clamp(aPos.x + 0.5, 0.0, 1.0);
      float bendCurve = u * u * (1.5 - 0.5 * u);
      vec3 displaced = aPos;
      displaced.z -= uBend * bendCurve;
      vLocal = aPos;
      vStress = clamp((1.0 - u) * 0.85 + abs(aPos.z) * 0.75, 0.0, 1.0);
      vec4 viewPos = uView * vec4(displaced, 1.0);
      vWorldPos = displaced;
      vNorm = normalize(mat3(uView) * aNorm);
      gl_Position = uProj * viewPos;
    }
  `;

  const FRAG_SRC = `
    precision mediump float;
    varying vec3 vNorm;
    varying vec3 vLocal;
    varying float vStress;
    varying vec3 vWorldPos;
    uniform vec3 uBaseColor;
    uniform float uIsFDM;
    uniform float uSliceX;
    uniform float uStressScale;
    uniform int uMode; // 0=material, 1=stress, 2=xray/layers
    uniform float uTime;

    vec3 stressColor(float t) {
      t = clamp(t, 0.0, 1.0);
      vec3 c0 = vec3(0.08, 0.32, 0.78);
      vec3 c1 = vec3(0.08, 0.78, 0.58);
      vec3 c2 = vec3(0.98, 0.82, 0.14);
      vec3 c3 = vec3(0.95, 0.20, 0.16);
      if (t < 0.33) return mix(c0, c1, t / 0.33);
      if (t < 0.66) return mix(c1, c2, (t - 0.33) / 0.33);
      return mix(c2, c3, (t - 0.66) / 0.34);
    }

    void main() {
      if (vLocal.x > uSliceX) discard;

      vec3 N = normalize(vNorm);
      if (!gl_FrontFacing) N = -N;

      // FDM vs SLA surface microstructure
      float layerWave = 0.0;
      if (uIsFDM > 0.5) {
        float freq = 140.0;
        layerWave = sin(vLocal.z * freq * 3.14159);
        N = normalize(N + vec3(0.0, 0.0, layerWave * 0.16));
      }

      vec3 L1 = normalize(vec3(0.55, 0.75, 0.85));
      vec3 L2 = normalize(vec3(-0.7, -0.3, 0.5));
      vec3 V = vec3(0.0, 0.0, 1.0);
      float diff1 = max(dot(N, L1), 0.0);
      float diff2 = max(dot(N, L2), 0.0) * 0.35;
      float specPow = uIsFDM > 0.5 ? 22.0 : 96.0;
      float specAmt = uIsFDM > 0.5 ? 0.16 : 0.62;
      vec3 H = normalize(L1 + V);
      float spec = pow(max(dot(N, H), 0.0), specPow) * specAmt;
      float fresnel = pow(1.0 - max(dot(N, V), 0.0), 3.0) * (uIsFDM > 0.5 ? 0.18 : 0.42);

      vec3 albedo = uBaseColor;
      if (uIsFDM > 0.5 && uMode == 0) {
        // Subtle carbon-fiber matte speckle + layer striation darkening
        float grain = fract(sin(dot(vLocal.xy * 210.0, vec2(12.9898, 78.233))) * 43758.5453);
        albedo *= 0.90 + 0.08 * layerWave + 0.06 * grain;
      } else if (uMode == 0) {
        // SLA silky glass-like tint
        albedo = mix(albedo, vec3(0.95, 0.97, 1.0), 0.14);
      }

      if (uMode == 1) {
        albedo = stressColor(vStress * uStressScale);
      } else if (uMode == 2) {
        if (uIsFDM > 0.5) {
          float band = smoothstep(0.62, 0.95, abs(sin(vLocal.z * 95.0)));
          albedo = mix(vec3(0.07, 0.25, 0.22), vec3(0.16, 0.92, 0.64), band);
        } else {
          albedo = mix(vec3(0.32, 0.18, 0.08), vec3(0.99, 0.66, 0.26), 0.45 + 0.55 * fresnel);
        }
      }

      // Highlight sliced cross-section face tint
      float cutEdge = smoothstep(0.015, 0.0, abs(vLocal.x - uSliceX));
      vec3 lit = albedo * (0.24 + 0.72 * diff1 + diff2) + vec3(spec) + albedo * fresnel;
      if (cutEdge > 0.01) {
        lit = mix(lit, vec3(1.0, 0.96, 0.75), cutEdge * 0.45);
      }
      if (!gl_FrontFacing) {
        lit *= uIsFDM > 0.5 ? 0.68 : 0.85;
      }
      gl_FragColor = vec4(lit, 1.0);
    }
  `;

  function createGLContext(canvas) {
    const gl = canvas.getContext("webgl", { antialias: true, alpha: true });
    if (!gl) return null;
    function compile(type, src) {
      const sh = gl.createShader(type);
      gl.shaderSource(sh, src);
      gl.compileShader(sh);
      if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
        console.error(gl.getShaderInfoLog(sh));
        return null;
      }
      return sh;
    }
    const vs = compile(gl.VERTEX_SHADER, VERT_SRC);
    const fs = compile(gl.FRAGMENT_SHADER, FRAG_SRC);
    const prog = gl.createProgram();
    gl.attachShader(prog, vs);
    gl.attachShader(prog, fs);
    gl.linkProgram(prog);
    gl.useProgram(prog);
    gl.enable(gl.DEPTH_TEST);

    return {
      gl,
      prog,
      posBuf: gl.createBuffer(),
      normBuf: gl.createBuffer(),
      vertCount: 0,
      attribs: {
        aPos: gl.getAttribLocation(prog, "aPos"),
        aNorm: gl.getAttribLocation(prog, "aNorm"),
      },
      unis: {
        uProj: gl.getUniformLocation(prog, "uProj"),
        uView: gl.getUniformLocation(prog, "uView"),
        uBend: gl.getUniformLocation(prog, "uBend"),
        uBaseColor: gl.getUniformLocation(prog, "uBaseColor"),
        uIsFDM: gl.getUniformLocation(prog, "uIsFDM"),
        uSliceX: gl.getUniformLocation(prog, "uSliceX"),
        uStressScale: gl.getUniformLocation(prog, "uStressScale"),
        uMode: gl.getUniformLocation(prog, "uMode"),
        uTime: gl.getUniformLocation(prog, "uTime"),
      },
    };
  }

  function uploadMesh(ctx, partId) {
    if (!ctx) return;
    const mesh = DATA.meshes[partId];
    const { gl, posBuf, normBuf } = ctx;
    gl.bindBuffer(gl.ARRAY_BUFFER, posBuf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(mesh.positions), gl.STATIC_DRAW);
    gl.bindBuffer(gl.ARRAY_BUFFER, normBuf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(mesh.normals), gl.STATIC_DRAW);
    ctx.vertCount = mesh.triangle_count * 3;
  }

  function drawViewport(ctx, canvas, mat, res, timeSec) {
    if (!ctx) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.floor(canvas.clientWidth * dpr);
    const h = Math.floor(canvas.clientHeight * dpr);
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    const { gl, prog, attribs, unis, posBuf, normBuf, vertCount } = ctx;
    gl.viewport(0, 0, w, h);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.useProgram(prog);

    gl.bindBuffer(gl.ARRAY_BUFFER, posBuf);
    gl.enableVertexAttribArray(attribs.aPos);
    gl.vertexAttribPointer(attribs.aPos, 3, gl.FLOAT, false, 0, 0);

    gl.bindBuffer(gl.ARRAY_BUFFER, normBuf);
    gl.enableVertexAttribArray(attribs.aNorm);
    gl.vertexAttribPointer(attribs.aNorm, 3, gl.FLOAT, false, 0, 0);

    const aspect = w / Math.max(1, h);
    gl.uniformMatrix4fv(unis.uProj, false, mat4Perspective(0.68, aspect, 0.1, 20.0));
    gl.uniformMatrix4fv(unis.uView, false, mat4Orbit(state.yaw, state.pitch, state.zoom));

    // Visual cantilever bend proportional to real computed deflection (capped nicely for visibility)
    const visualBend = Math.min(0.28, res.defl * 0.085);
    const sliceX = -0.55 + (state.slicePct / 100) * 1.15;
    const rgb = hexToRgb(mat.color_hex);
    const modeIdx = state.viewMode === "stress" ? 1 : state.viewMode === "wire" ? 2 : 0;

    gl.uniform1f(unis.uBend, visualBend);
    gl.uniform3fv(unis.uBaseColor, rgb);
    gl.uniform1f(unis.uIsFDM, mat.process === "FDM" ? 1.0 : 0.0);
    gl.uniform1f(unis.uSliceX, sliceX);
    gl.uniform1f(unis.uStressScale, Math.min(1.6, Math.max(0.22, res.stressRatio * 2.2)));
    gl.uniform1i(unis.uMode, modeIdx);
    gl.uniform1f(unis.uTime, timeSec);

    gl.drawArrays(gl.TRIANGLES, 0, vertCount);
  }

  // ---------- Browser Binary STL Export ----------
  function exportCurrentStl(partId) {
    const mesh = DATA.meshes[partId];
    const size = mesh.size_mm;
    const scale = Math.max(size[0], size[1], size[2]);
    const pos = mesh.positions;
    const nrm = mesh.normals;
    const triCount = mesh.triangle_count;
    const buf = new ArrayBuffer(84 + triCount * 50);
    const view = new DataView(buf);
    const header = `BOXBoxee ${partId} STL`;
    for (let i = 0; i < 80; i++) view.setUint8(i, i < header.length ? header.charCodeAt(i) : 32);
    view.setUint32(80, triCount, true);
    let off = 84;
    for (let t = 0; t < triCount; t++) {
      const bi = t * 9;
      view.setFloat32(off, nrm[bi], true); off += 4;
      view.setFloat32(off, nrm[bi + 1], true); off += 4;
      view.setFloat32(off, nrm[bi + 2], true); off += 4;
      for (let v = 0; v < 9; v++) {
        view.setFloat32(off, pos[bi + v] * scale, true);
        off += 4;
      }
      view.setUint16(off, 0, true); off += 2;
    }
    const blob = new Blob([buf], { type: "application/octet-stream" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${partId}.stl`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  // ---------- Render UI Controls & KPIs ----------
  function buildControls() {
    // Part tabs
    const tabs = document.getElementById("partTabs");
    tabs.innerHTML = "";
    DATA.parts.forEach((p) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "part-tab" + (p.id === state.partId ? " active" : "");
      btn.textContent = p.name;
      btn.addEventListener("click", () => {
        state.partId = p.id;
        state.loadN = Math.round(p.tip_load_n);
        state.tempC = Math.round(p.operating_temp_c);
        document.getElementById("loadSlider").value = state.loadN;
        document.getElementById("tempSlider").value = state.tempC;
        uploadMesh(glA, state.partId);
        uploadMesh(glB, state.partId);
        syncUI();
      });
      tabs.appendChild(btn);
    });

    // Material selects
    const selA = document.getElementById("selectA");
    const selB = document.getElementById("selectB");
    [selA, selB].forEach((sel, idx) => {
      sel.innerHTML = "";
      DATA.materials.forEach((m) => {
        const opt = document.createElement("option");
        opt.value = m.id;
        opt.textContent = `${m.brand} ${m.name} (${m.process})`;
        sel.appendChild(opt);
      });
      sel.value = idx === 0 ? state.matA : state.matB;
      sel.addEventListener("change", () => {
        if (idx === 0) state.matA = sel.value;
        else state.matB = sel.value;
        syncUI();
      });
    });

    // Mission presets
    const presets = document.getElementById("missionPresets");
    presets.innerHTML = "";
    Object.entries(DATA.mission_profiles).forEach(([pid, pinfo]) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "chip" + (pid === state.activeMission ? " active" : "");
      b.textContent = pinfo.label;
      b.addEventListener("click", () => {
        state.activeMission = pid;
        state.weights = { ...pinfo.weights };
        document.querySelectorAll("#missionPresets .chip").forEach((c) => c.classList.remove("active"));
        b.classList.add("active");
        buildWeightSliders();
        renderRankings();
      });
      presets.appendChild(b);
    });

    buildWeightSliders();
  }

  function buildWeightSliders() {
    const wrap = document.getElementById("weightSliders");
    wrap.innerHTML = "";
    AXIS_META.forEach(([key, label]) => {
      const val = Math.round((state.weights[key] || 0) * 100);
      const row = document.createElement("label");
      row.className = "w-row";
      row.innerHTML = `<div class="w-row-head"><span>${label}</span><strong id="wv_${key}">${val}%</strong></div>
        <input type="range" min="0" max="45" step="1" value="${val}" data-wkey="${key}" />`;
      row.querySelector("input").addEventListener("input", (e) => {
        state.weights[key] = Number(e.target.value) / 100;
        document.getElementById(`wv_${key}`).textContent = `${e.target.value}%`;
        renderRankings();
      });
      wrap.appendChild(row);
    });
  }

  function renderKpis(containerId, badgeId, hudId, mat, part, res) {
    const el = document.getElementById(containerId);
    el.innerHTML = `
      <div class="kpi"><div class="kpi-label">Effective E (${part.dominant_stress_axis})</div><div class="kpi-val">${(res.eEff / 1000).toFixed(2)} GPa</div><div class="kpi-sub">Therm ×${res.therm.toFixed(2)} · Wet ×${res.wetE.toFixed(2)}</div></div>
      <div class="kpi"><div class="kpi-label">Tip Deflection</div><div class="kpi-val">${res.defl.toFixed(3)} mm</div><div class="kpi-sub">Limit ${part.max_allowable_deflection_mm} mm</div></div>
      <div class="kpi"><div class="kpi-label">FOS / Shore</div><div class="kpi-val">${res.fos.toFixed(2)} · ${mat.shore_hardness}${mat.shore_scale}</div><div class="kpi-sub">Req FOS ≥ ${part.required_fos.toFixed(1)}</div></div>
      <div class="kpi"><div class="kpi-label">Mass / Part Cost</div><div class="kpi-val">${res.massG.toFixed(1)} g</div><div class="kpi-sub">${fmtCost(res.costUsd, res.costPhp)} · ${Math.round(res.totalMin)} min</div></div>
    `;
    const badge = document.getElementById(badgeId);
    badge.textContent = res.passAll ? "PASS · FLIGHT READY" : !res.passTherm ? "FAIL · HDT SOFTENING" : !res.passDef ? "FAIL · EXCESS FLEX" : "FAIL · FOS LOW";
    badge.className = "vp-hud-br " + (res.passAll ? "pass" : "fail");
    document.getElementById(hudId).textContent = `${mat.process} · Ra ${mat.surface_roughness_ra_um} µm · Tol ±${mat.dimensional_tolerance_mm} mm`;
  }

  function renderVerdict(matA, matB, resA, resB, part) {
    const deflWinner = resA.defl <= resB.defl ? matA : matB;
    const costWinner = resA.costUsd <= resB.costUsd ? matA : matB;
    const ratio = (Math.max(resA.costUsd, resB.costUsd) / Math.max(0.01, Math.min(resA.costUsd, resB.costUsd))).toFixed(1);
    const bar = document.getElementById("verdictBar");
    bar.innerHTML = `
      <div><strong>${part.name}:</strong> ${part.uav_role_note}</div>
      <div class="verdict-muted">
        Stiffer: <strong style="color:${deflWinner.process === "FDM" ? "#6ee7b7" : "#fdba74"}">${deflWinner.name}</strong> ·
        Cheaper: <strong style="color:#38bdf8">${costWinner.name}</strong> (${ratio}× cost delta) ·
        Manila PH mode: <strong>${state.ambientWet ? "75% RH Wet" : "Sealed Drybox"}</strong>
      </div>
    `;
  }

  // ---------- Dynamic SVG Charts ----------
  function renderAshby() {
    const svg = document.getElementById("ashbySvg");
    const W = 760, H = 360, pad = { l: 64, r: 28, t: 22, b: 44 };
    const xMin = 1.03, xMax = 1.74;
    const yMin = Math.log10(780), yMax = Math.log10(13500);
    const sx = (rho) => pad.l + ((rho - xMin) / (xMax - xMin)) * (W - pad.l - pad.r);
    const sy = (E) => H - pad.b - ((Math.log10(E) - yMin) / (yMax - yMin)) * (H - pad.t - pad.b);

    let out = "";
    [1000, 2000, 4000, 8000, 10000].forEach((tick) => {
      const y = sy(tick);
      out += `<line x1="${pad.l}" y1="${y}" x2="${W - pad.r}" y2="${y}" stroke="#1f2d40" stroke-dasharray="3 4" />`;
      out += `<text x="${pad.l - 8}" y="${y + 4}" text-anchor="end" fill="#8ea3ba" font-size="10" font-family="monospace">${tick >= 1000 ? tick / 1000 + "k" : tick}</text>`;
    });
    [1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7].forEach((tick) => {
      const x = sx(tick);
      out += `<line x1="${x}" y1="${pad.t}" x2="${x}" y2="${H - pad.b}" stroke="#1f2d40" stroke-dasharray="3 4" />`;
      out += `<text x="${x}" y="${H - pad.b + 16}" text-anchor="middle" fill="#8ea3ba" font-size="10" font-family="monospace">${tick.toFixed(1)}</text>`;
    });
    out += `<text x="${(pad.l + W - pad.r) / 2}" y="${H - 8}" text-anchor="middle" fill="#c7d5e4" font-size="11">Density ρ (g/cm³) ← lighter airframe</text>`;
    out += `<text x="16" y="${H / 2}" text-anchor="middle" fill="#c7d5e4" font-size="11" transform="rotate(-90 16 ${H / 2})">Effective Modulus E_XY (MPa, log)</text>`;

    // Guide lines E/rho
    [2000, 4000, 7500].forEach((k) => {
      const x1 = xMin, y1 = k * x1, x2 = xMax, y2 = k * x2;
      out += `<line x1="${sx(x1)}" y1="${sy(Math.max(780, y1))}" x2="${sx(x2)}" y2="${sy(Math.min(13500, y2))}" stroke="#2f435c" stroke-dasharray="2 4" />`;
    });

    DATA.materials.filter((m) => m.family !== "Elastomer").forEach((m) => {
      const E = state.ambientWet ? m.youngs_modulus_xy_wet_mpa : m.youngs_modulus_xy_mpa;
      const cx = sx(m.density_g_cm3);
      const cy = sy(Math.max(820, E));
      const isSel = m.id === state.matA || m.id === state.matB;
      const fill = m.process === "FDM" ? "#10b981" : "#f97316";
      const r = isSel ? 9.5 : 6.8;
      if (m.process === "FDM") {
        out += `<circle class="ashby-pt" data-mid="${m.id}" cx="${cx}" cy="${cy}" r="${r}" fill="${fill}" stroke="${isSel ? "#ffffff" : "#0a0f16"}" stroke-width="${isSel ? 2.4 : 1.2}" style="cursor:pointer" />`;
      } else {
        out += `<polygon class="ashby-pt" data-mid="${m.id}" points="${cx},${cy - r} ${cx + r},${cy} ${cx},${cy + r} ${cx - r},${cy}" fill="${fill}" stroke="${isSel ? "#ffffff" : "#0a0f16"}" stroke-width="${isSel ? 2.4 : 1.2}" style="cursor:pointer" />`;
      }
      if (isSel || ["bambu_ppa_cf", "bambu_pet_cf", "bambu_pa6_cf", "formlabs_rigid_10k", "formlabs_rigid_4000", "formlabs_tough_2000", "formlabs_durable"].includes(m.id)) {
        const align = m.density_g_cm3 > 1.55 ? "end" : "start";
        const dx = m.density_g_cm3 > 1.55 ? -12 : 10;
        out += `<text x="${cx + dx}" y="${cy + 3}" text-anchor="${align}" fill="${isSel ? "#ffffff" : "#b8c8d8"}" font-size="${isSel ? 10.5 : 9.2}" font-weight="${isSel ? 700 : 400}">${m.name}</text>`;
      }
    });

    svg.innerHTML = out;
    svg.querySelectorAll(".ashby-pt").forEach((el) => {
      el.addEventListener("click", () => {
        const m = getMat(el.dataset.mid);
        if (m.process === "FDM") {
          state.matA = m.id;
          document.getElementById("selectA").value = m.id;
        } else {
          state.matB = m.id;
          document.getElementById("selectB").value = m.id;
        }
        syncUI();
      });
    });
  }

  function renderRadar() {
    const svg = document.getElementById("radarSvg");
    const cx = 210, cy = 182, R = 122;
    const n = AXIS_META.length;
    const angle = (i) => -Math.PI / 2 + (i * 2 * Math.PI) / n;

    let out = "";
    [2, 4, 6, 8, 10].forEach((lvl) => {
      const pts = AXIS_META.map((_, i) => {
        const r = (lvl / 10) * R;
        return `${cx + r * Math.cos(angle(i))},${cy + r * Math.sin(angle(i))}`;
      }).join(" ");
      out += `<polygon points="${pts}" fill="none" stroke="#1f2d40" stroke-width="1" />`;
    });

    AXIS_META.forEach(([, lbl], i) => {
      const x = cx + R * Math.cos(angle(i));
      const y = cy + R * Math.sin(angle(i));
      const lx = cx + (R + 24) * Math.cos(angle(i));
      const ly = cy + (R + 20) * Math.sin(angle(i));
      out += `<line x1="${cx}" y1="${cy}" x2="${x}" y2="${y}" stroke="#233246" stroke-width="1" />`;
      const anchor = Math.cos(angle(i)) > 0.2 ? "start" : Math.cos(angle(i)) < -0.2 ? "end" : "middle";
      const short = lbl.split(" (")[0].replace(" & ", "/");
      out += `<text x="${lx}" y="${ly + 3}" text-anchor="${anchor}" fill="#b7c8da" font-size="9.5">${short}</text>`;
    });

    function poly(mid, color) {
      const cs = DATA.criterion_scores[mid];
      const pts = AXIS_META.map(([k], i) => {
        const r = (cs[k] / 10) * R;
        return `${cx + r * Math.cos(angle(i))},${cy + r * Math.sin(angle(i))}`;
      }).join(" ");
      return `<polygon points="${pts}" fill="${color}" fill-opacity="0.18" stroke="${color}" stroke-width="2.2" />`;
    }

    out += poly(state.matA, "#10b981");
    out += poly(state.matB, "#f97316");
    svg.innerHTML = out;
  }

  function renderAnisoBars() {
    const el = document.getElementById("anisoBars");
    const picks = [state.matA, state.matB, "bambu_pa6_cf", "bambu_pet_cf", "bambu_ppa_cf", "formlabs_tough_2000", "formlabs_rigid_10k"];
    const unique = [...new Set(picks.map(getMat))];
    el.innerHTML = unique.map((m) => `
      <div class="bar-item">
        <span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${m.brand.split(" ")[0]} ${m.name}</span>
        <div class="bar-track"><div class="bar-fill" style="width:${Math.min(100, m.z_strength_retention_pct)}%;background:${m.process === "FDM" ? "#10b981" : "#f97316"}"></div></div>
        <span class="bar-val">${m.z_strength_retention_pct.toFixed(0)}% · ${m.shore_hardness}${m.shore_scale}</span>
      </div>
    `).join("");
  }

  function renderTcoBars() {
    const el = document.getElementById("tcoBars");
    const kg = state.volKgYr;
    document.getElementById("volKgVal").textContent = `${kg} kg/yr`;
    const rows = DATA.printers.printers.map((p) => {
      const matUsd = p.id === "bambu_p1s_combo" ? 38 : p.id === "bambu_x1c_combo" ? 54 : p.id === "formlabs_form4_basic" ? 290 : 310;
      const capex = p.capex_usd + p.post_processing_hardware_usd;
      const opex = 3 * (p.annual_consumables_wear_usd + kg * matUsd * (1 + p.waste_factor_pct / 100));
      const totalUsd = capex + opex;
      return { name: p.model, process: p.process, totalUsd, totalPhp: totalUsd * USD_TO_PHP };
    });
    const maxVal = Math.max(...rows.map((r) => r.totalUsd));
    el.innerHTML = rows.map((r) => `
      <div class="bar-item">
        <span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis" title="${r.name}">${r.name.replace(" Engineering Setup", "")}</span>
        <div class="bar-track"><div class="bar-fill" style="width:${(r.totalUsd / maxVal) * 100}%;background:${r.process === "FDM" ? "#10b981" : "#f97316"}"></div></div>
        <span class="bar-val">${fmtCost(r.totalUsd, r.totalPhp)}</span>
      </div>
    `).join("");
  }

  function renderRankings() {
    const el = document.getElementById("rankingList");
    const wSum = Object.values(state.weights).reduce((a, b) => a + b, 0) || 1;
    const ranked = DATA.materials.map((m) => {
      const cs = DATA.criterion_scores[m.id];
      let score = 0;
      AXIS_META.forEach(([k]) => { score += cs[k] * ((state.weights[k] || 0) / wSum); });
      return { m, score };
    }).sort((a, b) => b.score - a.score).slice(0, 8);

    el.innerHTML = ranked.map((r, i) => `
      <div class="rank-row">
        <span class="rank-idx">#${i + 1}</span>
        <span>${r.m.brand.split(" ")[0]} <strong>${r.m.name}</strong></span>
        <div class="bar-track"><div class="bar-fill" style="width:${r.score * 10}%;background:${r.m.process === "FDM" ? "#10b981" : "#f97316"}"></div></div>
        <span class="bar-val">${r.score.toFixed(2)}</span>
      </div>
    `).join("");
  }

  function renderTable() {
    const body = document.getElementById("matTableBody");
    const q = state.search.toLowerCase();
    const list = DATA.materials
      .filter((m) => state.tableFilter === "ALL" || m.process === state.tableFilter)
      .filter((m) => !q || `${m.brand} ${m.name} ${m.family} ${m.recommended_uav_uses.join(" ")}`.toLowerCase().includes(q))
      .sort((a, b) => {
        const av = a[state.sortKey], bv = b[state.sortKey];
        return typeof av === "string" ? av.localeCompare(bv) * state.sortDir : (av - bv) * state.sortDir;
      });

    body.innerHTML = list.map((m) => {
      const cls = m.id === state.matA ? "row-sel-a" : m.id === state.matB ? "row-sel-b" : "";
      const costStr = state.currency === "PHP" ? `₱${Math.round(m.ph_php_per_kg).toLocaleString()}/kg` : `$${m.ph_usd_per_kg.toFixed(0)}/kg`;
      return `
        <tr class="${cls}" data-mid="${m.id}" title="Click to compare in viewport">
          <td><strong>${m.brand.split(" ")[0]} ${m.name}</strong></td>
          <td><span class="badge ${m.process === "FDM" ? "badge-fdm" : "badge-sla"}">${m.process}</span></td>
          <td>${m.density_g_cm3.toFixed(2)}</td>
          <td>${m.youngs_modulus_xy_mpa.toLocaleString()}</td>
          <td>${m.z_strength_retention_pct.toFixed(0)}%</td>
          <td>${m.tensile_strength_xy_mpa}</td>
          <td>${m.shore_hardness}${m.shore_scale}</td>
          <td>${m.hdt_045_c}</td>
          <td>-${m.wet_modulus_loss_pct.toFixed(1)}%</td>
          <td>${m.surface_roughness_ra_um.toFixed(1)}</td>
          <td>${m.printability_score.toFixed(1)}</td>
          <td>${m.accessibility_score.toFixed(1)}</td>
          <td>${costStr}</td>
        </tr>
      `;
    }).join("");

    body.querySelectorAll("tr").forEach((tr) => {
      tr.addEventListener("click", () => {
        const m = getMat(tr.dataset.mid);
        if (m.process === "FDM") { state.matA = m.id; document.getElementById("selectA").value = m.id; }
        else { state.matB = m.id; document.getElementById("selectB").value = m.id; }
        syncUI();
      });
    });
  }

  let glA, glB, latestResA, latestResB;

  function syncUI() {
    const part = getPart(state.partId);
    const matA = getMat(state.matA);
    const matB = getMat(state.matB);
    latestResA = evaluatePart(matA, part, state.loadN, state.tempC, state.ambientWet);
    latestResB = evaluatePart(matB, part, state.loadN, state.tempC, state.ambientWet);

    document.getElementById("loadVal").textContent = `${state.loadN} N`;
    document.getElementById("tempVal").textContent = `${state.tempC} °C`;
    document.getElementById("sliceVal").textContent = `${state.slicePct}%`;

    document.querySelectorAll(".part-tab").forEach((b) => {
      b.classList.toggle("active", b.textContent === part.name);
    });

    renderKpis("kpisA", "passBadgeA", "hudA", matA, part, latestResA);
    renderKpis("kpisB", "passBadgeB", "hudB", matB, part, latestResB);
    renderVerdict(matA, matB, latestResA, latestResB, part);
    renderAshby();
    renderRadar();
    renderAnisoBars();
    renderTcoBars();
    renderRankings();
    renderTable();
  }

  // ---------- Event Wiring ----------
  function bindEvents() {
    document.getElementById("loadSlider").addEventListener("input", (e) => { state.loadN = Number(e.target.value); syncUI(); });
    document.getElementById("tempSlider").addEventListener("input", (e) => { state.tempC = Number(e.target.value); syncUI(); });
    document.getElementById("sliceSlider").addEventListener("input", (e) => { state.slicePct = Number(e.target.value); syncUI(); });
    document.getElementById("volKgSlider").addEventListener("input", (e) => { state.volKgYr = Number(e.target.value); renderTcoBars(); });

    document.querySelectorAll("#humidityToggle button").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.ambientWet = btn.dataset.wet === "true";
        document.querySelectorAll("#humidityToggle button").forEach((b) => b.classList.toggle("active", b === btn));
        syncUI();
      });
    });

    document.querySelectorAll("#currencyToggle button").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.currency = btn.dataset.cur;
        document.querySelectorAll("#currencyToggle button").forEach((b) => b.classList.toggle("active", b === btn));
        syncUI();
      });
    });

    document.querySelectorAll("#viewModeToggle button").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.viewMode = btn.dataset.mode;
        document.querySelectorAll("#viewModeToggle button").forEach((b) => b.classList.toggle("active", b === btn));
      });
    });

    document.getElementById("resetCamBtn").addEventListener("click", () => {
      state.yaw = 0.58; state.pitch = 0.42; state.zoom = 1.55;
    });
    document.getElementById("downloadStlBtn").addEventListener("click", () => exportCurrentStl(state.partId));

    document.querySelectorAll(".table-filters .chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.tableFilter = btn.dataset.filter;
        document.querySelectorAll(".table-filters .chip").forEach((b) => b.classList.toggle("active", b === btn));
        renderTable();
      });
    });
    document.getElementById("searchInput").addEventListener("input", (e) => { state.search = e.target.value; renderTable(); });
    document.querySelectorAll("#matTable th").forEach((th) => {
      th.addEventListener("click", () => {
        const key = th.dataset.sort;
        if (state.sortKey === key) state.sortDir *= -1;
        else { state.sortKey = key; state.sortDir = -1; }
        renderTable();
      });
    });

    // Shared drag-to-orbit & scroll-to-zoom on both canvases
    let dragging = false, lx = 0, ly = 0;
    ["canvasA", "canvasB"].forEach((id) => {
      const c = document.getElementById(id);
      c.addEventListener("pointerdown", (e) => { dragging = true; lx = e.clientX; ly = e.clientY; c.setPointerCapture(e.pointerId); });
      c.addEventListener("pointermove", (e) => {
        if (!dragging) return;
        state.yaw += (e.clientX - lx) * 0.0085;
        state.pitch = Math.max(-1.35, Math.min(1.35, state.pitch + (e.clientY - ly) * 0.0085));
        lx = e.clientX; ly = e.clientY;
      });
      c.addEventListener("pointerup", () => { dragging = false; });
      c.addEventListener("wheel", (e) => {
        e.preventDefault();
        state.zoom = Math.max(0.95, Math.min(3.4, state.zoom + e.deltaY * 0.0014));
      }, { passive: false });
    });
  }

  // ---------- Boot ----------
  const canvasA = document.getElementById("canvasA");
  const canvasB = document.getElementById("canvasB");
  glA = createGLContext(canvasA);
  glB = createGLContext(canvasB);
  uploadMesh(glA, state.partId);
  uploadMesh(glB, state.partId);
  buildControls();
  bindEvents();
  syncUI();

  function frame(now) {
    const t = now * 0.001;
    // Very gentle idle yaw drift when untouched would be distracting; keep crisp CAD stillness
    drawViewport(glA, canvasA, getMat(state.matA), latestResA, t);
    drawViewport(glB, canvasB, getMat(state.matB), latestResB, t);
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
})();
