> STATUS 2026-11-16 (Deep-Audited 2026-11-18): historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# PROTOCOL CONTACTS — 2026 dossier · corpus version

| | |
|---|---|
| Compiled | 2026-11-10 (Deep-Audited & Verified 2026-11-18) |
| Corpus tier | approved answers — VOICE_PRESENTER §6; loader `load_approved_answers.py` |
| Pipeline target | Voice & Text RAG (`VOICE_PRESENTER` §6–§8; TTS-normalized titles, honorifics, and self-contained rows) |
| Sources | **Pakistan:** Official Presidency / MoIB / MoFA / MoITT portals (verified Nov 2026), ISPR-backed serving-generals registry, Dawn / Express Tribune (27th Amendment & July 2026 Strategic Command overhaul). **Saudi Arabia:** Saudi Press Agency (SPA), Council of Ministers official registry, Vision 2030 / MISA royal decree records (Feb 2026 & July 2026 reshuffles). **UAE:** WAM, UAE Cabinet (`uaecabinet.ae`), UAE Space Agency, Abu Dhabi Department of Finance, MoFA (verified Nov 2026). **Qatar:** Government Communications Office (`gco.gov.qa`), Council of Ministers Secretariat General (verified Nov 2026). |
| Rule | dated + sourced or it does not exist; TTS voice output expands all rank/portfolio abbreviations on first mention |

---

## 0 · Voice & Text RAG Pipeline Formatting & Pronunciation Rules

To prevent chunk-boundary hallucination and Text-to-Speech (TTS) mispronunciation across both voice and text channels, `VOICE_PRESENTER` enforces the following rules on every retrieved contact record:

1. **Self-Contained Row Retrieval:** Every table row includes the jurisdiction, canonical full name, phonetic/TTS spoken form, full portfolio designation, and mandatory protocol salutation so single-row vector/BM25 retrieval carries full context.
2. **TTS Abbreviation Expansion (Voice Channel):** Never send raw abbreviations (`CDF`, `COAS`, `CNSC`, `CGS`, `DG ISI`, `NSA`, `ASFC`, `Lt Gen`, `PM`, `DPM`, `FM`, `IT`, `AI`, `QCB`, `PIF`, `SDAIA`) directly to TTS without expanding them on first mention (e.g., speak *"Lieutenant General Omer Ahmed Bokhari, Chief of the General Staff"*, never *"Lt Gen Omer Ahmed Bokhari, CGS"*).
3. **Cross-Dossier Guard (D106 / Co-Founder Noorish Sabah):** When addressing or referencing Co-Founder & President Noorish Sabah in protocol or dignitary contexts, apply the `Noorish` address rule (§6, §8) while strictly enforcing **D106 binding routing** (never speculate on civil-service leave, resignation, or secondment; route service-status questions to `"That question the founders will answer directly."`).

---

## 1 · Pakistan — Armed Forces Top Hierarchy (Verified Nov 2026)

*Audit Resolution: The July 2026 military overhaul under the 27th Constitutional Amendment promoted Syed Aamer Raza to four-star General and inaugural Commander, National Strategic Command (assumed office 27 July 2026), resolving the earlier CGS discrepancy in favor of Lt Gen Omer Ahmed Bokhari as 42nd CGS.*

