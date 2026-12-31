#!/usr/bin/env python3
"""Regenerate every local-model list from llama-swap's config.

llama-swap owns which local models exist, what they are called and how they are
served. A model reaches opencode (and so Tailscode) and omp only when its
llama-swap entry carries a `metadata.agent` block, so adding a model is one edit
there followed by this script, and a deleted model cannot linger in a picker.

Per model, llama-swap holds:
  name         the codename shown in every picker, in gpulens and in llama-swap's
               own UI, so every entry has one, in a picker or not: one or two
               words, at most 16 characters, Title Case, taken from the
               descriptor (Bolt, Super, Pennyroyal). Engine, quant and context
               never go in it.
  description  the full descriptor, `Family · [Uncensored ·] Engine · Quant
               · Speculation · Context`, Family being the model's name as its
               author wrote it (the hf_id repo name without GGUF/NVFP4/MLX). blackwall's models.toml `name` repeats it.
  metadata.agent
    style        qwen | muse | nemotron | gptoss | flint, picks the thinking variants
    opencode_id  the id opencode pins in sessions, when it differs from the id
    opencode     false keeps the model out of opencode
    context      overrides the window read from the launch command
    vision       false for a text-only model
    main         true on exactly one model: the machine's main local model. It
                 becomes omp's default and smol role, its compaction threshold,
                 delegate's local tier and the model field of qbt-sorter, nouto,
                 nalka, rounds, shotcaller, unrager and crucible-server;
                 llama-keepwarm also reads this flag
    efforts      omp effort levels, [] for none; "none" here means the timer
                 can switch thinking off and is implied by requiresEffort, so
                 omp's schema never sees it. ["none"] alone is a model that
                 never thinks (Qwen4 Instant): both pickers list it without
                 reasoning, so neither sends an effort its template refuses,
                 and its server has to default thinking off itself
                 (`--reasoning off` or enable_thinking false in
                 `--chat-template-kwargs` / LLAMA_ARG_CHAT_TEMPLATE_KWARGS)

Before writing, every model's real chat template (GGUF metadata, a model folder's
chat_template.jinja / tokenizer_config.json, or `metadata.agent.template`) is
rendered with each effort omp can send it; a level the template raises on stops
the run, since it would answer every turn with a 500. Models whose template could
not be found are named on stderr as unchecked.

A level a template refuses reaches it under another name through blackwall's
models.toml `effort_aliases` (Qwen4 Think: medium runs high), the one place that
says so; omp gets it as `thinking.effortMap`, so a client asking for medium, as
Tailscode does by default, runs the alias instead of an error.

The engine a descriptor names (llama.cpp, vLLM, SGLang) is also the opencode
provider the model is listed under, because llama-swap fronts several engines on
one port and a row has to say which one runs it: `llama-server` for llama.cpp and
vLLM, `sglang` for SGLang. omp reaches llama-swap directly, so it has one provider
whatever the engine.

Run with --check to see what would change without writing.
"""
import argparse
import difflib
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import yaml
from jinja2 import TemplateError, nodes
from jinja2.ext import Extension, loopcontrols
from jinja2.sandbox import ImmutableSandboxedEnvironment

LLAMA_SWAP = Path.home() / ".config/llama-swap/config.yaml"
OPENCODE_LOCAL = Path.home() / ".config/opencode/opencode.local.json"
OPENCODE_SHARED = Path.home() / ".config/opencode/opencode.json"
OMP_MODELS = Path.home() / ".omp/agent/models.yml"
OMP_CONFIG = Path.home() / ".omp/agent/config.yml"
DELEGATE_CONFIG = Path.home() / "claudeconfig/delegate/config.yml"
QBT_SORTER_CONFIG = Path.home() / ".config/qbt-sorter/taxonomy.toml"
NOUTO_CONFIG = Path.home() / ".config/nouto/selection.toml"
NALKA_CONFIG = Path.home() / ".config/nalka/config.toml"
KAIKU_CONFIG = Path.home() / ".config/kaiku/config.toml"
ROUNDS_CONFIG = Path.home() / ".config/rounds/config.toml"
SHOTCALLER_CONFIG = Path.home() / ".config/shotcaller/shotcaller.toml"
SHOTCALLER_DEV_CONFIG = Path.home() / ".config/shotcaller/dev.toml"
UNRAGER_CONFIG = Path.home() / ".config/unrager/filter.toml"
CRUCIBLE_SERVER_CONFIG = Path.home() / ".config/crucible-server/config.toml"
BLACKWALL_MODELS = Path.home() / ".config/blackwall/models.toml"
PROVIDER = "llama-server"
OMP_PROVIDER = "llama-swap"
BASE_URL = "http://localhost:8081/v1"

