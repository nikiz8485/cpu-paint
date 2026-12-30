"""Command line interface."""
import argparse
import os
import platform
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from . import __version__
from .catalog import DEFAULT, MODELS
from .store import PaintError, engine_dir, home, install_engine, install_model, missing, model_path

MAX_SIDE = 1536


def parse_size(text):
    try:
        width, height = (int(part) for part in text.lower().split("x"))
    except ValueError:
        raise argparse.ArgumentTypeError("use WIDTHxHEIGHT, for example 512x512") from None
    for side in (width, height):
        if side % 64 or not 256 <= side <= MAX_SIDE:
            raise argparse.ArgumentTypeError(f"each side must be a multiple of 64 between 256 and {MAX_SIDE}")
    return width, height


def positive(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return value


def default_threads():
    # Hyper-threads do not help here, so use about one thread per physical core.
    try:
        count = len(os.sched_getaffinity(0))
    except AttributeError:
        count = os.cpu_count() or 1
    return max(1, count // 2) if count > 4 else count


def build_command(model, prompt, output, size, seed, steps, threads, refs=()):
    command = [str(engine_dir() / "sd-cli")]
    for option, item in model["files"].items():
        command += [option, str(model_path(item))]
    command += ["--cfg-scale", str(model["cfg"]), "--sampling-method", model["sampler"]]
    if model.get("scheduler"):
        command += ["--scheduler", model["scheduler"]]
    command += ["--steps", str(steps), "-W", str(size[0]), "-H", str(size[1])]
    command += ["-s", str(seed), "-t", str(threads)]
    for ref in refs:
        command += ["-r", str(ref)]
    return command + ["-p", prompt, "-o", str(output)]


def cmd_models(_args):
    for name, model in MODELS.items():
        size = sum(item["size"] for item in model["files"].values()) / 1e9
        state = "installed" if missing(model) == 0 else "not installed"
        mark = " (default)" if name == DEFAULT else ""
        print(f"{name}{mark}: {model['title']}, {size:.1f} GB, {model['license']}, {state}")
        print(f"  {model['note']}")
    return 0


def cmd_setup(args):
    model = MODELS[args.model]
    need = missing(model)
    if not need:
        print(f"{args.model} is already installed in {home()}")
        return 0
    home().mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(home()).free < need * 1.1 + 2e8:
        raise PaintError(f"not enough disk space in {home()}: {need / 1e9:.1f} GB needed")
    print(f"Downloading {need / 1e9:.1f} GB to {home()}. Model license: {model['license']}")
    install_engine()
    install_model(model)
    print("Done. Every file matched its pinned SHA-256.")
    return 0


def cmd_make(args):
    model = MODELS[args.model]
    output = Path(args.output)
    if output.suffix.lower() != ".png":
        raise PaintError("the output file must end in .png")
    if not output.resolve().parent.is_dir():
        raise PaintError(f"folder does not exist: {output.resolve().parent}")
    if output.exists() and not args.force:
        raise PaintError(f"{output} already exists (use --force to replace it)")
    if not args.prompt.strip():
        raise PaintError("the prompt is empty")
    if args.ref and not model.get("refs"):
        raise PaintError(f"model {args.model} cannot use reference images, use --model quality")
    for ref in args.ref:
        if not Path(ref).is_file():
            raise PaintError(f"reference image not found: {ref}")
    if missing(model):
        raise PaintError(f"model {args.model} is not installed, run: cpu-paint setup --model {args.model}")
    seed = random.randrange(2**31) if args.seed is None else args.seed
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = os.pathsep.join(filter(None, [str(engine_dir()), env.get("LD_LIBRARY_PATH")]))
    start = time.monotonic()
    with tempfile.TemporaryDirectory(dir=output.resolve().parent, prefix=".cpu-paint-") as temp:
        result = Path(temp) / "out.png"
        command = build_command(
            model, args.prompt, result, args.size, seed, args.steps or model["steps"], args.threads, args.ref
        )
        run = subprocess.run(
            command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, errors="replace",
        )
        if run.returncode or not result.is_file() or not result.stat().st_size:
            tail = "\n".join(run.stdout.replace("\r", "\n").splitlines()[-12:])
            raise PaintError(f"the engine failed with code {run.returncode}:\n{tail}")
        os.replace(result, output)
    seconds = time.monotonic() - start
    print(f"{output}  {args.size[0]}x{args.size[1]}  model={args.model}  seed={seed}  {seconds:.0f}s")
    return 0


def parser():
    top = argparse.ArgumentParser(prog="cpu-paint", description="Generate images locally on the CPU.")
    top.add_argument("--version", action="version", version=f"cpu-paint {__version__}")
    sub = top.add_subparsers(dest="command", required=True)
    sub.add_parser("models", help="list the models").set_defaults(run=cmd_models)
    setup = sub.add_parser("setup", help="download the engine and one model")
    setup.add_argument("--model", choices=MODELS, default=DEFAULT)
    setup.set_defaults(run=cmd_setup)
    make = sub.add_parser("make", help="generate one image")
    make.add_argument("prompt")
    make.add_argument("-o", "--output", required=True, help="target .png file")
    make.add_argument("--model", choices=MODELS, default=DEFAULT)
    make.add_argument("--size", type=parse_size, default=(512, 512), metavar="WxH")
    make.add_argument("--seed", type=int)
    make.add_argument("--steps", type=positive)
    make.add_argument("--threads", type=positive, default=default_threads())
    make.add_argument("--ref", action="append", default=[], metavar="IMAGE", help="image to edit (quality only)")
    make.add_argument("--force", action="store_true", help="replace an existing file")
    make.set_defaults(run=cmd_make)
    return top


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command != "models" and (sys.platform, platform.machine()) != ("linux", "x86_64"):
            raise PaintError("only Linux on x86-64 is supported")
        return args.run(args)
    except (PaintError, OSError) as exc:
        print(f"cpu-paint: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("cpu-paint: cancelled", file=sys.stderr)
        return 130
