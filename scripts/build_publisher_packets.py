#!/usr/bin/env python3
"""
Renders four executive-grade 8.5" x 11" University Press PDF submission packets
into book/publishing/packets/:
  1) Matthew_S_Yorek_Author_CV.pdf
  2) UVA_Press_Prospectus_and_Sample_Chapters_Yorek.pdf   (Angie Hogan, UVA Press)
  3) UVA_Aperio_Open_Monograph_Proposal_Yorek.pdf         (UVA Library Aperio)
  4) JHUP_Book_Proposal_and_Sample_Chapters_Yorek.pdf     (Suzanne Staszak-Silva, JHUP Step 2)
"""
import html as html_mod
import json
import re
import shutil
import subprocess
from pathlib import Path

from build_kdp_editions import select_flagship_54, sanitize_kdp_print_html
from print_layout_helpers import classify_print_exhibit, optimize_svg_for_print

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
PACKETS_DIR = ROOT / "book" / "publishing" / "packets"

CHROME_CANDIDATES = [
    shutil.which("google-chrome"),
    shutil.which("chromium"),
    shutil.which("chromium-browser"),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]
CHROME = next((c for c in CHROME_CANDIDATES if c and Path(c).exists()), None)

SAMPLE_SLUGS = [
    "fractal-wood-burning",
    "wire-behind-the-pain",
    "chocolate-brown-blood",
]

BASE_CSS = """
  @page {
    size: 8.5in 11in;
    margin: 0.78in 0.82in 0.80in 0.82in;
    @bottom-right {
      content: "Page " counter(page) " of " counter(pages);
      font-family: "Courier New", Courier, monospace;
      font-size: 7.5pt;
      color: #57534E;
    }
    @bottom-left {
      content: "MATTHEW S. YOREK, M.S. · HOW NOT TO DIE ON AN ORDINARY TUESDAY";
      font-family: "Courier New", Courier, monospace;
      font-size: 7.2pt;
      color: #78716C;
    }
  }
  @page :first {
    @bottom-left { content: normal; }
    @bottom-right { content: normal; }
  }
  * { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  body {
    font-family: Georgia, "Times New Roman", serif;
    font-size: 10.2pt;
    line-height: 1.48;
    color: #18181B;
    margin: 0;
  }
  h1, h2, h3, h4 { color: #111827; page-break-after: avoid; }
  .cover-banner {
    border-top: 6px solid #991B1B;
    border-bottom: 2px solid #181B20;
    background: #FAF9F6;
    padding: 22px 24px;
    margin-bottom: 20px;
  }
  .kicker {
    font-family: "Courier New", Courier, monospace;
    font-size: 8pt;
    font-weight: bold;
    letter-spacing: 0.11em;
    color: #991B1B;
    text-transform: uppercase;
    margin-bottom: 6px;
  }
  .cover-banner h1 {
    font-size: 23pt;
    line-height: 1.08;
    margin: 0 0 8px;
  }
  .cover-banner .sub {
    font-size: 11.2pt;
    font-style: italic;
    color: #3F3F46;
    margin: 0 0 14px;
  }
  .meta-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px 18px;
    font-family: Helvetica, Arial, sans-serif;
    font-size: 8.8pt;
    line-height: 1.38;
    border-top: 1px solid #D6D3D1;
    padding-top: 10px;
  }
  .sec-head {
    font-family: "Courier New", Courier, monospace;
    font-size: 8.2pt;
    font-weight: bold;
    letter-spacing: 0.1em;
    color: #991B1B;
    text-transform: uppercase;
    border-bottom: 1.5px solid #181B20;
    padding-bottom: 3px;
    margin: 18px 0 8px;
    page-break-after: avoid;
  }
  h2 { font-size: 14pt; margin: 4px 0 8px; }
  h3 { font-size: 11.5pt; margin: 12px 0 4px; }
  p { margin: 0 0 8px; text-align: left; }
  ul, ol { margin: 4px 0 10px; padding-left: 20px; }
  li { margin-bottom: 4px; }
  .callout {
    background: #F5F5F4;
    border-left: 3.5px solid #991B1B;
    padding: 10px 14px;
    margin: 10px 0 12px;
    font-size: 9.5pt;
    page-break-inside: avoid;
  }
  .toc-part-box {
    margin: 10px 0 12px;
    page-break-inside: avoid;
  }
  .toc-part-title {
    font-family: Helvetica, Arial, sans-serif;
    font-size: 9.5pt;
    font-weight: bold;
    color: #991B1B;
    border-bottom: 1px solid #D6D3D1;
    padding-bottom: 2px;
    margin-bottom: 5px;
  }
  .toc-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 8.6pt;
    line-height: 1.32;
  }
  .toc-table td {
    padding: 3px 4px;
    border-bottom: 0.5pt dotted #D6D3D1;
    vertical-align: top;
  }
  .toc-ch {
    font-family: "Courier New", Courier, monospace;
    font-weight: bold;
    width: 52px;
    color: #181B20;
    white-space: nowrap;
  }
  /* Sample chapter styling */
  .sample-divider {
    page-break-before: always;
    border-top: 5px solid #181B20;
    padding-top: 14px;
    margin-bottom: 14px;
  }
  .verdict-strip {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
    background: #FAF8F5;
    border: 1px solid #D6D1C7;
    border-left: 3.5px solid #991B1B;
    padding: 8px 11px;
    margin: 8px 0 12px;
    font-size: 9pt;
  }
  .verdict-strip b {
    font-family: "Courier New", Courier, monospace;
    font-size: 7.5pt;
    text-transform: uppercase;
    display: block;
    color: #57534E;
  }
  .diagram-box, .exhibit {
    margin: 10px 0;
    padding: 8px 11px;
    border: 1px solid #D1CCC2;
    border-top: 3px solid #181B20;
    background: #FAF9F6;
    page-break-inside: avoid;
    break-inside: avoid;
  }
  .diagram-box { clear: both; }
  .exhibit { border-top-color: #991B1B; }
  .diagram-box svg { width: 100%; max-height: 3.60in; height: auto; display: block; margin: 2px auto; }
  .diagram-box.svg-grid-2x2 svg { max-height: 4.10in; }
  .exhibit img { width: 100%; max-width: 100%; max-height: 3.25in; height: auto; display: block; margin: 4px auto 6px; object-fit: contain; }
  .exhibit.mode-wrap-half { float: right; width: 3.00in; margin: 0.10in 0 0.14in 0.24in; padding: 7px 9px; }
  .exhibit.mode-wrap-half img { max-height: 3.70in; }
  .exhibit.mode-full-detail, .exhibit.mode-full-wide, .exhibit.mode-full-ecg { clear: both; }
  .diagram-box figcaption, .exhibit figcaption { font-size: 8.4pt; line-height: 1.36; color: #3F3A34; }
  .epi-strip {
    clear: both;
    border-left: 3px solid #181B20;
    background: #F4F2ED;
    padding: 7px 10px;
    margin: 9px 0;
    font-size: 8.6pt;
    page-break-inside: avoid;
  }
  .card {
    clear: both;
    border: 1.5px dashed #181B20;
    background: #FAF7F2;
    padding: 9px 12px;
    margin: 10px 0 8px;
    font-size: 9pt;
    page-break-inside: avoid;
  }
  .src-foot {
    font-family: "Courier New", Courier, monospace;
    font-size: 7.6pt;
    color: #57534E;
    border-top: 0.5pt solid #D6D1C7;
    padding-top: 5px;
    margin-top: 7px;
  }
"""


