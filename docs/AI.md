# Local AI on the integrated GPU

The BC‑250's 16 GB of shared GDDR6 makes it a surprisingly capable local‑LLM box. SkillFishOS runs **Unsloth Studio** accelerated in **Vulkan** on the integrated GPU, controlled from the **AI** section of the Control Center — and mirrored in the Remote Manager — so it gives the GPU back when you want to game.

## Why Vulkan, not ROCm

ROCm **does not support `GFX1013`** (no rocBLAS/Tensile), and forcing `HSA_OVERRIDE_GFX_VERSION` is unsafe (ISA mismatch → silent errors/crashes). The right path is **llama.cpp on the RADV Vulkan backend**, which is exactly what Unsloth Studio ships.

Measured on the board with Qwen3‑1.7B Q4_K_M:

| | CPU only | GPU over Vulkan | |
|---|---:|---:|---|
| Generation | 41.5 tok/s | **210.7 tok/s** | **5.1×** |
| Prompt processing | 9.2 tok/s | **157.2 tok/s** | **17×** |

`UNSLOTH_FORCE_VULKAN=1` has to be set **before the installer runs**: it selects which llama.cpp bundle gets downloaded and cannot be changed at launch time.

## Memory tuning (critical)

By default TTM caps GPU‑addressable memory. SkillFishOS raises it on the kernel cmdline:

```
ttm.pages_limit=3538944 ttm.page_pool_size=3538944   # GTT ceiling: 4 KiB pages, so 3538944 = 13.5 GiB
```

With this, Vulkan sees **~13 GiB** (UMA VRAM + GTT) instead of just the VRAM split — enough to fit large models entirely on the GPU. All memory is the same GDDR6, so GTT runs at VRAM speed (no PCIe hop).

## The engine

`skillfish-unsloth.service` runs Unsloth Studio on `127.0.0.1:8888`. One native service provides **both** the chat UI and an **OpenAI‑compatible API**; it listens on loopback only, and remote access goes through the dashboard's PAM‑authenticated reverse proxy at `/unsloth`.

Models are **GGUF files pulled straight from Hugging Face** through Studio's own interface, rather than from a curated registry — a far wider choice of models and quantisations, including the builds the Unsloth team publishes themselves. On this board, keeping weights under ~11 GB leaves room for everything else.

The venv is built against **uv's bundled Python**, deliberately: an earlier install pointed at the system `python3.13`, and an `apt autoremove` that swept up the now‑orphaned interpreter left the service crash‑looping with `exec: .../bin/unsloth: not found` — the binary was there, the interpreter was not.

### AI mode: the board without a desktop

`skillfish-ai-mode on` closes the desktop and leaves its memory to the models; `skillfish-ai-mode off` brings it back. While it is on, the screen shows the address of the board, the name of the model in use in large letters, the tokens per second (now and on average, read from the engine) and `nvtop` underneath. The name follows the model: load another one and it changes by itself.

The engines need the GPU's groups (`render`, `video`). In the desktop the session gives access to the user, in AI mode nobody does: before 26.12.7 an installation whose user was not in `render` ran the models on the CPU without saying so. Measured on the board with Qwen3.8‑2B Q4: 32 tok/s on the CPU, 171 on the GPU. The services now ask for those groups themselves.

#### The engine alone

With the level *Engine only*, AI mode also stops Unsloth Studio and runs `llama-server` by itself on the same port, with the same key: about 450 MB more for the model. Four things can be set, in the Control Center and in the Remote Manager:

- **Model**: any GGUF on the disk.
- **Context**: from 8k to 128k, or *as much as fits*, which leaves 3 GB free for the system. Coding tools want 32k or more.
- **Faster when it edits code**: for models that carry an MTP head (Qwen3.8 does). The model guesses the next words and keeps the right ones. It pays when the answer repeats most of what you gave it; writing something new is slower, code included (166 tok/s instead of 187).
- **Remember on the SSD what it has already read**: shown only when the installed engine can do it (llama.cpp from the end of December 2026). A long text or a project comes back without being read again, even after a restart. It is off by default because the conversations stay on the disk as they are, in `~/.cache/skillfish/ai-prompts`, a folder only your user can open. It takes at most 16 GB, saves nothing when less than 20 GB would stay free, and turning it off deletes everything. llama.cpp calls this function experimental.

The next word is chosen on the GPU when the engine can do it. Measured on the BC‑250 with Qwen3.8‑2B Q4, tokens per second:

| | Story | Rewriting code |
|---|---:|---:|
| Before | 170 | 170 |
| Sampling on the GPU | **191** | 190 |
| …and *Faster when it edits code* | 134 | **261** |

The bigger the model, the less the choice of the word weighs: a 4B at Q8 goes from 72 to 74.

