# Integration setup guide

Open **Integrations** in the web application. Credentials are encrypted before storage and are never returned to the browser. “Pending verification” means the configuration is saved but the provider test has not succeeded.

## WhatsApp Business

Use the official WhatsApp Cloud API for production.

1. Create a Meta developer app and add WhatsApp.
2. Copy the phone number ID, a permanent/system-user access token, and the app secret.
3. In **WhatsApp Business → Configure**, enter the phone number ID, access token, app secret, and a random webhook verify token.
4. Save and test.
5. Configure the Meta webhook to `https://your-api.example.com/api/webhooks/whatsapp/{businessId}` with the `messages` field and your verify token.
6. The backend verifies `X-Hub-Signature-256` using the app secret.

Evolution API is available only as a legacy adapter. Review its additional license notification conditions and prefer the official Cloud API.

## Facebook Messenger and Instagram DMs

1. Create a Meta app with the required Page/Instagram messaging permissions.
2. Complete Meta’s app review and any required business verification.
3. Enter the Page ID for Facebook or Instagram user ID for Instagram, the access token, app secret, and verify token.
4. Configure `https://your-api.example.com/api/webhooks/meta/{businessId}/facebook` or `/instagram`.

These integrations remain **approval required** until Meta grants the necessary permissions. No scraping or unofficial DM automation is used.

## Telegram

1. Create a bot with BotFather and copy its token.
2. Choose a random webhook secret.
3. Enter the token and secret in **Telegram → Configure** and save/test.
4. Call BotFather’s `/setwebhook` with `https://your-api.example.com/api/webhooks/telegram/{businessId}` and the same `secret_token`.

## Gmail and Microsoft Outlook

1. Create a Google Cloud or Microsoft Entra application.
2. Request only required scopes, such as Gmail read/send or Microsoft Graph `Mail.ReadWrite`.
3. Complete OAuth consent and obtain access, refresh, client ID, and client secret values.
4. Enter them in **Gmail** or **Outlook → Configure**. The backend refreshes expired OAuth tokens when refresh credentials are available.
5. Save and test, then use **Sync email**.

## IMAP / SMTP

Enter the IMAP host/port/SSL settings, SMTP host/port/SSL settings, sender address, username, and password or app password. The backend uses real IMAP synchronization and SMTP sending. Approval mode keeps replies as drafts until an owner approves them.

## Programmable voice and LiveKit

For outgoing calls, configure a Twilio-compatible account SID, auth token, from number, and public voice URL. The backend checks consent and the do-not-call list before every call. Recording remains disabled unless both backend and integration settings allow it and local law permits recording.

Configure call-status webhooks at `/api/webhooks/voice/{businessId}/{callId}`. Twilio signatures are verified.

Set `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET` on the backend to issue room tokens through `/api/livekit/token`.

A complete AI phone conversation additionally requires a telephony media-stream/TwiML configuration and a Pipecat or LiveKit Agents voice worker. Pipecat is not embedded in this project, and no call is simulated when those components are absent.

## Chatwoot, n8n, Evolution API, and Twenty CRM

- **Chatwoot:** enter base URL, account ID, conversation ID, and API access token. Review Chatwoot’s enterprise and third-party license exceptions.
- **n8n:** enter a webhook URL. No request is sent during configuration verification. Review n8n’s Sustainable Use License before self-hosting.
- **Evolution API:** enter base URL, instance, and API key. This is a legacy option; official WhatsApp Cloud API is preferred.
- **Twenty CRM:** enter base URL and API token for the optional GraphQL adapter. The native CRM already provides customer and pipeline functionality. Review Twenty’s AGPLv3 and exception terms.

## X, TikTok, and LinkedIn

These are marked **unavailable** for general business DM automation because the intended functionality is not available through general official APIs. The project does not use scraping or unauthorized access.
