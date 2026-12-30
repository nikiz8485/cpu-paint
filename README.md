# cpu-paint

Generate images on a normal Linux computer: no GPU, no account, no API key, no Python packages. It is a small command around [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) and also a Claude Code plugin.

![The same prompt with the models fast, balanced and quality](docs/models.jpg)

The same prompt with `fast` (9 seconds), `balanced` (2 minutes) and `quality` (8.5 minutes) on a laptop CPU:

```
$ cpu-paint make "Photo of a red wooden rowing boat on a calm alpine lake at sunrise, mist over the water, mountains in the background, natural light, 35mm photograph" -o fast.png --seed 7
fast.png  512x512  model=fast  seed=7  9s
```

## Why

Most image tools for coding agents need a paid API or a running ComfyUI with a GPU. If you have a GPU, use those: they are faster and more capable. cpu-paint is for machines without one. It picks models that finish in a useful time on a CPU, downloads them at a pinned revision, checks the SHA-256 of every file, and uses one thread per physical core. On the test laptop, `fast` took 21 seconds with 10 threads and 12 seconds with 6.

## Install

Needs Linux on x86-64, Python 3.10 or newer, glibc 2.38 or newer (for example Ubuntu 24.04) and `libgomp1`. WSL2 works.

```
pipx install git+https://github.com/nikiz8485/cpu-paint@v0.1.0
cpu-paint setup
```

As a Claude Code plugin:

```
/plugin marketplace add nikiz8485/cpu-paint
/plugin install cpu-paint@cpu-paint
```

The skill asks before it downloads a model.

## Usage

```
cpu-paint models                               list models, sizes and licenses
cpu-paint setup [--model NAME]                 download the engine and one model
cpu-paint make PROMPT -o FILE.png [options]
    --model NAME      fast (default), balanced or quality
    --size WxH        multiples of 64, 256 to 1536 per side (default 512x512)
    --seed N          same seed and settings, same image
    --ref IMAGE       edit an existing image (quality only)
    --steps N, --threads N, --force
```

Write prompts in English. An existing file is only replaced with `--force`.

## Models

Measured with one 512x512 image on an Intel i7-1255U laptop in WSL2, including loading:

| name | model | download | time | license |
| --- | --- | --- | --- | --- |
| `fast` | SDXS 512 tiny | 0.7 GB | 9 to 13 s | openrail++ |
| `balanced` | DreamShaper 8 LCM | 2.1 GB | 128 s | creativeml-openrail-m |
| `quality` | FLUX.2 klein 4B, Q4 | 5.2 GB | 509 s | Apache-2.0 |

The engine adds 35 MB. The models are not part of this repository. They are downloaded from Hugging Face and have their own licenses, and the two OpenRAIL licenses contain use restrictions.

Files are stored in `~/.local/share/cpu-paint` (or `CPU_PAINT_HOME`). Delete that folder to remove everything. Prompts and images never leave the machine; only `setup` uses the network.

## Limits

- `fast` cannot write text: a sign that should say OPEN came out as "ORE TTOREEE". Hands and faces can be wrong.
- `fast` and `balanced` are trained for about 512x512. Much larger sizes repeat objects.
- Only Linux on x86-64. The engine has other builds, but they are not tested here.
- There is no content filter. You are responsible for what you generate.

## Development

```
PYTHONPATH=src python3 -m unittest discover -s tests
```

CI also downloads the real engine and the `fast` model and generates an image.

MIT license. stable-diffusion.cpp is MIT licensed by its authors.