Batch size, number of threads and a shorter prompt cache were measured too and change nothing worth having.

#### The memory of the conversation

What the model remembers of the conversation (the KV cache) is kept at 8 bits instead of 16, both in Unsloth Studio and in the engine alone. It takes half the memory, so twice the context fits, and on the BC‑250 a long prompt is read much faster. Measured with Qwen3‑4B Q8 and a prompt of 6,100 tokens:

| KV cache | Reads the prompt | Writes | GPU memory, 8k context |
|---|---:|---:|---:|
| 16 bit | 212 tok/s | 74 tok/s | 5,767 MB |
| **8 bit** | **734 tok/s** | 72 tok/s | 5,256 MB |

A 2B at Q4 already read at 1,700 tok/s and stays there: for it the gain is only the memory.

The engine is also told to keep at most 1 GB of past conversations in RAM (its own default is 8 GB, and here RAM and video memory are the same chip). In Studio the values come from `/usr/local/bin/skillfish-unsloth`: to change one, write it in `/etc/default/skillfish-unsloth`, for example `LLAMA_ARG_CACHE_TYPE_K=f16` and `LLAMA_ARG_CACHE_TYPE_V=f16`, and restart the service. The type chosen in Studio for a single model wins over both.

The 8-bit memory works on blocks of 32 numbers, so a few models cannot use it (Phi-2, for one). The engine alone sees it by itself and goes back to 16 bits. To choose by hand: `sudo skillfish-llama imposta kv=f16` (`kv=` goes back to automatic). In the same way `contesto=40960` sets a context that is not in the list of the Control Center.

Without an API key the engine answers only from the board itself. Create the key once in the AI section and it is open to the local network.

### Superseded: the Ollama + OpenWebUI stack

Earlier releases ran Ollama (`:11434`) plus OpenWebUI (`:8080`) as a docker-compose
stack with a custom Vulkan image, managed through Dockge.

As of 26.06.3 none of that is here any more. The Remote Manager and the Control
Center's AI section drive only Unsloth: every `docker compose` and `docker exec ollama` path was removed, and
Docker itself was uninstalled — it was running exactly one container, Dockge, whose
stack directory was empty once the AI moved to a native service. That is a daemon at
every boot, a bridge, iptables rules and a container-management panel listening on
`0.0.0.0:5001`, all for nothing.

An existing installation that still has Docker keeps its Ollama containers running;
they simply are not managed from our tools any more. New installations start with
Unsloth and nothing else.

## The AI section of the Control Center

Since 26.09.3, Unsloth Studio is managed from the **AI** section of the SkillFishOS
Control Center (`skillfish-control-center`, or the old `skillfish-ai-panel`
command, which now just opens this section). The same controls are mirrored in
the Remote Manager's *AI* card. This is how "AI now, games later" stays a
one‑click decision — AI and games should not share the GPU.

- **Engine**: on/off, and "at boot".
- **Version**: the installed Unsloth version, an update check, and a one‑click
  **Update** that reruns the official installer
  (`https://unsloth.ai/install.sh`, with `UNSLOTH_FORCE_VULKAN=1`) through
  `skillfish-unsloth-update`, in the user's home — never `/root`.
- **First sign‑in**: Unsloth generates a random initial password at install
  and shuts itself down after an hour if it isn't changed. The window lets
  the user pick the Studio password and creates the API key in the same
  step.
- **API key**: created from the Studio password, or pasted in. It is shared
  with the Remote Manager at `/etc/skillfish/unsloth.key` (root, mode 0600);
  the window keeps its own copy at `~/.config/skillfish/unsloth.key`.
- **Models**: what's on disk, with quantization and size; download GGUFs
  from the Hugging Face Hub by repository id (e.g. `unsloth/Qwen3-4B-GGUF`),
  with the available variants and their sizes listed.
- **Quick chat**: a small chat over the OpenAI‑compatible API
  (`http://127.0.0.1:8888/v1`) with measured tokens per second — for the
  full chat, Chat with Files (RAG), the Hub page, parallel chats and Deep
  Research, use Studio's own UI at `http://localhost:8888`.
- **Memory**: VRAM, GTT, RAM, swap and the model budget, plus a GTT limit
  slider — the kernel parameter `ttm.pages_limit`, applied after a reboot.
- **Network**: "reachable from the local network" sets `UNSLOTH_BIND=0.0.0.0`
  and `UNSLOTH_PARALLEL=<slots>` in `/etc/default/skillfish-unsloth`, read by
  `skillfish-unsloth.service`. Studio keeps its own login regardless.

See [OPTIMIZATIONS.md §5](OPTIMIZATIONS.md#5-memory-split--vram-uma--gtt) for the memory split details.
