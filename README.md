# 📧 Project 08: Email & Ticket Triage Classifier

## 📖 Overview
Handling support emails manually is tedious. This workflow receives an incoming support ticket via a webhook, passes it to a locally hosted LLM (Ollama) for classification, and automatically drafts an empathetic response. 

The AI categorizes the email into **URGENT**, **BILLING**, **TECH_SUPPORT**, or **SPAM**, assigns a priority (1–5), and returns a structured JSON payload—all without touching the cloud.

---

## 🔄 The Flow Process

The pipeline is built as a 4-node sequence in n8n:

1. **Webhook Node (`/webhook/triage`):** Acts as the entry point. It listens for incoming POST requests containing the email body and is set to respond *after* the workflow finishes.
2. **HTTP Request Node (Ollama):** Sends the email text to the local Ollama API (`http://host.docker.internal:11434/api/generate`). The prompt strictly enforces a JSON output format using `temperature: 0.0`.
3. **Code Node (Parse & Shape):** Receives the raw string from Ollama, parses it into a JSON object, and structures the final response payload.
4. **Respond to Webhook Node:** Returns the final classified data directly back to the client that called the webhook.

**Data Transformation Flow:**
```mermaid
flowchart LR
    Client([Client / Ticket]) -->|POST Request| Webhook[Webhook Node]
    
    subgraph n8n [n8n Workflow]
        Webhook -->|Email Text| HTTP[HTTP Request Node]
        HTTP -->|POST /api/generate| Code[Code Node]
        Code -->|Parse JSON String| Respond[Respond to Webhook Node]
    end
    
    HTTP -.->|Local API| Ollama[(Ollama\nqwen2.5-coder:3b)]
    Ollama -.->|Raw Text String| HTTP
    
    Respond -->|Classified JSON Payload| Client
```

---

## 🧠 Obstacles Conquered & Key Realizations

Building this locally surfaced several quirks in how Docker, PowerShell, and n8n handle data. Here is what was learned:

### 1. The PowerShell vs. Curl Quoting Trap
*   **Obstacle:** Testing the webhook using `curl.exe` in PowerShell resulted in `422 Failed to parse request body` errors. PowerShell mangles JSON quotes when passing arguments to native Windows executables.
*   **Realization:** `curl.exe` is a native process, meaning your JSON string has to survive PowerShell’s tokenizer, re-serialization, and `cmd.exe` escaping rules. The solution is to skip `curl` entirely in PowerShell and use the native `Invoke-RestMethod` with `ConvertTo-Json`, which builds the JSON in memory and bypasses the command-line mangling.

### 2. The n8n Webhook Response Disconnect
*   **Obstacle:** n8n threw an `Unused Respond to Webhook node found` error, and later output literal text instead of evaluating variables.
*   **Realization:** By default, n8n Webhooks respond *immediately* with a generic 200 OK, ignoring the rest of the workflow. You must change the Webhook node's "Respond" setting to **"Using 'Respond to Webhook' Node"**. Furthermore, n8n fields default to "Text" mode; to evaluate `{{ $json.variable }}`, you must click the **`fx` (Expression) toggle**.

### 3. The n8n Data Structure (`$input.first()`)
*   **Obstacle:** Writing `$input.json.response` in the Code node resulted in errors.
*   **Realization:** n8n is built for bulk processing, so data always moves between nodes as an **array (list)**, even if there is only one item. To grab the data, you must traverse the array: `$input.first()` (grab the first item) -> `.json` (open the payload) -> `.response` (extract the text). 

### 4. Separation of Concerns (Code vs. Respond)
*   **Obstacle:** Building the final JSON response manually inside the Respond node using `{{ }}` syntax caused "Invalid JSON" errors.
*   **Realization:** Let the **Code node** handle the heavy lifting. Use JavaScript to parse the AI's string and construct a clean JSON object. Then, set the Respond node to **"First Incoming Item"**. This passes the Code node's output directly through, eliminating syntax errors and UI expression toggles.

---

## ⚙️ The Core Logic (Code Node)

The Code node is the heart of the data transformation. It ensures the AI's string output is safely parsed and shaped into a predictable API response.

```javascript
// Parse the string response from Ollama
const parsed = JSON.parse($input.first().json.response);

// Return the structured payload
return {
  json: {
    status: "classified",
    category: parsed.category,
    priority: parsed.priority,
    draft_reply: parsed.draft_reply
  }
};
```

---

## 🚀 Testing & Verification

To test the active workflow, use PowerShell's `Invoke-RestMethod`:

```powershell
$body = @{
  email = "Hey, my invoice #9812 has a double billing charge for October. Please refund."
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:5678/webhook/triage" `
  -Method Post `
  -ContentType "application/json" `
  -Body $body
```

**Expected Output:**
```text
status     category priority draft_reply
------     -------- -------- -----------
classified BILLING  3        Thank you for contacting us regarding invoice #9812...
```