def render_pdf(html_str: str, out_pdf: Path):
    PACKETS_DIR.mkdir(parents=True, exist_ok=True)
    clean_html = sanitize_kdp_print_html(html_str)
    tmp_html = PACKETS_DIR / f"_tmp_{out_pdf.stem}.html"
    tmp_html.write_text(clean_html, encoding="utf-8")
    subprocess.run(
        [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--allow-file-access-from-files",
            f"--print-to-pdf={out_pdf}",
            "--no-pdf-header-footer",
            tmp_html.as_uri(),
        ],
        check=True,
        stderr=subprocess.DEVNULL,
    )
    tmp_html.unlink(missing_ok=True)
    pages = len(re.findall(rb"/Type\s*/Page\b", out_pdf.read_bytes()))
    print(f"  [PACKET] {out_pdf.name:52s} | {pages:2d} pp | {out_pdf.stat().st_size / 1024 / 1024:.2f} MB")


def build_toc_54_html(catalog, flagship_cases):
    by_part = {}
    for c in flagship_cases:
        by_part.setdefault(c["part"], []).append(c)
    ch_n = 0
    blocks = []
    for p in catalog["parts"]:
        pcs = by_part.get(p["id"], [])
        rows = []
        for c in pcs:
            ch_n += 1
            rows.append(
                f'<tr><td class="toc-ch">Ch. {ch_n:02d}</td>'
                f'<td><strong>{html_mod.escape(c["title"])}</strong> — '
                f'<span style="color:#44403C;">{html_mod.escape(c["subtitle"])}</span></td></tr>'
            )
        blocks.append(
            f'<div class="toc-part-box">'
            f'<div class="toc-part-title">{html_mod.escape(p["roman"])} — {html_mod.escape(p["title"])} ({len(pcs)} Chapters)</div>'
            f'<table class="toc-table">{"".join(rows)}</table></div>'
        )
    return "\n".join(blocks)