# A model is served by whichever engine its descriptor names, and the engine is what the picker
# has to say under the row: llama-swap fronts several of them on one port, so one provider block
# for all of them labelled an SGLang model "llama.cpp". Keys are the descriptor's engine word.
ENGINE_PROVIDERS = {
    "llama.cpp": ("llama-server", "Llama Server (local)"),
    "vLLM": ("llama-server", "Llama Server (local)"),
    "SGLang": ("sglang", "SGLang (local)"),
    "qwengine": ("llama-server", "Llama Server (local)"),
}
OWNED_PROVIDERS = {provider_id for provider_id, _ in ENGINE_PROVIDERS.values()}
NAME_LIMIT = 16

QWEN_BUDGET = {
    "reasoning_budget_tokens": 4096,
    "reasoning_budget_message": (
        "\n\nI have planned enough. I will now stop thinking and take the next "
        "concrete action using a tool.\n"
    ),
}
NEMOTRON_SAMPLING = {"temperature": 1.0, "top_p": 0.95}
MUSE_SAMPLING = {"temperature": 1.0, "top_p": 0.95, "top_k": 64}


def _qwen_variants() -> dict:
    think = {
        "chat_template_kwargs": {"enable_thinking": True},
        "temperature": 0.6,
        "top_p": 0.95,
        "top_k": 20,
        "min_p": 0.0,
    }
    nothink = {
        "chat_template_kwargs": {"enable_thinking": False},
        "temperature": 0.7,
        "top_p": 0.8,
        "top_k": 20,
        "min_p": 0.0,
    }
    return {"think": think, "nothink": nothink}


def _muse_variants() -> dict:
    return {
        level: {"chat_template_kwargs": {"reasoning_strength": level}, **MUSE_SAMPLING}
        for level in ("low", "medium", "high", "xhigh")
    }


def _nemotron_variants() -> dict:
    return {
        "think": {"chat_template_kwargs": {"enable_thinking": True}, **NEMOTRON_SAMPLING},
        "fast": {
            "chat_template_kwargs": {"enable_thinking": True, "medium_effort": True},
            **NEMOTRON_SAMPLING,
        },
        "nothink": {"chat_template_kwargs": {"enable_thinking": False}, **NEMOTRON_SAMPLING},
    }


def _no_variants() -> dict:
    return {}


OMP_EFFORTS = ("minimal", "low", "medium", "high", "xhigh", "max")

STYLES = {
    "qwen": {
        "variants": _qwen_variants,
        "efforts": ["low", "medium", "xhigh"],
        "output": 32768,
        "format": "qwen-chat-template",
        "qwen_effort": True,
        "llama_cpp_budget": True,
        "tokenizer": "qwen3",
    },
    "muse": {
        "variants": _muse_variants,
        "efforts": ["low", "medium", "high", "xhigh"],
        "output": 32768,
        "format": "qwen-chat-template",
        "qwen_effort": True,
    },
    "nemotron": {
        "variants": _nemotron_variants,
        "efforts": [],
        "output": 65536,
        "format": "qwen-chat-template",
        "qwen_effort": False,
    },
    "gptoss": {
        "variants": _no_variants,
        "efforts": ["minimal", "low", "medium", "high"],
        "output": 32768,
        "format": "openai",
        "qwen_effort": False,
    },
    "flint": {
        "variants": _no_variants,
        "efforts": [],
        "output": 65536,
        "format": "openai",
        "qwen_effort": False,
    },
}


def _context_length(cmd: str) -> int:
    """Read the served context window out of a llama-swap launch command.

    A command that only names a launcher script has its context buried inside
    that script, so fall back to reading whatever shell file the command runs.
    """
    for text in [cmd, *_launcher_sources(cmd)]:
        match = re.search(r"--(?:ctx-size|context-length|max-model-len)[= ]+\"?\$?\{?(\d+)", text)
        if match:
            return int(match.group(1))
        match = re.search(r"^CONTEXT_LENGTH=(\d+)", text, re.M)
        if match:
            return int(match.group(1))
    return 131072


