AGENTS = [
    {
        "key": "customer_support",
        "name": "Customer Support Agent",
        "description": "Answers customer questions using approved business knowledge.",
        "permissions": {"channels": ["website", "whatsapp", "instagram", "facebook", "telegram", "email"], "attachments": False, "refunds": False}
    },
    {
        "key": "sales",
        "name": "Sales Agent",
        "description": "Qualifies leads and prepares quotations from active products.",
        "permissions": {"channels": ["website", "whatsapp", "instagram", "facebook", "telegram", "email"], "quotations": True, "discounts": False}
    },
    {
        "key": "voice_calling",
        "name": "Voice Calling Agent",
        "description": "Handles consented incoming and outgoing voice conversations.",
        "permissions": {"outbound": True, "recording": False, "transfer": True}
    },
    {
        "key": "email_management",
        "name": "Email Management Agent",
        "description": "Classifies email, drafts replies, and detects urgent messages.",
        "permissions": {"send": False, "partnerships": True, "urgent_detection": True}
    },
    {
        "key": "social_media",
        "name": "Social Media Agent",
        "description": "Manages official social messaging APIs and escalations.",
        "permissions": {"channels": ["whatsapp", "instagram", "facebook", "telegram"], "attachments": False}
    },
    {
        "key": "lead_generation",
        "name": "Lead Generation Agent",
        "description": "Creates and qualifies leads through permitted interactions.",
        "permissions": {"scraping": False, "mass_messaging": False}
    },
    {
        "key": "business_analytics",
        "name": "Business Analytics Agent",
        "description": "Summarizes pipeline, conversation, and call analytics.",
        "permissions": {"export": True, "financial_data": False}
    },
    {
        "key": "follow_up",
        "name": "Follow-up Agent",
        "description": "Schedules permitted follow-ups and respects opt-outs.",
        "permissions": {"channels": ["email", "whatsapp", "telegram"], "opt_out_override": False}
    },
    {
        "key": "business_operations",
        "name": "Business Operations Agent",
        "description": "Coordinates approved business workflows and owner notifications.",
        "permissions": {"workflow_execution": True, "financial_commitments": False}
    }
]

INTEGRATIONS = [
    {"key": "whatsapp", "name": "WhatsApp Business", "provider": "whatsapp_cloud", "description": "Official WhatsApp Cloud API messaging and webhooks.", "availability": "available"},
    {"key": "instagram", "name": "Instagram Direct Messages", "provider": "meta_graph", "description": "Instagram messaging through Meta Graph API permissions.", "availability": "approval_required"},
    {"key": "facebook", "name": "Facebook Messenger", "provider": "meta_graph", "description": "Facebook Page messaging through Meta Graph API.", "availability": "approval_required"},
    {"key": "telegram", "name": "Telegram", "provider": "telegram_bot", "description": "Telegram Bot API messaging and webhooks.", "availability": "available"},
    {"key": "website_chat", "name": "Website Live Chat", "provider": "native", "description": "Native web chat backed by the unified inbox.", "availability": "available"},
    {"key": "gmail", "name": "Gmail", "provider": "gmail_api", "description": "Gmail API with OAuth and approval-controlled sending.", "availability": "approval_required"},
    {"key": "outlook", "name": "Microsoft Outlook", "provider": "graph_email", "description": "Microsoft Graph email with OAuth and approval-controlled sending.", "availability": "approval_required"},
    {"key": "imap_smtp", "name": "IMAP / SMTP", "provider": "imap_smtp", "description": "Standard email synchronization and sending through IMAP and SMTP.", "availability": "available"},
    {"key": "twilio", "name": "Programmable Voice", "provider": "twilio", "description": "Programmable voice calls through a compatible telephony provider.", "availability": "approval_required"},
    {"key": "livekit", "name": "LiveKit Voice Infrastructure", "provider": "livekit", "description": "Secure LiveKit access tokens for real-time voice sessions.", "availability": "approval_required"},
    {"key": "chatwoot", "name": "Chatwoot", "provider": "chatwoot_api", "description": "Optional Chatwoot omnichannel inbox synchronization.", "availability": "available"},
    {"key": "evolution_api", "name": "Evolution API", "provider": "evolution_api", "description": "Legacy WhatsApp gateway; official WhatsApp Cloud API is preferred.", "availability": "approval_required"},
    {"key": "n8n", "name": "n8n Automation", "provider": "n8n_webhook", "description": "Optional n8n workflow webhook adapter subject to its license.", "availability": "available"},
    {"key": "twenty_crm", "name": "Twenty CRM", "provider": "twenty_graphql", "description": "Optional Twenty CRM synchronization; native CRM is included.", "availability": "approval_required"},
    {"key": "x", "name": "X", "provider": "unsupported_dm", "description": "Official X APIs do not provide general business DM automation.", "availability": "unavailable"},
    {"key": "tiktok", "name": "TikTok", "provider": "unsupported_dm", "description": "Business messaging depends on specific official API approval.", "availability": "unavailable"},
    {"key": "linkedin", "name": "LinkedIn", "provider": "unsupported_dm", "description": "General DM automation is not permitted by LinkedIn APIs.", "availability": "unavailable"}
]

TRIGGER_TYPES = [
    "message.received",
    "email.received",
    "quotation.requested",
    "purchase.completed",
    "follow_up.due",
    "human_transfer.requested",
    "manual"
]

ACTION_TYPES = [
    "ai.reply",
    "ai.classify",
    "crm.update",
    "notification.send",
    "follow_up.schedule",
    "transfer.human",
    "quotation.create"
]
