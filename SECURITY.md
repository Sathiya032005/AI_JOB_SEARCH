# Security

## Your data
- Every private endpoint needs a signed token. Changing the password cancels all tokens.
- Every query is limited to the signed-in user. Tests call the endpoints as a second user and expect 404.
- `GET /me/export` returns everything stored about you. `DELETE /me` removes it.
- Passwords are hashed. Passwords for job sites are used once and never stored. Browser sessions are saved only with consent, encrypted.

## Applications
- Nothing is submitted without approving the exact review shown. Any change cancels the approval.
- A job marked as applied can't be submitted again by JobPilot.
- CAPTCHAs and sign-in checks are handed to you. Sensitive questions are always asked.
- The scheduler and the MCP server can't apply for a job.

## AI
- With the default setting, only a model running on your own computer (Ollama) is used. Embeddings are always local.
- A cloud model is used only if the server owner sets `AI_PROVIDER` or you choose it in Settings. It then receives resume and job text.
- Keys stay in `.env` on the server. The app reports only whether a key exists.
- Job descriptions are untrusted. Prompts say so, and AI wording that adds or loses facts is rejected. This lowers the risk of wrong text but can't remove it, so read documents before you approve them.

## Microphone
- Speaking an answer is optional and asks first. Your browser turns the sound into text. Chrome and Edge send the sound to Google or Microsoft for this, and Safari may send it to Apple.
- JobPilot never receives the sound. It stores only the text you submit.

## Running it on the internet
- Use HTTPS (the Docker setup includes Caddy) and set `JOBAGENT_TRUST_PROXY=1` only behind a proxy.
- Run one web process: sign-in limits and one-time codes are held in memory.
- The page uses inline scripts, so its content security policy is limited. All outside text is escaped.

## Report a problem
Open a private security advisory on the GitHub repository. Please don't put details in a public issue.