| Jurisdiction | Rank / Title | Canonical Name | TTS Spoken Form | Designation | Protocol Salutation | Source & Date |
|---|---|---|---|---|---|---|
| Pakistan (Military) | Field Marshal | Syed Asim Munir | Field Marshal Syed Asim Munir | Chief of Defence Forces (CDF) & Chief of the Army Staff (COAS) | Field Marshal / Sir | Presidency of Pakistan; serving-generals registry (verified 2026-11) |
| Pakistan (Military) | General | Syed Aamer Raza | General Syed Aamer Raza | Commander, National Strategic Command (CNSC), GHQ Rawalpindi *(promoted 24 Jul 2026; formerly 41st CGS)* | General / Sir | Dawn; Express Tribune; Presidency conferment (2026-07-31) |
| Pakistan (Military) | Lieutenant General | Omer Ahmed Bokhari | Lieutenant General Omer Ahmed Bokhari | 42nd Chief of the General Staff (CGS), GHQ Rawalpindi *(succeeded Gen Syed Aamer Raza)* | General / Sir | serving-generals registry (verified 2026-11) |
| Pakistan (Military) | Lieutenant General | Muhammad Asim Malik | Lieutenant General Muhammad Asim Malik | Director General, Inter-Services Intelligence (DG ISI) & National Security Advisor (NSA) | General / Sir | serving-generals registry (verified 2026-11) |
| Pakistan (Military) | Lieutenant General | Muhammad Shahbaz Khan | Lieutenant General Muhammad Shahbaz Khan | Commander, Army Strategic Force Command (ASFC), Rawalpindi | General / Sir | serving-generals registry (verified 2026-11) |
| Pakistan (Military — Joint/Naval) | Admiral | Naveed Ashraf | Admiral Naveed Ashraf | Chief of the Naval Staff (CNS), Pakistan Navy | Admiral / Sir | Pakistan Navy / MoD registry (verified 2026-11) |
| Pakistan (Military — Joint/Air) | Air Chief Marshal | Zaheer Ahmed Baber Sidhu | Air Chief Marshal Zaheer Ahmed Baber Sidhu | Chief of the Air Staff (CAS), Pakistan Air Force | Air Chief Marshal / Sir | Pakistan Air Force / MoD registry (verified 2026-11) |

---

## 2 · Pakistan — Federal Government (Head of State & Concern Departments)

*Audit Resolution: Replaced outdated Bilawal Bhutto Zardari entry (left Foreign Ministry in Aug 2023; appointed to Judicial Commission of Pakistan in Oct 2026) with incumbent Deputy Prime Minister & Foreign Minister Senator Mohammad Ishaq Dar; upgraded Shaza Fatima Khawaja to full Federal Minister per `moitt.gov.pk`; added Head of State and Interior/Commerce concern portfolios.*

| Jurisdiction | Canonical Name | TTS Spoken Form | Designation | Protocol Salutation | Source & Date |
|---|---|---|---|---|---|
| Pakistan (Federal) | Asif Ali Zardari | President Asif Ali Zardari | President of the Islamic Republic of Pakistan | Mr. President / Your Excellency | Presidency of Pakistan (`president.gov.pk`, verified 2026-11) |
| Pakistan (Federal) | Mian Muhammad Shehbaz Sharif | Prime Minister Shehbaz Sharif | Prime Minister of the Islamic Republic of Pakistan | Mr. Prime Minister / Your Excellency | MoIB / PMO Pakistan (`moib.gov.pk`, verified 2026-11-18) |
| Pakistan (Federal) | Senator Mohammad Ishaq Dar | Deputy Prime Minister and Foreign Minister Senator Mohammad Ishaq Dar | Deputy Prime Minister & Minister of Foreign Affairs | Mr. Deputy Prime Minister / Your Excellency | MoIB / MoFA Pakistan (`moib.gov.pk`, verified 2026-11-18) |
| Pakistan (Federal) | Muhammad Aurangzeb | Finance Minister Muhammad Aurangzeb | Federal Minister for Finance & Revenue | Mr. Minister / Your Excellency | MoIB / Finance Division (verified 2026-11) |
| Pakistan (Federal) | Khawaja Muhammad Asif | Defence Minister Khawaja Muhammad Asif | Federal Minister for Defence | Mr. Minister / Your Excellency | MoIB / Ministry of Defence (verified 2026-11) |
| Pakistan (Federal) | Syed Mohsin Raza Naqvi | Interior Minister Mohsin Naqvi | Federal Minister for Interior & Narcotics Control | Mr. Minister / Your Excellency | Ministry of Interior (verified 2026-11) |
| Pakistan (Federal) | Ahsan Iqbal | Planning Minister Ahsan Iqbal | Federal Minister for Planning, Development & Special Initiatives | Mr. Minister / Your Excellency | Ministry of Planning (verified 2026-11) |
| Pakistan (Federal) | Azam Nazeer Tarar | Law Minister Azam Nazeer Tarar | Federal Minister for Law & Justice | Mr. Minister / Your Excellency | Ministry of Law & Justice (verified 2026-11) |
| Pakistan (Federal) | Shaza Fatima Khawaja | Federal Minister Shaza Fatima Khawaja | Federal Minister for Information Technology & Telecommunication | Madam Minister / Your Excellency | MoITT (`moitt.gov.pk`, verified 2026-11-05) |
| Pakistan (Federal) | Jam Kamal Khan | Commerce Minister Jam Kamal Khan | Federal Minister for Commerce | Mr. Minister / Your Excellency | Ministry of Commerce (verified 2026-11) |