def build_sample_chapters_html(catalog, stories, exhibits, bespoke_diagrams, epi):
    epi_domains = {d["id"]: d for d in epi.get("domains", [])}
    epi_countries = epi.get("countries", {})
    epi_map = epi.get("storyMap", {})
    by_slug = {c["slug"]: c for c in catalog["cases"]}

    out = []
    for idx, slug in enumerate(SAMPLE_SLUGS, 1):
        c = by_slug[slug]
        st = stories[slug]
        ex_entry = (exhibits.get("stories") or {}).get(slug) or {}
        diag_id = ex_entry.get("diagramId") or slug
        diag_obj = bespoke_diagrams.get(diag_id)
        diag_html = ""
        if diag_obj and diag_obj.get("svg"):
            opt_svg, svg_cls = optimize_svg_for_print(diag_id, diag_obj["svg"])
            diag_html = (
                f'<figure class="diagram-box {svg_cls}">'
                f'<div class="kicker">{html_mod.escape(diag_obj.get("badge", "VECTOR MECHANISM BLUEPRINT"))}</div>'
                f'<h4 style="margin:2px 0 5px;">{html_mod.escape(diag_obj.get("title", ""))}</h4>'
                f'{opt_svg}'
                f'<figcaption>{html_mod.escape(diag_obj.get("caption", ""))}</figcaption></figure>'
            )

        figs = ex_entry.get("clinicalFigures") or []
        figs_html = ""
        fig_mode = ""
        if figs:
            fg = figs[0]
            tier = fg.get("tier", "primary")
            t_note = (
                " [Illustrative CC BY reference case; not index patient]" if tier == "reference"
                else (" [Verified hazard photograph; not index scene]" if tier == "hazard" else "")
            )
            raw_img = (ROOT / fg["src"]).resolve()
            fig_mode = classify_print_exhibit(fg, raw_img)["mode"]
            img_abs = raw_img.as_uri()
            figs_html = (
                f'<figure class="exhibit mode-{html_mod.escape(fig_mode)}">'
                f'<div class="kicker">{html_mod.escape(fg.get("exhibitCode", "EXHIBIT"))} · PRE-CLEARED COMMERCIAL LICENSE: {html_mod.escape(fg.get("license", "CC BY"))}</div>'
                f'<img src="{img_abs}" alt="" />'
                f'<figcaption>{html_mod.escape(fg["caption"])}{html_mod.escape(t_note)} — <em>{html_mod.escape(fg["citation"])} ({html_mod.escape(fg["license"])})</em></figcaption></figure>'
            )

        sm = epi_map.get(slug) or {}
        dom = epi_domains.get(sm.get("domainId", ""))
        co = epi_countries.get(sm.get("countryIso3", ""), epi_countries.get("WLD", {}))
        epi_html = ""
        co_tag = f" · Setting: {html_mod.escape(co.get('short', 'Global'))}" if co and co.get("iso3") != "WLD" else ""
        if sm.get("hazardLabel") and sm.get("headlineStat") and sm.get("summary"):
            epi_html = (
                f'<div class="epi-strip"><strong>POPULATION SCALE ({html_mod.escape(sm["hazardLabel"].upper())}{co_tag}):</strong> '
                f'{html_mod.escape(sm["headlineStat"])} — {html_mod.escape(sm["summary"])} '
                f'<em>[{html_mod.escape(sm.get("sourceCitation", ""))}]</em></div>'
            )
        elif dom:
            epi_html = (
                f'<div class="epi-strip"><strong>POPULATION SCALE ({html_mod.escape(dom["shortTitle"].upper())}{co_tag}):</strong> '
                f'{html_mod.escape(dom["headlineNumber"] + " " + dom["headlineUnit"])} — {html_mod.escape(dom["demographicSkew"])} '
                f'<em>[{html_mod.escape(dom["sourceCitation"])}]</em></div>'
            )

        sec_html = []
        placed_fig = False
        for s_idx, sec in enumerate(st["sections"]):
            if sec.get("kicker"):
                sec_html.append(f'<div class="kicker" style="margin-top:10px;">{html_mod.escape(sec["kicker"])}</div>')
            sec_html.append(f'<h3>{html_mod.escape(sec["heading"])}</h3>')
            if s_idx == 1 and figs_html and fig_mode == "wrap-half":
                sec_html.append(figs_html)
                placed_fig = True
            for para in sec.get("paragraphs", []):
                sec_html.append(f'<p>{html_mod.escape(para)}</p>')
            if sec.get("bullets"):
                sec_html.append("<ul>" + "".join(f"<li>{html_mod.escape(b)}</li>" for b in sec["bullets"]) + "</ul>")
            if s_idx == 0 and diag_html:
                sec_html.append(diag_html)
            if s_idx == 1 and figs_html and not placed_fig:
                sec_html.append(figs_html)
                placed_fig = True
        if figs_html and not placed_fig:
            sec_html.append(figs_html)
        if epi_html:
            sec_html.append(epi_html)

        sc = st["survivalCard"]
        sc_sub = (sc.get("subhead") or "").strip()
        sub_html = (
            f'<p style="font-weight:bold;color:#18181B;margin:2px 0 6px;">{html_mod.escape(sc_sub)}</p>'
            if sc_sub
            else ""
        )
        steps_li = "".join(
            f'<li><strong>{html_mod.escape(s["action"])}:</strong> {html_mod.escape(s["detail"])}</li>'
            for s in sc["steps"]
        )
        srcs_full = "<br>".join(html_mod.escape(s["label"]) for s in (st.get("sources") or []))

        sc_head = sc["headline"].strip()
        sc_kicker = sc_head if sc_head.upper().startswith("FIRST 60 SECONDS") else f"FIRST 60 SECONDS — {sc_head}"
        out.append(
            f'<section class="sample-divider">'
            f'<div class="kicker">COMPLETE ILLUSTRATED SAMPLE CHAPTER {idx} OF 3 · PART {c["part"].upper()}</div>'
            f'<h2 style="font-size:17pt;margin:3px 0 5px;">{html_mod.escape(st["title"])}</h2>'
            f'<p style="font-style:italic;color:#44403C;margin-bottom:8px;">{html_mod.escape(st["deck"])}</p>'
            f'<div class="verdict-strip"><div><b>Looks Like on Tuesday</b>{html_mod.escape(st["looksLike"])}</div>'
            f'<div><b style="color:#991B1B;">Actually Is</b>{html_mod.escape(st["actuallyIs"])}</div></div>'
            f'{"".join(sec_html)}'
            f'<div class="card"><div class="kicker">{html_mod.escape(sc_kicker)}</div>{sub_html}<ol>{steps_li}</ol></div>'
            f'<div class="src-foot"><strong>VERBATIM PEER-REVIEWED SOURCES:</strong><br>{srcs_full}</div>'
            f'</section>'
        )
    return "\n".join(out)


