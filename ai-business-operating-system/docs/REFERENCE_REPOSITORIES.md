# Reference repository and license review

The required repositories were inspected through their public GitHub metadata, README/license locations, and license text. No repository was copied wholesale into this project.

| Repository | Purpose | Observed license | Integration approach |
|---|---|---|---|
| [chatwoot/chatwoot](https://github.com/chatwoot/chatwoot) | Omnichannel inbox | MIT for content outside designated enterprise/third-party areas | Optional authenticated Chatwoot HTTP adapter for conversation messages |
| [evolution-foundation/evolution-api](https://github.com/evolution-foundation/evolution-api) | WhatsApp gateway | Apache 2.0 with additional notice/commercial-license conditions | Legacy optional adapter; official WhatsApp Cloud API is preferred. Required administrator notice is documented. |
| [n8n-io/n8n](https://github.com/n8n-io/n8n) | Workflow automation | Sustainable Use License with enterprise and third-party exceptions | Optional webhook URL adapter only; no n8n source code is redistributed. Review fair-code terms before self-hosting. |
| [pipecat-ai/pipecat](https://github.com/pipecat-ai/pipecat) | Real-time voice AI | BSD-2-Clause | Not embedded. A complete Pipecat media pipeline requires telephony transport configuration; this limitation is explicit. |
| [livekit/agents](https://github.com/livekit/agents) | Voice agents and real-time communication | Apache-2.0 | Secure LiveKit room-token service and telephony adapter structure |
| [langchain-ai/langgraph](https://github.com/langchain-ai/langgraph) | Multi-agent orchestration | MIT | Installed and used for retrieve/generate agent graphs |
| [twentyhq/twenty](https://github.com/twentyhq/twenty) | CRM and sales pipeline | Mostly AGPLv3 with enterprise and MIT exceptions | Native CRM is included; optional Twenty GraphQL adapter requires separate license review |

## Licensing notes

- Evolution API’s license includes an administrator-visible usage-notification condition and possible commercial-license requirements. The integration marketplace identifies the integration so an operator can provide that notice.
- n8n’s Sustainable Use License and enterprise files must be reviewed before deployment. This project does not claim that n8n is MIT or GPL licensed.
- Twenty CRM’s AGPLv3 and exception terms must be reviewed before offering a hosted integration or modified distribution.
- Chatwoot enterprise directories and third-party components have separate terms.
- Pipecat and LiveKit Agents are not copied into the Android APK or backend image.