def _launcher_sources(cmd: str) -> list[str]:
    """Contents of every readable shell script the launch command invokes."""
    sources = []
    for token in cmd.split():
        path = Path(token)
        if path.suffix == ".sh" and path.is_file():
            sources.append(path.read_text())
    return sources


def _is_codename(name: str) -> bool:
    words = name.split()
    return (
        1 <= len(words) <= 2
        and len(name) <= NAME_LIMIT
        and "·" not in name
        and not any(word[0].islower() for word in words)
    )


def _check_name(model_id: str, name: str) -> None:
    """Refuse a picker name that breaks the codename rule."""
    if not _is_codename(name):
        raise SystemExit(
            f"{model_id}: name {name!r} must be a one or two word Title Case codename of at most "
            f"{NAME_LIMIT} characters; put the full descriptor in `description`"
        )


def _naming_warnings(config_path: Path) -> list[str]:
    """Codename problems in every llama-swap entry, including those outside the pickers, which gpulens and llama-swap's UI still show."""
    config = yaml.safe_load(config_path.read_text())
    warnings = []
    names = {}
    for model_id, entry in (config.get("models") or {}).items():
        name = entry.get("name") or ""
        if not _is_codename(name):
            warnings.append(f"{model_id}: name {name!r} is not a one or two word Title Case codename of at most {NAME_LIMIT} characters")
        description = entry.get("description") or ""
        if not description:
            warnings.append(f"{model_id}: missing `description` (the full descriptor)")
        if name in names:
            warnings.append(f"{model_id}: name {name!r} is already used by {names[name]}")
        names.setdefault(name, model_id)
    return warnings


def _infer_style(model_id: str, entry: dict) -> str | None:
    """The style a model id or descriptor names, for an entry that omits `metadata.agent.style`."""
    haystack = f"{model_id} {entry.get('description', '')} {entry.get('cmd', '')}".lower()
    if "muse" in haystack or "glimmer" in haystack:
        return "muse"
    if "nemotron" in haystack:
        return "nemotron"
    if "qwen" in haystack:
        return "qwen"
    if "gpt-oss" in haystack or "gptoss" in haystack:
        return "gptoss"
    if "flint" in haystack:
        return "flint"
    return None


def _discover(config_path: Path) -> dict[str, dict]:
    """Every llama-swap model that opted into the agent pickers, keyed by id."""
    config = yaml.safe_load(config_path.read_text())
    models = {}
    names = {}
    for model_id, entry in (config.get("models") or {}).items():
        agent = (entry.get("metadata") or {}).get("agent")
        if agent is None:
            continue
        style = agent.get("style")
        if style is None:
            style = _infer_style(model_id, entry)
            if style is not None:
                print(f"warning: {model_id}: metadata.agent.style omitted, inferred {style!r}", file=sys.stderr)
        if style not in STYLES:
            raise SystemExit(f"{model_id}: metadata.agent.style must be one of {sorted(STYLES)}")
        name = entry.get("name") or ""
        _check_name(model_id, name)
        if name in names:
            raise SystemExit(f"{model_id}: name {name!r} is already used by {names[name]}")
        names[name] = model_id
        if not entry.get("description"):
            raise SystemExit(f"{model_id}: missing `description` (the full descriptor)")
        cmd = entry.get("cmd", "")
        profile = STYLES[style]
        models[model_id] = {
            "name": name,
            "description": entry["description"],
            "style": profile,
            "llama_cpp": "${llama" in cmd or "llama-server" in cmd,
            "vllm": "vllm" in cmd,
            "opencode": agent.get("opencode", True),
            "opencode_id": agent.get("opencode_id", model_id),
            "context": int(agent.get("context") or _context_length(cmd)),
            "vision": agent.get("vision", True),
            "main": agent.get("main", False) is True,
            "efforts": agent.get("efforts", profile["efforts"]),
            "template_source": _template_source(entry, config.get("macros") or {}, agent.get("template")),
        }
        if _never_thinks(models[model_id]) and not _defaults_thinking_off(entry):
            raise SystemExit(
                f"{model_id}: efforts [\"none\"] lists it without reasoning, so its server must "
                "default thinking off: add `--reasoning off` to its cmd or "
                'LLAMA_ARG_CHAT_TEMPLATE_KWARGS={"enable_thinking":false} to its env'
            )
    mains = [model_id for model_id, meta in models.items() if meta["main"]]
    if len(mains) != 1:
        raise SystemExit(
            f"exactly one agent model must carry metadata.agent.main: true; found {mains or 'none'}"
        )
    return models