def build_cv_pdf():
    cv_html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><style>{BASE_CSS}</style></head><body>
      <div class="cover-banner">
        <div class="kicker">CURRICULUM VITAE · AUTHOR BIOGRAPHY &amp; PEER-REVIEWED BIBLIOGRAPHY</div>
        <h1>Matthew S. Yorek, M.S.</h1>
        <div class="sub">Research Scientist, Department of Anesthesiology · University of Virginia Health System (Charlottesville, VA)</div>
        <div class="meta-grid">
          <div><strong>Email:</strong> yorekms@gmail.com<br><strong>Location:</strong> Charlottesville, Virginia</div>
          <div><strong>ORCID:</strong> 0000-0002-4737-9367<br><strong>Portfolio &amp; Lab:</strong> my-scientist.carrd.co</div>
        </div>
      </div>

      <div class="sec-head">1. Academic Appointments, Clinical Data Governance &amp; Safety Leadership</div>
      <ul>
        <li><strong>Research Scientist — University of Virginia Health System, Department of Anesthesiology</strong> (Charlottesville, VA · <em>July 2024 – present</em>): Coordinate and execute small-molecule Na<sub>V</sub>1.6 seizure pharmacology and cellular electrophysiology workflows; coauthor of multidisciplinary investigations in <em>Journal of Clinical Investigation</em> (2026), <em>Neuro-Oncology</em> (2026), and <em>JCI Insight</em> (2024).</li>
        <li><strong>Research Associate &amp; Departmental Environmental Health &amp; Safety (EHS) Lead — University of Iowa Healthcare</strong> (Iowa City, IA · <em>June 2016 – July 2024</em>): First-author investigator in the NCI Metabolic Dysregulation and Cancer Risk (MeDOC) consortium (<em>eLife</em> 2024); managed restricted human biospecimen registries in REDCap; directed departmental EHS chemical-hazard governance (2017–2021), migrating MSDS archives to digital SDS tracking, leading hazardous chemical facility relocations, and executing HPLC, GC, and LC-MS impurity surveillance.</li>
        <li><strong>Laboratory &amp; Biological Research Specialist — Iowa City VA Health Care System</strong> (Center for the Prevention and Treatment of Visual Loss · <em>2012 – 2016</em>): Designed and analyzed multi-arm preclinical neuropathy and blast-TBI pharmacology studies (6 first-author papers); served on the <strong>VA Institutional Safety Committee (2013–2016)</strong> and <strong>IACUC (2012–2013)</strong>.</li>
      </ul>

      <div class="sec-head">2. Education</div>
      <ul>
        <li><strong>M.S. in Neuropharmacology</strong>, University of Iowa (2012) — Thesis: <em>Mechanism of TRPM8-Mediated Intracellular Calcium Oscillation in Sensory Neurons</em>.</li>
        <li><strong>B.S. in Psychology with Honors</strong> (Minor in Biology), University of Iowa (2008).</li>
      </ul>

      <div class="sec-head">3. Science Communication &amp; Public Scholarship Platform</div>
      <ul>
        <li><strong>Creator, Deep Dive Open-Science Audio &amp; Web Network (2024–present):</strong> Engineered and published <strong>1,951 long-form scientific audio treatises</strong> (15.19 million transcribed words across 16 subject hubs covering medical testing, toxicology, pharmacology, electrophysiology, and forensic pathology) at <code>my-scientist.carrd.co</code>.</li>
        <li><strong>Author, <em>How Not to Die on an Ordinary Tuesday</em> Open-Science Companion Lab:</strong> Built the live open-access diagnostic &amp; epidemiology portal (<code>yorekms.github.io/my-ordinary-tuesday</code>), pairing 295 peer-reviewed case reconstructions with 42 original vector mechanism diagrams, 294 open-license clinical/hazard exhibits, and a 28-country epidemiological burden atlas.</li>
      </ul>

      <div class="sec-head">4. Selected Peer-Reviewed Publications (From 23 Total · 9 First-Author)</div>
      <p style="font-size:8.8pt;color:#44403C;">Full verified PubMed bibliography (all 23 peer-reviewed articles): <code>ncbi.nlm.nih.gov/myncbi/1XAQAfuLLOMkz/bibliography/public/</code></p>
      <ol style="font-size:9pt;line-height:1.4;">
        <li>Reever CM, Boscia AR, Deutsch TCJ, Patel MP, Miralles RM, Kittur S, Fleischel EJ, Buo AML, <strong>Yorek MS</strong>, Meisler MH, Farber CR, Patel MK. Base editing rescues seizures and sudden death in a <em>SCN8A</em> mutation-associated developmental epileptic encephalopathy model. <em>J Clin Invest.</em> 2026;136(3):e196402.</li>
        <li>Dube CJ, Zhang Y, Saha S, Deutsch TCJ, <strong>Yorek M</strong>, Lai M, et al., Patel MK, Abounader R. Microenvironment T-type calcium channels regulate neuronal and glial processes in tumor cells to promote glioblastoma growth. <em>Neuro-Oncology.</em> 2026;28(9):2123–2135.</li>
        <li><strong>Yorek M</strong>, Jiang X, Liu S, Hao J, Yu J, Avellino A, et al., Li B. FABP4-mediated lipid accumulation and lipolysis in tumor-associated macrophages promote breast cancer metastasis. <em>eLife.</em> 2024;13:RP101221. <em>(First author)</em></li>
        <li>Miralles RM, Boscia AR, Kittur S, Hanflink JC, Panchal PS, <strong>Yorek MS</strong>, Deutsch TCJ, Reever CM, Vundela SR, Wengert ER, Patel MK. Parvalbumin interneuron impairment causes synaptic transmission deficits and seizures in <em>SCN8A</em> developmental and epileptic encephalopathy. <em>JCI Insight.</em> 2024;9(20):e181005.</li>
        <li><strong>Yorek MS</strong>, Obrosov A, Shevalye H, Coppey LJ, Kardon RH, Yorek MA. Early vs. late intervention of high-fat/low-dose streptozotocin-treated C57Bl/6J mice with enalapril, alpha-lipoic acid, menhaden oil or their combination. <em>Neuropharmacology.</em> 2017;116:122–131. <em>(First author)</em></li>
        <li><strong>Yorek MS</strong>, Davidson EP, Poolman P, Coppey LJ, Obrosov A, Holmes A, Kardon RH, Yorek MA. Corneal sensitivity to hyperosmolar eye drops: a novel behavioral assay to assess diabetic peripheral neuropathy. <em>Invest Ophthalmol Vis Sci.</em> 2016;57(6):2412–2419. <em>(First author)</em></li>
        <li>Trammell SAJ, Weidemann BJ, Chadda A, <strong>Yorek MS</strong>, Holmes A, Coppey LJ, Obrosov A, Kardon RH, Yorek MA, Brenner C. Nicotinamide riboside opposes type 2 diabetes and neuropathy in mice. <em>Sci Rep.</em> 2016;6:26933.</li>
        <li>Dutca LM, Stasheff SF, Hedberg-Buenz A, Rudd DS, Batra N, Blodi FR, <strong>Yorek MS</strong>, et al., Pieper AA, Harper MM. Early detection of subclinical visual damage after blast-mediated TBI enables prevention of chronic visual deficit by treatment with P7C3-S243. <em>Invest Ophthalmol Vis Sci.</em> 2014;55(12):8330–8341.</li>
      </ol>
    </body></html>"""
    render_pdf(cv_html, PACKETS_DIR / "Matthew_S_Yorek_Author_CV.pdf")


def build_uva_press_pdf(toc_html, samples_html):
    html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><style>{BASE_CSS}</style></head><body>
      <div class="cover-banner">
        <div class="kicker">UNIVERSITY OF VIRGINIA PRESS · TRADE SCIENCE &amp; PREVENTIVE MEDICINE PROSPECTUS</div>
        <h1>How Not to Die on an Ordinary Tuesday</h1>
        <div class="sub">What the Autopsy Table and Deceptive “Normal” Tests Reveal About Surviving Everyday Life</div>
        <div class="meta-grid">
          <div><strong>To:</strong> Angie Hogan, Editor (Science, Environment &amp; Humanities)<br><strong>Print Status:</strong> 100% Unpublished in Print (First Print Rights Available)</div>
          <div><strong>Author:</strong> Matthew S. Yorek, M.S. (UVA Health Anesthesiology)<br><strong>Specs:</strong> ~85,000 words · 54 Chapters · Pre-Cleared Art &amp; 42 SVGs</div>
        </div>
      </div>

      <div class="callout">
        <strong>Turnkey Production &amp; Zero Image-Permission Cost:</strong> The complete 54-chapter manuscript (~85,000 words), 42 original infinite-resolution vector mechanism diagrams, and all 54 peer-reviewed clinical/hazard photographs (100% verified <code>CC BY</code>, <code>CC0</code>, or <code>Public Domain</code>—zero third-party permission fees) are complete and ready for delivery within 30 days of contract.
      </div>

      <div class="sec-head">1. Concept, Scope &amp; Narrative Voice</div>
      <p>Why do smart, careful people land in intensive care—or the medical examiner’s logbook—on an ordinary Tuesday afternoon? Rarely because they did something reckless. Far more often, everyday physics or household chemistry quietly violated human intuition, or a trusted screening test printed the word <em>“Normal”</em> while an emergency accelerated underneath.</p>
      <p><em>How Not to Die on an Ordinary Tuesday</em> opens the peer-reviewed forensic pathology, toxicology, and emergency-medicine literature to general readers. Organized as a tour through six everyday spaces—<strong>Garage &amp; Yard</strong>, <strong>Kitchen &amp; Table</strong>, <strong>Medicine Cabinet</strong>, <strong>Gym, Trail &amp; Water</strong>, <strong>The Emergency Room (“The First Test Looked Normal”)</strong>, and <strong>One Medicine (Household Pets)</strong>—each brisk 1,500-word chapter reconstructs a documented medical mystery and closes with a concrete <strong>First 60 Seconds</strong> survival protocol and population-scale epidemiological context (WHO, America’s Poison Centers NPDS, <em>Lancet</em> GBD, <em>BMJ Quality &amp; Safety</em>).</p>
      <ul>
        <li><strong>Zero composite patients or invented dialogue:</strong> Every vital sign, lab artifact, and mechanism derives verbatim from cited peer-reviewed case reports.</li>
        <li><strong>Punching up at physics, never down at people:</strong> Wry, vivid prose roasts bad product engineering, treacherous thermodynamics, and misleading lab assays while treating patients and families with complete dignity.</li>
      </ul>

      <div class="sec-head">2. Market, Audience &amp; Comparable Titles</div>
      <p><strong>Primary Audience:</strong> General readers of popular science and narrative medicine (readers of Mary Roach, Atul Gawande, Lisa Sanders, and Deborah Blum), alongside clinicians, EMTs, nurses, medical students, and safety-conscious households.</p>
      <ul>
        <li><strong>Mary Roach, <em>Stiff: The Curious Lives of Human Cadavers</em> (W. W. Norton):</strong> Proved massive trade appetite for warm, witty forensic science; <em>Ordinary Tuesday</em> channels that curiosity directly into practical household and ER survival.</li>
        <li><strong>Atul Gawande, <em>Complications</em> &amp; <em>The Checklist Manifesto</em> (Metropolitan):</strong> Showed how frontline clinical narratives + simple checklists save lives; <em>Ordinary Tuesday</em> puts 60-second checklists in the hands of patients and families <em>before</em> they reach the hospital.</li>
        <li><strong>Lisa Sanders, M.D., <em>Every Patient Tells a Story</em> (Broadway):</strong> Captures diagnostic detective work; our Part V focuses specifically on <em>why</em> first-line ER screens print false negatives and what respectful bedside question breaks the tie.</li>
        <li><strong>Deborah Blum, <em>The Poisoner’s Handbook</em> (Penguin):</strong> Classic Jazz Age toxicology; <em>Ordinary Tuesday</em> is the 21st-century forensic guide to modern kitchens, lithium coin batteries, supplements, and workshops.</li>
      </ul>

      <div class="sec-head">3. About the Author (UVA Health System, Charlottesville, VA)</div>
      <p><strong>Matthew S. Yorek, M.S.</strong> (<code>ORCID: 0000-0002-4737-9367</code>) is a Research Scientist in the Department of Anesthesiology at the University of Virginia Health System in Charlottesville, VA. Across 18+ years at UVA Health, University of Iowa Healthcare, and the VA Health Care System, he has authored <strong>23 peer-reviewed publications (9 first-author)</strong> in <em>Journal of Clinical Investigation</em>, <em>Neuro-Oncology</em>, <em>eLife</em>, <em>JCI Insight</em>, and <em>Neuropharmacology</em>, led departmental Environmental Health &amp; Safety (EHS) chemical-hazard operations (2017–2021), and served four years on the VA Institutional Safety Committee. He also created the 1,951-episode Deep Dive Open-Science Audio Network (15.19M words).</p>

      <div class="sec-head">4. Annotated 6-Part Table of Contents (54 Chapters)</div>
      {toc_html}

      {samples_html}
    </body></html>"""
    render_pdf(html, PACKETS_DIR / "UVA_Press_Prospectus_and_Sample_Chapters_Yorek.pdf")


