export const PRIVACY_POLICY_CONTENT = `# Privacy Policy

**Effective Date:** December 6, 2026  
**Last Updated:** December 6, 2026

---

## Table of Contents

1. [Introduction](#introduction)
2. [Who Operates Nexuss](#who-operates-nexuss)
3. [Scope of This Policy](#scope-of-this-policy)
4. [Information We Collect](#information-we-collect)
5. [Information We Do Not Intentionally Collect](#information-we-do-not-intentionally-collect)
6. [How We Use Information](#how-we-use-information)
7. [Legal Bases or Applicable Grounds for Processing](#legal-bases)
8. [AI Processing and Model Providers](#ai-processing)
9. [Google Account Connections and Google User Data](#google-user-data)
10. [Other Third-Party Integrations](#other-integrations)
11. [Data Storage and Hosting](#data-storage)
12. [Data Security](#data-security)
13. [Data Retention](#data-retention)
14. [Account Deletion and Data Deletion](#account-deletion)
15. [Disconnecting Third-Party Accounts](#disconnecting-accounts)
16. [Cookies and Similar Technologies](#cookies)
17. [Analytics, Diagnostics and Logs](#analytics)
18. [Data Sharing and Disclosure](#data-sharing)
19. [International Data Transfers](#international-transfers)
20. [Children's Privacy](#childrens-privacy)
21. [User Privacy Rights](#user-rights)
22. [India — Digital Personal Data Protection Act, 2023](#india-dpdp)
23. [International Privacy Rights](#international-rights)
24. [GDPR Rights](#gdpr-rights)
25. [California Privacy Rights](#california-rights)
26. [Changes to This Privacy Policy](#changes)
27. [Contact Information](#contact)
28. [Google API Services Limited Use Disclosure](#google-limited-use)

---

## 1. Introduction {#introduction}

Nexuss ("we", "our", "us") is an AI-powered chat application that helps you interact with multiple large language models through a single interface. This Privacy Policy explains how we collect, use, store, share, and protect your personal information when you use Nexuss at https://www.nexuss.in and any associated applications (collectively, the "Service").

We are committed to transparency about our data practices. This policy is written to be understandable to ordinary users while providing sufficient detail for regulatory compliance, including Google OAuth verification requirements.

---

## 2. Who Operates Nexuss {#who-operates-nexuss}

Nexuss is operated by the Nexuss development team. The primary contact for privacy matters is:

**Email:** pillishanu5@gmail.com  
**Website:** https://www.nexuss.in

*[IMPLEMENTATION NOTE: A registered company name, legal business address, Data Protection Officer, and grievance officer are required under the DPDP Act for production deployment. These details must be provided by the owner before public launch. See Section 27 for the current contact.]*

---

## 3. Scope of This Policy {#scope-of-this-policy}

This policy applies to:

- **The Nexuss web application** at https://www.nexuss.in
- **Any desktop or mobile applications** we may distribute
- **The Nexuss backend API** that powers cloud AI features

This policy does **not** apply to:
- Third-party websites or services you access through links in Nexuss
- AI model providers' own processing of data you send to them (see Section 8)
- Your local device's operating system or browser telemetry

---

## 4. Information We Collect {#information-we-collect}

We collect only the information necessary to provide the Service. We do not collect more data than needed.

### A. Account Information

| Category | Collected? | Details |
|----------|------------|---------|
| Email address | Yes | Provided during registration or Google sign-in |
| Display name | Yes | From Firebase Auth profile or manually set |
| Authentication identifiers | Yes | Firebase UID, provider IDs (password, google.com) |
| Profile photo URL | Yes | From Google profile if you sign in with Google |
| Account preferences | Yes | Theme (dark/light), language, default provider/model |
| Account creation date | Yes | Stored on our servers |

**Source:** You provide this directly, or it comes from Firebase Authentication when you sign in with Google.

### B. User-Generated Information

| Category | Collected? | Where Stored |
|----------|------------|--------------|
| Chat messages & conversation history | Yes | **Your browser only** (IndexedDB). Not synced to our servers by default. |
| Uploaded documents/files | No | Feature not implemented |
| Generated outputs | Yes | **Your browser only** (IndexedDB) |
| User instructions/preferences | Yes | **Your browser only** (IndexedDB/localStorage) |

**Important:** Your chat history lives in your browser's IndexedDB. It is **not** automatically uploaded to our servers. The backend only stores conversations if you explicitly use a sync feature (not currently implemented in the version audited).

### C. AI Processing Information

When you send a message to a cloud AI provider (Groq, Gemini, OpenRouter), the following is transmitted **to that provider** via our backend proxy:

- Your message content (including conversation history you choose to include)
- System prompts (which may include your display name for personalization)
- Screen-share frames (only when you explicitly capture and send one)
- Workspace context (only when you explicitly attach local file references)

The provider returns the model's response, which we stream back to you. **We do not store your chat content on our servers** for cloud provider requests. The backend processes the request transiently.

### D. Connected Account Information

| Category | Collected? | Details |
|----------|------------|---------|
| Google OAuth access/refresh tokens | **No** | We use **Firebase Authentication with Google sign-in only**. We do NOT request Gmail, Drive, or Calendar scopes. |
| Gmail/Drive/Calendar data | **No** | Not accessed. No such integration exists. |
| Other service credentials | No | No other OAuth integrations implemented |

### E. Technical Information

| Category | Collected? | Details |
|----------|------------|---------|
| IP address | Indirectly | Seen by our hosting infrastructure (Vercel/Railway) in standard HTTP logs; not stored in our application database |
| Browser/device info | Minimal | \`navigator.deviceMemory\` and storage estimate read client-side for local model recommendations; not sent to our servers |
| Cookies/session IDs | Minimal | Firebase Auth uses localStorage for ID token persistence; no tracking cookies set by us |
| Error logs | Yes | Server-side error logs (no chat content, no API keys) |
| Usage/diagnostic data | Yes | **Metadata only**: provider, model, token counts, latency, success/failure. **Never chat content.** See Section 17. |

### F. Optional Features

| Feature | Implemented? | Data Collected |
|---------|--------------|----------------|
| Voice recordings/transcripts | No | — |
| Screen sharing | **Yes** | Single frame captured via \`getDisplayMedia\` when you click "Capture Frame"; sent only with your explicit question to a vision-capable model; never stored |
| Browser automation | No | — |
| Local device data | Yes | Device RAM/disk estimates (via \`navigator.deviceMemory\` and Storage API) for local model recommendations; kept client-side |

---

## 5. Information We Do Not Intentionally Collect {#information-we-do-not-intentionally-collect}

We do **not** collect:

- Government identifiers (Aadhaar, PAN, SSN, passport numbers)
- Precise geolocation
- Biometric data
- Health or medical data
- Racial/ethnic origin, political opinions, religious beliefs, sexual orientation
- Credit card or financial details (payments not implemented)
- Contact lists or address books
- Call logs or SMS messages
- Keystrokes or input outside the chat composer
- Data from other apps on your device
- Data from Gmail, Google Drive, Google Calendar, or any Google API beyond the basic profile provided by Firebase Google sign-in

---

## 6. How We Use Information {#how-we-use-information}

| Purpose | Data Used | Legal Basis |
|---------|-----------|-------------|
| Create and manage your account | Email, name, Firebase UID, provider | Contract performance; consent |
| Authenticate you securely | Firebase ID tokens, re-authentication for sensitive actions | Contract performance; security |
| Provide cloud AI chat | Message content, history, provider/model selection, API keys | Contract performance; your explicit request per message |
| Provide local AI chat (Ollama/LM Studio) | Message content, history (processed entirely on your device or local network) | Contract performance; your configuration |
| Screen-share analysis | Single captured frame + your question | Your explicit action per capture |
| Remember your preferences | Theme, language, provider/model, last chat ID (localStorage/IndexedDB) | Legitimate interest; contract performance |
| Usage analytics (metadata only) | Provider, model, tokens, latency, success/failure | Legitimate interest (service improvement) |
| Account security & abuse prevention | Audit logs (admin actions), rate limiting, recent-auth checks for deletion | Legitimate interest; legal obligation |
| Email OTP for password setup | Email address, OTP code (transient in email only) | Contract performance; consent |
| Data export / account deletion | All your account data | Legal obligation; your request |

---

## 7. Legal Bases or Applicable Grounds for Processing {#legal-bases}

As Nexuss is operated from India and serves users globally, we identify the following grounds:

| Jurisdiction | Basis |
|--------------|-------|
| **India (DPDP Act, 2023)** | Consent (explicit for account creation, Google sign-in, API key storage); contract performance (providing the Service); legal obligation (audit logs, deletion verification); legitimate interest (analytics metadata, security, fraud prevention) |
| **EU/UK (GDPR, where applicable)** | Consent (Art. 6(1)(a)); Contract (Art. 6(1)(b)); Legitimate Interests (Art. 6(1)(f)) for analytics/security; Legal Obligation (Art. 6(1)(c)) |
| **California (CCPA/CPRA, where applicable)** | Business purpose / service provision; consent for sensitive inferences (none collected); sale opt-out not applicable (we do not sell data) |

*We do not claim GDPR or CCPA applicability merely because these sections exist. They apply only where the regulation's territorial scope is met.*

---

## 8. AI Processing and Model Providers {#ai-processing}

### Cloud Providers (requests proxied through our backend)

| Provider | Endpoint | What Leaves Your Browser | Your API Key Used? | Provider Retains Data? | Used for Training? |
|----------|----------|--------------------------|-------------------|------------------------|-------------------|
| **Groq** | \`https://api.groq.com/openai/v1/chat/completions\` | Messages, history, system prompt, screen frame (if any), workspace context (if attached) | Your key if saved; otherwise server default key | Per Groq policy (see below) | Per Groq policy |
| **Gemini** | \`https://generativelanguage.googleapis.com/v1beta/openai/chat/completions\` | Same as above | Your key if saved | Per Google policy | Per Google policy |
| **OpenRouter** | \`https://openrouter.ai/api/v1/chat/completions\` | Same as above | Your key if saved | Per OpenRouter policy | Per OpenRouter policy |

**Important:** We do not control whether these providers retain your prompts or use them for model training. You should review each provider's privacy policy:
- Groq: https://groq.com/privacy/
- Google (Gemini): https://policies.google.com/privacy
- OpenRouter: https://openrouter.ai/privacy

**Your API keys** for these providers are stored **encrypted at rest** in our PostgreSQL database (Fernet, key from \`API_KEY_ENCRYPTION_KEY\` env var). They are decrypted in memory only for the duration of a single provider request and are never returned to the frontend, logged, or exposed in exports.

### Local Providers (requests go directly from your browser)

| Provider Type | Where Request Goes | Data Leaves Your Machine? |
|---------------|-------------------|---------------------------|
| **Ollama** (default \`http://127.0.0.1:11434/v1\`) | Your local Ollama instance | **No** — stays on your machine / local network |
| **LM Studio** | Your local LM Studio server | **No** |
| **vLLM** | Your local vLLM server | **No** |
| **Generic OpenAI-compatible** | Your configured endpoint | Only if you configure a remote endpoint |

When you use a local provider, **your chat content never reaches our servers or any cloud provider**. The request goes directly from your browser to the local endpoint. The only exception: if you configure a non-loopback endpoint (e.g., a remote server), data goes to that endpoint.

### Fallback Behavior

If your primary cloud provider fails with a temporary error (rate limit, overload, 5xx, network), our backend automatically retries the next configured provider in this priority: **OpenRouter → Gemini → Groq**. This uses your saved API key for that fallback provider (or the server default for Groq). You are notified in the UI when a fallback occurs.

---

## 9. Google Account Connections and Google User Data {#google-user-data}

### What Happens When You Connect Your Google Account

Nexuss uses **Firebase Authentication with the Google sign-in provider**. This is **only for authentication** — to verify your identity and create or access your Nexuss account.

**We do NOT request, and our application does NOT use, any of the following Google OAuth scopes:**
- \`https://www.googleapis.com/auth/gmail.readonly\`
- \`https://www.googleapis.com/auth/gmail.modify\`
- \`https://www.googleapis.com/auth/drive.readonly\`
- \`https://www.googleapis.com/auth/drive.file\`
- \`https://www.googleapis.com/auth/calendar.readonly\`
- \`https://www.googleapis.com/auth/calendar.events\`
- Any other Google API scope beyond basic profile/email

The only data we receive from Google during sign-in is your **basic profile**: email address, display name, profile photo URL, and a Google-issued Firebase UID. This is the standard \`openid email profile\` scope inherent in Firebase Google sign-in.

### How You Authorize Access

1. You click "Continue with Google" on the sign-in or registration screen.
2. Google's consent screen appears, showing you are signing in to "Nexuss" (Firebase project \`chatbot-ads-dev\` or production equivalent).
3. You grant permission for Nexuss to receive your basic profile.
4. Google redirects you back to Nexuss with an ID token; Firebase verifies it and creates/updates your account.

### OAuth Token Handling

- **Access/refresh tokens:** Firebase manages these internally. We do not store or handle Google OAuth tokens directly.
- **Firebase ID tokens:** Used to authenticate you to our backend. Short-lived (~1 hour), cached in memory, refreshed automatically.
- **Storage:** Tokens are kept in browser memory/localStorage by the Firebase SDK. We do not write them to our database.

### Google User Data Usage

| Data | Used For | Sent to AI Provider? |
|------|----------|---------------------|
| Email | Account identification, OTP delivery | No |
| Display name | Personalization in system prompt ("The user's name is X") | **Yes** — included in system prompt for cloud requests |
| Profile photo | Avatar display in UI | No |
| Google UID (Firebase) | Account linking, deletion verification | No |

**The display name is the only Google-derived data that may be sent to a cloud AI provider**, and only as part of the system prompt for personalization. It is not sent to local providers.

### How You Disconnect/Revoke

- **From Nexuss:** Settings → Account → Delete Account (permanently deletes your Nexuss account and Firebase auth user).
- **From Google:** Visit https://myaccount.google.com/permissions → find "Nexuss" → Remove access. This revokes the Firebase Google provider link. You can then sign in with email/password if you set one, or re-link Google later.

### Data Deletion Request for Google Data

Since we only store the basic profile (email, name, photo URL) from Google, requesting account deletion in Nexuss (Section 14) removes this data from our systems. To delete data from Google's systems, use Google's own account controls.

---

## 10. Other Third-Party Integrations {#other-integrations}

| Integration | Purpose | Data Shared | Your Control |
|-------------|---------|-------------|--------------|
| **Firebase Authentication** | User auth (email/password, Google sign-in) | Email, name, photo, UID, provider IDs | Delete account |
| **Firebase Admin SDK (backend)** | Verify ID tokens, delete auth users | ID token (transient), UID | N/A (server-side) |
| **PostgreSQL database** (hosted, e.g., Supabase/Railway) | Store account data, settings, encrypted API keys, usage metadata, audit logs | See Section 4 | Delete account |
| **Email delivery** (Resend HTTPS API or SMTP) | Send OTP codes for password setup | Email address, OTP code (in email body only) | Don't use "Set Password" flow |
| **AI Providers** (Groq, Gemini, OpenRouter) | Generate AI responses | See Section 8 | Don't use cloud providers; use local models |
| **Local AI** (Ollama, LM Studio, vLLM) | Local inference | None to us; goes to your local endpoint | Configure/disconnect in Settings → Models |

**No other third-party SDKs, analytics platforms (GA, Posthog, Sentry, etc.), crash reporters, or advertising networks are integrated.**

---

## 11. Data Storage and Hosting {#data-storage}

| Data | Storage | Location | Encryption |
|------|---------|----------|------------|
| Chat messages, history, local models | **IndexedDB (Dexie)** in your browser | Your device only | Browser-managed |
| Account profile, settings | PostgreSQL (backend) | Hosted PostgreSQL (e.g., Supabase, Railway) | TLS in transit; at-rest per host |
| Encrypted API keys | PostgreSQL \`user_api_keys.encrypted_api_key\` | Same as above | **Fernet (AES-128-GCM)** at rest; key from \`API_KEY_ENCRYPTION_KEY\` env var |
| Usage records (metadata) | PostgreSQL \`usage_records\` | Same as above | TLS in transit |
| Feedback | PostgreSQL \`feedback\` | Same as above | TLS in transit |
| Audit logs (admin actions) | PostgreSQL \`audit_log\` | Same as above | TLS in transit |
| Account deletion job state | PostgreSQL \`account_deletions\` (temporary) | Same as above | TLS in transit; row deleted on completion |
| Email OTP hashes | PostgreSQL \`email_otps\` | Same as above | bcrypt hash; OTP never stored in plaintext |
| Firebase Auth users | Firebase Authentication (Google Cloud) | Google's infrastructure | Google-managed |

**Frontend hosting:** Vercel (per CORS origins configuration in \`backend/app/config.py\`)  
**Backend hosting:** Railway (indicated by configuration comments in \`backend/app/config.py\`)  
**Database:** Managed PostgreSQL (provider not hardcoded in repository; configured via \`DATABASE_URL\` environment variable)

---

## 12. Data Security {#data-security}

| Control | Implemented? | Details |
|---------|--------------|---------|
| **Encryption in transit** | Yes | HTTPS/TLS 1.2+ for all frontend↔backend, backend↔AI providers, backend↔database, backend↔Firebase, backend↔Email API |
| **Encryption at rest (API keys)** | Yes | Fernet (AES-128-GCM) with key from \`API_KEY_ENCRYPTION_KEY\` env var. Dev fallback only for local SQLite. |
| **User-level credential isolation** | Yes | API keys scoped to \`firebase_uid\`; unique constraint per (uid, provider). Chats scoped to \`userId\` in IndexedDB and \`user_id\` in PostgreSQL. |
| **Authentication** | Yes | Firebase ID tokens verified by Firebase Admin SDK on every authenticated request |
| **Authorization** | Yes | Backend derives user identity from verified token; users can only access their own data |
| **Session management** | Yes | Short-lived ID tokens (1 hr), cached 55 min, force-refreshed for sensitive actions (deletion) |
| **OAuth token security** | N/A | We don't store Google OAuth tokens; Firebase manages them |
| **Recent-auth requirement for deletion** | Yes | Deletion requires ID token issued within 5 minutes (after re-authentication) |
| **Rate limiting** | Yes | Middleware on backend (IP-based, respects \`X-Forwarded-For\` behind proxy) |
| **CORS restrictions** | Yes | Configured allowlist: production origins + localhost for dev |
| **Security monitoring** | Basic | Structured error logging (no secrets); audit log for admin actions |
| **Incident handling** | Code-level | Bounded retry for deletion; graceful degradation for usage logging; no automated incident response |

**We do not claim** certifications (SOC 2, ISO 27001) or penetration testing unless separately verified.

---

## 13. Data Retention {#data-retention}

| Data Category | Retention Period | Deletion Mechanism |
|---------------|------------------|-------------------|
| **IndexedDB chats/messages** | Until you delete them or clear browser data | Manual delete per chat; "Delete Account" purges all your IndexedDB data |
| **IndexedDB usage records** | Until you delete them or clear browser data | Same as above |
| **Local model configs** | Until you delete them | Manual remove in Settings → Models; "Delete Account" purges all |
| **PostgreSQL: account profile** | Until account deletion | \`DELETE FROM users CASCADE\` (cascades to conversations, settings, usage, feedback, API keys) |
| **PostgreSQL: conversations/messages** | Until account deletion | Cascade from user deletion |
| **PostgreSQL: API keys (encrypted)** | Until account deletion or manual removal | Cascade or \`DELETE FROM user_api_keys\` |
| **PostgreSQL: usage records** | Until account deletion | Cascade |
| **PostgreSQL: feedback** | Until account deletion | Cascade |
| **PostgreSQL: audit logs** | **Indefinite** (admin actions) | Not deleted on user deletion; \`admin_user_id\` SET NULL on admin deletion |
| **PostgreSQL: account_deletions** | Temporary (job duration) | Row deleted on successful completion |
| **PostgreSQL: email_otps** | 10 min expiry + cleanup | Automatic expiry; cleanup job |
| **Firebase Auth user** | Until account deletion | \`firebase_admin.auth.delete_user(uid)\` in deletion job |
| **Backend logs (stdout/stderr)** | Hosting provider retention (e.g., Railway: ~7 days) | Not in our control |
| **Email delivery logs (Resend/SMTP)** | Provider retention | Not in our control |

**No automated retention policy** deletes your chat history or account data after a fixed period. You control deletion.

**Backups:** Hosting/database providers may retain backups per their policies (typically 7–30 days). We do not operate separate backups. Account deletion removes live data; backup expiration is outside our control.

---

## 14. Account Deletion and Data Deletion {#account-deletion}

### What "Delete Account" Does

When you initiate account deletion (Settings → Account → Delete Account → type "DELETE" → re-authenticate):

1. **Backend job starts** (resumable, bounded retries, survives browser close).
2. **Stage 1 — Deleting data:** Removes your \`users\` row (cascades to \`conversations\`, \`messages\`, \`user_settings\`, \`user_api_keys\`, \`usage_records\`, \`feedback\`).
3. **Stage 2 — Removing auth:** Calls Firebase Admin SDK to delete your Firebase Authentication user.
4. **Stage 3 — Verifying:** Confirms Firebase user is gone and no orphaned data remains.
5. **Completion:** Job row deleted; no persistent trace linking to you.
6. **Client cleanup:** Browser purges your IndexedDB data (\`chats\`, \`messages\`, \`usageRecords\`, \`localProviders\`, \`localModels\`, per-chat agent state) and clears your \`lastChatId\` from localStorage.
7. **Sign out:** You are signed out and returned to the landing page.

### What Is NOT Deleted

- **Audit logs** of admin actions (admin_user_id set to NULL; no personal identifiers)
- **Hosting/provider logs** (infrastructure access logs, email API logs)
- **Database backups** (expire per provider policy)
- **Data already sent to AI providers** (you must contact them directly per their policies)

### How to Request Deletion

1. Sign in to Nexuss.
2. Open Settings → Account tab.
3. Click "Delete your Nexuss account".
4. Type \`DELETE\` exactly.
5. Re-authenticate (password or Google popup).
6. Confirm.

The deletion runs on our servers. You can close the window; it continues automatically. If it fails after bounded retries, you can retry from the same dialog.

### Data Export (Before Deletion)

Settings → Account → "Export my data" downloads a JSON file containing:
- **Server export:** Profile, settings, API key metadata (not keys), conversations/messages (if any on server), usage records, feedback.
- **Local export:** All IndexedDB data (chats, messages, usage, local models), local preferences.

API keys (encrypted) are **never included** in exports.

---

## 15. Disconnecting Third-Party Accounts {#disconnecting-accounts}

| Account | How to Disconnect | Effect |
|---------|-------------------|--------|
| **Google sign-in** | Google Account → Security → Third-party apps → Nexuss → Remove access | You can no longer sign in with Google. If you have a password set, you can still sign in with email/password. |
| **Password** | Settings → Account → Set Password (if Google-only) or Delete Account | Removes password credential from Firebase. |
| **Cloud API keys** | Settings → Keys → Remove next to provider | Key deleted from our encrypted storage. You can re-add later. |
| **Local model endpoints** | Settings → Models → Disconnect / Remove | Removes from your browser's IndexedDB only. |

---

## 16. Cookies and Similar Technologies {#cookies}

| Technology | Used? | Purpose |
|------------|-------|---------|
| **HTTP Cookies** | No | We do not set any cookies. |
| **localStorage** | Yes | Firebase Auth persistence (ID token), theme, provider/model preferences, \`lastChatId\` per account. |
| **sessionStorage** | No | Not used. |
| **IndexedDB** | Yes | Chats, messages, usage records, local model configs (all user-scoped). |
| **Firebase Auth cookies** | No | Firebase SDK uses localStorage in browser; no cookies set by us. |
| **Tracking pixels/beacons** | No | Not used. |

You can clear all Nexuss data from your browser via Settings → Account → Delete Account, or by clearing site data for \`nexuss.in\` in your browser settings.

---

## 17. Analytics, Diagnostics and Logs {#analytics}

### What We Record (Application-Level)

| Log Type | Contains | Does NOT Contain |
|----------|----------|------------------|
| **Usage records** (DB \`usage_records\`) | provider, model, request_type (chat/screen_share), attempt #, status, HTTP status, error category, input/output/total tokens, latency_ms, timestamp | **Chat content, messages, images, API keys, workspace context** |
| **Audit logs** (DB \`audit_log\`) | admin_user_id, action, target_type, target_id, JSON details (before/after values), IP address, timestamp | **Regular user actions; chat content; API keys** |
| **Backend error logs** (stdout) | Error type, message, stack trace (no secrets), request path, user ID (if authenticated) | **Chat content, API keys, passwords, OTP codes** |
| **Firebase Auth logs** | Google-managed | N/A |

### What We Do NOT Use

- Google Analytics / GA4
- PostHog, Mixpanel, Amplitude
- Sentry, Bugsnag, Rollbar
- Hotjar, FullStory
- Any third-party analytics or session replay

### Purpose

Usage records power the **Admin Analytics dashboard** (provider usage, token trends, fallback rates). Audit logs provide accountability for admin actions. Error logs enable debugging.

---

## 18. Data Sharing and Disclosure {#data-sharing}

We **do not sell** your personal data. We do not share it with data brokers, advertisers, or for marketing.

We share data only as follows:

| Recipient | Data Shared | Purpose | Safeguards |
|-----------|-------------|---------|------------|
| **AI Providers** (Groq, Gemini, OpenRouter) | Your messages, history, system prompt, screen frame, workspace context (only when you use cloud providers) | Generate AI responses | Contractual (provider ToS/Privacy Policy); we proxy via backend so your IP is not directly exposed to provider |
| **Firebase (Google Cloud)** | Email, name, photo, UID, provider data | Authentication | Google Cloud DPA; Firebase ToS |
| **Database Host** (Supabase/Railway/PostgreSQL) | All PostgreSQL data (encrypted API keys, usage metadata, etc.) | Data storage | Host DPA; encryption in transit; API keys encrypted at rest |
| **Email Provider** (Resend/SMTP) | Email address, OTP code (in email body) | Deliver OTP | Provider DPA; HTTPS (Resend) or TLS (SMTP) |
| **Hosting Platforms** (Vercel, Railway) | HTTP request logs (IP, path, headers) | Serve the application | Platform DPA |
| **Legal Authorities** | Any data we hold | Comply with valid legal process (court order, government request) | We review requests for validity; notify you if legally permitted |

**We do not share** chat content, API keys, or usage metadata with any party not listed above.

---

## 19. International Data Transfers {#international-transfers}

Nexuss is operated from **India**. Your data may be processed in:

| Location | Entities | Transfer Mechanism |
|----------|----------|-------------------|
| **India** | Our development team, database host (if in India) | Local law (DPDP Act) |
| **United States** | Google (Firebase, Gemini), Groq, OpenRouter, Vercel, Resend, Railway (if US regions) | Standard Contractual Clauses (SCCs) / Provider DPA; your consent via use of cloud providers |
| **Singapore / EU / Other** | Database host regions, CDN edges | Provider DPA / SCCs |

**For local AI providers (Ollama, LM Studio, vLLM):** No international transfer occurs — data stays on your device or local network.

**DPDP Act Note:** The Central Government may notify countries/territories to which transfer is restricted. As of this policy's date, no such notification has been issued. We will update this policy if restrictions apply.

---

## 20. Children's Privacy {#childrens-privacy}

Nexuss is **not directed to children under 18**. We do not knowingly collect personal information from children under 18.

- **India (DPDP Act):** "Child" = under 18. Parental consent required. We do not have age-gating or parental consent flows implemented. **This is a known gap requiring implementation before allowing users under 18.**
- **GDPR:** Under 16 (or 13 per member state) requires parental consent. Not implemented.
- **COPPA (US):** Under 13 requires verifiable parental consent. Not implemented.

**If you are a parent/guardian and believe your child has provided us data, contact us at pillishanu5@gmail.com to request deletion.**

---

## 21. User Privacy Rights {#user-rights}

You have the following rights regarding your personal data:

| Right | How to Exercise |
|-------|-----------------|
| **Access** | Settings → Account → "Export my data" (downloads complete JSON) |
| **Correction** | Update display name in Firebase (Google profile) or contact support for email changes |
| **Deletion** | Settings → Account → "Delete your Nexuss account" (permanent, self-service) |
| **Portability** | Export function provides machine-readable JSON |
| **Restriction/Objection** | Stop using cloud providers; switch to local models; don't use screen share |
| **Withdraw Consent** | Delete account (revokes all consents); remove individual API keys |
| **Grievance/Complaint** | Email pillishanu5@gmail.com |

**Response time:** We will respond to grievances within the period prescribed under the DPDP Act and applicable Rules (currently 30 days per the Draft Rules). We will update this timeline if the final notified Rules specify a different period.

---

## 22. India — Digital Personal Data Protection Act, 2023 {#india-dpdp}

### Applicability

The **Digital Personal Data Protection Act, 2023 (DPDP Act)** was enacted in August 2023. The **Digital Personal Data Protection Rules, 2025** were notified in 2025. Certain provisions have commenced; others await notification. This policy reflects obligations applicable as of the Effective Date.

### Nexuss as Data Fiduciary

Nexuss determines the purpose and means of processing your personal data and is a **Data Fiduciary** under the Act.

### Our Obligations (Implemented)

| Obligation | Status | Implementation |
|------------|--------|----------------|
| **Lawful processing** (Sec. 4) | ✅ | Consent (account creation, Google sign-in, API keys); Contract (service provision); Legal obligation (audit, deletion); Legitimate interest (analytics metadata, security) |
| **Notice** (Sec. 5) | ✅ | This policy; in-product disclosures at sign-in, API key save, screen share, deletion |
| **Consent** (Sec. 6–7) | ✅ | Explicit for account creation, Google sign-in, API key storage; granular per feature |
| **Data Principal rights** (Sec. 11–14) | ✅ | Access/Export, Deletion, Correction (partial), Grievance contact |
| **Data accuracy** (Sec. 8) | ✅ | Profile from Firebase; user controls preferences |
| **Storage limitation** (Sec. 8) | ✅ | No fixed retention; user controls deletion; job-based deletion purges data |
| **Security safeguards** (Sec. 8) | ✅ | See Section 12 |
| **Breach notification** (Sec. 8(6)) | ⚠️ Partial | Code-level error handling; no automated breach detection/notification system yet |
| **Data Protection Officer** (Sec. 10) | ❌ **Gap** | Required only for "Significant Data Fiduciary" (not yet designated). Not appointed. |
| **Grievance Officer** (Sec. 10) | ❌ **Gap** | Contact email exists; formal grievance process not documented |
| **Children's data** (Sec. 9) | ❌ **Gap** | No age verification or parental consent flow implemented |
| **Cross-border transfer** (Sec. 16) | ✅ | No government restriction notified; provider DPAs in place |

### Your Rights Under DPDP Act

- **Right to access** (Sec. 11): Export my data
- **Right to correction/erasure** (Sec. 12): Delete account; contact for corrections
- **Right to grievance redressal** (Sec. 13): Email pillishanu5@gmail.com
- **Right to nominate** (Sec. 14): Not implemented (digital heir nomination)

---

## 23. International Privacy Rights {#international-rights}

This section summarizes rights that **may apply** depending on your jurisdiction. We do not claim these regulations apply to Nexuss merely because they are described here.

| Regulation | Applies If | Key Rights |
|------------|------------|------------|
| **GDPR (EU/UK)** | You are in EU/UK; we offer services there | Access, Rectification, Erasure, Restriction, Portability, Objection, Automated decision-making, Complaint to supervisory authority |
| **CCPA/CPRA (California)** | You are a California resident; we meet thresholds | Know, Delete, Opt-out of sale (N/A — we don't sell), Limit sensitive data use (N/A), Non-discrimination |
| **LGPD (Brazil)** | You are in Brazil; we process data there | Similar to GDPR |
| **PIPEDA (Canada)** | Commercial activity in Canada | Access, Correction, Withdraw consent |
| **APPI (Japan)** | Processing in Japan | Disclosure, Correction, Suspension |

**To exercise any right:** Email pillishanu5@gmail.com with "Privacy Rights Request" in the subject.

---

## 24. GDPR Rights {#gdpr-rights}

*Applicable only where GDPR applies.*

| Right | Basis | How We Fulfil |
|-------|-------|---------------|
| Access (Art. 15) | Art. 15 | Export my data |
| Rectification (Art. 16) | Art. 16 | Contact support; Firebase profile update |
| Erasure (Art. 17) | Art. 17 | Delete Account (self-service) |
| Restriction (Art. 18) | Art. 18 | Switch to local models; don't use features |
| Portability (Art. 20) | Art. 20 | Export provides JSON |
| Objection (Art. 21) | Art. 21 | Legitimate interest processing (analytics): contact us |
| Automated decisions (Art. 22) | Art. 22 | No solely automated decisions with legal effect |
| Complaint (Art. 77) | Art. 77 | Supervisory authority in your member state |

**Lawful bases:** See Section 7. **DPA with processors:** In place with Firebase, database host, email provider, hosting platforms.

---

## 25. California Privacy Rights {#california-rights}

*Applicable only where CCPA/CPRA applies.*

| Right | How We Fulfil |
|-------|---------------|
| **Know** (what data collected, sources, purpose, shared with) | This policy (Sections 4, 6, 18) |
| **Delete** | Delete Account (self-service) |
| **Opt-out of sale** | We do not sell personal information |
| **Limit sensitive data use** | We do not collect sensitive personal information |
| **Non-discrimination** | Exercising rights does not degrade service |
| **Authorized agent** | Contact support with written authorization |

**Shine the Light (Cal. Civ. Code § 1798.83):** We do not share with third parties for direct marketing.

---

## 26. Changes to This Privacy Policy {#changes}

We may update this policy to reflect changes in our practices, legal requirements, or features.

- **Material changes:** We will notify you via a prominent in-app banner at least 30 days before the change takes effect. *[Implementation requirement: in-app banner notification system must be built before this commitment is operational.]*
- **Non-material changes:** Updated "Last Updated" date at the top of this page.
- **Version history:** Available upon request.

Continued use of Nexuss after the effective date constitutes acceptance of the updated policy.

---

## 27. Contact Information {#contact}

**Privacy Contact:**  
**Email:** pillishanu5@gmail.com  
**Website:** https://www.nexuss.in

*[IMPLEMENTATION BLOCKER: The following are legally required under DPDP Act for production deployment and must be provided by the owner before public launch:]*
- [ ] Registered company / legal entity name
- [ ] Registered office address
- [ ] Data Protection Officer (if designated as Significant Data Fiduciary)
- [ ] Grievance Officer name and contact details
- [ ] Company registration number (CIN/LLPIN)
- [ ] Phone number for grievance redressal

**Do not publish placeholder text.** These must be genuine, verified details.

---

## 28. Google API Services Limited Use Disclosure {#google-limited-use}

This section addresses the **Google API Services User Data Policy** and **Limited Use** requirements.

### Google Data We Access

We access **only** the following Google user data via **Firebase Authentication Google sign-in** (standard \`openid email profile\` scope):
- Email address
- Display name
- Profile photo URL
- Google-issued Firebase UID

### Google Data We Do NOT Access

We do **not** request, access, or use any of the following:
- Gmail messages, labels, drafts, settings
- Google Drive files, folders, metadata
- Google Calendar events, calendars, settings
- Google Contacts
- YouTube data
- Google Photos
- Any other Google API scope

### Limited Use Compliance

| Requirement | How We Comply |
|-------------|---------------|
| **Use only for providing/improving user-facing features prominent in the UI** | Google profile used only for: (1) account identification, (2) display name personalization in system prompt, (3) avatar display. All are prominent user-facing features. |
| **Do not sell Google user data** | We do not sell any user data. |
| **Do not use for advertising or personalized ads** | No advertising in Nexuss; no ad networks integrated. |
| **Do not transfer to data brokers** | No data broker relationships. |
| **Do not use for unrelated purposes** | Google data used only for auth and the personalization feature described above. |
| **No human reads Google data except permitted cases** | Only automated system prompt insertion. No human review of Google profile data. |
| **Permitted transfers to service providers** | Display name sent to cloud AI providers (Groq/Gemini/OpenRouter) as part of system prompt for personalization. This is a transfer to provide the user-facing chat feature. Providers act as subprocessors **subject to Data Processing Agreements (DPAs) with each provider**. DPA status: Firebase (Google Cloud DPA in place), Database host (DPA required — verify with Supabase/Railway), Email provider (DPA required — verify with Resend/SMTP host), AI providers (DPAs required — verify Groq, Google, OpenRouter DPAs for GDPR Art. 28 compliance). |
| **AI processing of Google data follows Limited Use** | Display name in system prompt → sent to AI provider → provider returns response. We do not use Google data for model training. Provider retention/training per their policies (see Section 8). |
| **Do not claim Google data never shared if sent to AI provider** | We explicitly disclose: display name is sent to cloud AI providers in the system prompt. |
| **Do not claim Google data never used for training unless established** | We do not claim this. Provider policies govern training. |
| **Do not request broader permissions than needed** | We request only \`openid email profile\` via Firebase Google sign-in. No additional scopes. |
| **Users control authorization and can revoke** | Google Account → Security → Third-party apps → Nexuss → Remove access. Also Nexuss Delete Account. |

### In-Product Disclosure (Google Sign-In Flow)

Before you click "Continue with Google", the sign-in screen states:

> "By continuing with Google, you allow Nexuss to receive your basic profile (name, email, photo) from Google. This is used only to create your account and personalize your experience. Your Google account is not used for Gmail, Drive, or Calendar access. You can revoke access anytime in your Google Account settings."

---

---

*End of Privacy Policy*

---

**Document Version:** 1.0  
**Effective:** December 6, 2026  
**Next Review:** March 6, 2027 (or upon material change)
`;