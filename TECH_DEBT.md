# Technical debt and performance ledger: maganghub-readiness-kit

Reviewed on 2026-11-08 against current source. Locations refer to the unchanged source. Diffs are complete proposals, not applied code. No fresh test run is claimed in this document.

## 1. Escape browser logbook values before assigning innerHTML

Location: `web/index.html:793-815`. Form text fields flow directly into table markup. The previous proposal declared a helper but never used it. This proposal escapes every interpolated entry field, retaining only the fixed table markup.

```diff
diff --git a/web/index.html b/web/index.html
--- a/web/index.html
+++ b/web/index.html
@@ -790,6 +790,8 @@
       return score;
     }
 
+    const escapeHtml = (value) => String(value).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
+
     function renderLogbook() {
       const tbody = document.getElementById('logbookTableBody');
       tbody.innerHTML = '';
@@ -805,13 +807,13 @@
 
         const tr = document.createElement('tr');
         tr.innerHTML = `
-          <th>H-${e.hari_ke}<br><span style="font-weight:400;color:var(--muted)">${e.tanggal} (${e.durasi_jam}j)</span></th>
-          <td><span class="badge">${e.jalur_kompetensi}</span></td>
-          <td>${e.uraian_kegiatan}</td>
-          <td>${e.kompetensi_teknis.join('; ')}</td>
-          <td>${e.output_bukti_kerja}</td>
-          <td>${e.kendala_solusi}</td>
-          <td><span class="badge ok">${e.verifikasi_mentor}</span><br><small class="mono">Skor: ${sc}/100</small></td>
+          <th>H-${escapeHtml(e.hari_ke)}<br><span style="font-weight:400;color:var(--muted)">${escapeHtml(e.tanggal)} (${escapeHtml(e.durasi_jam)}j)</span></th>
+          <td><span class="badge">${escapeHtml(e.jalur_kompetensi)}</span></td>
+          <td>${escapeHtml(e.uraian_kegiatan)}</td>
+          <td>${escapeHtml(e.kompetensi_teknis.join('; '))}</td>
+          <td>${escapeHtml(e.output_bukti_kerja)}</td>
+          <td>${escapeHtml(e.kendala_solusi)}</td>
+          <td><span class="badge ok">${escapeHtml(e.verifikasi_mentor)}</span><br><small class="mono">Skor: ${sc}/100</small></td>
         `;
         tbody.appendChild(tr);
       });
```

Validation: Submit `<img src=x onerror=alert(1)>`, ampersands and quotes in each text field. They must render as text and produce no injected element.

## 2. Preserve Markdown table structure for pipes and line breaks

Location: `web/index.html:864-866`; compare `src/maganghub_kit/logbook.py:654-656`. Exported activity text can contain pipes and newlines. Normalize CR, CRLF and LF and escape pipe characters before table interpolation.

```diff
diff --git a/web/index.html b/web/index.html
--- a/web/index.html
+++ b/web/index.html
@@ -861,8 +861,9 @@
         "| Hari | Tanggal | Jalur Kompetensi | Uraian Kegiatan | Kompetensi Teknis | Output / Bukti Kerja | Kendala & Solusi | Verifikasi |",
         "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |"
       ];
+      const mdCell = (v) => String(v).split(/\r\n?|\n/).join(' ').replace(/\|/g, '\\|').trim();
       logbookEntries.forEach((e) => {
-        lines.push(`| H-${e.hari_ke} | ${e.tanggal} | ${e.jalur_kompetensi} | ${e.uraian_kegiatan} | ${e.kompetensi_teknis.join('; ')} | ${e.output_bukti_kerja} | ${e.kendala_solusi} | ${e.verifikasi_mentor} |`);
+        lines.push(`| H-${e.hari_ke} | ${mdCell(e.tanggal)} | ${mdCell(e.jalur_kompetensi)} | ${mdCell(e.uraian_kegiatan)} | ${mdCell(e.kompetensi_teknis.join('; '))} | ${mdCell(e.output_bukti_kerja)} | ${mdCell(e.kendala_solusi)} | ${mdCell(e.verifikasi_mentor)} |`);
       });
       downloadBlob('MAGANGHUB_LOGBOOK_MINGGUAN.md', lines.join('\n'), 'text/markdown;charset=utf-8');
     });
```