def build_aperio_pdf(toc_html, samples_html, kdp_editions=None):
    ed_list = (kdp_editions or {}).get("editions") or []
    flagship_pp = next((e.get("pageCount") for e in ed_list if e.get("id") == "flagship"), 238)
    series_pp = sum(e.get("pageCount", 0) for e in ed_list if e.get("id") != "flagship") or 1221
    html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><style>{BASE_CSS}</style></head><body>
      <div class="cover-banner">
        <div class="kicker">UVA LIBRARY APERIO · OPEN-ACCESS ILLUSTRATED MONOGRAPH PROPOSAL</div>
        <h1>How Not to Die on an Ordinary Tuesday</h1>
        <div class="sub">True Stories From the Autopsy Table, Deceptive Normal Tests, and the 60-Second Moves That Keep You Alive</div>
        <div class="meta-grid">
          <div><strong>Program:</strong> Aperio Open-Access Books (publish@virginia.edu)<br><strong>UVA Affiliation:</strong> Dept. of Anesthesiology, UVA Health System</div>
          <div><strong>Author:</strong> Matthew S. Yorek, M.S. (ORCID: 0000-0002-4737-9367)<br><strong>Formats:</strong> 54-Ch ({flagship_pp} pp) / 4-Vol ({series_pp:,} pp)</div>
        </div>
      </div>

      <div class="callout">
        <strong>Turnkey Open-Access &amp; Fulcrum Readiness:</strong> Available immediately in either a curated <strong>54-Chapter Single-Volume Open Monograph</strong> (~85,000 words, {flagship_pp} pages at 6" &times; 9") or the complete <strong>295-Chapter, 4-Volume Reference Compendium</strong> (~542,000 words, {series_pp:,} pages across four 6" &times; 9" volumes), with 100% open-license-audited figures (<code>CC BY</code> / <code>CC0</code> / <code>Public Domain</code>), 42 original SVG schematics, and 295 companion audio treatises ideal for Fulcrum multimodal hosting + DataCite DOIs + optional Print-on-Demand.
      </div>

      <div class="sec-head">1. Mission Alignment &amp; Open Public-Health Impact</div>
      <p>Millions of preventable medical, toxicological, and diagnostic emergencies—including 2.09 million annual U.S. human poison exposures, ~795,000 serious diagnostic harms, 236,000+ global drownings, and 451,000+ animal poisonings—unfold in ordinary homes and triage bays while the primary clinical case literature explaining exact failure mechanisms remains scattered behind journal paywalls or specialist jargon.</p>
      <p>Publishing through UVA Library’s <em>Aperio</em> gives students, EMTs, nursing and medical trainees, clinicians, and families worldwide permanent, zero-paywall EPUB/PDF/Fulcrum access to evidence-based survival checklists while pairing naturally with low-cost 6" x 9" Print-on-Demand paperbacks for libraries and classrooms.</p>

      <div class="sec-head">2. Single-Author Quality Assurance &amp; License Firewall</div>
      <p>In direct alignment with <em>Aperio</em>’s quality-management standards for single-author monographs, every chapter passes four programmatic and editorial verification gates (<code>scripts/validate_archive.py</code>):</p>
      <ol>
        <li><strong>Verbatim Primary-Literature Grounding:</strong> Zero composite patients or invented dialogue; every clinical value, timeline, and autopsy finding traces directly to peer-reviewed DOIs/PMCIDs listed at the foot of each chapter.</li>
        <li><strong>Forensic Tri-Separation:</strong> Explicit separation of Cause, Pathophysiological Mechanism, and Manner/Outcome alongside the specific False Reassurance that delayed recognition.</li>
        <li><strong>Automated Open-License Firewall:</strong> Line-by-line verification in <code>book/IMAGE_STOCK_LICENSE_LEDGER.md</code> confirming all 294 clinical/hazard photographs carry <code>CC BY 2.0/3.0/4.0</code>, <code>CC0 1.0</code>, or <code>Public Domain</code> status (zero <code>NC</code>, <code>ND</code>, or <code>SA</code> restrictions), paired with 42 author-drawn vector SVGs.</li>
        <li><strong>Course &amp; OER Adoption Scope:</strong> Modular 1,500-word chapters ready for undergraduate pre-health seminars, toxicology, pathophysiology, patient safety / diagnostic reasoning, veterinary technology (<em>One Medicine</em>), and EMS continuing education.</li>
      </ol>

      <div class="sec-head">3. Flagship 54-Chapter Structure (With Optional 4-Volume 295-Chapter Expansion)</div>
      {toc_html}

      {samples_html}
    </body></html>"""
    render_pdf(html, PACKETS_DIR / "UVA_Aperio_Open_Monograph_Proposal_Yorek.pdf")


def build_jhup_pdf(toc_html, samples_html):
    html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><style>{BASE_CSS}</style></head><body>
      <div class="cover-banner">
        <div class="kicker">JOHNS HOPKINS UNIVERSITY PRESS · HEALTH &amp; WELLNESS SIX-PART BOOK PROPOSAL</div>
        <h1>How Not to Die on an Ordinary Tuesday</h1>
        <div class="sub">Evidence-Based Survival Stories From the ER, the Toxicology Desk, and Deceptive “Normal” Tests</div>
        <div class="meta-grid">
          <div><strong>To:</strong> Suzanne Staszak-Silva, Senior Acquisitions Editor (Health &amp; Wellness)<br><strong>Print Status:</strong> 100% Unpublished in Print (First Print Rights Available)</div>
          <div><strong>Author:</strong> Matthew S. Yorek, M.S. (UVA Health Dept. of Anesthesiology)<br><strong>Specs:</strong> ~85,000 words · 54 Chapters · Zero-Fee Cleared Illustrations</div>
        </div>
      </div>

      <div class="sec-head">Section 1. Working Title &amp; Brief Description</div>
      <p>Every year in the United States, Poison Control manages <strong>2.09 million human exposures</strong> (America’s Poison Centers NPDS), dietary supplements trigger <strong>23,005 emergency department visits</strong> (<em>NEJM</em>), and diagnostic errors cause an estimated <strong>795,000 deaths or permanent disabilities</strong>—a landmark benchmark established by Johns Hopkins’ own Dr. David Newman-Toker and colleagues (<em>BMJ Quality &amp; Safety</em>). In case after case, tragedy strikes not because patients or families are reckless, but because a household hazard looks benign until the final sixty seconds—or because a routine first-line test prints <em>“Normal”</em> outside its true analytical window.</p>
      <p><em>How Not to Die on an Ordinary Tuesday</em> answers one practical, lifesaving question across 54 true, peer-reviewed chapters: <strong>What does a high-stakes household or emergency-room trap look like in its first disguise—and what single action or bedside question breaks the chain in the first 60 seconds?</strong></p>

      <div class="sec-head">Section 2. Context &amp; Reason for Writing (How It Empowers Readers &amp; Families)</div>
      <ul>
        <li><strong>For Parents &amp; Caregivers:</strong> Recognizes radiolucent expanding water beads missed on plain X-ray, delayed button-battery aorto-esophageal fistulas after removal, silent crowded-pool drowning, and safe newborn skin-to-skin positioning during the first two hours of life.</li>
        <li><strong>For Older Adults &amp; Medication Users:</strong> Unpacks late-onset ACE-inhibitor airway swelling after ten stable years, heat-accelerated transdermal patches, duplicate herbal/prescription potassium crashes, and post-bariatric vitamin traps.</li>
        <li><strong>For Patients Advocating Respectfully in the ER (Part V — “The First Test Looked Normal”):</strong> Explains in plain English why finger pulse oximeters freeze at 85% in methemoglobinemia, why urine pregnancy strips turn falsely negative at extreme hCG levels, why endoscopes miss extraluminal fish bones, and what confirmatory test to ask about (co-oximetry, quantitative serum hCG, thin-slice CT).</li>
        <li><strong>For Pet-Owning Households (Part VI — One Medicine):</strong> Bridges veterinary and human health across feline Easter lilies, minoxidil pillowcases, xylitol gum, and shared household leptospirosis.</li>
      </ul>

      <div class="sec-head">Section 3. Competing &amp; Comparable Titles</div>
      <p>Occupies a high-appeal space alongside JHUP’s acclaimed consumer health list between narrative medical nonfiction (Atul Gawande’s <em>Complications</em> and <em>The Checklist Manifesto</em>; Lisa Sanders’s <em>Every Patient Tells a Story</em>; Mary Roach’s <em>Stiff</em>) and practical household emergency guides—giving readers stories vivid enough to read cover-to-cover paired with <strong>First 60 Seconds</strong> checklists clear enough to remember under stress.</p>

      <div class="sec-head">Section 4. Manuscript Readiness &amp; Zero-Cost Illustrations</div>
      <p><strong>100% drafted and fact-checked</strong> (~85,000 words across 54 chapters of ~1,500 words each; tailored final delivery within 30–60 days), accompanied by <strong>42 original author-drawn vector mechanism diagrams</strong> and up to <strong>54 pre-cleared clinical/hazard figures</strong> audited 100% under <code>CC BY</code>, <code>CC0</code>, or <code>Public Domain</code> licenses (zero permission subsidies needed).</p>

      <div class="sec-head">Section 5. About the Author</div>
      <p><strong>Matthew S. Yorek, M.S.</strong> (<code>ORCID: 0000-0002-4737-9367</code>) is a Research Scientist in the Department of Anesthesiology at the University of Virginia Health System, with <strong>23 peer-reviewed articles (9 first-author)</strong> across <em>Journal of Clinical Investigation</em>, <em>Neuro-Oncology</em>, <em>eLife</em>, <em>JCI Insight</em>, and <em>Neuropharmacology</em>, four years as Departmental Environmental Health &amp; Safety (EHS) Lead, four years on the VA Institutional Safety Committee, and 1,951 episodes produced for the Deep Dive Open-Science Audio Network.</p>

      <div class="sec-head">Section 6. Annotated Table of Contents (54 Chapters) &amp; Sample Chapters</div>
      {toc_html}

      {samples_html}
    </body></html>"""
    render_pdf(html, PACKETS_DIR / "JHUP_Book_Proposal_and_Sample_Chapters_Yorek.pdf")


