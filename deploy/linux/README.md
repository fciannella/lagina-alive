# Lagina Linux renderer

Install Unreal's Third Person templates and feature packs with your engine. On
a fresh source checkout, `package-lagina-linux.sh` copies the template content
from your Unreal installation and generates the project's base materials. It
builds the Pipecat libraries and Unreal targets, cooks the game, and stages the
Lagina JSON files. The build uses the procedural sanctuary and template
characters and can use local Lagina art when present.

On a Linux x86-64 build host with Epic's Unreal Engine 5.8.4 Linux installation, its native toolchain, CMake, Ninja, Python 3, and rsync:

```bash
export UE_ROOT=/path/to/UE_5.8.4
export PIPECAT_CLIENT_CXX=/path/to/pipecat-client-cxx
./Scripts/package-lagina-linux.sh
docker build --platform linux/amd64 -t lagina-linux:ue5.8.4 Saved/LaginaLinux
```

The local Mac build used Pipecat client revision `eab6fb2e1777dd18b07b3cfa59499b018ffea82c`. Supply an output path as the first argument to keep multiple packages. `LAGINA_BUILD_JOBS` sets the maximum number of parallel compilation actions and defaults to 12. On a failed build, the script reports the build directory so the cook logs can be inspected.

To run one renderer on a Linux NVIDIA GPU with NVIDIA Container Toolkit and a driver that supports Unreal's Vulkan SM6 profile:

```bash
docker run --rm --runtime=nvidia --gpus device=0 \
    -p 127.0.0.1:8080:8080 lagina-linux:ue5.8.4
```

If the GPU is visible to `nvidia-smi` inside the container but Vulkan detects no devices, check that the NVIDIA Vulkan ICD and the GPU's matching `/dev/dri` card and render nodes are visible inside the container. The `/dev/dri/by-path` symlinks on the host map those nodes to the PCI bus ID reported by `nvidia-smi`. Pass the matching nodes with `--device` and their group IDs with `--group-add` when the runtime does not expose them automatically.

Open `http://127.0.0.1:8080` on the GPU host to check the player. Focus the video, use WASD and the mouse, and press **2** to walk to the temple. The default render is 1280×720. `LAGINA_WIDTH` and `LAGINA_HEIGHT` set the render size. A remote browser needs an ICE media route in addition to the HTTP and WebSocket signaling connection. To supply ICE servers, mount a Pixel Streaming `peer_options` JSON file and set `LAGINA_PEER_OPTIONS_FILE` to its path in the container.

## NVCF browser streaming

Build the NVCF image from the same Linux package. The overlay uses NVIDIA ovstream to encode the Unreal back buffer and passes browser keyboard and mouse events to the local Unreal player. It includes the NVIDIA Vulkan driver manifest used by the USD Explorer smoke test and loads the driver libraries from the GPU host. The NVCF launcher disables Unreal's Pixel Streaming and NVCodecs plugins so CUDA initializes in the encoder process, where the NVIDIA driver can load its own OpenSSL. The default stream is 1280×720 at up to 30 fps.

```bash
docker build --platform linux/amd64 \
    --build-arg LAGINA_BASE_IMAGE=lagina-linux:ue5.8.4 \
    -t lagina-nvcf:ue5.8.4 Saved/LaginaLinux/nvcf
```

Push the overlay to a registry accessible from NVCF. Register a private `STREAMING` function with `apiBodyFormat` set to `CUSTOM`, inference port `49100` and path `/sign_in`. Use HTTP health checks on port `8011` at `/v1/streaming/ready`, with status code 200. Deploy one streaming-optimized L40S worker and use the NVIDIA WebRTC client with a proxy that keeps the NVCF credentials on the server. Request the configured stream dimensions and set `newSession: false` so the gateway allocates the session when the WebSocket opens.

For Thaleia's guide, set `OPENROUTER_API_KEY` as a private function secret. Set
`LAGINA_STT_PROVIDER` and `LAGINA_TTS_PROVIDER` in the container environment
and add the keys for any [selected speech providers](../../docs/lagina/GUIDED-TOUR.md#speech-providers)
as private function secrets. The container reads the NVCF secret mount at
`/var/secrets/secrets.json` and starts Pipecat on loopback. With a local Docker
run, you can pass the same values through the container environment. The launcher
supports keyboard and mouse exploration when the guide service is unavailable.

Copy the two modules from `deploy/linux/browser/` into the NVIDIA WebRTC player source. Set `audioElementId` to its incoming audio element, call `LaginaVoice.requestStatus()` when the stream starts, forward custom events to `LaginaVoice.onMessage()`, and call `LaginaVoice.stop()` when the stream closes. The button turns on playback and asks the browser for microphone access. To begin, say “Start the guided tour” or focus the scene and press **T**.

[Epic Pixel Streaming Infrastructure](https://github.com/EpicGames/PixelStreamingInfrastructure/tree/UE5.8) · [NVIDIA ovstream](https://github.com/NVIDIA-Omniverse/ovstream) · [NVCF low-latency streaming](https://docs.nvidia.com/nvcf/overview/streaming-functions)
