# AWY frontend

Use Node.js 22 or 24. Run `npm ci` and `npm run dev` from this directory. The local client uses FastAPI on port 8000. Open `/assistant` for calls or `/staff` for dealership operations.

## Deploy on Vercel

The Next.js site runs on Vercel. Browsers connect directly to FastAPI over HTTPS and WSS. Live calls need a persistent WebSocket server. The existing repository [Dockerfile](../Dockerfile) packages that server separately.

1. Deploy the backend from the repository root to a WebSocket-capable container host. Route HTTPS and WebSocket upgrades to port 8000. Set the following backend environment variables, replacing the example domains and credentials.

   ```dotenv
   APP_ENV=production
   SECRET_KEY=<unique-random-secret>
   DATABASE_URL=postgresql+asyncpg://user:password@host:5432/awy
   ALLOWED_ORIGINS=https://your-project.vercel.app
   TTS_PROVIDER=elevenlabs
   ELEVENLABS_API_KEY=<server-only-key>
   ELEVENLABS_VOICE_ID=<custom-voice-id>
   ELEVENLABS_VOICE_NAME="Surya + British"
   ELEVENLABS_MODEL_ID=eleven_multilingual_v2
   ```

   Run `alembic upgrade head` as a release step against the production database before starting the API. Check `/api/v1/health/ready`. Voice verification requires voice read access and synthesis requires available API key credits. Keep Gemini, search and ElevenLabs credentials on the backend. Protect paid endpoints with access controls and usage limits before opening the service to the public.

2. In Vercel import `sreeram0343/awy`, select the **Next.js** preset, set **Root Directory** to `frontend` and **Production Branch** to `main`. Leave the output directory at the framework default. The included vercel.json uses `npm ci` and `npm run build`.

3. Set `NEXT_PUBLIC_API_URL=https://api.example.com` to your actual backend origin in Vercel. Set it separately for Production and any Preview environments. Redeploy after changing this build-time variable. The client adds `/api/v1` and uses the same host for secure voice streaming.

4. Confirm the deployed site's exact HTTPS origin is in the backend's `ALLOWED_ORIGINS`. Use comma-separated origins without trailing slashes for additional custom or preview domains. Restart the backend after changes. Avoid wildcard access to unrelated Vercel projects.

5. Test `/assistant` in Chrome. Type “SUV”, then select **Talk to AWY**, allow microphone access and answer the budget question. Confirm the conversation continues, the WebSocket upgrades at `/api/v1/voice/stream/{session_id}` and audio plays. Check `/staff` with an authorized account.

For local checks run `npm run lint`, `npx tsc --noEmit` and `npm run build`. See [environment setup](../docs/ENV_SETUP.md) for backend configuration.
