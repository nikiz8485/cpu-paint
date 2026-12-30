"""Pinned downloads. Every file has a fixed revision, size and SHA-256."""

HF = "https://huggingface.co/{repo}/resolve/{rev}/{path}"

ENGINE = {
    "version": "master-1352-400a530",
    "url": "https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1352-400a530/"
    "sd-master-400a530-bin-Linux-Ubuntu-24.04-x86_64.zip",
    "sha256": "d4ea6a1a1e3d98ae55efb136ea62c1e86406547896766fc14dd75cc75e9393dd",
    "size": 35499266,
}


def _hf(repo, rev, path, sha256, size):
    return {"url": HF.format(repo=repo, rev=rev, path=path), "name": path, "sha256": sha256, "size": size}


MODELS = {
    "fast": {
        "title": "SDXS 512 tiny (1 step)",
        "license": "openrail++",
        "note": "Seconds per image. Good for landscapes and drafts, weak at hands, faces and text.",
        "cfg": 1.0,
        "steps": 1,
        "sampler": "euler",
        "files": {
            "-m": _hf(
                "concedo/sdxs-512-tinySDdistilled-GGUF",
                "3144d898d61492f8382ffcabec055733fc5b2a0e",
                "sdxs-512-tinySDdistilled_Q8_0.gguf",
                "409ab23582ee074c6b9d5395784fc0741b0599fb9d138686c69087c71678eb6a",
                682847200,
            ),
        },
    },
    "balanced": {
        "title": "DreamShaper 8 LCM (4 steps)",
        "license": "creativeml-openrail-m",
        "note": "More detail than fast, in a slightly stylised look.",
        "cfg": 1.0,
        "steps": 4,
        "sampler": "lcm",
        "files": {
            "-m": _hf(
                "Lykon/dreamshaper-8-lcm",
                "4645d8bc6a8e6b106d21606d63e8460cdad4f1a6",
                "DreamShaper8_LCM.safetensors",
                "a4f3e1526c5dc4fcbe342f5c410d83ae202c7a415fcefcbb92e0f93fcd0a87c3",
                2133804992,
            ),
        },
    },
    "quality": {
        "title": "FLUX.2 klein 4B Q4 (4 steps)",
        "license": "apache-2.0",
        "note": "Best result and can edit images with --ref, but takes minutes. Needs about 6 GB of free RAM.",
        "cfg": 1.0,
        "steps": 4,
        "sampler": "euler",
        "refs": True,
        "files": {
            "--diffusion-model": _hf(
                "leejet/FLUX.2-klein-4B-GGUF",
                "3b1f5a9dc3abb32238b053aeb3d823c30afdacbd",
                "flux-2-klein-4b-Q4_0.gguf",
                "d1023499ef3f2f82ff7c50e6778495195c1b6cc34835741778868428111f9ff4",
                2460378560,
            ),
            "--llm": _hf(
                "unsloth/Qwen3-4B-GGUF",
                "22c9fc8a8c7700b76a1789366280a6a5a1ad1120",
                "Qwen3-4B-Q4_K_M.gguf",
                "f6f851777709861056efcdad3af01da38b31223a3ba26e61a4f8bf3a2195813a",
                2497281312,
            ),
            "--vae": _hf(
                "black-forest-labs/FLUX.2-small-decoder",
                "a3efc24f613ef42d9428af62fdbd6f5fd8856c4a",
                "full_encoder_small_decoder.safetensors",
                "ea4273f02d1fafbf8e1d1c2cf6018ed8748652eb0bf34f2dd91171f16f15ab62",
                249519092,
            ),
        },
    },
}
DEFAULT = "fast"
