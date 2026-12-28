# MANUS_BUILD_INSTRUCTIONS

Use this file to import the project and build an Android APK. The backend is not embedded in the APK and must be deployed separately.

## 1. Prerequisites

- Node.js 22 and npm
- Android Studio with Android SDK 35
- Java 17
- A reachable HTTPS deployment of the FastAPI backend, PostgreSQL, and Redis
- For push notifications only: a Firebase project and its Android `google-services.json`

The repository already contains the Capacitor Android project, Gradle wrapper, launcher icons, splash resources, and web assets configuration.

## 2. Deploy the backend first

1. Copy `.env.example` to `.env` on the backend host.
2. Replace `APP_SECRET_KEY`, `ENCRYPTION_KEY`, database credentials, and all provider placeholders you intend to use.
3. Set `APP_ENV=production`.
4. Set `WEB_ORIGINS` to include the public web origin and `https://localhost` for the Capacitor WebView.
5. Deploy with `docker compose up --build`, or run the API, Celery worker, PostgreSQL, and Redis as independent services.
6. Confirm `GET /api/health` returns `{"status":"ok","database":"connected"}` over HTTPS.

Do not use an HTTP backend URL in a production APK. Do not place API keys in the Android application.

## 3. Build the mobile client

From the extracted project root:

```bash
cd ai-business-operating-system
npm ci
export VITE_API_BASE_URL='https://api.your-domain.com'
npm test
npm run build
npx cap sync android
npx capacitor-assets generate --android
```

`VITE_API_BASE_URL` must not include `/api`; the client appends `/api` itself. For example, use `https://api.your-domain.com`, not `https://api.your-domain.com/api`.

Alternatively, create `apps/web/.env` with:

```text
VITE_API_BASE_URL=https://api.your-domain.com
```

## Login or connection troubleshooting

If the app shows `Unexpected token '<'`, `HTML instead of JSON`, or a similar error, the request reached a web page instead of the API. Set `VITE_API_BASE_URL` to the API origin only, rebuild the web assets, and run `npx cap sync android` again. Confirm `GET /api/health` returns JSON over HTTPS. For web deployments, also confirm the Nginx `/api/` reverse proxy is enabled.

## 4. Build the APK

Open `android/` in Android Studio and run the debug build, or use the included Gradle wrapper:

```bash
cd android
./gradlew :app:assembleDebug
```

The debug APK is written to:

```text
android/app/build/outputs/apk/debug/app-debug.apk
```

For a release build, configure a private signing key and run `./gradlew :app:assembleRelease`. Do not commit signing keys or keystore passwords.

## 5. Push notifications

In-app notifications are already functional. To enable Android push notifications:

1. Create a Firebase Android app with package name `com.avisapps.bios`.
2. Download its `google-services.json` to `android/app/google-services.json`.
3. Rebuild the Android project.
4. Register a push provider on the backend and send notifications through that provider. No Firebase credentials are included in this project.

The manifest already requests `POST_NOTIFICATIONS`; Android 13+ also requires the user to grant notification permission at runtime.

## 6. Voice and microphone

The manifest requests `RECORD_AUDIO` and `MODIFY_AUDIO_SETTINGS`. Outgoing PSTN calls are placed by the backend telephony adapter and require Twilio-compatible credentials. LiveKit tokens require `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET` on the backend. A complete real-time AI voice pipeline additionally requires a telephony media-stream/TwiML configuration and a Pipecat or LiveKit Agents voice worker; no call is simulated when these services are absent.

## 7. Validation before distribution

- Confirm the APK installs on a physical Android device.
- Confirm the device can reach the HTTPS API and that login succeeds.
- Test dark/light themes, touch navigation, inbox drafts, CRM editing, and workflow creation.
- Test microphone permission only after configuring a real voice worker.
- Confirm no provider secret is present in the APK or web bundle.
- Test push notifications only after adding your own Firebase configuration.