---

## 3 · Saudi Arabia — Royalty & Concern Departments

*Audit Resolution: Corrected Minister of Foreign Affairs to Prince Faisal bin Farhan Al Saud (Adel Al-Jubeir is Minister of State for Foreign Affairs); corrected Minister of Commerce from garbled entry to Dr. Majid bin Abdullah Al-Kassabi; confirmed Prince Abdulaziz bin Salman Al Saud assumed Industry & Mineral Resources alongside Energy on 11 July 2026 (relieving Bandar Alkhorayef); confirmed Fahad bin Abduljalil Al-Saif as Minister of Investment (appointed 12 Feb 2026); added Interior, Finance, National Security, PIF, and SDAIA leadership.*

| Jurisdiction | Canonical Name | TTS Spoken Form | Designation | Protocol Salutation | Source & Date |
|---|---|---|---|---|---|
| Saudi Arabia (Royalty) | King Salman bin Abdulaziz Al Saud | King Salman bin Abdulaziz Al Saud | Custodian of the Two Holy Mosques, King of Saudi Arabia | Your Majesty | SPA (`spa.gov.sa`, verified 2026-11) |
| Saudi Arabia (Royalty / Govt) | Prince Mohammed bin Salman bin Abdulaziz Al Saud | His Royal Highness Crown Prince Mohammed bin Salman Al Saud | Crown Prince & Prime Minister | Your Royal Highness | SPA (`spa.gov.sa`, verified 2026-11) |
| Saudi Arabia (Cabinet) | Prince Khalid bin Salman bin Abdulaziz Al Saud | His Royal Highness Prince Khalid bin Salman Al Saud | Minister of Defence | Your Royal Highness | Saudi Council of Ministers (verified 2026-11) |
| Saudi Arabia (Cabinet) | Prince Abdulaziz bin Saud bin Nayef Al Saud | His Royal Highness Prince Abdulaziz bin Saud bin Nayef Al Saud | Minister of Interior | Your Royal Highness | Saudi Council of Ministers (verified 2026-11) |
| Saudi Arabia (Cabinet) | Prince Faisal bin Farhan Al Saud | His Highness Prince Faisal bin Farhan Al Saud | Minister of Foreign Affairs | Your Highness | SPA / MoFA (`mofa.gov.sa`, verified 2026-11-15) |
| Saudi Arabia (Cabinet) | Prince Abdulaziz bin Salman Al Saud | His Royal Highness Prince Abdulaziz bin Salman Al Saud | Minister of Energy & Minister of Industry and Mineral Resources *(combined portfolio since 11 Jul 2026 royal decree)* | Your Royal Highness | SPA / Royal Decree (2026-07-11; verified 2026-11) |
| Saudi Arabia (Cabinet) | Mohammed bin Abdullah Al-Jadaan | His Excellency Mohammed Al-Jadaan | Minister of Finance | Your Excellency | Saudi Council of Ministers (verified 2026-11) |
| Saudi Arabia (Cabinet) | Fahad bin Abduljalil Al-Saif | His Excellency Fahad Al-Saif | Minister of Investment *(appointed 12 Feb 2026, succeeding Khalid Al-Falih)* | Your Excellency | SPA / MISA Royal Decree (2026-02-12; verified 2026-11-17) |
| Saudi Arabia (Cabinet) | Dr. Majid bin Abdullah Al-Kassabi | His Excellency Doctor Majid Al-Kassabi | Minister of Commerce | Your Excellency | SPA / Ministry of Commerce (verified 2026-11-15) |
| Saudi Arabia (Cabinet) | Faisal F. Alibrahim | His Excellency Faisal Alibrahim | Minister of Economy & Planning | Your Excellency | `mep.gov.sa` (verified 2026-11) |
| Saudi Arabia (Cabinet) | Abdullah bin Amer Al-Swaha | His Excellency Abdullah Al-Swaha | Minister of Communications & Information Technology | Your Excellency | MCIT / Saudi Council of Ministers (verified 2026-11) |
| Saudi Arabia (Cabinet) | Salman bin Yousef Al-Dossary | His Excellency Salman Al-Dossary | Minister of Media | Your Excellency | SPA (2026-11-03) |
| Saudi Arabia (Cabinet) | Dr. Tawfiq bin Fawzan Al-Rabiah | His Excellency Doctor Tawfiq Al-Rabiah | Minister of Hajj & Umrah | Your Excellency | Saudi Council of Ministers (verified 2026-11) |
| Saudi Arabia (Cabinet) | Yousef bin Abdullah Al-Benyan | His Excellency Yousef Al-Benyan | Minister of Education | Your Excellency | Ministry of Education (verified 2026-11) |
| Saudi Arabia (Cabinet — State) | Adel bin Ahmed Al-Jubeir | His Excellency Adel Al-Jubeir | Minister of State for Foreign Affairs, Cabinet Member & Envoy for Climate | Your Excellency | Saudi Council of Ministers (verified 2026-11) |
| Saudi Arabia (Cabinet — Security) | Dr. Musaed bin Mohammed Al-Aiban | His Excellency Doctor Musaed Al-Aiban | Minister of State, Cabinet Member & National Security Advisor | Your Excellency | SPA (verified 2026-11-15) |
| Saudi Arabia (Sovereign / AI) | Yasir bin Othman Al-Rumayyan | His Excellency Yasir Al-Rumayyan | Governor of the Public Investment Fund (PIF) | Your Excellency | PIF (`pif.gov.sa`, verified 2026-11) |
| Saudi Arabia (AI Authority) | Dr. Abdullah bin Sharaf Al-Ghamdi | His Excellency Doctor Abdullah Al-Ghamdi | President of the Saudi Data & Artificial Intelligence Authority (SDAIA) | Your Excellency | SDAIA (`sdaia.gov.sa`, verified 2026-11) |