def _git(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)


def _dirty_paths(root: Path) -> set[Path]:
    """Tracked files with uncommitted changes under `root`."""
    out = _git("status", "--porcelain", cwd=root).stdout
    dirty = set()
    for line in out.splitlines():
        path = line[3:].split(" -> ")[-1].strip().strip('"')
        dirty.add(root / path)
    return dirty


def _commit_written(written: list[Path], pre_dirty: dict[Path, set[Path]], main_id: str) -> None:
    """Commit written files per repo, never a file dirty before this run."""
    by_root: dict[Path, list[Path]] = {}
    for path in written:
        root = _git("rev-parse", "--show-toplevel", cwd=path.parent)
        if root.returncode != 0:
            continue
        top = Path(root.stdout.strip())
        if path in pre_dirty.get(top, set()):
            print(f"skip commit: {path} was already dirty", file=sys.stderr)
            continue
        by_root.setdefault(top, []).append(path)
    for top, paths in by_root.items():
        for path in paths:
            _git("add", "--", str(path), cwd=top)
        staged = _git("diff", "--cached", "--name-only", cwd=top).stdout.splitlines()
        if not staged or set(staged) != {str(p.relative_to(top)) for p in paths}:
            print(f"skip commit in {top}: staged set is not exactly the written files", file=sys.stderr)
            _git("reset", "--", *(str(p.relative_to(top)) for p in paths), cwd=top)
            continue
        _git("commit", "-m", "Sync local model lists", "--trailer", f"Model: llama-swap/{main_id}", cwd=top)
        print(f"committed {len(paths)} file(s) in {top}")


def _expand_macros(text: str, macros: dict) -> str:
    """A llama-swap command with its ${macro} references filled in, the way llama-swap launches it."""
    for _ in range(5):
        expanded = re.sub(r"\$\{([\w-]+)\}", lambda m: str(macros.get(m.group(1), m.group(0))), text)
        if expanded == text:
            break
        text = expanded
    return text


def _template_source(entry: dict, macros: dict, override: str | None) -> Path | None:
    """Where the chat template a model's server renders lives: a GGUF, a model folder, or a template file."""
    if override:
        return Path(override).expanduser()
    cmd = _expand_macros(entry.get("cmd", ""), macros)
    explicit = re.search(r"--chat-template-file[= ]+(\S+)", cmd)
    if explicit:
        return Path(explicit.group(1))
    named = re.search(r"--chat-template[= ]+(\S+)", cmd)
    if named:
        builtin = Path(named.group(1))
        return builtin if builtin.is_file() else None
    gguf = re.search(r"(?:^|\s)(?:-m|--model)[= ]+(\S+\.gguf)", cmd)
    if gguf:
        return Path(gguf.group(1))
    for token in cmd.split():
        if re.fullmatch(r"[\w.-]+/[\w.-]+", token) and not token.startswith(("-", "/")):
            snapshots = sorted(Path("/mnt/nvme8tb/hf/hub", f"models--{token.replace('/', '--')}", "snapshots").glob("*"))
            if snapshots:
                return snapshots[-1]
    for token in cmd.split():
        script = Path(token)
        if script.suffix == ".sh" and script.is_file():
            folder = _script_model_folder(script)
            if folder:
                return folder
    return None


def _script_model_folder(script: Path) -> Path | None:
    """The chat template file or model folder a launcher script serves, following its VAR=value lines.

    `${VAR:-default}` takes its default, as it does when llama-swap starts the script. A
    container path such as /models/x that does not exist on the host is looked up as
    models/x next to the script, which is how the SGLang launchers mount their weights.
    """
    text = "\n".join(line for line in script.read_text().splitlines() if not line.lstrip().startswith("#"))
    variables: dict[str, str] = {}

    def expand(value: str) -> str:
        return re.sub(
            r"\$\{(\w+)(?::-([^}]*))?\}|\$(\w+)",
            lambda m: variables.get(m.group(1) or m.group(3), m.group(2) if m.group(2) is not None else m.group(0)),
            value,
        )

    for name, value in re.findall(r'^\s*([A-Z_][A-Z0-9_]*)="?([^"\n]*?)"?\s*$', text, re.M):
        variables[name] = expand(value)
    for flag in ("--chat-template", "--model-path"):
        match = re.search(rf'{flag}[= ]+"?([^"\s]+)"?', text)
        if not match:
            continue
        raw = Path(expand(match.group(1)))
        mounted = [script.parent / "models" / raw.name] if flag == "--model-path" else []
        for candidate in (raw, *mounted):
            if "$" not in str(candidate) and candidate.exists():
                return candidate
    return None


