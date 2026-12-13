# Vercel preview

Vercel serves the browser player and forwards signaling on `/sign_in`. The browser exchanges WebRTC video, audio, and input with the existing NVCF worker. Unreal and Thaleia's voice services run on that worker. The hosted player supports one visitor at a time with the current GPU deployment.

Stage the project using `backend/deps/nvcf-proxy.tgz` from NVIDIA's NVCF web app scaffold.

```bash
preview_dir="$(bash deploy/vercel/stage.sh /path/to/nvidia-app/backend/deps/nvcf-proxy.tgz)"
cd "$preview_dir"
npm ci
npm run build
```

For local testing, set `NVCF_API_KEY`, `NVCF_FUNCTION_ID`, and `NVCF_FUNCTION_VERSION_ID` in the shell and run `npm run start:local`.

For Vercel, use a protected Preview deployment. Set those three variables for the Preview environment. Use an NGC service key with **Invoke Function** permission scoped to the Lagina function. Verify that anonymous requests to the preview and to `/sign_in` require authorization before enabling live access.

The signaling connection has a five-minute Vercel Function lifetime under the current configuration. If the stream ends, **Reconnect** starts a fresh session through the browser player.
