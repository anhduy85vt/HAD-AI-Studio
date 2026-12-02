HAD AI Studio V3.2

OVERVIEW
- Desktop Tkinter app + Flask mobile web UI.
- ComfyUI backend at http://127.0.0.1:8188.
- Shared character profiles are stored under character_profiles on the PC. Desktop and iPhone use the same files when Mobile runs on that PC.
- Character profiles support Face / Body / Style LoRA roles, enable flags, strengths, trigger words, schema upgrades, and version history.
- Every generated PNG should have a sibling JSON file containing settings and the ComfyUI workflow. The gallery can restore settings from that JSON.

START
1. Start ComfyUI first.
2. Run START.bat for Desktop.
3. Run START_MOBILE.bat for iPhone access. Keep the PC awake and connected to the network.
4. The mobile password is printed in the PC console on startup. Set HAD_PASSWORD before launch if you want a fixed password.
5. Do not expose port 7860 directly to the public Internet. Use your existing trusted private network / Tailscale connection.

CHARACTER PROFILES
- Desktop and Mobile share character_profiles/profiles.
- Older files in mobile_profiles are imported into the shared store when Mobile lists profiles.
- Overwriting a profile creates a snapshot in character_profiles/versions.
- References and user-specific profile data stay local and are excluded from Git.

VRAM
- For a 6 GB RTX 4050, start with moderate latent sizes such as 768x1024 or 832x1216, batch size 1, and avoid running Desktop and Mobile generations simultaneously.
- 4K output should use a supported upscale workflow after base generation; do not start with a native 4K latent.
- FaceDetailer, IPAdapter and upscale nodes require their corresponding ComfyUI custom nodes and model files.

DATA / PRIVACY
- settings.json, studio.log, outputs, uploads, character profiles, model weights, and checkpoints are local-only and ignored by Git.
- Never commit API keys, passwords, private face references, or personal profile data.

VALIDATION
- GitHub Actions performs Python syntax compilation and Mobile JavaScript syntax checks.
- This does not replace a real ComfyUI generation test or iPhone connectivity test on the PC.