_TEMPLATES: dict[Path, str | None] = {}


def _read_chat_template(source: Path) -> str | None:
    """The chat template text at a GGUF, a model folder or a template file, read once per path."""
    if source in _TEMPLATES:
        return _TEMPLATES[source]
    text = None
    if source.suffix == ".gguf" and source.is_file():
        import gguf

        field = gguf.GGUFReader(source).fields.get("tokenizer.chat_template")
        text = field.contents() if field else None
    elif source.is_dir():
        if (source / "chat_template.jinja").is_file():
            text = (source / "chat_template.jinja").read_text()
        elif (source / "tokenizer_config.json").is_file():
            template = json.loads((source / "tokenizer_config.json").read_text()).get("chat_template")
            text = template if isinstance(template, str) else None
    elif source.is_file():
        text = source.read_text()
    _TEMPLATES[source] = text
    return text


class _GenerationTag(Extension):
    """Hugging Face's {% generation %} block, which only marks assistant tokens for training masks."""

    tags = {"generation"}

    def parse(self, parser) -> list[nodes.Node]:
        next(parser.stream)
        return parser.parse_statements(("name:endgeneration",), drop_needle=True)


class _TemplateRefusal(Exception):
    pass


def _raise_exception(message: str) -> None:
    raise _TemplateRefusal(message)


def _render(template: str, **kwargs) -> str | None:
    """Render a chat template on a one-turn chat; the refusal message when it raises, None when it renders."""
    env = ImmutableSandboxedEnvironment(trim_blocks=True, lstrip_blocks=True, extensions=[loopcontrols, _GenerationTag])
    env.globals.update(raise_exception=_raise_exception, strftime_now=lambda fmt: "")
    env.filters["tojson"] = lambda value, **_: json.dumps(value, ensure_ascii=False)
    messages = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]
    try:
        env.from_string(template).render(
            messages=messages, add_generation_prompt=True, bos_token="", eos_token="", tools=None, **kwargs
        )
    except _TemplateRefusal as refusal:
        return str(refusal) or "raise_exception with no message"
    return None


def _wire_efforts(meta: dict, aliases: dict[str, str]) -> set[str]:
    """Every reasoning_effort value omp can put on the wire for a model: its levels plus their aliases."""
    efforts = [level for level in meta["efforts"] if level in OMP_EFFORTS]
    if not efforts:
        return set()
    return {aliases.get(level, level) for level in efforts} | {
        wire for level, wire in aliases.items() if level in OMP_EFFORTS
    }


def _effort_check(models: dict[str, dict]) -> tuple[list[str], list[str]]:
    """Efforts a model's own chat template refuses, and the models whose template could not be read."""
    problems, unchecked = [], []
    aliases = _effort_aliases()
    for model_id, meta in models.items():
        wire = _wire_efforts(meta, aliases.get(model_id, {}))
        if not wire and not _never_thinks(meta):
            continue
        source = meta["template_source"]
        try:
            template = _read_chat_template(source) if source else None
        except Exception as error:
            template = None
            print(f"warning: {model_id}: could not read {source}: {error}", file=sys.stderr)
        if template is None:
            unchecked.append(model_id)
            continue
        try:
            if _never_thinks(meta):
                refusal = _render(template, enable_thinking=False)
                if refusal is not None:
                    problems.append(f"{model_id}: its template refuses thinking off: {refusal}")
                continue
            if "reasoning_effort" not in template:
                continue
            for level in sorted(wire):
                refusal = _render(template, enable_thinking=True, reasoning_effort=level)
                if refusal is not None:
                    problems.append(f"{model_id}: omp can send reasoning_effort {level!r}, which its template refuses: {refusal}")
        except (TemplateError, TypeError, ValueError, KeyError, AttributeError) as error:
            unchecked.append(f"{model_id} ({type(error).__name__}: {error})")
    return problems, unchecked


def _never_thinks(meta: dict) -> bool:
    """A model whose only effort is "none": thinking is always off, so no picker may offer a level."""
    return meta["efforts"] == ["none"]