Validation: Export an entry containing `|V_AB|` and each newline form. Preserve eight table columns and one physical line per entry.

## 3. Align the browser quality score with the Python rubric

Location: `web/index.html:781-791`; Python policy `src/maganghub_kit/logbook.py:270-366`. The browser combines date/duration, gives a single competency 15 instead of 6 plus the independently valid track's 10, omits action-keyword scoring and accepts any mentor status. The proposal mirrors the Python numeric quality score for the typed browser entry model, including real calendar-date validation. It does not duplicate Python's errors, warnings, claim audit or arbitrary-mapping coercion.

```diff
diff --git a/web/index.html b/web/index.html
--- a/web/index.html
+++ b/web/index.html
@@ -779,14 +779,24 @@
     ];
 
     function scoreEntry(e) {
+      const tracks = new Set(["Teknik, Perangkat Keras", "Teknik, Perangkat Lunak"]);
+      const statuses = new Set(["Disetujui", "Menunggu Verifikasi", "Perlu Revisi"]);
+      const action = new RegExp(["inspeksi", "pengukuran", "kalibrasi", "pengujian", "analisis", "implementasi", "integrasi", "konfigurasi", "pemeliharaan", "verifikasi", "validasi", "komisioning", "otomasi", "optimasi", "pengembangan", "mengembangkan", "membangun", "akuisisi", "perhitungan", "debugging", "simulasi", "monitoring", "audit", "evaluasi", "perancangan"].join('|'), 'i');
       let score = 0;
-      if (/^\d{4}-\d{2}-\d{2}$/.test(e.tanggal) && e.durasi_jam >= 0.5 && e.durasi_jam <= 12) score += 15;
-      if (e.jalur_kompetensi && e.kompetensi_teknis.length >= 2) score += 20;
-      else if (e.kompetensi_teknis.length === 1) score += 15;
-      if (e.uraian_kegiatan.length >= 25) score += 25;
-      if (e.output_bukti_kerja.length >= 12) score += 20;
-      if (e.kendala_solusi.length >= 10) score += 10;
-      if (e.verifikasi_mentor) score += 10;
+      const day = String(e.tanggal).trim();
+      const parsed = new Date(day + 'T00:00:00Z');
+      if (/^\d{4}-\d{2}-\d{2}$/.test(day) && Number(day.slice(0, 4)) >= 1 &&
+          !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === day) score += 8;
+      if (typeof e.durasi_jam === 'number' && Number.isFinite(e.durasi_jam) &&
+          e.durasi_jam >= 0.5 && e.durasi_jam <= 12) score += 7;
+      if (tracks.has(e.jalur_kompetensi)) score += 10;
+      const competencies = e.kompetensi_teknis.map(String).map((x) => x.trim()).filter(Boolean);
+      score += competencies.length >= 2 ? 10 : competencies.length === 1 ? 6 : 0;
+      const activity = e.uraian_kegiatan.trim();
+      if (activity.length >= 25) score += action.test(activity) ? 25 : 20;
+      if (e.output_bukti_kerja.trim().length >= 12) score += 20;
+      if (e.kendala_solusi.trim().length >= 10) score += 10;
+      if (statuses.has(e.verifikasi_mentor)) score += 10;
       return score;
     }
 
```

Validation: Compare quality scores across valid/invalid tracks, zero/one/two competencies, impossible dates, valid date with invalid duration, descriptions with/without action keywords and all mentor statuses. Browser data fields have the types constructed by the submit handler.

## Reviewed aging policy

`src/maganghub_kit/field_calculators.py:302-322` computes beginning-of-life autonomy and applies aging margin to recommended design capacity. Those are different planning quantities. Their difference alone does not establish a calculation defect. A switch to end-of-life autonomy would change the public model and needs an explicit requirement. The previous unqualified physics-change proposal has been removed.
