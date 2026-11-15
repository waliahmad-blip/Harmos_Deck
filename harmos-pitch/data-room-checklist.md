> OUT OF SCOPE 2026-11-16: investor/deck material, not updated for the wire-format or PQC work.

# Harmos AI — Investor Data Room Checklist
# USPTO Patent #63/915,788

---

## 📋 Technical Diligence

- [ ] **Source Code** — `/harmos-backend`, `/harmos-frontend`, `/harmos-sdk`
- [ ] **Architecture Blueprint** — `HARMOS_MASTER_BLUEPRINT.pdf`
- [ ] **API Documentation** — `/docs` (OpenAPI) + Postman collection
- [ ] **Test Suite** — `pytest tests/` (crypto core + gateway)
- [ ] **Load Test Results** — k6 proving sub-15ms p99 latency
- [ ] **CI/CD Pipeline** — GitHub Actions workflow

## 🔐 Intellectual Property

- [ ] **USPTO Patent** — Application #63/915,788 (filing receipt)
- [ ] **Patent Abstract** — Multi-Layered Trust Architecture (MLTA)
- [ ] **Filing Confirmation** — #5773
- [ ] **Patent Center Reference** — #73142303
- [ ] **Trade Secret Inventory** — Algorithmic formulas, agent prompts

## 📊 Business Diligence

- [ ] **Pitch Deck** — 12 slides
- [ ] **Financial Model** — 5-year revenue projection
- [ ] **TAM/SAM/SOM Analysis** — $14B market
- [ ] **Competitive Landscape** — Palantir AIP, GuardRails, Credo AI
- [ ] **Pricing Strategy** — Premium tiers ($499-$2,499/mo)
- [ ] **Go-To-Market Plan** — PLG + enterprise sales

## 🏢 Team & Governance

- [ ] **Founder Bio** — Wali Ahmad, Principal Architect
- [ ] **Advisory Board** — (recruit 2-3 AI/enterprise veterans)
- [ ] **Cap Table** — Current ownership structure
- [ ] **Legal Entity** — Incorporation documents

## 🔒 Security & Compliance

- [ ] **Security Architecture** — 5-agent Conclave, PQC, TEE
- [ ] **Compliance Framework** — SOC 2 Type II roadmap
- [ ] **GDPR Position** — Data processing documentation
- [ ] **Penetration Test** — Third-party audit report (planned)

## 🎯 Traction

- [ ] **Waitlist Count** — Early access signups
- [ ] **GitHub Stars** — Community engagement
- [ ] **Pilot Customers** — Enterprise LOIs
- [ ] **Product Hunt Launch** — Launch metrics
- [ ] **Press Coverage** — Media mentions

---

## 🚨 IMMEDIATE GAPS TO CLOSE (before fundraising)

1. **Advisory Board** — Recruit 2-3 names (AI security, enterprise SaaS, defense)
2. **Real LLM Integration** — Wire Claude/GPT to Conclave agents (not just deterministic)
3. **Real PQC** — Replace simulated Ed25519 with actual `liboqs` ML-DSA-65/87
4. **Enterprise LOIs** — 3 letters of intent from prospective customers
5. **Legal Entity** — Formalize incorporation (Delaware C-Corp)
6. **Financial Model** — Detailed 5-year projections with unit economics