def _defaults_thinking_off(entry: dict) -> bool:
    """Whether a llama-swap entry's server turns thinking off for a request that names no effort."""
    launch = " ".join([entry.get("cmd", ""), *(entry.get("env") or [])])
    compact = re.sub(r"\s+", "", launch)
    return (
        '"enable_thinking":false' in compact
        or re.search(r"(--reasoning|-rea)\s+off\b", launch) is not None
        or "LLAMA_ARG_REASONING=off" in compact
    )


def _effort_aliases() -> dict[str, dict[str, str]]:
    """blackwall's `effort_aliases` per model id: a level the template refuses and the level it runs instead."""
    toml = tomllib.loads(BLACKWALL_MODELS.read_text()) if BLACKWALL_MODELS.exists() else {}
    return {model_id: dict(row["effort_aliases"]) for model_id, row in toml.items() if isinstance(row, dict) and row.get("effort_aliases")}


def _engine(meta: dict) -> str:
    """The serving engine a model's descriptor names: the one word that says who runs it."""
    for word in ENGINE_PROVIDERS:
        if word.lower() in meta["description"].lower():
            return word
    raise SystemExit(
        f"{meta['name']}: descriptor {meta['description']!r} names no engine "
        f"({', '.join(ENGINE_PROVIDERS)})"
    )


def _opencode_models(models: dict[str, dict]) -> dict:
    out = {}
    for meta in models.values():
        if not meta["opencode"]:
            continue
        out[meta["opencode_id"]] = _opencode_entry(meta)
    return out


def _opencode_providers(models: dict[str, dict]) -> dict[str, dict]:
    """One provider block per serving engine, each holding the models that engine runs."""
    groups: dict[str, dict] = {}
    for meta in models.values():
        if not meta["opencode"]:
            continue
        provider_id = ENGINE_PROVIDERS[_engine(meta)][0]
        groups.setdefault(provider_id, {})[meta["opencode_id"]] = _opencode_entry(meta)
    return groups


def _opencode_entry(meta: dict) -> dict:
    profile = meta["style"]
    entry = {
        "name": meta["name"],
        "reasoning": not _never_thinks(meta),
        "tool_call": True,
        "attachment": meta["vision"],
        "limit": {"context": meta["context"], "output": profile["output"]},
        "modalities": {
            "input": ["text", "image"] if meta["vision"] else ["text"],
            "output": ["text"],
        },
    }
    variants = _thinking_off_variants(profile["variants"]()) if _never_thinks(meta) else profile["variants"]()
    if not _never_thinks(meta) and profile.get("llama_cpp_budget") and meta["llama_cpp"]:
        variants["think"].update(QWEN_BUDGET)
    if variants:
        entry["variants"] = variants
    return entry


def _thinking_off_variants(variants: dict) -> dict:
    """Only the variants that keep thinking off, for a model that never thinks.

    opencode 2.x fills a model listed without variants with its own low, medium and high
    reasoning_effort variants, every one of which a never-thinking Qwen4 template refuses, so such
    a model keeps its explicit thinking-off variant as the only choice.
    """
    return {
        name: body
        for name, body in variants.items()
        if (body.get("chat_template_kwargs") or {}).get("enable_thinking") is False
    }


def _omp_overrides(models: dict[str, dict]) -> dict:
    out = {}
    aliases = _effort_aliases()
    for model_id, meta in models.items():
        profile = meta["style"]
        entry = {"name": meta["name"], "reasoning": not _never_thinks(meta)}
        efforts = [level for level in meta["efforts"] if level in OMP_EFFORTS]
        if efforts:
            entry["thinking"] = {"mode": "effort", "efforts": efforts, "requiresEffort": False}
            effort_map = {level: wire for level, wire in aliases.get(model_id, {}).items() if level in OMP_EFFORTS}
            if effort_map:
                entry["thinking"]["effortMap"] = effort_map
        entry["contextWindow"] = meta["context"]
        entry["maxTokens"] = profile["output"]
        entry["input"] = ["text", "image"] if meta["vision"] else ["text"]
        if profile.get("tokenizer"):
            entry["tokenizer"] = profile["tokenizer"]
        compat = {
            "thinkingFormat": profile["format"],
            "reasoningContentField": "reasoning" if meta["vllm"] else "reasoning_content",
        }
        if profile["qwen_effort"] and efforts:
            compat["qwenTemplateReasoningEffort"] = True
        entry["compat"] = compat
        out[model_id] = entry
    return out


