# Publishing Playbook & 15-Minute Amazon KDP Full-Color Upload Guide

This directory (`book/publishing/`) + `book/kdp/` contains everything needed to:
1. **Self-publish & order $6.86–$10.54 Full-Color 6" × 9" Print Books on Amazon KDP today** (and turn on live "Buy on Amazon" buttons on the website in one command), **AND**
2. **Pitch UVA Library *Aperio*, University of Virginia Press, and Johns Hopkins University Press** without any licensing or rights conflicts.

---

## 1. Exact KDP Full-Color Print Specs & Economics (Generated in `book/kdp/`)

Every volume below has been typeset to **exact 6.0" × 9.0" trim** with mirrored spine gutters (`0.82"` inside / `0.54"` outside), commercial-cleared color clinical/hazard exhibits (`CC BY` / `CC0` / `Public Domain` only), infinite-DPI vector infographics, and a **300-DPI Wraparound Print Cover PDF** calculated to the exact page count (`Width = 12.5" + kdp_pages × 0.002252"`, `Height = 9.25"`, including a clear `2.05" × 1.22"` white barcode zone on the lower-right back cover).

| Edition | Chapters | Pages (KDP Billed) | Spine Width | KDP **Standard Color** Print Cost | KDP **B&W** Print Cost | Suggested Retail | Your Amazon Royalty / Sale (60%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Flagship Trade Edition** (*54 Essential Dispatches*) | 54 | 233 pp (234) | `0.527"` | **$6.97** | $3.81 | **$27.95** | **$9.80** |
| **Vol. I:** *Workshop, Backyard & Kitchen* (Parts I–II) | 64 | 257 pp (258) | `0.581"` | **$7.58** | $4.10 | **$29.95** | **$10.39** |
| **Vol. II:** *Medicine Cabinet & Trail* (Parts III–IV) | 82 | 340 pp (340) | `0.7657"` | **$9.67** | $5.08 | **$32.95** | **$10.10** |
| **Vol. III:** *“The First Test Looked Normal”* (Part V) | 93 | 374 pp (374) | `0.8422"` | **$10.54** | $5.49 | **$34.95** | **$10.43** |
| **Vol. IV:** *One Medicine: Four-Legged Roommates* (Part VI) | 56 | 230 pp (230) | `0.518"` | **$6.86** | $3.76 | **$27.95** | **$9.91** |
| **Complete 295-Case 4-Volume Collector’s Set Total** | **295** | **1,201 pp** | — | **$34.65 total!** | **$18.43 total!** | $125.80 set | **$40.83 / set** |

---

## 2. Step-by-Step Amazon KDP Upload Checklist (`https://kdp.amazon.com`)

1. Sign in at **https://kdp.amazon.com** → click **+ Create** → **Create Paperback**.
2. **Paperback Details (Tab 1):**
   - **Title & Subtitle:** Copy directly from `data/kdp_editions.json` (for Volumes I–IV, click **Add to Series** → create series *"How Not to Die on an Ordinary Tuesday: Complete Archive"* so Amazon automatically groups all 4 volumes on one Series Page!).
   - **Author:** `Matthew S. Yorek`
   - **Publishing Rights:** Select *"I own the copyright and I hold necessary publishing rights."* (If KDP asks about AI/open-license figures during disclosure, note that text and 42 vector diagrams are original and third-party clinical/hazard images are `CC BY` / `CC0` / `Public Domain` documented in `book/IMAGE_STOCK_LICENSE_LEDGER.md`.)
   - **Categories:** *Medical -> Emergency Medicine*, *Science -> Life Sciences -> Human Anatomy & Physiology*, *Health, Fitness & Dieting -> Safety & First Aid*.
3. **Paperback Content (Tab 2 — CRITICAL SETTINGS):**
   - **Print ISBN:** Click **Assign me a free KDP ISBN** (zero cost; KDP automatically stamps the barcode inside the white box we reserved on the lower-right back cover!).
   - **Print Options → Ink and paper type:** Select **Standard color interior with white paper** *(this is the $6.86–$10.54 secret—do NOT pick Premium Color unless you want glossy $25+ paper)*.
   - **Trim size:** Select **6 × 9 in (15.24 × 22.86 cm)**.
   - **Bleed settings:** Select **No Bleed (PDF only)** *(our interior figures and callout boxes stay strictly inside the mirrored margins)*.
   - **Paperback cover finish:** **Matte** *(looks like a museum/university press forensic manual and resists fingerprints)*.
   - **Manuscript:** Upload `book/kdp/KDP_<Edition>_Interior_6x9_Color.pdf`.
   - **Book Cover:** Select **Upload a cover you already have (PDF only)** → upload `book/kdp/KDP_<Edition>_Cover_Wrap_Color.pdf`.
   - Click **Launch Previewer** → approve proof! *(Tip: Before clicking Publish, or right after, you can click **Order Proof / Author Copies** to ship copies to your house at the exact $6.86–$10.54 print cost!)*
4. **Paperback Rights & Pricing (Tab 3):**
   - Territories: **All territories (worldwide rights)**.
   - Primary Marketplace: **Amazon.com** → enter the Suggested Retail Price above (`$27.95` – `$34.95`).
   - Click **Publish Your Paperback Book** (usually live on Amazon worldwide within 24–72 hours).

---

## 3. Activating Live "Buy on Amazon" Buttons on Your Website in 10 Seconds

The website (`index.html`, `story.html`, and `carrd/embed.js`) already showcases all 5 full-color print editions in the **Print Bookstore & Open-Access Shelf**. The moment Amazon emails that your books are live, run:

```bash
cd ~/Documents/my-ordinary-tuesday
~/.ordinary-tuesday-venv/bin/python scripts/set_kdp_links.py \
  --flagship "https://www.amazon.com/dp/YOUR_FLAGSHIP_ASIN" \
  --vol1 "https://www.amazon.com/dp/YOUR_VOL1_ASIN" \
  --vol2 "https://www.amazon.com/dp/YOUR_VOL2_ASIN" \
  --vol3 "https://www.amazon.com/dp/YOUR_VOL3_ASIN" \
  --vol4 "https://www.amazon.com/dp/YOUR_VOL4_ASIN"

~/.ordinary-tuesday-venv/bin/python scripts/publish_release.py --message "Activate live Amazon KDP purchase links"
```

Every **Order Full-Color Print** button across GitHub Pages and Carrd will immediately link directly to your Amazon product pages!

---

## 4. Strategic Rights Tip: How KDP Coexists With UVA *Aperio*, UVA Press & Johns Hopkins Press

- **UVA Library *Aperio* (`01_UVA_Aperio_Open_Monograph_Pitch_and_Proposal.md`):** *100% compatible with KDP immediately!* *Aperio* uses non-exclusive open-access Creative Commons licensing (`CC BY`), meaning you can host the official UVA *Aperio* / Fulcrum Open Monograph with DataCite DOIs *and* sell your KDP color print volumes simultaneously.
- **UVA Press (`02_UVA_Press_...`) & Johns Hopkins University Press (`03_Johns_Hopkins_Press_...`):** Traditional university presses acquire exclusive trade rights to the **single-volume 54-chapter curated book**.
  - **Best strategy if pitching JHUP / UVA Press right now:** Put **Volumes I–IV (the 4-Volume Complete Archive)** live on Amazon KDP immediately so visitors can buy physical color books right away (and order personal copies of the Flagship 54-case book as un-published **KDP Proof Copies** for `$6.97`), OR publish all 5 on KDP with free KDP ISBNs—just note in any future JHUP/UVA Press conversation if the 54-case compendium is already in print, since trade editors prefer un-published single-volume compilations while an online research archive/podcast is seen as a **major audience platform asset**!