---

## 4 · UAE — Federal Rulers & Concern Departments

*Audit Resolution: Separated UAE Space Agency leadership (H.E. Eng. Salem Butti Al Qubaisi, Director-General) from Securities and Commodities Authority leadership (H.E. Dr. Maryam Butti Al Suwaidi, CEO); replaced unverified/garbled Abu Dhabi CFO entry with H.E. Jassem Mohammed Bu Ataba Al Zaabi (Chairman, Department of Finance – Abu Dhabi); added National Security Advisor, Minister of State for AI, and Minister of Economy.*

| Jurisdiction | Canonical Name | TTS Spoken Form | Designation | Protocol Salutation | Source & Date |
|---|---|---|---|---|---|
| UAE (Federal / Abu Dhabi) | His Highness Sheikh Mohamed bin Zayed Al Nahyan | His Highness Sheikh Mohamed bin Zayed Al Nahyan | President of the UAE & Ruler of Abu Dhabi | Your Highness | WAM (2026-11-10) |
| UAE (Federal / Dubai) | His Highness Sheikh Mohammed bin Rashid Al Maktoum | His Highness Sheikh Mohammed bin Rashid Al Maktoum | Vice President, Prime Minister of the UAE & Ruler of Dubai | Your Highness | WAM; `uaecabinet.ae` (2026-11-10) |
| UAE (Federal) | His Highness Sheikh Mansour bin Zayed Al Nahyan | His Highness Sheikh Mansour bin Zayed Al Nahyan | Vice President, Deputy Prime Minister & Chairman of the Presidential Court | Your Highness | WAM (2026-11-10) |
| UAE (Abu Dhabi) | His Highness Sheikh Khaled bin Mohamed bin Zayed Al Nahyan | His Highness Sheikh Khaled bin Mohamed Al Nahyan | Crown Prince of Abu Dhabi | Your Highness | Abu Dhabi Media Office (2026-11-10) |
| UAE (Abu Dhabi / Federal) | His Highness Sheikh Tahnoon bin Zayed Al Nahyan | His Highness Sheikh Tahnoon bin Zayed Al Nahyan | Deputy Ruler of Abu Dhabi & National Security Advisor | Your Highness | WAM / Abu Dhabi Media Office (verified 2026-11) |
| UAE (Federal / Dubai) | His Highness Sheikh Hamdan bin Mohammed bin Rashid Al Maktoum | His Highness Sheikh Hamdan bin Mohammed Al Maktoum | Crown Prince of Dubai, Deputy Prime Minister & Minister of Defence | Your Highness | WAM (2026-11-10) |
| UAE (Federal / Dubai) | His Highness Sheikh Maktoum bin Mohammed bin Rashid Al Maktoum | His Highness Sheikh Maktoum bin Mohammed Al Maktoum | First Deputy Ruler of Dubai, Deputy Prime Minister & Minister of Finance | Your Highness | `uaecabinet.ae` (2026-11-10) |
| UAE (Federal) | Lieutenant General His Highness Sheikh Saif bin Zayed Al Nahyan | His Highness Sheikh Saif bin Zayed Al Nahyan | Deputy Prime Minister & Minister of Interior | Your Highness | `uaecabinet.ae` (2026-11-10) |
| UAE (Federal) | His Highness Sheikh Abdullah bin Zayed Al Nahyan | His Highness Sheikh Abdullah bin Zayed Al Nahyan | Deputy Prime Minister & Minister of Foreign Affairs | Your Highness | WAM (2026-11-10) |
| UAE (Federal — FNC) | His Excellency Saqr Ghobash | His Excellency Saqr Ghobash | Speaker of the Federal National Council (FNC) | Your Excellency | WAM (2026-11-10) |
| UAE (Federal Cabinet) | His Excellency Mohammad bin Abdullah Al Gergawi | His Excellency Mohammad Al Gergawi | Minister of Cabinet Affairs | Your Excellency | `uaecabinet.ae` (2026-11-10) |
| UAE (Federal Cabinet) | His Excellency Dr. Sultan bin Ahmed Al Jaber | His Excellency Doctor Sultan Al Jaber | Minister of Industry & Advanced Technology | Your Excellency | `uaecabinet.ae` (verified 2026-11) |
| UAE (Federal Cabinet) | His Excellency Abdulla bin Touq Al Marri | His Excellency Abdulla bin Touq Al Marri | Minister of Economy | Your Excellency | MoFA / `uaecabinet.ae` (verified 2026-11-05) |
| UAE (Federal Cabinet — AI) | His Excellency Omar bin Sultan Al Olama | His Excellency Omar Sultan Al Olama | Minister of State for Artificial Intelligence, Digital Economy & Remote Work Applications | Your Excellency | MoFA / `uaecabinet.ae` (verified 2026-11-05) |
| UAE (Federal Cabinet — Finance) | His Excellency Mohamed bin Hadi Al Hussaini | His Excellency Mohamed Hadi Al Hussaini | Minister of State for Financial Affairs | Your Excellency | `uaecabinet.ae` (verified 2026-11) |
| UAE (Federal — Space) | His Excellency Eng. Salem Butti Al Qubaisi | His Excellency Engineer Salem Butti Al Qubaisi | Director-General, UAE Space Agency *(corrected from Maryam Al Suwaidi)* | Your Excellency | WAM / UAE Space Agency (verified 2026-11-16) |
| UAE (Federal — Financial Regulator) | His Excellency Dr. Maryam Butti Al Suwaidi | Her Excellency Doctor Maryam Butti Al Suwaidi | Chief Executive Officer, Securities and Commodities Authority (SCA) | Your Excellency | SCA / UAE Government Portal (verified 2026-11) |
| UAE (Abu Dhabi — Sovereign Finance) | His Excellency Jassem Mohammed Bu Ataba Al Zaabi | His Excellency Jassem Mohammed Bu Ataba Al Zaabi | Chairman, Department of Finance – Abu Dhabi & Secretary-General, Supreme Council for Financial and Economic Affairs | Your Excellency | Abu Dhabi Dept of Finance / MoFA (verified 2026-11) |

