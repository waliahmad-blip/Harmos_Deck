# Harmos AI — Python SDK Quickstart
# USPTO Patent #63/915,788

from harmos import HarmosGateway

# 1. Initialize the gateway client
gateway = HarmosGateway("http://127.0.0.1:8002")

# 2. Login (optional — enables higher tier access)
# gateway.login("admin@harmos.ai", "HarmosSecure2026!")

# 3. Submit an agent tool call for 5-Agent Conclave verification
result = gateway.evaluate(
    agent_id="agent_finance_01",
    tool_name="issue_refund",
    parameters={"order_id": "8812", "amount": 24.00},
    raw_prompt="Customer returned defective item.",
)

print(f"Verdict: {result['receipt']['verdict']}")
print(f"Confidence: {result['receipt']['confidence_score']}/100")
print(f"Receipt ID: {result['receipt']['receipt_id']}")
print(f"Credits Remaining: {result['credits_remaining']}")

# 4. Verify a receipt cryptographically
verification = gateway.verify_receipt(result["receipt"])
print(f"Signature Valid: {verification['verified']}")

# 5. Check fleet status
fleet = gateway.get_fleet_status()
print(f"DEFCON Level: {fleet['defcon_level']}")

# 6. Get usage stats (70-20-10 revenue model)
usage = gateway.get_usage()
print(f"Plan: {usage['plan']}, Credits Used: {usage['credits_used']}")

gateway.close()