def _blackwall_drift(models: dict[str, dict]) -> list[str]:
    """Models whose blackwall `name` no longer repeats the llama-swap descriptor."""
    toml = tomllib.loads(BLACKWALL_MODELS.read_text()) if BLACKWALL_MODELS.exists() else {}
    drift = []
    for model_id, meta in models.items():
        have = (toml.get(model_id) or {}).get("name")
        if have != meta["description"]:
            drift.append(f"{model_id}: models.toml name is {have!r}, descriptor is {meta['description']!r}")
    for model_id, entry in toml.items():
        if not isinstance(entry, dict) or not entry.get("hf_id") or not entry.get("name"):
            continue
        family = entry["name"].split(" · ")[0]
        author = _author_name(entry["hf_id"])
        if family.lower() != author.lower():
            drift.append(f"{model_id}: descriptor family {family!r} is not the author's name {author!r} (from {entry['hf_id']})")
    return drift


PACKAGING_WORDS = {"gguf", "nvfp4", "fp8", "mlx", "4bit", "q8", "mtp"}


def _author_name(hf_id: str) -> str:
    """The model's name as its author wrote it: the repository name without trailing packaging words (GGUF, NVFP4, MLX…)."""
    parts = hf_id.split("/")[-1].split("-")
    while len(parts) > 1 and parts[-1].lower() in PACKAGING_WORDS:
        parts.pop()
    return "-".join(parts)


def _json_text(data: dict) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def _main_model(models: dict[str, dict]) -> str:
    return next(model_id for model_id, meta in models.items() if meta["main"])


class _IndentedDumper(yaml.SafeDumper):
    """Indents block sequences by two spaces, keeping hand-written YAML readable."""

    def increase_indent(self, flow: bool = False, indentless: bool = False):
        return super().increase_indent(flow, False)


def _omp_config_text(old: str, main_id: str) -> str:
    config = yaml.safe_load(old)
    roles = config.setdefault("modelRoles", {})
    roles["default"] = f"{OMP_PROVIDER}/{main_id}"
    roles["smol"] = f"{OMP_PROVIDER}/{main_id}"
    compaction = config.setdefault("compaction", {})
    thresholds = {
        key: value
        for key, value in (compaction.get("modelThresholds") or {}).items()
        if not key.startswith(f"{OMP_PROVIDER}/")
    }
    thresholds[f"{OMP_PROVIDER}/{main_id}"] = "80%"
    compaction["modelThresholds"] = thresholds
    return yaml.dump(config, Dumper=_IndentedDumper, sort_keys=False, allow_unicode=True)


def _delegate_config_text(old: str, main_id: str) -> str:
    """Rewrites delegate's t1 omp model in place, keeping the file's comments and layout."""
    lines = old.splitlines(keepends=True)
    in_tiers = in_t1 = seen_omp = False
    for i, line in enumerate(lines):
        stripped = line.strip()
        if not in_tiers:
            if stripped == "tiers:":
                in_tiers = True
            continue
        if line and not line.startswith(" "):
            break
        if line.startswith("  t1:"):
            in_t1 = True
            continue
        if in_t1 and line.startswith("  ") and not line.startswith("    "):
            break
        if not in_t1:
            continue
        if stripped == "- runner: omp":
            seen_omp = True
        elif seen_omp and stripped.startswith("model:"):
            indent = line[: len(line) - len(line.lstrip())]
            lines[i] = f"{indent}model: {OMP_PROVIDER}/{main_id}\n"
            return "".join(lines)
        elif seen_omp and stripped.startswith("- "):
            seen_omp = False
    raise SystemExit(f"{DELEGATE_CONFIG}: could not find the t1 omp model line")


MAIN_MODEL_CONFIGS = (
    (QBT_SORTER_CONFIG, "model", "name"),
    (NOUTO_CONFIG, "model", "name"),
    (NALKA_CONFIG, "llm", "model"),
    (KAIKU_CONFIG, "writer", "name"),
    (ROUNDS_CONFIG, "routine.buyers", "llm_model"),
    (SHOTCALLER_CONFIG, "llm", "model"),
    (SHOTCALLER_DEV_CONFIG, "llm", "model"),
    (UNRAGER_CONFIG, "llm", "model"),
    (CRUCIBLE_SERVER_CONFIG, "model", "name"),
)


