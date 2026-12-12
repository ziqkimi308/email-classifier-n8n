import ollama, json

# constant
sample_email = """
Subject: Production database locked down - CANNOT PROCESS ORDERS!
From: mark@clientcorp.com
Body: Our payment gateway is throwing 500 errors and our checkout is completely frozen. 
We are losing customers every minute. Fix this immediately!
"""

# prepare prompt & ollama generate
prompt = (
    f"Classify this email. Output ONLY a raw JSON object with keys:\n"
    f"- category: 'URGENT', 'BILLING', 'TECH_SUPPORT', or 'SPAM'\n"
    f"- priority: integer 1 to 5\n"
    f"- draft_reply: 2-sentence professional reassurance\n\n"
    f"Email:\n{sample_email}\nJSON:"
)

res = ollama.generate(model="qwen2.5-coder:3b", prompt=prompt)["response"].strip()
data = json.loads(res.replace("```json", "").replace("```", "").strip())

print(f"Category : {data['category']}")
print(f"Priority : {data['priority']}/5")
print(f"Draft    : {data['draft_reply']}")