def main():
    catalog = json.loads((DATA_DIR / "catalog.json").read_text(encoding="utf-8"))
    stories = json.loads((DATA_DIR / "stories.json").read_text(encoding="utf-8"))
    exhibits = json.loads((DATA_DIR / "exhibits.json").read_text(encoding="utf-8"))
    epi = json.loads((DATA_DIR / "epidemiology.json").read_text(encoding="utf-8"))
    kdp_editions_path = DATA_DIR / "kdp_editions.json"
    kdp_editions = json.loads(kdp_editions_path.read_text(encoding="utf-8")) if kdp_editions_path.exists() else {}
    diag_json = subprocess.check_output(
        ["node", "-e", f"global.window={{}}; require({json.dumps(str(ROOT / 'assets/diagrams.js'))}); console.log(JSON.stringify(window.OT_DIAGRAMS || {{}}));"],
        text=True,
    )
    bespoke_diagrams = json.loads(diag_json)

    flagship_cases = select_flagship_54(catalog, stories, exhibits)
    toc_html = build_toc_54_html(catalog, flagship_cases)
    samples_html = build_sample_chapters_html(catalog, stories, exhibits, bespoke_diagrams, epi)

    build_cv_pdf()
    build_uva_press_pdf(toc_html, samples_html)
    build_aperio_pdf(toc_html, samples_html, kdp_editions)
    build_jhup_pdf(toc_html, samples_html)


if __name__ == "__main__":
    main()
