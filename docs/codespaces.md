# Stulua in GitHub Codespaces

**English** · [Português](codespaces.pt.md)

Codespaces is the fallback when the local VM does not have enough free RAM.
The default machine has **2 cores and 8 GB of RAM**, which clears Stulua's
1,200 MB per-session guard with room to spare.

GitHub Free includes **120 core-hours/month** (60 real hours on a 2-core
machine) and 15 GB-month of storage. A payment method is not required to
start.

## Open it

1. In `g3stavo73/stulua`, choose **Code → Codespaces → Create codespace on
   main** and keep the default 2-core machine.
2. The `.devcontainer/devcontainer.json` builds the project `Dockerfile` and
   starts its normal entrypoint: supervisor, file server and noVNC.
3. In the VS Code **Ports** tab, open port **6080**. Keep visibility
   **private**; only your GitHub account can reach it.
4. Read the generated VNC password inside the codespace:

   ```bash
   cat ~/.local/share/stulua/web-password.txt
   ```

5. On the Studio screen, use **Login via Browser**. No password goes through
   the repository or chat.

## Honest limits

- No GPU: rendering uses Lavapipe/llvmpipe, same as the local Docker path.
- A codespace stops after about 30 idle minutes but still consumes quota while
  it runs. Stop or delete it when finished.
- The first start downloads Vinegar, Wine and Studio (several GB) and takes a
  while.
- Never make port 6080 public: whoever reaches it controls the logged-in
  Studio.
- This path has **not** been validated end to end in a real codespace yet. The
  image is the same one exercised locally and in CI; the first Codespaces run
  still needs to confirm the runtime.