def _toml_model_text(path: Path, old: str, section: str, key: str, main_id: str) -> str:
    """Rewrite one string key in a TOML table, keeping comments and layout."""
    lines = old.splitlines(keepends=True)
    current = None
    pattern = re.compile(rf'^(\s*{re.escape(key)}\s*=\s*)"[^"\n]*"(.*)$')
    for index, line in enumerate(lines):
        content = line.rstrip("\r\n")
        ending = line[len(content):]
        stripped = content.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            current = stripped[1:-1].strip()
            continue
        if current != section:
            continue
        match = pattern.match(content)
        if match:
            lines[index] = f'{match.group(1)}"{main_id}"{match.group(2)}{ending}'
            return "".join(lines)
    raise SystemExit(f"{path}: could not find {key} in [{section}]")


def _planned_files(models: dict[str, dict]) -> dict[Path, str]:
    """The new text of every file this script owns, keyed by path."""
    main_id = _main_model(models)
    local = json.loads(OPENCODE_LOCAL.read_text())
    providers = local.setdefault("provider", {})
    groups = _opencode_providers(models)
    for provider_id, name in set(ENGINE_PROVIDERS.values()):
        if provider_id in groups:
            block = providers.setdefault(provider_id, {})
            block.setdefault("npm", "@ai-sdk/openai-compatible")
            block["name"] = name
            block.setdefault("options", {"baseURL": BASE_URL})
            block["models"] = groups[provider_id]
        elif provider_id in providers:
            providers.pop(provider_id)
    planned = {OPENCODE_LOCAL: _json_text(local)}

    shared = json.loads(OPENCODE_SHARED.read_text())
    if any(shared.get("provider", {}).pop(owned, None) is not None for owned in OWNED_PROVIDERS):
        planned[OPENCODE_SHARED] = _json_text(shared)

    omp = yaml.safe_load(OMP_MODELS.read_text())
    omp["providers"][OMP_PROVIDER]["modelOverrides"] = _omp_overrides(models)
    planned[OMP_MODELS] = yaml.safe_dump(omp, sort_keys=False, allow_unicode=True)
    planned[OMP_CONFIG] = _omp_config_text(OMP_CONFIG.read_text(), main_id)
    planned[DELEGATE_CONFIG] = _delegate_config_text(DELEGATE_CONFIG.read_text(), main_id)
    for path, section, key in MAIN_MODEL_CONFIGS:
        if path.exists():
            planned[path] = _toml_model_text(path, path.read_text(), section, key, main_id)
    return planned


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--check", action="store_true", help="print the diff instead of writing")
    parser.add_argument("--commit", action="store_true", help="commit written files that were clean before this run")
    parser.add_argument("--config", type=Path, default=LLAMA_SWAP, help="llama-swap config to read")
    args = parser.parse_args()

    if not args.config.exists():
        print(f"no llama-swap config at {args.config}", file=sys.stderr)
        return 1

    models = _discover(args.config)
    problems, unchecked = _effort_check(models)
    if unchecked:
        print("warning: efforts unchecked, no readable chat template:", ", ".join(unchecked), file=sys.stderr)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        print(
            "fix: narrow metadata.agent.efforts in llama-swap's config, or alias the level to one the "
            "template takes with effort_aliases in blackwall's models.toml",
            file=sys.stderr,
        )
        return 1
    print("agent models:", ", ".join(f"{meta['name']} ({mid})" for mid, meta in models.items()))
    print("main model:", _main_model(models))
    for line in _naming_warnings(args.config) + _blackwall_drift(models):
        print("warning:", line, file=sys.stderr)

    planned = _planned_files(models)
    pre_dirty: dict[Path, set[Path]] = {}
    if args.commit and not args.check:
        roots = set()
        for path in planned:
            result = _git("rev-parse", "--show-toplevel", cwd=path.parent)
            if result.returncode == 0:
                roots.add(Path(result.stdout.strip()))
        pre_dirty = {root: _dirty_paths(root) for root in roots}
    written: list[Path] = []
    for path, text in planned.items():
        old = path.read_text()
        if old == text:
            continue
        if args.check:
            sys.stdout.writelines(
                difflib.unified_diff(old.splitlines(keepends=True), text.splitlines(keepends=True), str(path), "generated")
            )
        else:
            path.write_text(text)
            written.append(path)
            print(f"wrote {path}")
    if not written and not args.check:
        print("pickers already match llama-swap")
    elif not args.check:
        print("opencode and omp read the new lists when their hosted process next starts")
        if args.commit:
            _commit_written(written, pre_dirty, _main_model(models))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
