# Amazon KDP Exact Form Entries & Live Bookshelf Ledger

Every Title and Subtitle below is **70–85 characters combined** (well under Amazon KDP’s 200-character limit) and matches the printed Title Page, Spine, and Front Cover **word for word** so KDP automated and human review pass on the first submission.

---

## Live KDP Bookshelf Status (Updated 2026-12-09 — Print Figure, Text-Wrap Gutter & Clinical Figure Upgrade Live on All 4 KDP Drafts)

- **Amazon KDP Series Created:** `How Not to Die on an Ordinary Tuesday: Complete Forensic Archive` · **KDP Series ID:** `82PJSC2BHJY` (Ordered Series; Books #1–#3 attached; series review shown in Bookshelf)
- **Dec 9 Print-Figure, Text-Wrap Gutter & Clinical Figure Upgrade (`book/kdp/KDP_*.pdf` — all `< 14 MB`, Live on KDP Drafts):** Rebuilt all 5 interiors and 5 wraparound covers with closed-loop per-chapter adaptive figure sizing (expanding 166 chapter instances into unused trailing buffer at `+0` page cost and eliminating all 32 near-blank orphan pages), generous `0.22"` horizontal text-wrap gutters on `.exhibit.mode-wrap-half` scans, peer-reviewed `CC BY 4.0` clinical veterinary toxicology data (`PMC13163057`, Voorhorst et al., 2026) replacing the generic stock cat photo on `dog-flea-drops-on-kitten`, clarified Wikimedia hazard captions, 2× Lanczos `4:4:4` dark-trace ECG sharpening, 2×2 print-reflowed vector diagrams, enlarged callout/caption fonts, and `0.358"`/`0.342"` inset running headers/folios. Re-uploaded, **Approved in KDP Print Previewer (`0` errors)**, and **Saved as `Draft`** across all 4 existing KDP titles (`TCY446A17WT`, `GHX9WPSCV40`, `R2364DSYHT0`, `REA1TGHD89R`).
- **Book 1 — 54-Case Flagship Proof Edition (UNPUBLISHED DRAFT — Dec 9 Upgraded PDFs Uploaded & Print Previewer Approved):**
  - **KDP Title ID:** `TCY446A17WT` · **Assigned Free KDP ISBN:** `979-8-1484-4187-8` (`9798148441878`)
  - **Status:** Dec 9 upgraded Interior (`232 pp`, `10.2 MB`) + Cover Wrap (`0.5225"` spine) uploaded, **Print Previewer Approved (`232 pp`, `0` errors)**, exact KDP Standard Color print cost **`$6.92`**, `$27.95` list price (`$9.85` Amazon 60% royalty), **Saved as `Paperback: Draft`** (never published).
  - **Prior Proof Copy Order:** `#113-6220792-9050620` (used for the Dec 9 figure, wrap-gutter, and `pg 206` clinical figure upgrade; ready to order a fresh proof copy from Bookshelf `Draft -> Request author copies / Order proof copies` whenever desired). **Do NOT click `Publish Your Paperback Book`** without explicit authorization.
- **Book 2 — Volume I: The Workshop, Backyard & Kitchen (Series Book #1 — UNPUBLISHED DRAFT — Print Previewer Approved):**
  - **KDP Title ID:** `GHX9WPSCV40` · **Assigned Free KDP ISBN:** `979-8-1484-5075-7` (`9798148450757`) · **Series Book #:** `1`
  - **Status:** Dec 9 upgraded Interior (`257 pp`, `10.1 MB`) + Cover Wrap (`0.5810"` spine) uploaded, **Print Previewer Approved (`257 pp`, `0` errors)**, exact KDP Standard Color print cost **`$7.55`**, `$29.95` list price, **Saved as `Paperback: Draft`**.
- **Book 3 — Volume II: Medicine Cabinet Roulette & The Trail (Series Book #2 — UNPUBLISHED DRAFT — Print Previewer Approved):**
  - **KDP Title ID:** `R2364DSYHT0` · **Assigned Free KDP ISBN:** `979-8-1493-2507-8` (`9798149325078`) · **Series Book #:** `2`
  - **Status:** Dec 9 upgraded Interior (`339 pp`, `13.7 MB`) + Cover Wrap (`0.7657"` spine) uploaded, **Print Previewer Approved (`339 pp`, `0` errors)**, exact KDP Standard Color print cost **`$9.64`**, `$32.95` list price, **Saved as `Paperback: Draft`**.
- **Book 4 — Volume III: “The First Test Looked Normal” (Series Book #3 — UNPUBLISHED DRAFT — Print Previewer Approved):**
  - **KDP Title ID:** `REA1TGHD89R` · **Assigned Free KDP ISBN:** `979-8-1493-6051-2` (`9798149360512`) · **Series Book #:** `3`
  - **Status:** Dec 9 upgraded Interior (`368 pp`, `11.9 MB`) + Cover Wrap (`0.8287"` spine) uploaded, **Print Previewer Approved (`368 pp`, `0` errors)**, exact KDP Standard Color print cost **`$10.38`**, `$34.95` list price, **Saved as `Paperback: Draft`**.
- **Book 5 — Volume IV (Pending Weekly KDP Creation Cap Reset):**
  - Amazon KDP enforces a standard platform-wide cap of **2 new Paperback titles per week**, resetting every **Sunday at 12:00 AM UTC (Saturday at 7:00 PM EST)**:
    - **Batch 3 (After Saturday, Dec 12 @ 7:00 PM EST):** Upload **Volume IV** (`KDP_Vol4_One_Medicine_Pets_*`, **`228 pp` [`9.0 MB`]**, spine `0.5135"`, `$6.81` print cost, `$27.95` draft list price, Book #4 in Series `82PJSC2BHJY`) as a Proof-ready Draft.
  - Once Amazon approves Volumes I–IV (typically 24–72 hours after clicking *Publish*), wire their live `https://www.amazon.com/dp/<ASIN>` URLs into the website bookstore with one command:
    ```bash
    ~/.ordinary-tuesday-venv/bin/python scripts/set_kdp_links.py --vol1 "https://www.amazon.com/dp/..."
    ~/.ordinary-tuesday-venv/bin/python scripts/publish_release.py -m "Add live Amazon KDP purchase links"
    ```

---

## Shared Settings Across All 5 Books

- **Language:** English
- **Author:** First Name: `Matthew S.` · Last Name: `Yorek`
- **Publishing Rights:** *I own the copyright and I hold necessary publishing rights.*
- **Primary Audience:** Adult (No sexually explicit content → select **No**; Minimum/Maximum age optional → leave blank)
- **Marketplace:** `Amazon.com`
- **Categories (pick up to 3 in KDP Category Chooser):**
  1. `Books › Medical Books › Medicine › Internal Medicine › Emergency`
  2. `Books › Health, Fitness & Dieting › Safety & First Aid`
  3. `Books › Science & Math › Biological Sciences › Anatomy` *(for Vol. IV, swap #3 to `Books › Crafts, Hobbies & Home › Pets & Animal Care › Veterinary`)*
- **Print Options (Tab 2 — Paperback Content):**
  - **Print ISBN:** *Assign me a free KDP ISBN*
  - **Publication Date:** Leave blank (auto-stamps live date)
  - **Ink and paper type:** **Standard color interior with white paper** *(critical — gives the $6.86–$10.54 print cost!)*
  - **Trim size:** **6 × 9 in (15.24 × 22.86 cm)**
  - **Bleed settings:** **No Bleed (PDF only)**
  - **Paperback cover finish:** **Matte**
- **AI Disclosure Question (Tab 2):**
  - If KDP asks whether AI tools assisted in workflow/editing: answer transparently per your workflow, noting all clinical facts, citations, and CC BY / CC0 / Public Domain diagnostic exhibits derive directly from cited peer-reviewed literature (`book/IMAGE_STOCK_LICENSE_LEDGER.md`).
- **Territories & Pricing (Tab 3):**
  - **Territories:** *All territories (worldwide rights)*
  - **Expanded Distribution:** Optional (check if you want bookstores/libraries to order via Ingram wholesale)

---

## BOOK 1 (Start Here to Order a Single $6.92 Full-Color Book!): Flagship 54-Case Edition

- **Book Title:** `How Not to Die on an Ordinary Tuesday`
- **Subtitle:** `The 54 Essential Field Dispatches`
- **Series:** *(Leave blank for standalone Flagship Edition, or create separate standalone listing)*
- **Edition Number:** `1`
- **Interior PDF to Upload:** `book/kdp/KDP_Flagship_54_Cases_Interior_6x9_Color.pdf` (232 pages)
- **Cover PDF to Upload:** `book/kdp/KDP_Flagship_54_Cases_Cover_Wrap_Color.pdf` (`13.0225" × 9.25"`)
- **Print Cost (Author Copy Price):** **$6.92** (+ shipping)
- **List Price (`Amazon.com`):** **`$27.95`** (earns **$9.85** royalty per public sale)
- **7 Search Keyword Boxes (≤50 chars each):**
  1. `emergency medicine true medical stories`
  2. `forensic pathology toxicology case reports`
  3. `first aid household safety survival guide`
  4. `diagnostic error medical mystery cases`
  5. `poison control everyday hazards science`
  6. `veterinary pet poison emergency guide`
  7. `medical student er nurse gift book`
- **HTML Description (Paste directly into KDP Description source/box):**
```html
<p><b>Physics doesn’t care that it’s Tuesday.</b></p>
<p>Why do smart, careful people land in the emergency room—or the medical examiner’s logbook—on an ordinary afternoon? Almost never because they were reckless. Far more often, everyday physics or household chemistry quietly outpaced human intuition, or a routine screening test printed the word <i>“Normal”</i> while a crisis accelerated underneath.</p>
<p><b><i>How Not to Die on an Ordinary Tuesday: The 54 Essential Field Dispatches</i></b> gathers 54 unforgettable, peer-reviewed forensic, toxicology, and emergency-medicine cases across six everyday danger zones—roasting bad product design, treacherous thermodynamics, and deceptive lab artifacts (never the patients or families caught in them) so you know what to do in the <b>first 60 seconds</b>:</p>
<ul>
  <li><b>Part I — Garage &amp; Workshop:</b> 15,000-volt craft arcs, split-rim tire blasts, dry ice in closed SUVs, 3,000-PSI pinhole injections, hydrofluoric acid calcium theft, and unguarded 288 km/h angle grinders.</li>
  <li><b>Part II — Kitchen &amp; Table:</b> Invisible wire grill bristles, bleach-plus-acid chlorine clouds, temperature-reversed reef fish, Black Sea “mad honey,” and boiling-proof bongkrekic acid.</li>
  <li><b>Part III — Medicine Cabinet Roulette:</b> Over-the-counter benzocaine turning blood chocolate-brown while pulse oximeters freeze at 85%, hot baths dumping fentanyl patches, ten-year blood-pressure pills closing airways, and 290x vape molecules invisible to drug screens.</li>
  <li><b>Part IV — Gym, Trail &amp; Water:</b> First-session spin-class rhabdomyolysis, tap-water amoebas under contact lenses, 300-pound pool-drain vacuum traps, and 20-millisecond commotio cordis.</li>
  <li><b>Part V — “The First Test Looked Normal”:</b> Falsely negative ER pregnancy strips during ruptured ectopic bleeds, extraluminal fish bones walking past endoscopes, and bedside counter-questions that break diagnostic deadlocks.</li>
  <li><b>Part VI — One Medicine (Pets):</b> Zero-delay feline Easter lily kidney failure, minoxidil pillowcases, xylitol gum, 14-pound puppy bloat, and household dog-to-human leptospirosis.</li>
</ul>
<p>Every chapter includes <b>full-color clinical or hazard exhibits</b>, crisp <b>vector mechanism blueprints</b>, <b>open-source epidemiological benchmarks</b>, verbatim journal citations, and a tear-out <b>First 60 Seconds</b> survival card.</p>
```

---

## BOOKS 2–5: The Complete 295-Chapter 4-Volume Collector’s Set

For Volumes I–IV, click **Add to Series** in KDP Tab 1:
- **Series Title:** `How Not to Die on an Ordinary Tuesday: Complete Forensic Archive` *(Ordered Series: Volume 1, 2, 3, 4)*

### Volume I (64 Cases · 257 pp [258 KDP billed] · Author Print Cost: **$7.58** · List Price: **`$29.95`**)
- **Book Title:** `How Not to Die on an Ordinary Tuesday`
- **Subtitle:** `Volume I: The Workshop, Backyard & Kitchen`
- **Series Volume:** `1`
- **Interior PDF:** `book/kdp/KDP_Vol1_Workshop_and_Kitchen_Interior_6x9_Color.pdf`
- **Cover PDF:** `book/kdp/KDP_Vol1_Workshop_and_Kitchen_Cover_Wrap_Color.pdf`
- **HTML Description:**
```html
<p><b>Volume I of the complete 295-chapter full-color forensic archive</b> covers all 64 peer-reviewed dispatches from the two most underestimated rooms in an ordinary home: the Saturday workshop and the Tuesday kitchen.</p>
<ul>
  <li><b>Part I — The Garage, Backyard &amp; Hardware Store (39 Cases):</b> High-voltage arcs, pressurized vessel blasts, confined-space H2S/CO2 pits, dermal hydrofluoric acid, welding manganese, and rotational tool physics.</li>
  <li><b>Part II — The Kitchen &amp; Dining Table (25 Cases):</b> Household chloramine/chlorine gas mixes, ingested wire bristles and migrating bones, heat-stable cereulide and bongkrekic acid, reef-fish neurotoxins, lead glazes, and toxic botanicals.</li>
</ul>
<p>Illustrated throughout in full color with clinical/hazard exhibits, vector mechanism diagrams, WHO/NPDS/Lancet epidemiological context, and tear-out <b>First 60 Seconds</b> survival checklists.</p>
```

### Volume II (82 Cases · 339 pp [340 KDP billed] · Author Print Cost: **$9.67** · List Price: **`$32.95`**)
- **Book Title:** `How Not to Die on an Ordinary Tuesday`
- **Subtitle:** `Volume II: Medicine Cabinet Roulette & The Trail`
- **Series Volume:** `2`
- **Interior PDF:** `book/kdp/KDP_Vol2_Medicine_and_Outdoors_Interior_6x9_Color.pdf`
- **Cover PDF:** `book/kdp/KDP_Vol2_Medicine_and_Outdoors_Cover_Wrap_Color.pdf`
- **HTML Description:**
```html
<p><b>Volume II of the complete 295-chapter full-color forensic archive</b> unites 82 peer-reviewed dispatches from bathroom shelves, supplement counters, indoor gyms, swimming pools, and backcountry trails.</p>
<ul>
  <li><b>Part III — Medicine Cabinet Roulette (46 Cases):</b> OTC methemoglobinemia, transdermal heat dumps, sustained-release time bombs, duplicate herbal/prescription electrolyte crashes, post-bariatric vitamin traps, and unlisted synthetic vape/supplement molecules.</li>
  <li><b>Part IV — The Gym, Trail &amp; Vacation (36 Cases):</b> Exertional rhabdomyolysis, silent crowded-pool drowning, hydrostatic drain entrapment, thermal extremes, harness suspension trauma, envenomations, and commotio cordis.</li>
</ul>
<p>Features full-color clinical/hazard exhibits, vector mechanism diagrams, open-source epidemiological benchmarks, and tear-out <b>First 60 Seconds</b> survival protocols.</p>
```

### Volume III (93 Cases · 368 pp · Author Print Cost: **$10.38** · List Price: **`$34.95`**)
- **Book Title:** `How Not to Die on an Ordinary Tuesday`
- **Subtitle:** `Volume III: “The First Test Looked Normal”`
- **Series Volume:** `3`
- **Interior PDF:** `book/kdp/KDP_Vol3_ER_Diagnostic_Fakeouts_Interior_6x9_Color.pdf`
- **Cover PDF:** `book/kdp/KDP_Vol3_ER_Diagnostic_Fakeouts_Cover_Wrap_Color.pdf`
- **HTML Description:**
```html
<p><b>Diagnostic errors cause an estimated 795,000 serious harms every year in the United States.</b> Volume III of the complete 295-chapter full-color forensic archive documents all 93 peer-reviewed emergency and forensic fakeouts where the first test, monitor, or scan printed <i>“Normal”</i>—and the exact counter-question that exposed the truth.</p>
<ul>
  <li><b>Pre-Analytical &amp; Assay Blindspots:</b> Hook-effect negative pregnancy strips, frozen pulse oximeters, hemolyzed tube potassium, lithium-heparin sample artifacts, and serogroup-narrow antigen tests.</li>
  <li><b>Anatomical &amp; Vascular Disguises:</b> Subclavian tears behind spotless aortas, pulmonary AVMs bypassing lung filters, extraluminal sharps, newborn skin-to-skin postnatal collapse, and Poiseuille airway cliffs above normal chest X-rays.</li>
</ul>
<p>Includes full-color radiology/pathology exhibits, vector mechanism blueprints, epidemiological risk profiles, and bedside <b>First 60 Seconds</b> checklists.</p>
```

### Volume IV (56 Cases · 228 pp · Author Print Cost: **$6.81** · List Price: **`$27.95`**)
- **Book Title:** `How Not to Die on an Ordinary Tuesday`
- **Subtitle:** `Volume IV: One Medicine: Four-Legged Roommates`
- **Series Volume:** `4`
- **Interior PDF:** `book/kdp/KDP_Vol4_One_Medicine_Pets_Interior_6x9_Color.pdf`
- **Cover PDF:** `book/kdp/KDP_Vol4_One_Medicine_Pets_Cover_Wrap_Color.pdf`
- **HTML Description:**
```html
<p><b>Over 451,000 animal poison emergencies hit U.S. toxicology hotlines every year.</b> Volume IV of the complete 295-chapter full-color forensic archive gathers all 56 companion-animal, exotic-pet, equine, and shared-household <i>One Medicine</i> cases.</p>
<ul>
  <li><b>Household Counter &amp; Bouquet Traps:</b> Easter lily pollen in cats, human minoxidil drops on pillowcases, dog permethrin spot-ons on kittens, sugar-free xylitol gum, zinc-oxide diaper cream, sago palms, and backyard soil lead.</li>
  <li><b>Surgical &amp; Zoonotic Clues:</b> 14-pound puppy gastric dilatation-volvulus, migrating grass awns, female feline urethral stones, super-rat brodifacoum bait, canine “iceberg bites,” and household leptospirosis connecting vet clinic and human ICU charts.</li>
</ul>
<p>Illustrated in full color with veterinary radiology/hazard exhibits, vector mechanism blueprints, ASPCA/WHO epidemiology, and zero-delay <b>First 60 Seconds</b> emergency cards.</p>
```