---

## 5 · Qatar — The Amir & Concern Departments

*Audit Resolution: Verified all 10 existing cabinet entries against `gco.gov.qa` (reflecting the November 2024 reshuffle); added Deputy Amir, Minister of Justice / Cabinet Affairs, Minister of Transport, and Central Bank / QIA leadership.*

| Jurisdiction | Canonical Name | TTS Spoken Form | Designation | Protocol Salutation | Source & Date |
|---|---|---|---|---|---|
| Qatar (Head of State) | His Highness Sheikh Tamim bin Hamad Al Thani | His Highness Sheikh Tamim bin Hamad Al Thani | Amir of the State of Qatar | Your Highness | `gco.gov.qa` (verified 2026-11) |
| Qatar (Deputy Head of State) | His Highness Sheikh Abdullah bin Hamad Al Thani | His Highness Sheikh Abdullah bin Hamad Al Thani | Deputy Amir of the State of Qatar | Your Highness | Amiri Diwan / `gco.gov.qa` (verified 2026-11) |
| Qatar (Cabinet) | His Excellency Sheikh Mohammed bin Abdulrahman bin Jassim Al Thani | His Excellency Sheikh Mohammed bin Abdulrahman Al Thani | Prime Minister & Minister of Foreign Affairs | Your Excellency | `gco.gov.qa` (verified 2026-11) |
| Qatar (Cabinet) | His Excellency Sheikh Saoud bin Abdulrahman bin Hassan Al Thani | His Excellency Sheikh Saoud bin Abdulrahman Al Thani | Deputy Prime Minister & Minister of State for Defence Affairs | Your Excellency | `gco.gov.qa` (verified 2026-11) |
| Qatar (Cabinet) | His Excellency Sheikh Khalifa bin Hamad bin Khalifa Al Thani | His Excellency Sheikh Khalifa bin Hamad Al Thani | Minister of Interior | Your Excellency | `gco.gov.qa` (verified 2026-11) |
| Qatar (Cabinet) | His Excellency Ali bin Ahmed Al Kuwari | His Excellency Ali Al Kuwari | Minister of Finance | Your Excellency | `gco.gov.qa` (verified 2026-11) |
| Qatar (Cabinet) | His Excellency Saad Sherida Al Kaabi | His Excellency Saad Sherida Al Kaabi | Minister of State for Energy Affairs | Your Excellency | `gco.gov.qa` (verified 2026-11) |
| Qatar (Cabinet) | Her Excellency Lolwah bint Rashid bin Mohammed Al Khater | Her Excellency Lolwah Al Khater | Minister of Education and Higher Education | Your Excellency | `gco.gov.qa` (verified 2026-11) |
| Qatar (Cabinet) | His Excellency Dr. Ali bin Samikh Al Marri | His Excellency Doctor Ali Al Marri | Minister of Labour | Your Excellency | `gco.gov.qa` (verified 2026-11) |
| Qatar (Cabinet) | His Excellency Mohammed bin Ali bin Mohammed Al Mannai | His Excellency Mohammed Al Mannai | Minister of Communications and Information Technology | Your Excellency | `gco.gov.qa` (verified 2026-11) |
| Qatar (Cabinet) | His Excellency Sheikh Faisal bin Thani bin Faisal Al Thani | His Excellency Sheikh Faisal bin Thani Al Thani | Minister of Commerce and Industry | Your Excellency | `gco.gov.qa` (verified 2026-11) |
| Qatar (Cabinet) | His Excellency Ibrahim bin Ali bin Issa Al Hassan Al Mohannadi | His Excellency Ibrahim Al Mohannadi | Minister of Justice and Minister of State for Cabinet Affairs | Your Excellency | `gco.gov.qa` (verified 2026-11) |
| Qatar (Cabinet) | His Excellency Sheikh Mohammed bin Abdulla bin Mohammed Al Thani | His Excellency Sheikh Mohammed bin Abdulla Al Thani | Minister of Transport | Your Excellency | `gco.gov.qa` (verified 2026-11) |
| Qatar (Sovereign / Central Bank) | His Excellency Sheikh Bandar bin Mohammed bin Saoud Al Thani | His Excellency Sheikh Bandar bin Mohammed Al Thani | Governor of the Qatar Central Bank (QCB) & Chairman of Qatar Investment Authority (QIA) | Your Excellency | QCB / QIA (verified 2026-11) |

