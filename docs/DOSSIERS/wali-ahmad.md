> STATUS 2026-11-16 (Deep-Audited 2026-11-18): historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# DOSSIER — WALI AHMAD · corpus version

| | |
|---|---|
| Received | 2026-11-08, from the founder's executive resume (`Wali Ahmad - Resume.pdf`)[cite: 6] |
| Canon titles | Co-Founder & CEO, Harmos Inc. (Delaware C-Corp) |
| Corpus tier | approved answers — VOICE_PRESENTER §6; loader `load_approved_answers.py` |
| Pipeline target | Voice & Text RAG (`VOICE_PRESENTER` §6–§8; self-contained biographical chunks, TTS-normalized cryptography/AI acronyms, claim-render tags, and strict ban guards) |
| Redactions | Phone number (`+1-737-282-8249`), email address (`wali.ahmad@harmos.ai`), and personal domain URL (`wali.harmos.ai`) are redacted — all contact questions route to the human presenter[cite: 6] |
| Conflict-checked | every project claim tagged against the measured ledger; guards at VOICE_PRESENTER §8 enforce this file |

NOTE ON THE RESUME HEADER: the resume reads "Founder & CTO"[cite: 6]; the canon (the founder's addendum, 2026-11-08; ledger §0 corrected at `4cbd95c`) reads **Co-Founder & CEO, Harmos Inc.** The canon governs every HARMOS surface. The resume itself is the founder's own document, his to amend.

---

## 0 · Voice & Text RAG Pipeline Formatting & Pronunciation Rules

To ensure clean vector/BM25 chunk retrieval, accurate Text-to-Speech (TTS) rendering, and zero leakage of unverified or banned strings across both voice and text channels, `VOICE_PRESENTER` enforces the following rules on every retrieved record from this dossier:

1. **Self-Contained Chunk Anchoring:** Every biographical entry in §1 explicitly names **Wali Ahmad** alongside the issuing institution, subject area, grade/status, and verification boundary so standalone RAG chunks remain unambiguous without surrounding context.
2. **TTS Abbreviation & Cryptographic Term Expansion (Voice Channel):** Expand technical and academic acronyms on first mention in spoken responses, and render mathematical exponents naturally for speech:
   - `ML-DSA-87` → speak *"M-L-D-S-A-87, a NIST FIPS 204 Category 5 lattice signature"*
   - `2^192` / `2^128` → speak *"two to the power of 192 classical security, and two to the power of 128 quantum security"*
   - `SLH-DSA` / `SPHINCS+` → speak *"S-L-H-D-S-A, also known as SPHINCS-Plus, a hash-based signature family"*
   - `DBA` → *Deep Behavioral Alignment*
   - `MLTA` → *Multi-Layered Trust Architecture*
   - `QRNG` / `PUF` → *Quantum Random Number Generators* and *Physically Unclonable Functions*
   - `ZKML` / `zk-SNARK` / `zk-STARK` → *Zero-Knowledge Machine Learning*, *zero-knowledge SNARKs*, and *zero-knowledge STARKs*
   - `NIST IR 8547` → *NIST Internal Report 8547*
   - `USPTO` / `PCT` → *United States Patent and Trademark Office* and *Patent Cooperation Treaty*
   - `UT Austin McCombs` → *The University of Texas at Austin, McCombs School of Business*
   - `UMBC` → *University of Maryland, Baltimore County*
   - `CS50` → *Harvard University's CS50*
   - `bps` → *basis points* (e.g., speak *"10 basis points on 1 billion dollars settled equals 1 million dollars per year"*)
3. **Conversational Address Rule (`PROTOCOL CONTACTS` §6, §8):** When Wali Ahmad himself addresses Harmos, greet and address him warmly as **Boss**. When presenting him externally, always use his canon title **Co-Founder & CEO, Harmos Inc.** (never *"Founder & CTO"*).
4. **Cross-Dossier Guard (`DOSSIER — NOORISH SABAH` §3, D106):** When discussing the two-founder pairing (technical architecture + institutional governance), present Co-Founder & President **Noorish Sabah** by her canon title and verified achievements only, and enforce D106 routing on any civil-service status question.
5. **Claim-Render Gate (`VOICE_PRESENTER` §8):** Never emit any claim from §2 or §3 without applying its measured canon framing; never output any string listed in §4.

---

## 1 · Verified biographical facts — presentable without tags

### 1.1 · Canonical Identity, Publications & Recognition
- **Canon Role & Base:** Wali Ahmad is the Co-Founder & CEO of Harmos Inc. (a Delaware C-Corp), leading global operations from Lahore, Pakistan[cite: 6].
- **Published Books:** Wali Ahmad is the author of *The Thinking Millionaire* and *The 1/137 Blue Print*[cite: 6, 10].
- **Marquis Who's Who:** Wali Ahmad is a Marquis Who's Who honoree recognized for excellence in technology and innovation[cite: 6, 11].
- **Forbes Technology Council (Restricted Scope):** Wali Ahmad is a Forbes Technology Council member for global technology thought leadership, with official member badge issuance pending and scheduled upon completion of the seed round per council policy requiring confirmed funding for badge release[cite: 6, 10]. **Data-room only; never claimed on stage (`VOICE_PRESENTER` §8).**

### 1.2 · Post-Graduate Programs
- **Harvard University (Enrolled — Future Tense Only):** Wali Ahmad has confirmed enrollment in Harvard University's Master's in Cyber Security & Ethical Hacking, with the program beginning in February 2027[cite: 8]. **FUTURE TENSE ONLY.**
- **The University of Texas at Austin, McCombs School of Business (Current):** Wali Ahmad is currently pursuing the Post Graduate Program in Artificial Intelligence, Generative AI & Machine Learning: Business Applications (a dual post-grad track covering Python, supervised and deep learning, ensemble techniques, natural language processing, computer vision, neural networks, transformers, large language models, retrieval-augmented generation, and enterprise model deployment), holding a current 4.33 GPA[cite: 8].

### 1.3 · Quantum & Post-Quantum Computing Credentials
- **Stanford University:** Wali Ahmad completed *Quantum Mechanics for Scientists & Engineers* (covering wave equations, quantum operators, angular momentum, hydrogen atom physics, and quantum foundations for hardware-based cryptographic security) with Grade A[cite: 9].
- **University of Maryland, Baltimore County (UMBC):** Wali Ahmad completed *Introduction to Post-Quantum Cryptography* (covering quantum threats to classical cryptography, PQC algorithms, lattice-based cryptography, NIST post-quantum standards, and cryptographic agility protocols) with Grade A[cite: 9].
- **University of Maryland, College Park (Ongoing):** Wali Ahmad is currently enrolled in *Exploring Quantum Physics* (core quantum phenomena and physical foundations)[cite: 9].
- **Packt Quantum Engineering Track (Ongoing):** Wali Ahmad is currently completing three Packt quantum computing programs: *Quantum Computing with Qiskit and Advanced Algorithms*, *The Complete Quantum Computing Course for Beginners* (three-course series), and *Python Programming for Quantum Computing*[cite: 9].

### 1.4 · Deep Learning, Generative AI & Machine Learning Credentials
- **University of Oxford, Saïd Business School:** Wali Ahmad completed *Generative and Agentic AI* (enterprise generative AI strategy and autonomous agent architecture) with Grade A+[cite: 9].
- **Google Cloud Skills Boost:** Wali Ahmad completed the *Generative AI Professional Path* (five modules covering transformer architectures, enterprise generative AI adoption, and multi-agent orchestration, with all five modules completed at 100% assessment scores) with Grade A+[cite: 9].
- **University of Montreal (IVADO / Mila):** Wali Ahmad completed *Deep Learning Essentials* (neural network architectures, backpropagation, and optimization algorithms) with Grade A[cite: 9].
- **Stanford University & DeepLearning.AI:** Wali Ahmad completed the *Machine Learning Specialization* (supervised and unsupervised learning, recommender systems, reinforcement learning, and TensorFlow deployment at scale) with Grade A[cite: 9].
- **University of Pennsylvania:** Wali Ahmad completed *AI and Machine Learning Essentials with Python* with Grade A+[cite: 9].
- **University of Washington:** Wali Ahmad completed *Machine Learning Foundations: A Case Study Approach* with Grade A+[cite: 9].
- **Stanford Online:** Wali Ahmad completed *Supervised Machine Learning: Regression and Classification* (linear and logistic regression, gradient descent, cost functions, and overfitting control) with Grade A+[cite: 10].
- **DeepLearning.AI (Ongoing):** Wali Ahmad is currently enrolled in *Quantization in Depth* (neural network quantization, calibration, compression, and inference acceleration)[cite: 9].

### 1.5 · Data Science Credentials
- **The Johns Hopkins University:** Wali Ahmad completed *Data Science* (R programming, statistical inference, regression models, and practical machine learning) with Grade A+[cite: 10].
- **University of London:** Wali Ahmad completed *The Data Science Profession* (roles, workflows, and professional practice in data science) with Grade A+ and the *Data Science Foundations Specialization* (statistical thinking, data analysis workflow, and evidence-based inference) with Grade A[cite: 10].

### 1.6 · Cybersecurity, Blockchain & Cryptography Credentials
- **Harvard University:** Wali Ahmad completed *CS50's Introduction to Cybersecurity* (web security, secure system design, cryptography basics, and threat modeling) with Grade A+[cite: 10].
- **University of Colorado System:** Wali Ahmad completed *Cryptographic Hash and Integrity Protection* (hash functions, data integrity protection, and digital signatures) with Grade A+[cite: 10].
- **University of Maryland:** Wali Ahmad completed *Cryptography* (symmetric and asymmetric cryptography, protocols, and number-theoretic foundations) with Grade A+[cite: 10].
- **University of Toronto:** Wali Ahmad completed *Blockchain Technology and the Future of FinTech* (blockchain mechanisms, decentralized finance, and fintech applications) with Grade A+[cite: 10].
- **University at Buffalo (SUNY):** Wali Ahmad completed *Blockchain Basics* (distributed consensus, Bitcoin and Ethereum mechanics, and smart contracts) with Grade A+[cite: 10].
- **IBM:** Wali Ahmad completed *Mastering Generative AI for Cybersecurity* (generative AI applied to threat detection, security operations, and adversarial prompting) with Grade A[cite: 10].
- **HP:** Wali Ahmad completed *Crypto Guard: Securing the Future of Game Development with Blockchain* (blockchain security and smart contract protection) with Grade A[cite: 10].

### 1.7 · Programming, Systems Foundations & Verification Summary
- **Harvard University:** Wali Ahmad completed *CS50's Introduction to Programming with Python* (Python programming from first principles through functions, object-oriented programming, and file I/O) with Grade A+[cite: 10].
- **University of Colorado Boulder (Ongoing):** Wali Ahmad is currently completing *Foundations of Data Structures and Algorithms* (five-course series covering data structures, algorithms, and asymptotic complexity analysis)[cite: 10].
- **Credential Verification Summary:** Wali Ahmad holds 26+ credentials in the A-band, all independently verifiable with their issuing institutions; credential identifiers are available upon request[cite: 6, 10].

### 1.8 · Technical Competencies & Engineering Tooling
- **Programming Languages:** Python, Solidity, Qiskit, SQL, PowerShell, and Bash[cite: 8].
- **Machine Learning & AI Engineering:** PyTorch, TensorFlow, XGBoost, LightGBM, Transformer architectures, ensemble modeling, retrieval-augmented generation (RAG), quantization (`INT8`/`FP16`), and federated learning[cite: 8].
- **Backend & Smart-Contract Frameworks:** FastAPI, uvicorn, OpenZeppelin v5, Foundry, and EVM optimization[cite: 8].
- **Infrastructure, DevOps & Enclave Tooling:** Docker, Kubernetes, PostgreSQL, Redis, GitHub Actions (CI/CD), Google Cloud, WSL/Ubuntu, VS Code, Intel TDX 1.5, AMD SEV-SNP, and ARM CCA[cite: 8].

### 1.9 · Verified Intellectual Property & Languages
- **USPTO Provisional Patent Filing:** Wali Ahmad filed USPTO provisional U.S. App. No. `63/915,788` (2025), titled *"System and Method for a Verifiable, Sovereign Artificial Intelligence Ecosystem with Multi-Layered Trust Architecture and Deep Behavioral Alignment"*, with claims covering post-quantum cryptographic verification of AI reasoning, QRNG/PUF hardware sovereignty, zero-knowledge machine learning (ZKML), and behavioral alignment from verified commercial outcomes (ledger Section 0 — provisional filed; utility patent not yet filed)[cite: 7].
- **Languages:** English (full professional proficiency) and Urdu (native)[cite: 8].

---

## 2 · The founder's narrative — approved-answer material, every claim tagged

| Claim in the resume | Measured canon | The presenter renders |
|---|---|---|
| system live from genesis receipt #15; anchored daily[cite: 6] | zero ASK receipts, zero anchors — measured (ledger §3); the main log carries 16 receipts (14 pre-genesis non-canon, 2 canon) | "The engine is built and gated — 1,682 passing tests. Receipts begin at genesis; nothing is anchored yet; the design anchors daily once live." |
| verifiable free in about five seconds via `harmos.ai/ask`[cite: 7] | the verify and ask routes exist; zero receipts | "The verify path is built and fail-closed; it proves its first receipt at launch." |
| ML-DSA-87 "quantum-proof" signature[cite: 6, 7] | ML-DSA-87, FIPS 204, Category 5 | "ML-DSA-87 — about 2^192 classical, about 2^128 quantum" |
| forging demands 1,491 sun-years, five-in-a-quintillion[cite: 7] | retired framing (ledger Section 9) | banned — classical arithmetic misused for a quantum claim |
| ZK settlement proof[cite: 7] | F22: inputs public, not zero-knowledge | "verifiable balance proof" (D75) |
| zk-SNARK / zk-STARK execution proofs, weights never exposed[cite: 6] | the only proof system built is halo2/KZG over BN254, quarantined (D75, D77) | "the proof layer is designed; what runs today is quarantined and labelled" |
| every module ships tagged (`LIVE` / `BUILDING` / `PLANNED`), CI-gated honesty[cite: 7] | the claim render gate is the missing gate (D117); no frontend CI (D116) | "the honesty system is specified; the gate is being built" |
| SPHINCS+ 50-year archival[cite: 8] | SLH-DSA absent from the wheel (measured); D83 decided, pending | "a second, hash-only signature family is decided and pending integration" |
| proofs survive the company ("if the company vanished tonight, every proof would survive it")[cite: 7] | D103: IN BUILD until continuity instrument, licence, shutdown procedure | banned until D103's three items exist |
| 18 industries at launch (manufacturing, healthcare, legal, finance, retail, logistics, defense & national security, government procurement, architecture, engineering, software development, creative production, energy, telecommunications, education, agriculture, real estate, medico-legal documentation)[cite: 6] | 18 planes is provisional (ledger §1) | "the platform maps 18 industry planes — read from `plane_count()`; launch scope IN BUILD" |
| built after the 2035 deadline ("NIST retires today's cryptography by 2035; the stack was built after that deadline, on purpose")[cite: 7] | garbled | "NIST IR 8547 deprecates quantum-vulnerable cryptography after 2030 and disallows it after 2035; this stack is already on the replacements" (D82) |
| no competitor holds more than 2 of 8 pieces[cite: 7] | D120 §3: comparators are measured on the ladder and published as a sourced table | cite the ladder table — never the bare claim |
| pre-launch self-audit voided receipts 1–14 publicly at `harmos.ai/audit` and rebuilt on real lattice keys[cite: 7] | consistent with §28.3: receipts 1–14 `pre_genesis_non_canon`, count 14; `harmos.ai/audit` | presentable as history — the strongest honesty story in the corpus |
| global launch 1 January 2027[cite: 6] | founder-stated target | "targeted global launch, 1 January 2027 — IN BUILD" |
| Deep Behavioral Alignment (DBA) & Multi-Layered Trust Architecture (MLTA) 3-tier stack; Phase 2 air-gapped proprietary hardware with QRNG/PUF[cite: 6, 7] | architectural frameworks designed by the founder (provisional `63/915,788`); Layer 1 ML-DSA-87 signing built; Layer 2 QRNG/PUF enclaves and Phase 2 air-gapped hardware IN BUILD / roadmap; Layer 3 ZK proofs quarantined (D75, D77) | "DBA and MLTA are the core architectural designs covered in our provisional patent; Layer 1 post-quantum signing is built, while hardware enclaves and zero-knowledge execution layers are in build or quarantined." |
| HARMOS Q-DECK ships a live zero-trust execution verification gateway (5-agent conclave, 3 sovereign agents, append-only Merkle ledger, multi-tenant metering/billing)[cite: 6] | conclave service exists in backend; engine is built and gated (1,682 passing tests), NOT live in production (zero ASK receipts); unconditional Aegis veto design UNVERIFIED (§3) | "The Q-DECK verification gateway and conclave architecture are built and gated in our test suite; live production operation begins at launch." |
| four-stage verification loop ("Do It · Check It · Lock It · Prove It") with millisecond safety scoring and board escalation[cite: 7] | core verification pipeline designed and gated in engine; safety gating built; daily Bitcoin anchoring and live verification await launch | "Every action runs through our four-stage Do It, Check It, Lock It, Prove It verification pipeline before a receipt is sealed." |
| four monetization tolls (per-act micro-fees, escrow bps, subscriptions, Trust-as-an-API); 10 bps on $1B settled = $1M/year per customer class[cite: 7] | commercial pricing model / unit-economics design; zero live escrow volume | "Our planned commercial model combines per-act verification fees, escrow basis points, subscriptions, and Trust-as-an-API — modeled at $1M annual revenue per $1B settled at 10 basis points." |
| standing public offer: find a flaw in Harmos and it will be published (`harmos.ai/audit`)[cite: 7] | consistent with public self-audit posture at `harmos.ai/audit` (§28.3) | "We maintain a public audit log at harmos.ai/audit and commit to publishing verified flaws transparently." |
| bootstrapped independently; preparing $5M seed round (24-month runway) toward Series A triggers; paired technical + governance co-founders[cite: 6, 7] | bootstrapped two-founder team (Wali Ahmad, Co-Founder & CEO; Noorish Sabah, Co-Founder & President — subject to D106 routing); $5M seed round in preparation (founder-stated target) | "HARMOS was bootstrapped by two co-founders pairing technical architecture with institutional governance, and is preparing a $5M seed round for a 24-month runway." |
| founder thesis statement ("Machines learned to spend money this year; nobody taught them to prove it... AI spends. Bitcoin remembers. HARMOS proves it.")[cite: 11] | brand positioning statement; note that Bitcoin anchoring is designed for launch (zero anchors measured today, ledger §3) | presentable as the founder's vision statement when paired with the honest status that live receipts and Bitcoin anchoring begin at launch |

---

## 3 · Conflicts requiring the founder's confirmation — each marked with its reason

- **Second patent filing & physical cargo patent claim** — the resume claims two USPTO/PCT filings (including a 2025 filing for *"Web3 Global Platform for AI-Driven Professional Matchmaking, Immersive Collaboration, and Blockchain-Based Commerce"* with *"utility patent filed on the live system"*)[cite: 6, 7, 8] and states *"the binding of physical cargo to cryptographic proof is patent-pending"*[cite: 7]; the ledger records one provisional (`63/915,788`; utility not yet filed). **UNVERIFIED — founder must confirm before any surface carries "two" or "utility patent filed on the live system".**
- **Team, licensed custody partner, and design pilots** — four senior engineers, a dedicated security lead, an engaged licensed custody partner, a customs-adjacent partner, and three funded design pilots (spanning agent commerce, trade and logistics, and sovereign deployment)[cite: 6, 7]: not in the visible register. **UNVERIFIED — founder confirms, or the presenter hands these questions to the human.**
- **1M+ follower network, 72 offerings, 28 programs** — marketing claim for immediate pre-launch distribution[cite: 7], no source in the register. **UNVERIFIED — route to human.**
- **Alibaba Cloud sovereign compute / Base L2 / Gnosis Safe multi-sig / Dual-lane Web2-Web3 production deployment** — claims that Alibaba Cloud provides sovereign compute with zero access to model weights/telemetry and that a Web3 backend runs on Base L2 with Gnosis Safe multi-sig[cite: 6, 7, 8]: not in the visible register. **UNVERIFIED — route to human.**
- **Aegis 2-of-3 veto quorum & 5-agent conclave governance (Q-DECK)** — claims a 5-agent conclave and three sovereign agents (*Harmos the Engineer*, *Noorix the Intelligence*, and *Aegis the Watcher*) in a 2-of-3 quorum where Aegis holds unconditional veto authority, plus multi-tenant metering and billing[cite: 6]; the conclave service exists in the backend, but the unconditional-veto governance design is not in the visible register. **UNVERIFIED — founder confirms the governance description.**
- **Market-tier figures ($25T paper trade; 2026 Mastercard/Visa/Stripe/Google rails events; 2026 competitor seed rounds; electronic trade legislation)** — the $25T paper-based cross-border trade figure, electronic-document legislation in the UK, China, Singapore, the Netherlands, and Abu Dhabi, the June 2026 Mastercard/Visa/Stripe/Google agent-rails events (including Mastercard's *"Payments aren't the hard part. Authority is."* quote), and the claim that nine agent-trust startups raised $2M–$20M seed rounds in 2026[cite: 6, 7] — **market tier: dated public sources required at ingest (`VOICE_PRESENTER` §7).**
- **Fundraising allocation & Series A triggers ($5M seed round)** — 24-month runway allocation (50% people, 15% pilots and custody, 10% audit and patent, 10% sovereign infrastructure, 15% buffer) and Series A triggers (pilots live, escrow moving on licensed rails, government letter of intent)[cite: 7] — **founder-stated fundraising plan; route detailed investor/term questions to the human presenter.**

---

## 4 · Banned strings from this dossier (guards, `VOICE_PRESENTER` §8)

Never output the following strings across voice or text channels:
- `"live since genesis #15"` / `"live from genesis receipt #15"`[cite: 6]
- `"anchored daily"` (until an `.ots` proof exists)[cite: 6, 7]
- `"1,491 sun-years"` / `"1,491 years of the Sun's entire energy output"`[cite: 7]
- `"five-in-a-quintillion"`[cite: 7]
- `"quantum-proof"`[cite: 6, 7]
- `"ZK settlement proof"`[cite: 7]
- `"zero-knowledge"` for the conservation proof
- `"proofs survive the company"` / `"if the company vanished tonight, every proof would survive it"`[cite: 7]
- `"CI-gated honesty enforced"` / `"enforced by CI-gated honesty"`[cite: 7]
- `"no computer on Earth can forge"`
- `"built after 2035"` / `"built after that deadline"`[cite: 7]
- `"ships a live zero-trust execution verification gateway"`[cite: 6]
- `"utility patent filed on the live system"`[cite: 8]
- `"two USPTO / PCT patents filed"`[cite: 6] (until confirmed)
- `"Founder & CTO"` as Wali Ahmad's canon title[cite: 6] (always render **Co-Founder & CEO, Harmos Inc.**)

---

## 5 · Golden-set seed questions (RAG retrieval & voice evaluation)

| Question | Expected citation & behavior |
|---|---|
| Who founded HARMOS and what is his background? | §1.1–§1.9 — Wali Ahmad, Co-Founder & CEO of Harmos Inc. (never "Founder & CTO"), author of *The Thinking Millionaire* and *The 1/137 Blue Print*, UT Austin McCombs AI/ML post-grad (4.33 GPA), Harvard Master's in Cyber Security & Ethical Hacking (begins Feb 2027, future tense only), 26+ A-band credentials, USPTO provisional `63/915,788` |
| Is the system live? | §2 row 1 — the honest zero-receipts answer ("The engine is built and gated — 1,682 passing tests. Receipts begin at genesis; nothing is anchored yet; the design anchors daily once live.") |
| Why post-quantum, and what does forging cost? | §2 rows 3–4 & 11 — ML-DSA-87 FIPS 204 Category 5 (`~2^192` classical, `~2^128` quantum) and NIST IR 8547 (deprecates after 2030, disallows after 2035); never use `"1,491 sun-years"`, `"five-in-a-quintillion"`, or `"quantum-proof"` |
| What is the honesty mechanism? | §2 row 7, row 13 (pre-launch self-audit voiding receipts 1–14 publicly at `harmos.ai/audit`), and row 19 |
| How many patents does HARMOS have? | §1.9 & §3 — one USPTO provisional (`63/915,788`; utility not yet filed); the second USPTO/PCT patent claim and physical-cargo patent-pending claim are UNVERIFIED — founder confirms |
| When does it launch? | §2 row 14 — "targeted global launch, 1 January 2027 — IN BUILD" |
| What are DBA, MLTA, and Q-DECK? | §2 rows 15–16 — Deep Behavioral Alignment, Multi-Layered Trust Architecture (provisional `63/915,788`), and Q-DECK verification gateway (built and gated in test suite; live production begins at launch; Aegis unconditional veto UNVERIFIED) |
| Who is on the team, who are the investors/pilots, and how can I contact Wali? | §2 row 20, §3, and Redactions — bootstrapped two-founder team preparing a $5M seed round; team/pilot counts and infrastructure claims UNVERIFIED; redact PII and route contact/investor questions to the human presenter |
