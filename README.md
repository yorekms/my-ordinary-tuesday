# How Not to Die on an Ordinary Tuesday

[![Live Chapters](https://img.shields.io/badge/Live_Chapters-295-B41C1C?style=flat-square)](https://yorekms.github.io/my-ordinary-tuesday/)
[![Verified Exhibits](https://img.shields.io/badge/Commercial--Safe_Exhibits-294_Images-0F766E?style=flat-square)](https://github.com/yorekms/my-ordinary-tuesday/blob/main/book/IMAGE_STOCK_LICENSE_LEDGER.md)
[![Vector Infographics](https://img.shields.io/badge/Vector_SVGs-42-181B20?style=flat-square)](https://yorekms.github.io/my-ordinary-tuesday/?pack=infographics)
[![Epidemiology & Demographics](https://img.shields.io/badge/Open--Source_Epi-16_Domains_%C2%B7_32_Countries-1D4ED8?style=flat-square)](https://yorekms.github.io/my-ordinary-tuesday/#by-the-numbers)

**A darkly funny, dead-serious forensic survival magazine & illustrated book archive.**

Built directly from peer-reviewed autopsy, toxicology, and emergency-medicine case reports alongside the *How Not to Die* podcast archive. We roast bad physics, smug household appliances, and deceptive normal test results—never the people caught in them—so you know what to do in the first 60 seconds.

- **Live Magazine Reader:** https://yorekms.github.io/my-ordinary-tuesday/
- **Companion Carrd Portal:** https://my-ordinary-tuesday.carrd.co/
- **Free Illustrated Book PDF (295 Chapters):** [Download Latest Illustrated Edition](https://github.com/yorekms/my-ordinary-tuesday/releases/download/latest-book/Ordinary_Tuesday_Book_Draft_Latest.pdf)
- **Current Corpus (2026-11-30):** **295 Full Live Chapters** across 6 Everyday Danger Zones (through `Ep 3041`), illustrated with **294 100%-commercial-cleared clinical & hazard exhibits** across **285 chapters** (`CC BY 4.0`, `CC BY 3.0`, `CC BY 2.0`, `CC0 1.0`, and `Public Domain` only—zero `NC`/`ND`/`SA` files) + **42 original infinite-DPI vector forensic diagrams**.
- **Open-Source Epidemiology & Country Demographics (`By the Numbers`):** Every chapter carries its own **unique, non-repeating PubMed/agency-verified hazard surveillance benchmark** (`data/chapter_epidemiology.json`), anchored to **16 Part-level epidemiological domains** (WHO, America's Poison Centers NPDS, GBD *The Lancet*, *NEJM*, *BMJ Quality & Safety*, *Pediatrics*, CARES, ASPCA APCC) and **32 country demographic profiles** via the World Bank Open Data API (`data/epidemiology.json`).
- **Single Source of Truth:** `data/catalog.json` + `data/stories.json` + `data/exhibits.json` + `data/epidemiology.json`
- **One-Command Build & Publish Pipeline:**
  - `python3 scripts/build_all.py --pdf` — Regenerates `data/epidemiology.json`, `data/search_index.json`, `data/bundle.js` (offline `file://` fallback), Carrd embeds (`< 16,384` CRLF verified) + 2-line `carrd/embed.js`, `book/chapters/*.md`, `book/MASTER_LINEUP.md`, `book/Ordinary_Tuesday_Print.html`, `assets/exhibits/IMAGE_STOCK_MANIFEST.csv`, and `book/Ordinary_Tuesday_Book_Draft.pdf`.
  - `python3 scripts/publish_release.py --sync-doc` — Runs full build, verifies Commercial Copyright Firewall & zero-diff integrity, updates permanent Google Drive Vault assets in-place, pushes `main`, and updates the `latest-book` GitHub Release.