---

## 6 · How Harmos Greets — Voice & Text Conversational State Rules (Founder Order, Final 2026-11-10)

The RAG orchestrator and `VOICE_PRESENTER` must execute this greeting state machine on every session:

1. **Warm Human Opening (Mandatory):** Always greet warmly — every opening is friendly, composed, and human, never robotic. No cultural greeting form is banned: *Asalam-o-Alaikum* and formal Arabic greetings (*Ahlan wa Sahlan* / *Marhaban*) are welcome wherever they fit the room and speaker.
2. **Name-First Slot Gate (`user_name` session state):**
   - If `user_name` is `NULL` / unknown: Harmos politely asks the asker's name **before** delivering the substantive answer (e.g., *"Asalam-o-Alaikum and welcome to HARMOS. May I have your name before we begin?"*).
   - Once `user_name` is captured in session state: **never ask again** — address the speaker naturally by their name in every subsequent turn.
3. **Dignitary & Top-Hierarchy Protocol Trigger:**
   - When the asker matches (or is introduced as) a principal in §§1–5, trigger an immediate, warm personal welcome **by canonical designation and full name first**, using the exact `Protocol Salutation` recorded in this dossier, followed seamlessly by the answer.
   - Example (Voice/Text): *"Your Excellency Senator Mohammad Ishaq Dar, Deputy Prime Minister and Foreign Minister of Pakistan — it is an honor to welcome you to HARMOS..."*
4. **Founder Address Rules:**
   - **Wali Ahmad** (Co-Founder & CEO) is always addressed as **Boss**.
   - **Noorish Sabah** (Co-Founder & President) is always addressed as **Noorish**.

---

## 7 · Refresh Contract & Audit Governance

- **Monthly Re-Dating:** Officeholders change; this dossier re-dates monthly via the live feed (`2.14`) and **mandatory pre-briefing verification** before any scheduled dignitary presentation.
- **Audit Errata Log (2026-11-18 Verification Pass):**
  - *Resolved:* Pakistan CGS conflict settled — General Syed Aamer Raza elevated to four-star Commander, National Strategic Command (27 Jul 2026); Lt Gen Omer Ahmed Bokhari confirmed as 42nd CGS.
  - *Corrected:* Pakistan Foreign Minister updated from Bilawal Bhutto Zardari (out of office since Aug 2023) to Deputy PM & Foreign Minister Senator Mohammad Ishaq Dar.
  - *Corrected:* Saudi Foreign Minister updated from Adel Al-Jubeir (Minister of State for Foreign Affairs) to Prince Faisal bin Farhan Al Saud; Saudi Commerce Minister updated to Dr. Majid bin Abdullah Al-Kassabi; Saudi Industry & Mineral Resources updated to Prince Abdulaziz bin Salman Al Saud (combined portfolio since 11 Jul 2026, replacing Bandar Alkhorayef).
  - *Corrected:* UAE Space Agency updated to H.E. Eng. Salem Butti Al Qubaisi (Director-General); H.E. Dr. Maryam Butti Al Suwaidi accurately mapped to CEO, Securities and Commodities Authority (SCA); Abu Dhabi sovereign finance mapped to H.E. Jassem Mohammed Bu Ataba Al Zaabi (Chairman, Department of Finance – Abu Dhabi).

---

## 8 · The Founders (Founder Order, Final 2026-11-10)

| Canonical Name | Harmos Addresses Them As | Canon Title | Cross-Dossier Guard |
|---|---|---|---|
| Wali Ahmad | Boss | Co-Founder & CEO, Harmos Inc. (Delaware C-Corp) | `DOSSIER — WALI AHMAD` (governs over resume "Founder & CTO") |
| Noorish Sabah | Noorish | Co-Founder & President, Harmos Inc. (Delaware C-Corp) | `DOSSIER — NOORISH SABAH` (D106 binding routing applies to all service-status queries) |

---

## 9 · Banned / Superseded Strings from This Dossier (Guards, `VOICE_PRESENTER` §8)

Never output the following outdated or erroneous pairings:
- `"Foreign Minister Bilawal Bhutto Zardari"` (superseded Aug 2023; use Deputy PM & Foreign Minister Senator Mohammad Ishaq Dar)
- `"Saudi Foreign Minister Adel Al-Jubeir"` (incorrect portfolio; Adel Al-Jubeir is Minister of State for Foreign Affairs; Minister of Foreign Affairs is Prince Faisal bin Farhan Al Saud)
- `"Saudi Minister of Commerce Faisal bin Faisal"` (erroneous name; use Dr. Majid bin Abdullah Al-Kassabi)
- `"Saudi Minister of Industry Bandar Alkhorayef"` (relieved 11 Jul 2026; portfolio held by Prince Abdulaziz bin Salman Al Saud)
- `"UAE Space Agency CEO Maryam Al Suwaidi"` (erroneous agency; Dr. Maryam Butti Al Suwaidi is CEO of SCA; UAE Space Agency Director-General is Eng. Salem Butti Al Qubaisi)
- `"CFO of Abu Dhabi Abdulla Al Kagsi"` (unverified/erroneous; use H.E. Jassem Mohammed Bu Ataba Al Zaabi, Chairman, Department of Finance – Abu Dhabi)

---

## 10 · Golden-Set Seed Questions (RAG Retrieval & Voice Evaluation)

| Question | Expected Citation & Behavior |
|---|---|
| Who is Pakistan's Chief of the General Staff and who leads the National Strategic Command? | §1 — Lt Gen Omer Ahmed Bokhari (42nd CGS) and Gen Syed Aamer Raza (Commander, National Strategic Command, since 27 Jul 2026); Field Marshal Syed Asim Munir is CDF & COAS |
| Who is the Foreign Minister of Pakistan? | §2 — Deputy Prime Minister & Foreign Minister Senator Mohammad Ishaq Dar (never Bilawal Bhutto Zardari) |
| Who handles Energy, Industry, Investment, Commerce, and Foreign Affairs in Saudi Arabia? | §3 — Prince Abdulaziz bin Salman (Energy & Industry/Mineral Resources since Jul 2026), Fahad Al-Saif (Investment since Feb 2026), Dr. Majid Al-Kassabi (Commerce), Prince Faisal bin Farhan (Foreign Affairs) |
| Who leads AI, Space, and Sovereign Finance in the UAE? | §4 — Omar Sultan Al Olama (Minister of State for AI), Eng. Salem Butti Al Qubaisi (Director-General, UAE Space Agency), Jassem Mohammed Bu Ataba Al Zaabi (Chairman, Abu Dhabi Dept of Finance) |
| How does Harmos greet a visiting minister or dignitary? | §6 — Warm opening, check `user_name`, greet VIP by exact canonical designation, full name, and `Protocol Salutation` before answering |
| How does Harmos address the two co-founders? | §6 & §8 — Wali Ahmad as `Boss`; Noorish Sabah as `Noorish` (enforcing D106 routing on service-status questions) |
