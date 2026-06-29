import base64
import ctypes
import ctypes.wintypes
import getpass
import hashlib
import json
import os
import platform
import re
import sys
import subprocess
import threading
import time
import tkinter as tk
import urllib.error
import urllib.request
from pathlib import Path
from tkinter import messagebox, ttk

import pyautogui
import pyperclip
from PIL import Image, ImageDraw
from pynput import keyboard
import pystray

try:
    from pywinauto import Desktop as UIADesktop
except Exception:
    UIADesktop = None

APP_NAME = "Atende Rápido"
APP_SLUG = "AtendeRapido"
APP_VERSION = "0.7.0"
BASE_DIR = Path(__file__).resolve().parent

DEFAULT_AI_HOTKEYS = {
    "open_panel": "alt+i",
    "read_screen": "alt+l",
    "paste_result": "alt+p",
}

AI_API_FORMAT_OPENAI = "openai_compatible"
AI_API_FORMAT_ANTHROPIC = "anthropic"

AI_PROVIDER_PRESETS = {
    "OpenAI": {
        "api_format": AI_API_FORMAT_OPENAI,
        "endpoint": "https://api.openai.com/v1/chat/completions",
        "model": "gpt-4o-mini",
    },
    "Claude": {
        "api_format": AI_API_FORMAT_ANTHROPIC,
        "endpoint": "https://api.anthropic.com/v1/messages",
        "model": "claude-haiku-4-5",
    },
    "OpenRouter": {
        "api_format": AI_API_FORMAT_OPENAI,
        "endpoint": "https://openrouter.ai/api/v1/chat/completions",
        "model": "~openai/gpt-latest",
    },
    "Groq": {
        "api_format": AI_API_FORMAT_OPENAI,
        "endpoint": "https://api.groq.com/openai/v1/chat/completions",
        "model": "llama-3.3-70b-versatile",
    },
    "Ollama local": {
        "api_format": AI_API_FORMAT_OPENAI,
        "endpoint": "http://localhost:11434/v1/chat/completions",
        "model": "llama3.1",
    },
    "Personalizado": {
        "api_format": AI_API_FORMAT_OPENAI,
        "endpoint": "https://api.openai.com/v1/chat/completions",
        "model": "gpt-4o-mini",
    },
}

AI_PROVIDER_NAMES = list(AI_PROVIDER_PRESETS.keys())
AI_API_FORMAT_LABELS = {
    AI_API_FORMAT_OPENAI: "OpenAI compatível",
    AI_API_FORMAT_ANTHROPIC: "Claude/Anthropic",
}
AI_API_FORMAT_BY_LABEL = {label: key for key, label in AI_API_FORMAT_LABELS.items()}

AI_SHORTCUT_LABELS = {
    "open_panel": "Abrir IA",
    "read_screen": "Abrir IA lendo janela",
    "paste_result": "Inserir resultado IA",
}

DEFAULT_AI_CONFIG = {
    "enabled": False,
    "provider": "OpenAI",
    "api_format": AI_API_FORMAT_OPENAI,
    "endpoint": AI_PROVIDER_PRESETS["OpenAI"]["endpoint"],
    "model": AI_PROVIDER_PRESETS["OpenAI"]["model"],
    "temperature": 0.3,
    "max_context_chars": 12000,
    "max_output_tokens": 1200,
    "company_instructions": "",
    "hotkeys": dict(DEFAULT_AI_HOTKEYS),
}

AI_ACTIONS = [
    "Reescrever",
    "Corrigir português",
    "Resumir",
    "Expandir",
    "Responder mensagem",
    "Responder conversa",
    "Criar texto",
    "Personalizado",
]

AI_ACTION_PROMPTS = {
    "Reescrever": "Reescreva o texto mantendo o sentido, com mais clareza e naturalidade.",
    "Corrigir português": "Corrija português, pontuação e concordância, mantendo o sentido original.",
    "Resumir": "Resuma o texto de forma objetiva, preservando os pontos importantes.",
    "Expandir": "Expanda o texto com mais detalhes úteis, sem inventar informações.",
    "Responder mensagem": "Considere o texto como uma única mensagem recebida. Gere somente uma resposta direta para essa mensagem, seguindo a instrução extra do usuário e as instruções padrão da configuração da IA.",
    "Responder conversa": "Considere o texto como uma conversa entre cliente e atendente. Gere somente a próxima resposta do atendente para o cliente, pronta para revisão/envio. Não responda como cliente e não continue a conversa dos dois lados.",
    "Criar texto": "Crie um texto novo conforme a instrução do usuário.",
    "Personalizado": "Siga exatamente a instrução extra do usuário.",
}

AI_KEY_FILE = "ai_key.sec"
DPAPI_DESCRIPTION = "AtendeRapido IA API Key"

DEFAULT_REPLACEMENT_TIMING = {
    # Perfil padrão mais rápido, mantendo validação do clipboard antes de apagar a sequência.
    "input_settle_delay": 0.035,
    "clipboard_copy_attempts": 3,
    "clipboard_copy_delay": 0.025,
    "backspace_interval": 0.006,
    "before_paste_delay": 0.025,
    "after_paste_delay": 0.12,
    "clipboard_restore_delay": 0.55,
}

TEMPORARY_API_STATUS_CODES = {408, 409, 425, 429, 500, 502, 503, 504, 522, 523, 524, 529}

pyautogui.FAILSAFE = False

ERROR_ALREADY_EXISTS = 183
_SINGLE_INSTANCE_MUTEX = None


def ensure_single_instance() -> None:
    """Impede abrir várias cópias do app e acumular ícones na bandeja."""
    global _SINGLE_INSTANCE_MUTEX
    if os.name != "nt":
        return

    try:
        kernel32 = ctypes.windll.kernel32
        _SINGLE_INSTANCE_MUTEX = kernel32.CreateMutexW(None, False, "Global\\AtendeRapido_SingleInstance")
        already_running = kernel32.GetLastError() == ERROR_ALREADY_EXISTS
        if already_running:
            try:
                ctypes.windll.user32.MessageBoxW(
                    None,
                    "O Atende Rápido já está em execução. Verifique o ícone na bandeja do Windows.",
                    APP_NAME,
                    0x40,
                )
            except Exception:
                pass
            sys.exit(0)
    except Exception:
        # Se a trava falhar por algum motivo, o app ainda pode abrir normalmente.
        return


DEFAULT_TRIGGERS = [
    {
        "id": "saudacao_inicial",
        "sequencia": "q1",
        "titulo": "Saudação inicial",
        "texto": "Olá, tudo bem? Meu nome é [SEU NOME] e vou te ajudar por aqui.",
    },
    {
        "id": "solicitar_dados",
        "sequencia": "q2",
        "titulo": "Solicitar dados",
        "texto": "Para localizar seu atendimento, pode me informar seu nome completo e CPF/CNPJ, por favor?",
    },
    {
        "id": "verificacao",
        "sequencia": "q3",
        "titulo": "Verificação",
        "texto": "Vou verificar essa informação para você. Peço que aguarde um momento, por favor.",
    },
    {
        "id": "retorno_analise",
        "sequencia": "q4",
        "titulo": "Retorno após análise",
        "texto": "Verifiquei as informações e vou te explicar o que aconteceu.",
    },
    {
        "id": "confirmacao",
        "sequencia": "q5",
        "titulo": "Pedido de confirmação",
        "texto": "Pode confirmar se ficou tudo certo por aí?",
    },
    {
        "id": "prazo",
        "sequencia": "q6",
        "titulo": "Orientação de prazo",
        "texto": "O prazo para essa solicitação é de até [PRAZO]. Assim que houver atualização, você será informado.",
    },
    {
        "id": "encaminhamento",
        "sequencia": "q7",
        "titulo": "Encaminhamento",
        "texto": "Vou encaminhar sua solicitação para o setor responsável e acompanhar o retorno.",
    },
    {
        "id": "indisponibilidade",
        "sequencia": "q8",
        "titulo": "Indisponibilidade",
        "texto": "No momento, essa opção está indisponível. Posso verificar uma alternativa para você.",
    },
    {
        "id": "encerramento",
        "sequencia": "q9",
        "titulo": "Encerramento",
        "texto": "Fico à disposição caso precise de mais alguma coisa. Tenha um ótimo dia!",
    },
    {
        "id": "agradecimento_final",
        "sequencia": "q0",
        "titulo": "Agradecimento final",
        "texto": "Agradeço pelo contato. Foi um prazer ajudar.",
    },
]

BLOCKED_SEQUENCES = {
    "a", "e", "i", "o", "u",
    "oi", "ok", "sim", "nao", "não",
    "q", "w", "s", "n",
}

SUGGESTED_SEQUENCES = [
    "q-", "q=", "q/", "q.", "q,", "q;", "q'", "q[", "q]",
    "qq", "qw", "qe", "qr", "qt", "qy", "qu", "qi", "qo", "qp",
    "qa", "qs", "qd", "qf", "qg", "qh", "qj", "qk", "ql",
    "qz", "qx", "qc", "qv", "qb", "qn", "qm",
    "x1", "x2", "x3", "x4", "x5", "x6", "x7", "x8", "x9", "x0",
    "z1", "z2", "z3", "z4", "z5", "z6", "z7", "z8", "z9", "z0",
]


def running_as_exe() -> bool:
    return bool(getattr(sys, "frozen", False))


def resource_path(relative: str) -> Path:
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / relative
    return BASE_DIR / relative


def user_config_dir() -> Path:
    if os.name == "nt":
        appdata = os.getenv("APPDATA") or str(Path.home())
        return Path(appdata) / APP_SLUG
    return Path.home() / f".{APP_SLUG.lower()}"


def config_path() -> Path:
    if running_as_exe():
        return user_config_dir() / "config.json"
    return BASE_DIR / "config.json"


def secure_key_path() -> Path:
    return user_config_dir() / AI_KEY_FILE


STARTUP_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_REG_NAME = APP_SLUG


def startup_command() -> str:
    """Comando usado para iniciar o app no login do usuário atual."""
    if running_as_exe():
        return f'"{sys.executable}"'

    python_exe = Path(sys.executable)
    main_file = BASE_DIR / "main.py"
    return f'"{python_exe}" "{main_file}"'


def is_startup_enabled() -> bool:
    if os.name != "nt":
        return False

    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_REG_PATH, 0, winreg.KEY_READ) as key:
            value, _value_type = winreg.QueryValueEx(key, STARTUP_REG_NAME)
        return bool(str(value or "").strip())
    except FileNotFoundError:
        return False
    except Exception:
        return False


def set_startup_enabled(enabled: bool) -> tuple[bool, str]:
    if os.name != "nt":
        if enabled:
            return False, "Inicialização com Windows disponível apenas no Windows."
        return True, ""

    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            STARTUP_REG_PATH,
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            if enabled:
                winreg.SetValueEx(key, STARTUP_REG_NAME, 0, winreg.REG_SZ, startup_command())
            else:
                try:
                    winreg.DeleteValue(key, STARTUP_REG_NAME)
                except FileNotFoundError:
                    pass
        return True, ""
    except Exception as exc:
        return False, f"Não foi possível alterar a inicialização com o Windows: {exc}"


def normalize_hotkey(value: str) -> str:
    raw = (value or "").strip().lower()
    raw = raw.replace("control", "ctrl").replace(" ", "")
    raw = raw.replace("++", "+")
    if not raw:
        return ""

    aliases = {
        "esc": "escape",
        "return": "enter",
        "del": "delete",
        "pgup": "page_up",
        "pgdn": "page_down",
    }
    parts = [aliases.get(part, part) for part in raw.split("+") if part]

    # Ordem fixa melhora comparação e evita duplicidade visual.
    order = {"ctrl": 0, "alt": 1, "shift": 2}
    modifiers = []
    keys = []
    for part in parts:
        if part in {"ctrl", "alt", "shift"}:
            if part not in modifiers:
                modifiers.append(part)
        elif part not in keys:
            keys.append(part)

    modifiers.sort(key=lambda item: order[item])
    return "+".join(modifiers + keys)


def get_ai_hotkeys(ai_config: dict | None = None) -> dict:
    hotkeys = dict(DEFAULT_AI_HOTKEYS)
    if isinstance(ai_config, dict):
        existing = ai_config.get("hotkeys", {})
        if isinstance(existing, dict):
            for key in DEFAULT_AI_HOTKEYS:
                hotkeys[key] = normalize_hotkey(existing.get(key, hotkeys[key]))

        # Compatibilidade com configs v0.6.3 que tinham atalhos por sequência.
        # Eles não são reutilizados porque a IA agora precisa de atalhos globais.
        if "hotkeys" not in ai_config and "shortcuts" in ai_config:
            hotkeys = dict(DEFAULT_AI_HOTKEYS)

    return hotkeys



def normalize_ai_api_format(value: str | None, provider: str | None = None) -> str:
    raw = (value or "").strip().lower().replace("-", "_")
    if raw in {"anthropic", "claude", "claude_anthropic"}:
        return AI_API_FORMAT_ANTHROPIC
    if raw in {"openai", "openai_compatible", "compatible", "chat_completions"}:
        return AI_API_FORMAT_OPENAI

    provider_name = (provider or "").strip()
    preset = AI_PROVIDER_PRESETS.get(provider_name)
    if preset:
        return preset.get("api_format", AI_API_FORMAT_OPENAI)

    return AI_API_FORMAT_OPENAI


def ai_api_format_label(api_format: str | None) -> str:
    return AI_API_FORMAT_LABELS.get(normalize_ai_api_format(api_format), AI_API_FORMAT_LABELS[AI_API_FORMAT_OPENAI])


def ai_api_format_from_label(label: str | None) -> str:
    value = (label or "").strip()
    return AI_API_FORMAT_BY_LABEL.get(value, normalize_ai_api_format(value))


def apply_provider_defaults(config: dict) -> dict:
    provider = (config.get("provider") or "OpenAI").strip() or "OpenAI"
    preset = AI_PROVIDER_PRESETS.get(provider)

    config["provider"] = provider
    config["api_format"] = normalize_ai_api_format(config.get("api_format"), provider)

    if not (config.get("endpoint") or "").strip():
        config["endpoint"] = (preset or AI_PROVIDER_PRESETS["OpenAI"])["endpoint"]
    if not (config.get("model") or "").strip():
        config["model"] = (preset or AI_PROVIDER_PRESETS["OpenAI"])["model"]

    return config


def get_ai_config(data: dict | None = None) -> dict:
    source = data if data is not None else {}
    ai_config = dict(DEFAULT_AI_CONFIG)
    ai_config["hotkeys"] = dict(DEFAULT_AI_HOTKEYS)
    existing = source.get("ai", {}) if isinstance(source, dict) else {}
    if isinstance(existing, dict):
        ai_config.update(existing)
    ai_config.pop("shortcuts", None)
    ai_config = apply_provider_defaults(ai_config)
    ai_config["hotkeys"] = get_ai_hotkeys(ai_config)
    return ai_config


def _float_setting(source: dict, key: str, default: float, minimum: float, maximum: float) -> float:
    try:
        value = float(str(source.get(key, default)).replace(",", "."))
    except Exception:
        value = default
    return max(minimum, min(value, maximum))


def _int_setting(source: dict, key: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(float(str(source.get(key, default)).replace(",", ".")))
    except Exception:
        value = default
    return max(minimum, min(value, maximum))


def get_replacement_timing(data: dict | None = None) -> dict:
    source = data if isinstance(data, dict) else {}
    existing = source.get("replacement_timing", {}) if isinstance(source.get("replacement_timing", {}), dict) else {}
    timing = dict(DEFAULT_REPLACEMENT_TIMING)
    timing.update(existing)
    return {
        "input_settle_delay": _float_setting(timing, "input_settle_delay", DEFAULT_REPLACEMENT_TIMING["input_settle_delay"], 0.0, 0.3),
        "clipboard_copy_attempts": _int_setting(timing, "clipboard_copy_attempts", DEFAULT_REPLACEMENT_TIMING["clipboard_copy_attempts"], 1, 8),
        "clipboard_copy_delay": _float_setting(timing, "clipboard_copy_delay", DEFAULT_REPLACEMENT_TIMING["clipboard_copy_delay"], 0.0, 0.2),
        "backspace_interval": _float_setting(timing, "backspace_interval", DEFAULT_REPLACEMENT_TIMING["backspace_interval"], 0.0, 0.08),
        "before_paste_delay": _float_setting(timing, "before_paste_delay", DEFAULT_REPLACEMENT_TIMING["before_paste_delay"], 0.0, 0.2),
        "after_paste_delay": _float_setting(timing, "after_paste_delay", DEFAULT_REPLACEMENT_TIMING["after_paste_delay"], 0.0, 0.5),
        "clipboard_restore_delay": _float_setting(timing, "clipboard_restore_delay", DEFAULT_REPLACEMENT_TIMING["clipboard_restore_delay"], 0.1, 3.0),
    }


def format_ai_hotkeys_help(ai_config: dict | None = None) -> str:
    hotkeys = get_ai_hotkeys(ai_config or {})
    open_key = hotkeys.get("open_panel", "") or "—"
    screen_key = hotkeys.get("read_screen", "") or "—"
    paste_key = hotkeys.get("paste_result", "") or "—"
    return f"Atalhos IA: {open_key} abre | {screen_key} lê janela | {paste_key} insere"


def normalize_sequence(value: str) -> str:
    return (value or "").strip().lower().replace(" ", "")


def slugify(value: str) -> str:
    value = (value or "atalho").strip().lower()
    value = re.sub(r"[^a-z0-9áàâãéèêíïóôõöúçñ]+", "_", value, flags=re.IGNORECASE)
    value = value.strip("_")
    return value or "atalho"


def default_config() -> dict:
    return {
        "app_name": APP_NAME,
        "version": APP_VERSION,
        "start_with_windows": is_startup_enabled(),
        "replacement_timing": dict(DEFAULT_REPLACEMENT_TIMING),
        "triggers": DEFAULT_TRIGGERS,
        "ai": dict(DEFAULT_AI_CONFIG),
    }


def normalize_config(data: dict) -> dict:
    if "triggers" not in data and "hotkeys" in data:
        migrated = []
        for index, item in enumerate(data.get("hotkeys", []), start=1):
            key = item.get("atalho", "")
            number_match = re.search(r"(\d)$", key)
            number = number_match.group(1) if number_match else str(index % 10)
            migrated.append(
                {
                    "id": item.get("id") or slugify(item.get("titulo", f"texto_{index}")),
                    "sequencia": f"q{number}",
                    "titulo": item.get("titulo", f"Texto {index}"),
                    "texto": item.get("texto", ""),
                }
            )
        data = {
            "app_name": data.get("app_name", APP_NAME),
            "version": APP_VERSION,
            "start_with_windows": data.get("start_with_windows", is_startup_enabled()),
            "replacement_timing": data.get("replacement_timing", dict(DEFAULT_REPLACEMENT_TIMING)),
            "triggers": migrated,
        }

    data.setdefault("app_name", APP_NAME)
    data.setdefault("version", APP_VERSION)
    # A configuração reflete o estado real do Windows. Assim, se o instalador
    # criar/remover a inicialização, a tela abre coerente na próxima execução.
    data["start_with_windows"] = is_startup_enabled() if os.name == "nt" else bool(data.get("start_with_windows", False))
    data.setdefault("triggers", DEFAULT_TRIGGERS)
    data["replacement_timing"] = get_replacement_timing(data)
    data["ai"] = get_ai_config(data)
    return data


def load_config() -> dict:
    path = config_path()

    if path.exists():
        with path.open("r", encoding="utf-8") as file:
            return normalize_config(json.load(file))

    bundled = resource_path("config.json")
    if running_as_exe() and bundled.exists():
        with bundled.open("r", encoding="utf-8") as file:
            data = normalize_config(json.load(file))
    else:
        data = default_config()

    save_config(data)
    return data


def save_config(data: dict) -> None:
    data["app_name"] = APP_NAME
    data["version"] = APP_VERSION
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def current_process_has_focus() -> bool:
    if os.name != "nt":
        return False

    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        hwnd = user32.GetForegroundWindow()
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value == kernel32.GetCurrentProcessId()
    except Exception:
        return False


def is_prefix_conflict(sequence: str, other: str) -> bool:
    return sequence.startswith(other) or other.startswith(sequence)


def suggest_sequence(triggers: list[dict], skip_index: int | None = None) -> str:
    used = []
    for index, item in enumerate(triggers):
        if skip_index is not None and index == skip_index:
            continue
        sequence = normalize_sequence(item.get("sequencia", ""))
        if sequence:
            used.append(sequence)

    for candidate in SUGGESTED_SEQUENCES:
        if candidate in BLOCKED_SEQUENCES:
            continue
        if all(candidate != other and not is_prefix_conflict(candidate, other) for other in used):
            return candidate

    for prefix in ["x", "z", "v", "k"]:
        for char in "-=/.;,[]'0123456789abcdefghijklmnopqrstuvwxyz":
            candidate = f"{prefix}{char}"
            if candidate in BLOCKED_SEQUENCES:
                continue
            if all(candidate != other and not is_prefix_conflict(candidate, other) for other in used):
                return candidate

    return "q-"


def validate_sequence_basic(sequence: str, allow_empty: bool = False) -> tuple[bool, str]:
    sequence = normalize_sequence(sequence)

    if not sequence:
        if allow_empty:
            return True, ""
        return False, "Informe uma sequência."

    if len(sequence) < 2:
        return False, "Use uma sequência com pelo menos 2 caracteres. Ex.: q1, q-, q=."

    if sequence in BLOCKED_SEQUENCES:
        return False, f"A sequência '{sequence}' é comum demais. Use algo como q-, q= ou qq."

    if any(char.isspace() for char in sequence):
        return False, "A sequência não pode conter espaços."

    return True, ""


def validate_sequence(sequence: str, triggers: list[dict], skip_index: int | None = None) -> tuple[bool, str]:
    sequence = normalize_sequence(sequence)

    ok, message = validate_sequence_basic(sequence)
    if not ok:
        return False, message

    for index, item in enumerate(triggers):
        if skip_index is not None and index == skip_index:
            continue

        other = normalize_sequence(item.get("sequencia", ""))
        if not other:
            continue

        if sequence == other:
            return False, f"A sequência '{sequence}' já está em uso."

        if is_prefix_conflict(sequence, other):
            suggestion = suggest_sequence(triggers, skip_index=skip_index)
            return (
                False,
                f"A sequência '{sequence}' conflita com '{other}'. "
                f"Evite sequências em que uma começa igual a outra. Sugestão: {suggestion}.",
            )

    return True, ""


def validate_all_triggers(triggers: list[dict]) -> tuple[bool, str]:
    for index, item in enumerate(triggers):
        ok, message = validate_sequence(item.get("sequencia", ""), triggers, skip_index=index)
        if not ok:
            title = item.get("titulo", "Sem título")
            return False, f"{title}: {message}"
    return True, ""



VALID_HOTKEY_KEYS = {
    *list("abcdefghijklmnopqrstuvwxyz"),
    *list("0123456789"),
    "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12",
    "space", "enter", "tab", "escape", "insert", "delete", "home", "end", "page_up", "page_down",
    "up", "down", "left", "right",
}

HOTKEY_CAPTURE_KEY_ALIASES = {
    "escape": "escape",
    "esc": "escape",
    "return": "enter",
    "enter": "enter",
    "space": "space",
    "tab": "tab",
    "insert": "insert",
    "delete": "delete",
    "home": "home",
    "end": "end",
    "prior": "page_up",
    "page_up": "page_up",
    "next": "page_down",
    "page_down": "page_down",
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
}


def hotkey_capture_key_name(keysym: str | None) -> str:
    key = (keysym or "").strip().lower()
    if not key:
        return ""
    if key in {"control_l", "control_r", "ctrl_l", "ctrl_r", "shift_l", "shift_r", "alt_l", "alt_r", "iso_level3_shift"}:
        return ""
    if len(key) == 1 and key.isprintable():
        return key.lower()
    if key.startswith("kp_") and key[3:].isdigit():
        return key[3:]
    if re.fullmatch(r"f([1-9]|1[0-2])", key):
        return key
    return HOTKEY_CAPTURE_KEY_ALIASES.get(key, key)


def parse_hotkey(value: str) -> set[str]:
    hotkey = normalize_hotkey(value)
    return {part for part in hotkey.split("+") if part}


def validate_ai_hotkeys(hotkeys: dict) -> tuple[bool, str]:
    normalized = get_ai_hotkeys({"hotkeys": hotkeys})
    used: list[tuple[str, str]] = []

    for key, label in AI_SHORTCUT_LABELS.items():
        hotkey = normalize_hotkey(normalized.get(key, ""))
        if not hotkey:
            return False, f"{label}: informe um atalho. Ex.: alt+i ou ctrl+shift+i."

        parts = parse_hotkey(hotkey)
        modifiers = parts.intersection({"ctrl", "alt", "shift"})
        normal_keys = parts - {"ctrl", "alt", "shift"}

        if not ({"ctrl", "alt"}.intersection(modifiers)):
            return False, f"{label}: use um atalho global com Ctrl ou Alt. Ex.: alt+i, alt+p ou ctrl+shift+i."
        if not normal_keys:
            return False, f"{label}: informe uma tecla principal. Ex.: alt+i ou ctrl+shift+i."
        if len(normal_keys) > 1:
            return False, f"{label}: use apenas uma tecla principal. Ex.: alt+p ou ctrl+alt+v."

        main_key = next(iter(normal_keys))
        if main_key not in VALID_HOTKEY_KEYS:
            return False, f"{label}: tecla '{main_key}' não suportada. Use letras, números, F1-F12 ou teclas comuns."

        for used_label, used_hotkey in used:
            if hotkey == used_hotkey:
                return False, f"{label}: o atalho '{hotkey}' já está em uso em '{used_label}'."

        used.append((label, hotkey))

    return True, ""


def load_icon_image() -> Image.Image:
    for relative in ["icons/icon.png", "icons/icon.ico"]:
        path = resource_path(relative)
        if path.exists():
            try:
                return Image.open(path).convert("RGBA")
            except Exception:
                pass

    img = Image.new("RGBA", (256, 256), (0, 120, 215, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((35, 75, 221, 175), radius=24, fill=(255, 255, 255, 255))
    draw.rectangle((72, 190, 184, 214), fill=(255, 255, 255, 255))
    draw.text((78, 105), "AR", fill=(0, 120, 215, 255))
    return img


class DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", ctypes.wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def _dpapi_protect(raw: bytes) -> bytes:
    if os.name != "nt":
        raise RuntimeError("DPAPI indisponível fora do Windows.")

    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_buffer = ctypes.create_string_buffer(raw)
    blob_in = DATA_BLOB(len(raw), ctypes.cast(in_buffer, ctypes.POINTER(ctypes.c_char)))
    blob_out = DATA_BLOB()

    ok = crypt32.CryptProtectData(
        ctypes.byref(blob_in),
        DPAPI_DESCRIPTION,
        None,
        None,
        None,
        0,
        ctypes.byref(blob_out),
    )
    if not ok:
        raise ctypes.WinError()

    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def _dpapi_unprotect(raw: bytes) -> bytes:
    if os.name != "nt":
        raise RuntimeError("DPAPI indisponível fora do Windows.")

    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_buffer = ctypes.create_string_buffer(raw)
    blob_in = DATA_BLOB(len(raw), ctypes.cast(in_buffer, ctypes.POINTER(ctypes.c_char)))
    blob_out = DATA_BLOB()

    ok = crypt32.CryptUnprotectData(
        ctypes.byref(blob_in),
        None,
        None,
        None,
        None,
        0,
        ctypes.byref(blob_out),
    )
    if not ok:
        raise ctypes.WinError()

    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def _local_secret() -> bytes:
    seed = "|".join(
        [
            APP_SLUG,
            getpass.getuser(),
            platform.node(),
            str(user_config_dir()),
        ]
    )
    return hashlib.sha256(seed.encode("utf-8", errors="ignore")).digest()


def _xor_bytes(data: bytes, secret: bytes) -> bytes:
    stream = bytearray()
    counter = 0
    while len(stream) < len(data):
        counter_bytes = counter.to_bytes(4, "big")
        stream.extend(hashlib.sha256(secret + counter_bytes).digest())
        counter += 1
    return bytes(byte ^ stream[index] for index, byte in enumerate(data))


def _fallback_protect(raw: bytes) -> bytes:
    return _xor_bytes(raw, _local_secret())


def _fallback_unprotect(raw: bytes) -> bytes:
    return _xor_bytes(raw, _local_secret())


def save_api_key(api_key: str) -> None:
    value = (api_key or "").strip()
    if not value:
        raise ValueError("Informe uma API key válida.")

    raw = value.encode("utf-8")
    method = "dpapi" if os.name == "nt" else "local"
    encrypted = _dpapi_protect(raw) if method == "dpapi" else _fallback_protect(raw)
    payload = {"method": method, "value": base64.b64encode(encrypted).decode("ascii")}

    path = secure_key_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)


def load_api_key() -> str:
    path = secure_key_path()
    if not path.exists():
        return ""

    with path.open("r", encoding="utf-8") as file:
        payload = json.load(file)

    method = payload.get("method")
    encrypted = base64.b64decode(payload.get("value", ""))
    raw = _dpapi_unprotect(encrypted) if method == "dpapi" else _fallback_unprotect(encrypted)
    return raw.decode("utf-8", errors="replace").strip()


def has_api_key() -> bool:
    return secure_key_path().exists()


def delete_api_key() -> None:
    try:
        secure_key_path().unlink()
    except FileNotFoundError:
        pass


def sanitize_error(message: str) -> str:
    text = str(message or "")
    text = re.sub(r"sk-[A-Za-z0-9_\-]{10,}", "[API_KEY_OCULTA]", text)
    text = re.sub(r"Bearer\s+[A-Za-z0-9_\-.]+", "Bearer [API_KEY_OCULTA]", text, flags=re.IGNORECASE)
    return text


def capture_selected_text(delay: float = 0.18) -> str:
    try:
        original_clipboard = pyperclip.paste()
    except Exception:
        original_clipboard = ""

    marker = f"__ATENDE_RAPIDO_EMPTY_SELECTION_{time.time_ns()}__"
    try:
        pyperclip.copy(marker)
        time.sleep(0.03)
        pyautogui.hotkey("ctrl", "c")
        time.sleep(delay)
        captured = pyperclip.paste()
    except Exception:
        captured = ""
    finally:
        try:
            pyperclip.copy(original_clipboard)
        except Exception:
            pass

    if not captured or captured == marker:
        return ""
    return str(captured).strip()


def _append_unique(texts: list[str], seen: set[str], value: str, max_chars: int) -> None:
    cleaned = re.sub(r"\s+", " ", value or "").strip()
    if not cleaned:
        return
    if len(cleaned) <= 1:
        return
    if cleaned.lower() in seen:
        return
    seen.add(cleaned.lower())
    current_size = sum(len(item) + 1 for item in texts)
    if current_size + len(cleaned) <= max_chars:
        texts.append(cleaned)


def _get_foreground_window_handle() -> int | None:
    if os.name != "nt":
        return None
    try:
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        return int(hwnd) if hwnd else None
    except Exception:
        return None


def _get_window_text(hwnd: int) -> str:
    if os.name != "nt" or not hwnd:
        return ""
    try:
        user32 = ctypes.windll.user32
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        return buffer.value.strip()
    except Exception:
        return ""


def _get_class_name(hwnd: int) -> str:
    if os.name != "nt" or not hwnd:
        return ""
    try:
        buffer = ctypes.create_unicode_buffer(256)
        ctypes.windll.user32.GetClassNameW(hwnd, buffer, 256)
        return buffer.value.strip()
    except Exception:
        return ""


def _read_window_text_win32(hwnd: int, max_chars: int) -> str:
    if os.name != "nt" or not hwnd:
        return ""

    user32 = ctypes.windll.user32
    texts: list[str] = []
    seen: set[str] = set()

    _append_unique(texts, seen, _get_window_text(hwnd), max_chars)

    EnumChildProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)

    def enum_proc(child_hwnd, _lparam):
        try:
            if not user32.IsWindowVisible(child_hwnd):
                return True
            class_name = _get_class_name(int(child_hwnd)).lower()
            if "password" in class_name:
                return True
            _append_unique(texts, seen, _get_window_text(int(child_hwnd)), max_chars)
        except Exception:
            pass
        return True

    user32.EnumChildWindows(hwnd, EnumChildProc(enum_proc), 0)
    return "\n".join(texts).strip()


def _append_uia_element_text(texts: list[str], seen: set[str], element, max_chars: int) -> None:
    """Adiciona texto de um elemento UIA, ignorando campos sensíveis e duplicados."""
    try:
        if hasattr(element, "is_visible") and not element.is_visible():
            return
        info = getattr(element, "element_info", None)
        control_type = (getattr(info, "control_type", "") or "").lower()
        name = getattr(info, "name", "") or ""
        class_name = (getattr(info, "class_name", "") or "").lower()
        if "password" in control_type or "password" in class_name or "senha" in name.lower():
            return
        _append_unique(texts, seen, name, max_chars)
        try:
            value = element.window_text()
            _append_unique(texts, seen, value, max_chars)
        except Exception:
            pass
    except Exception:
        return


def _read_window_text_uia(hwnd: int, max_chars: int) -> str:
    """Lê somente a janela ativa por UI Automation.

    Em navegadores, tenta priorizar controles do tipo Document, que normalmente
    representam o conteúdo da aba ativa. Se isso não render texto suficiente,
    cai para os demais elementos visíveis da mesma janela.
    """
    if UIADesktop is None or os.name != "nt" or not hwnd:
        return ""

    try:
        window = UIADesktop(backend="uia").window(handle=hwnd)
    except Exception:
        return ""

    document_texts: list[str] = []
    document_seen: set[str] = set()
    all_texts: list[str] = []
    all_seen: set[str] = set()

    try:
        _append_unique(all_texts, all_seen, window.window_text(), max_chars)
    except Exception:
        pass

    try:
        descendants = window.descendants()
    except Exception:
        descendants = []

    for element in descendants:
        try:
            info = getattr(element, "element_info", None)
            control_type = (getattr(info, "control_type", "") or "").lower()
            if control_type == "document":
                _append_uia_element_text(document_texts, document_seen, element, max_chars)
                try:
                    for child in element.descendants():
                        _append_uia_element_text(document_texts, document_seen, child, max_chars)
                except Exception:
                    pass
            _append_uia_element_text(all_texts, all_seen, element, max_chars)
        except Exception:
            continue

    document_text = "\n".join(document_texts).strip()
    if len(document_text) >= 20:
        return document_text[:max_chars]

    return "\n".join(all_texts).strip()[:max_chars]


def read_active_window_text(max_chars: int = 12000) -> str:
    """Coleta textos da janela atualmente selecionada, sem print/OCR.

    Não enumera outras janelas da área de trabalho. Em navegadores, a tentativa
    principal é ler o documento/conteúdo da aba ativa via acessibilidade.
    """
    hwnd = _get_foreground_window_handle()
    if not hwnd:
        return ""

    title = _get_window_text(hwnd)
    uia_text = _read_window_text_uia(hwnd, max_chars=max_chars)
    text = uia_text if len(uia_text) >= 20 else _read_window_text_win32(hwnd, max_chars=max_chars)
    text = (text or "").strip()[:max_chars]
    if not text and not title:
        return ""
    if title and title not in text[:300]:
        return f"Janela ativa: {title}\n{text}".strip()[:max_chars]
    return text[:max_chars]


def _get_window_pid(hwnd: int) -> int:
    if os.name != "nt" or not hwnd:
        return 0
    try:
        pid = ctypes.c_ulong()
        ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return int(pid.value)
    except Exception:
        return 0


def _enum_visible_top_windows() -> list[int]:
    if os.name != "nt":
        return []
    user32 = ctypes.windll.user32
    handles: list[int] = []
    current_pid = ctypes.windll.kernel32.GetCurrentProcessId()

    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)

    def enum_proc(hwnd, _lparam):
        try:
            hwnd_int = int(hwnd)
            if not user32.IsWindowVisible(hwnd_int):
                return True
            if _get_window_pid(hwnd_int) == current_pid:
                return True
            title = _get_window_text(hwnd_int)
            if not title:
                return True
            handles.append(hwnd_int)
        except Exception:
            pass
        return True

    user32.EnumWindows(EnumWindowsProc(enum_proc), 0)
    return handles


def read_visible_screen_text(max_chars: int = 12000) -> str:
    """Compatibilidade: versões anteriores chamavam isto de leitura de tela.
    Agora a leitura é limitada à janela ativa.
    """
    return read_active_window_text(max_chars=max_chars)


def build_ai_messages(ai_config: dict, action: str, instruction: str, context: str, source_label: str) -> list[dict]:
    action_instruction = AI_ACTION_PROMPTS.get(action, AI_ACTION_PROMPTS["Personalizado"])
    company_instructions = (ai_config.get("company_instructions") or "").strip()
    is_message_reply_action = action == "Responder mensagem"
    is_conversation_reply_action = action in ("Responder", "Responder conversa")
    is_reply_action = is_message_reply_action or is_conversation_reply_action

    system_prompt = (
        "Você é um assistente de escrita integrado ao Atende Rápido. "
        "Execute a ação solicitada usando somente o texto e as instruções fornecidas. "
        "Não invente informações. Se faltar informação essencial, peça os dados necessários. "
        "Não mencione que é IA, salvo se o usuário pedir."
    )
    if is_message_reply_action:
        system_prompt += (
            " Para a ação Responder mensagem, trate o texto como uma única mensagem recebida que precisa de resposta. "
            "A saída deve ser somente a mensagem de resposta, pronta para revisão/envio. "
            "Use a instrução extra do usuário quando houver; se não houver, use as instruções padrão da empresa. "
            "Não inclua análise, explicação, título, prefixos ou variações alternativas."
        )
    elif is_conversation_reply_action:
        system_prompt += (
            " Para a ação Responder conversa, trate o texto como uma conversa entre cliente e atendente. "
            "A saída deve ser somente a próxima mensagem do atendente para o cliente. "
            "Não escreva falas do cliente, não simule a conversa inteira e não use prefixos como 'Atendente:'."
        )
    if company_instructions:
        system_prompt += f"\n\nInstruções padrão da empresa:\n{company_instructions}"

    if is_message_reply_action:
        context_title = "Mensagem a responder"
        final_instruction = "Entregue somente a resposta à mensagem, pronta para o usuário revisar, copiar ou inserir."
    elif is_conversation_reply_action:
        context_title = "Conversa cliente/atendente"
        final_instruction = "Entregue somente a resposta do atendente, pronta para o usuário revisar, copiar ou inserir."
    else:
        context_title = "Texto/contexto"
        final_instruction = "Entregue somente o texto final, pronto para o usuário revisar, copiar ou inserir."

    user_prompt = (
        f"Fonte do contexto: {source_label or 'Manual'}\n"
        f"Ação: {action}\n"
        f"Diretriz da ação: {action_instruction}\n"
        f"Instrução extra do usuário: {(instruction or '').strip() or 'Nenhuma'}\n\n"
        f"{context_title}:\n{(context or '').strip() or '[sem texto de entrada]'}\n\n"
        f"{final_instruction}"
    )
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def is_temporary_api_status(status_code: int | None) -> bool:
    try:
        return int(status_code or 0) in TEMPORARY_API_STATUS_CODES
    except Exception:
        return False


def friendly_api_error_message(status_code: int | None = None, detail: str = "", provider: str = "") -> str:
    detail = sanitize_error(detail or "")
    try:
        code = int(status_code or 0)
    except Exception:
        code = 0

    provider_label = (provider or "serviço de IA").strip() or "serviço de IA"

    if code in {401, 403}:
        return (
            f"Não foi possível autenticar no {provider_label}. "
            "Verifique a API key configurada e as permissões da conta. "
            f"Código técnico: {code}."
        )
    if code == 404:
        return (
            f"O endpoint ou modelo configurado para o {provider_label} não foi encontrado. "
            f"Código técnico: {code}."
        )
    if code in {408, 522, 523, 524}:
        return (
            "Não foi possível conectar à IA agora. O serviço demorou para responder. "
            f"Tente novamente em instantes. Código técnico: {code}."
        )
    if code in {429, 529}:
        return (
            "A IA recusou temporariamente a solicitação por limite de uso ou excesso de tráfego. "
            f"Aguarde alguns instantes e tente novamente. Código técnico: {code}."
        )
    if 500 <= code <= 599:
        return (
            "O serviço de IA apresentou instabilidade temporária. "
            f"Tente novamente em alguns instantes. Código técnico: {code}."
        )

    if detail:
        return f"Falha na comunicação com a IA. {detail}"
    return "Falha na comunicação com a IA. Verifique sua conexão, provedor e modelo configurado."


def _request_json(endpoint: str, payload: dict, headers: dict, timeout: int = 90, provider: str = "") -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    max_attempts = 2
    last_error: Exception | None = None

    for attempt in range(max_attempts):
        request = urllib.request.Request(endpoint, data=body, method="POST", headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read().decode("utf-8", errors="replace")
                return json.loads(raw)
        except urllib.error.HTTPError as exc:
            try:
                detail = exc.read().decode("utf-8", errors="replace")
            except Exception:
                detail = str(exc)
            last_error = exc
            if is_temporary_api_status(exc.code) and attempt < max_attempts - 1:
                time.sleep(1.2)
                continue
            raise RuntimeError(friendly_api_error_message(exc.code, detail, provider)) from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            last_error = exc
            if attempt < max_attempts - 1:
                time.sleep(1.2)
                continue
            raise RuntimeError(
                "Não foi possível conectar à IA agora. Verifique a internet ou tente novamente em instantes."
            ) from exc
        except Exception as exc:
            last_error = exc
            if attempt < max_attempts - 1:
                time.sleep(1.2)
                continue
            raise RuntimeError(friendly_api_error_message(detail=str(exc), provider=provider)) from exc

    raise RuntimeError(friendly_api_error_message(detail=str(last_error or ""), provider=provider))


def _call_openai_compatible_service(
    ai_config: dict,
    api_key: str,
    messages: list[dict],
    endpoint: str,
    model: str,
    temperature: float,
) -> str:
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }
    data = _request_json(
        endpoint,
        payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        provider=str(ai_config.get("provider") or "OpenAI compatível"),
    )

    try:
        content = data["choices"][0]["message"]["content"]
    except Exception as exc:
        raise RuntimeError("Resposta da API em formato inesperado para OpenAI compatível.") from exc

    return (content or "").strip()


def _call_anthropic_service(
    ai_config: dict,
    api_key: str,
    messages: list[dict],
    endpoint: str,
    model: str,
    temperature: float,
) -> str:
    try:
        max_tokens = int(ai_config.get("max_output_tokens", DEFAULT_AI_CONFIG["max_output_tokens"]))
    except Exception:
        max_tokens = DEFAULT_AI_CONFIG["max_output_tokens"]
    max_tokens = max(128, min(max_tokens, 8192))

    system_prompt = ""
    user_messages: list[dict] = []
    for message in messages:
        role = message.get("role")
        content = message.get("content", "")
        if role == "system":
            system_prompt = f"{system_prompt}\n\n{content}".strip() if system_prompt else str(content)
        else:
            user_messages.append({"role": "assistant" if role == "assistant" else "user", "content": str(content)})

    if not user_messages:
        user_messages = [{"role": "user", "content": ""}]

    payload = {
        "model": model,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "messages": user_messages,
    }
    if system_prompt:
        payload["system"] = system_prompt

    data = _request_json(
        endpoint,
        payload,
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        },
        provider=str(ai_config.get("provider") or "Claude"),
    )

    try:
        parts = data.get("content", [])
        texts = []
        for part in parts:
            if isinstance(part, dict):
                if part.get("type") == "text" or "text" in part:
                    texts.append(str(part.get("text", "")))
            elif isinstance(part, str):
                texts.append(part)
        content = "".join(texts).strip()
    except Exception as exc:
        raise RuntimeError("Resposta da API em formato inesperado para Claude/Anthropic.") from exc

    if not content:
        raise RuntimeError("Resposta da API Claude/Anthropic veio sem texto.")
    return content


def call_ai_service(ai_config: dict, api_key: str, action: str, instruction: str, context: str, source_label: str) -> str:
    if not (api_key or "").strip():
        raise RuntimeError("API key não configurada.")

    ai_config = apply_provider_defaults(dict(ai_config or {}))
    endpoint = (ai_config.get("endpoint") or DEFAULT_AI_CONFIG["endpoint"]).strip()
    model = (ai_config.get("model") or DEFAULT_AI_CONFIG["model"]).strip()
    api_format = normalize_ai_api_format(ai_config.get("api_format"), ai_config.get("provider"))
    try:
        temperature = float(ai_config.get("temperature", DEFAULT_AI_CONFIG["temperature"]))
    except Exception:
        temperature = DEFAULT_AI_CONFIG["temperature"]

    messages = build_ai_messages(ai_config, action, instruction, context, source_label)

    if api_format == AI_API_FORMAT_ANTHROPIC:
        return _call_anthropic_service(ai_config, api_key, messages, endpoint, model, temperature)

    return _call_openai_compatible_service(ai_config, api_key, messages, endpoint, model, temperature)


_CLIPBOARD_OP_LOCK = threading.Lock()
_CLIPBOARD_OP_VERSION = 0


def begin_clipboard_operation() -> int:
    """Marca uma nova operação do Atende Rápido sobre o clipboard.

    Isso impede que restaurações atrasadas de uma substituição anterior
    sobrescrevam o texto de uma substituição nova ou um conteúdo copiado
    manualmente pelo usuário.
    """
    global _CLIPBOARD_OP_VERSION
    with _CLIPBOARD_OP_LOCK:
        _CLIPBOARD_OP_VERSION += 1
        return _CLIPBOARD_OP_VERSION


def is_current_clipboard_operation(token: int | None) -> bool:
    if token is None:
        return True
    with _CLIPBOARD_OP_LOCK:
        return token == _CLIPBOARD_OP_VERSION


def copy_clipboard_with_retry(text: str, attempts: int = 3, delay: float = 0.025) -> bool:
    """Prepara o clipboard antes de apagar a sequência digitada.

    A cópia é validada antes do backspace. Se o Windows/clipboard estiver ocupado,
    a sequência digitada é preservada em vez de limpar o campo.
    """
    for _ in range(max(1, attempts)):
        try:
            pyperclip.copy(text)
            if delay > 0:
                time.sleep(delay)
            if pyperclip.paste() == text:
                return True
        except Exception:
            pass
        if delay > 0:
            time.sleep(delay)
    return False


def restore_clipboard_later(
    value: str,
    delay: float = 0.55,
    expected_current: str | None = None,
    token: int | None = None,
) -> None:
    """Restaura o clipboard de forma segura.

    Só restaura se esta ainda for a operação mais recente do Atende Rápido e,
    quando informado, se o clipboard ainda estiver com o texto que o próprio app
    colocou. Assim uma restauração atrasada não cola conteúdo antigo em uma
    próxima sequência e não sobrescreve algo que o usuário copiou manualmente.
    """
    def worker() -> None:
        time.sleep(delay)
        try:
            if not is_current_clipboard_operation(token):
                return
            if expected_current is not None and pyperclip.paste() != expected_current:
                return
            pyperclip.copy(value)
        except Exception:
            pass

    threading.Thread(target=worker, daemon=True).start()


class SequenceEngine:
    def __init__(self, status_callback, ai_callback=None, paste_ai_callback=None):
        self.status_callback = status_callback
        self.ai_callback = ai_callback
        self.paste_ai_callback = paste_ai_callback
        self.listener = None
        self.active = False
        self.replacing = False
        self.buffer = ""
        self.triggers = []
        self.ai_hotkeys = get_ai_hotkeys()
        self.max_sequence_len = 2
        self.lock = threading.Lock()
        self.pressed_keys: set[str] = set()
        self.hotkey_fired: set[str] = set()
        self.hotkeys_suspended = False
        self.replacement_timing = get_replacement_timing({})

    def set_status(self, message: str) -> None:
        self.status_callback(message)

    def refresh_max_sequence_len(self) -> None:
        trigger_lengths = [len(row["sequencia"]) for row in self.triggers if row.get("sequencia")]
        self.max_sequence_len = max(trigger_lengths + [2])

    def set_triggers(self, triggers: list[dict]) -> None:
        valid = []
        for item in triggers:
            sequence = normalize_sequence(item.get("sequencia", ""))
            text = item.get("texto", "")
            title = item.get("titulo", "Sem título")
            if sequence and text.strip():
                valid.append(
                    {
                        "id": item.get("id") or slugify(title),
                        "sequencia": sequence,
                        "titulo": title,
                        "texto": text,
                    }
                )

        valid.sort(key=lambda row: len(row["sequencia"]), reverse=True)

        with self.lock:
            self.triggers = valid
            self.refresh_max_sequence_len()
            self.buffer = ""

    def set_ai_hotkeys(self, hotkeys: dict | None) -> None:
        with self.lock:
            self.ai_hotkeys = get_ai_hotkeys({"hotkeys": hotkeys or {}})
            self.hotkey_fired = set()

    def set_replacement_timing(self, timing: dict | None) -> None:
        with self.lock:
            self.replacement_timing = get_replacement_timing({"replacement_timing": timing or {}})

    def set_hotkeys_suspended(self, suspended: bool) -> None:
        with self.lock:
            self.hotkeys_suspended = bool(suspended)
            self.hotkey_fired = set()

    def start(self) -> None:
        if self.active:
            return

        self.active = True
        self.buffer = ""
        self.pressed_keys = set()
        self.hotkey_fired = set()
        self.listener = keyboard.Listener(on_press=self.on_press, on_release=self.on_release)
        self.listener.daemon = True
        self.listener.start()

    def stop(self) -> None:
        if not self.active:
            return

        self.active = False
        self.buffer = ""
        self.pressed_keys = set()
        self.hotkey_fired = set()
        if self.listener:
            try:
                self.listener.stop()
            except Exception:
                pass
            finally:
                self.listener = None

    def key_id(self, key) -> str | None:
        alt_keys = {keyboard.Key.alt, keyboard.Key.alt_l, keyboard.Key.alt_r}
        alt_gr = getattr(keyboard.Key, "alt_gr", None)
        if alt_gr is not None:
            alt_keys.add(alt_gr)
        if key in alt_keys:
            return "alt"
        if key in {keyboard.Key.ctrl, keyboard.Key.ctrl_l, keyboard.Key.ctrl_r}:
            return "ctrl"
        if key in {keyboard.Key.shift, keyboard.Key.shift_l, keyboard.Key.shift_r}:
            return "shift"

        special_map = {
            keyboard.Key.backspace: "backspace",
            keyboard.Key.space: "space",
            keyboard.Key.enter: "enter",
            keyboard.Key.tab: "tab",
            keyboard.Key.esc: "escape",
            keyboard.Key.insert: "insert",
            keyboard.Key.delete: "delete",
            keyboard.Key.home: "home",
            keyboard.Key.end: "end",
            keyboard.Key.page_up: "page_up",
            keyboard.Key.page_down: "page_down",
            keyboard.Key.up: "up",
            keyboard.Key.down: "down",
            keyboard.Key.left: "left",
            keyboard.Key.right: "right",
        }
        if key in special_map:
            return special_map[key]

        try:
            for index in range(1, 13):
                if key == getattr(keyboard.Key, f"f{index}"):
                    return f"f{index}"
        except Exception:
            pass

        try:
            if hasattr(key, "char") and key.char and len(str(key.char)) == 1 and str(key.char).isprintable():
                return str(key.char).lower()
        except Exception:
            pass

        try:
            vk = getattr(key, "vk", None)
            if isinstance(vk, int):
                if 65 <= vk <= 90:
                    return chr(vk).lower()
                if 48 <= vk <= 57:
                    return chr(vk)
                if 96 <= vk <= 105:
                    return str(vk - 96)
        except Exception:
            pass

        return None

    def on_press(self, key) -> None:
        if not self.active or self.replacing:
            return

        key_id = self.key_id(key)
        if key_id:
            self.pressed_keys.add(key_id)

        with self.lock:
            hotkeys_suspended = self.hotkeys_suspended

        if not hotkeys_suspended and self.handle_global_hotkeys():
            with self.lock:
                self.buffer = ""
            return

        if current_process_has_focus():
            return

        if "alt" in self.pressed_keys or "ctrl" in self.pressed_keys:
            return

        char = self.key_to_char(key)
        if char is None:
            self.handle_special_key(key)
            return

        with self.lock:
            self.buffer += char.lower()
            self.buffer = self.buffer[-self.max_sequence_len:]
            matched = None
            for row in self.triggers:
                if self.buffer.endswith(row["sequencia"]):
                    matched = dict(row)
                    break

        if matched:
            threading.Thread(target=self.replace_sequence, args=(matched,), daemon=True).start()

    def on_release(self, key) -> None:
        key_id = self.key_id(key)
        if key_id:
            self.pressed_keys.discard(key_id)
        if not {"alt", "ctrl", "shift"}.intersection(self.pressed_keys):
            self.hotkey_fired.clear()

    def handle_global_hotkeys(self) -> bool:
        keys = set(self.pressed_keys)

        with self.lock:
            hotkeys = dict(self.ai_hotkeys)

        candidates = []
        for action, hotkey in hotkeys.items():
            required = parse_hotkey(hotkey)
            if required:
                candidates.append((action, required))

        # Atalhos mais específicos vêm antes. Ex.: alt+shift+i não deve cair em alt+i.
        candidates.sort(key=lambda item: len(item[1]), reverse=True)

        for action, required in candidates:
            if required.issubset(keys):
                if action == "read_screen":
                    return self.fire_hotkey(action, lambda: self.ai_callback("screen") if self.ai_callback else None)
                if action == "paste_result":
                    return self.fire_hotkey(action, self.paste_ai_callback)
                return self.fire_hotkey(action, lambda: self.ai_callback("selection") if self.ai_callback else None)

        return False

    def fire_hotkey(self, name: str, callback) -> bool:
        if name in self.hotkey_fired:
            return True
        self.hotkey_fired.add(name)
        if callback:
            threading.Thread(target=callback, daemon=True).start()
        return True

    def key_to_char(self, key) -> str | None:
        try:
            if hasattr(key, "char") and key.char:
                char = key.char
                if len(char) == 1 and char.isprintable():
                    return char
        except Exception:
            return None
        return None

    def handle_special_key(self, key) -> None:
        with self.lock:
            if key == keyboard.Key.backspace:
                self.buffer = self.buffer[:-1]
            elif key in {
                keyboard.Key.shift, keyboard.Key.shift_l, keyboard.Key.shift_r,
                keyboard.Key.ctrl, keyboard.Key.ctrl_l, keyboard.Key.ctrl_r,
                keyboard.Key.alt, keyboard.Key.alt_l, keyboard.Key.alt_r,
            }:
                return
            else:
                self.buffer = ""


    def replace_sequence(self, row: dict) -> None:
        sequence = row["sequencia"]
        text = row["texto"]
        title = row["titulo"]

        self.replacing = True
        try:
            with self.lock:
                timing = dict(self.replacement_timing)

            settle_delay = float(timing.get("input_settle_delay", DEFAULT_REPLACEMENT_TIMING["input_settle_delay"]))
            if settle_delay > 0:
                time.sleep(settle_delay)

            try:
                original_clipboard = pyperclip.paste()
            except Exception:
                original_clipboard = ""

            clipboard_token = begin_clipboard_operation()
            if not copy_clipboard_with_retry(
                text,
                attempts=int(timing.get("clipboard_copy_attempts", DEFAULT_REPLACEMENT_TIMING["clipboard_copy_attempts"])),
                delay=float(timing.get("clipboard_copy_delay", DEFAULT_REPLACEMENT_TIMING["clipboard_copy_delay"])),
            ):
                self.set_status("Falha ao preparar área de transferência. Sequência preservada.")
                return

            # Garante que nenhuma tecla modificadora presa pelo dispositivo interfira no Ctrl+V.
            for modifier in ("ctrl", "alt", "shift"):
                try:
                    pyautogui.keyUp(modifier)
                except Exception:
                    pass

            pyautogui.press(
                "backspace",
                presses=len(sequence),
                interval=float(timing.get("backspace_interval", DEFAULT_REPLACEMENT_TIMING["backspace_interval"])),
            )
            before_paste_delay = float(timing.get("before_paste_delay", DEFAULT_REPLACEMENT_TIMING["before_paste_delay"]))
            if before_paste_delay > 0:
                time.sleep(before_paste_delay)
            pyautogui.hotkey("ctrl", "v")
            after_paste_delay = float(timing.get("after_paste_delay", DEFAULT_REPLACEMENT_TIMING["after_paste_delay"]))
            if after_paste_delay > 0:
                time.sleep(after_paste_delay)

            restore_clipboard_later(
                original_clipboard,
                delay=float(timing.get("clipboard_restore_delay", DEFAULT_REPLACEMENT_TIMING["clipboard_restore_delay"])),
                expected_current=text,
                token=clipboard_token,
            )

            with self.lock:
                self.buffer = ""

            self.set_status(f"Texto inserido: {sequence} — {title}")
        except Exception as exc:
            self.set_status(f"Falha ao inserir texto: {sanitize_error(str(exc))}")
        finally:
            self.replacing = False


class AISettingsDialog:
    def __init__(self, app: "AtendeRapidoApp"):
        self.app = app
        self.window = tk.Toplevel(app.root)
        self.window.title("Configurações de IA")
        self.window.geometry("800x660")
        self.window.minsize(740, 560)
        self.window.transient(app.root)
        self.window.grab_set()
        self.app.engine.set_hotkeys_suspended(True)
        self.capture_target_var: tk.StringVar | None = None
        self.capture_previous_value = ""
        self.capture_modifiers: set[str] = set()
        self.capture_press_bind = None
        self.capture_release_bind = None

        ai_config = get_ai_config(app.config_data)
        self.enabled_var = tk.BooleanVar(value=bool(ai_config.get("enabled")))
        self.provider_var = tk.StringVar(value=ai_config.get("provider", "OpenAI"))
        self.api_format_var = tk.StringVar(value=ai_api_format_label(ai_config.get("api_format")))
        self.endpoint_var = tk.StringVar(value=ai_config.get("endpoint", DEFAULT_AI_CONFIG["endpoint"]))
        self.model_var = tk.StringVar(value=ai_config.get("model", DEFAULT_AI_CONFIG["model"]))
        self.temperature_var = tk.StringVar(value=str(ai_config.get("temperature", DEFAULT_AI_CONFIG["temperature"])))
        self.max_context_var = tk.StringVar(value=str(ai_config.get("max_context_chars", DEFAULT_AI_CONFIG["max_context_chars"])))
        self.max_output_var = tk.StringVar(value=str(ai_config.get("max_output_tokens", DEFAULT_AI_CONFIG["max_output_tokens"])))
        self.new_key_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Chave configurada" if has_api_key() else "Chave não configurada")
        self.test_status_var = tk.StringVar(value="")
        hotkeys = get_ai_hotkeys(ai_config)
        self.hotkey_open_var = tk.StringVar(value=hotkeys.get("open_panel", DEFAULT_AI_HOTKEYS["open_panel"]))
        self.hotkey_screen_var = tk.StringVar(value=hotkeys.get("read_screen", DEFAULT_AI_HOTKEYS["read_screen"]))
        self.hotkey_paste_var = tk.StringVar(value=hotkeys.get("paste_result", DEFAULT_AI_HOTKEYS["paste_result"]))

        self.build_ui(ai_config)
        self.window.protocol("WM_DELETE_WINDOW", self.close)

    def build_ui(self, ai_config: dict) -> None:
        outer = ttk.Frame(self.window)
        outer.pack(fill=tk.BOTH, expand=True)

        # Conteúdo rolável para telas menores. Os botões ficam fora do scroll,
        # sempre visíveis na parte inferior da janela.
        canvas = tk.Canvas(outer, highlightthickness=0)
        scrollbar = ttk.Scrollbar(outer, orient=tk.VERTICAL, command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        frame = ttk.Frame(canvas, padding=14)
        window_id = canvas.create_window((0, 0), window=frame, anchor="nw")

        def update_scroll_region(_event=None) -> None:
            canvas.configure(scrollregion=canvas.bbox("all"))

        def update_canvas_width(event) -> None:
            canvas.itemconfigure(window_id, width=event.width)

        frame.bind("<Configure>", update_scroll_region)
        canvas.bind("<Configure>", update_canvas_width)
        canvas.bind_all("<MouseWheel>", lambda event: canvas.yview_scroll(int(-1 * (event.delta / 120)), "units"))

        ttk.Label(frame, text="IA Universal", font=("Segoe UI", 15, "bold")).pack(anchor=tk.W)
        ttk.Label(
            frame,
            text="A chave é salva protegida localmente e não será exibida após salvar.",
            foreground="#555555",
        ).pack(anchor=tk.W, pady=(2, 12))

        ttk.Checkbutton(frame, text="Ativar recursos de IA", variable=self.enabled_var).pack(anchor=tk.W, pady=(0, 8))

        grid = ttk.Frame(frame)
        grid.pack(fill=tk.X)
        grid.columnconfigure(1, weight=1)

        ttk.Label(grid, text="Provedor").grid(row=0, column=0, sticky=tk.W, pady=4)
        provider_combo = ttk.Combobox(grid, textvariable=self.provider_var, values=AI_PROVIDER_NAMES, state="readonly", width=22)
        provider_combo.grid(row=0, column=1, sticky=tk.W, padx=(12, 0), pady=4)
        provider_combo.bind("<<ComboboxSelected>>", self.on_provider_selected)

        ttk.Label(grid, text="Formato API").grid(row=1, column=0, sticky=tk.W, pady=4)
        ttk.Combobox(
            grid,
            textvariable=self.api_format_var,
            values=list(AI_API_FORMAT_LABELS.values()),
            state="readonly",
            width=22,
        ).grid(row=1, column=1, sticky=tk.W, padx=(12, 0), pady=4)

        ttk.Label(grid, text="Endpoint").grid(row=2, column=0, sticky=tk.W, pady=4)
        ttk.Entry(grid, textvariable=self.endpoint_var).grid(row=2, column=1, sticky=tk.EW, padx=(12, 0), pady=4)

        ttk.Label(grid, text="Modelo").grid(row=3, column=0, sticky=tk.W, pady=4)
        ttk.Entry(grid, textvariable=self.model_var).grid(row=3, column=1, sticky=tk.EW, padx=(12, 0), pady=4)

        ttk.Label(grid, text="Temperatura").grid(row=4, column=0, sticky=tk.W, pady=4)
        ttk.Entry(grid, textvariable=self.temperature_var, width=12).grid(row=4, column=1, sticky=tk.W, padx=(12, 0), pady=4)

        ttk.Label(grid, text="Limite contexto").grid(row=5, column=0, sticky=tk.W, pady=4)
        ttk.Entry(grid, textvariable=self.max_context_var, width=12).grid(row=5, column=1, sticky=tk.W, padx=(12, 0), pady=4)

        ttk.Label(grid, text="Limite resposta").grid(row=6, column=0, sticky=tk.W, pady=4)
        ttk.Entry(grid, textvariable=self.max_output_var, width=12).grid(row=6, column=1, sticky=tk.W, padx=(12, 0), pady=4)

        ttk.Label(
            grid,
            text="OpenAI e Claude são suportados diretamente. OpenRouter, Groq, Ollama/local e Personalizado usam presets editáveis.",
            foreground="#555555",
            wraplength=690,
        ).grid(row=7, column=0, columnspan=2, sticky=tk.W, pady=(4, 0))

        hotkeys_box = ttk.LabelFrame(frame, text="Atalhos globais da IA", padding=10)
        hotkeys_box.pack(fill=tk.X, pady=(12, 8))
        hotkeys_box.columnconfigure(1, weight=1)
        hotkeys_box.columnconfigure(3, weight=1)
        ttk.Label(
            hotkeys_box,
            text="Use atalhos globais com Ctrl ou Alt. Você pode digitar manualmente ou clicar em Capturar e pressionar a combinação desejada. Ex.: alt+i, alt+p, ctrl+shift+i.",
            foreground="#555555",
            wraplength=700,
        ).grid(row=0, column=0, columnspan=5, sticky=tk.W, pady=(0, 8))

        self.add_hotkey_row(hotkeys_box, 1, "Abrir IA", self.hotkey_open_var)
        self.add_hotkey_row(hotkeys_box, 2, "Ler janela", self.hotkey_screen_var)
        self.add_hotkey_row(hotkeys_box, 3, "Inserir resultado", self.hotkey_paste_var)

        ttk.Label(
            hotkeys_box,
            text="Padrão em novas instalações: alt+i abre IA, alt+l lê textos da janela ativa, alt+p insere o último resultado no campo selecionado.",
            foreground="#555555",
            wraplength=700,
        ).grid(row=4, column=0, columnspan=5, sticky=tk.W, pady=(4, 0))

        key_box = ttk.LabelFrame(frame, text="API key", padding=10)
        key_box.pack(fill=tk.X, pady=(12, 8))
        key_box.columnconfigure(1, weight=1)

        ttk.Label(key_box, text="Status").grid(row=0, column=0, sticky=tk.W, pady=4)
        ttk.Label(key_box, textvariable=self.status_var, font=("Segoe UI", 10, "bold")).grid(row=0, column=1, sticky=tk.W, padx=(12, 0), pady=4)

        ttk.Label(key_box, text="Nova chave").grid(row=1, column=0, sticky=tk.W, pady=4)
        ttk.Entry(key_box, textvariable=self.new_key_var, show="*").grid(row=1, column=1, sticky=tk.EW, padx=(12, 0), pady=4)

        key_buttons = ttk.Frame(key_box)
        key_buttons.grid(row=2, column=1, sticky=tk.E, padx=(12, 0), pady=(6, 0))
        ttk.Button(key_buttons, text="Remover chave", command=self.remove_key).pack(side=tk.LEFT)
        ttk.Button(key_buttons, text="Testar conexão", command=self.test_connection).pack(side=tk.LEFT, padx=(8, 0))

        ttk.Label(frame, text="Instruções padrão da empresa").pack(anchor=tk.W, pady=(10, 2))
        self.instructions_box = tk.Text(frame, height=5, wrap=tk.WORD, font=("Segoe UI", 10), relief=tk.SOLID, bd=1)
        self.instructions_box.pack(fill=tk.BOTH, expand=False)
        self.instructions_box.insert("1.0", ai_config.get("company_instructions", ""))

        ttk.Label(frame, textvariable=self.test_status_var, foreground="#555555").pack(anchor=tk.W, pady=(8, 0))

        footer = ttk.Frame(self.window, padding=(14, 10, 14, 12))
        footer.pack(fill=tk.X, side=tk.BOTTOM)
        ttk.Separator(self.window).pack(fill=tk.X, side=tk.BOTTOM)
        ttk.Button(footer, text="Cancelar", command=self.close).pack(side=tk.RIGHT)
        ttk.Button(footer, text="Salvar", command=self.save).pack(side=tk.RIGHT, padx=(0, 8))

    def on_provider_selected(self, _event=None) -> None:
        provider = self.provider_var.get().strip()
        preset = AI_PROVIDER_PRESETS.get(provider)
        if not preset:
            return
        self.api_format_var.set(ai_api_format_label(preset.get("api_format")))
        self.endpoint_var.set(preset.get("endpoint", self.endpoint_var.get()))
        self.model_var.set(preset.get("model", self.model_var.get()))
        self.test_status_var.set(f"Preset aplicado: {provider}. Endpoint e modelo continuam editáveis.")

    def add_hotkey_row(self, parent, row: int, label: str, variable: tk.StringVar) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky=tk.W, pady=4)
        entry = ttk.Entry(parent, textvariable=variable, width=18)
        entry.grid(row=row, column=1, sticky=tk.W, padx=(12, 8), pady=4)
        ttk.Button(
            parent,
            text="Capturar",
            command=lambda var=variable: self.start_hotkey_capture(var),
        ).grid(row=row, column=2, sticky=tk.W, padx=(0, 18), pady=4)

    def start_hotkey_capture(self, target_var: tk.StringVar) -> None:
        self.stop_hotkey_capture(restore=False)
        self.capture_target_var = target_var
        self.capture_previous_value = target_var.get()
        self.capture_modifiers = set()
        target_var.set("Pressione o atalho...")
        self.test_status_var.set("Pressione a combinação desejada. Ex.: Alt+I, Alt+P ou Ctrl+Shift+I. Esc cancela.")
        self.window.focus_force()
        self.capture_press_bind = self.window.bind("<KeyPress>", self.on_hotkey_capture_press, add="+")
        self.capture_release_bind = self.window.bind("<KeyRelease>", self.on_hotkey_capture_release, add="+")

    def stop_hotkey_capture(self, restore: bool = False) -> None:
        if self.capture_press_bind:
            try:
                self.window.unbind("<KeyPress>", self.capture_press_bind)
            except Exception:
                pass
        if self.capture_release_bind:
            try:
                self.window.unbind("<KeyRelease>", self.capture_release_bind)
            except Exception:
                pass
        if restore and self.capture_target_var is not None:
            self.capture_target_var.set(self.capture_previous_value)
        self.capture_target_var = None
        self.capture_previous_value = ""
        self.capture_modifiers = set()
        self.capture_press_bind = None
        self.capture_release_bind = None

    def on_hotkey_capture_press(self, event) -> str | None:
        if self.capture_target_var is None:
            return None

        keysym = (getattr(event, "keysym", "") or "").lower()
        if keysym in {"control_l", "control_r", "ctrl_l", "ctrl_r"}:
            self.capture_modifiers.add("ctrl")
            return "break"
        if keysym in {"alt_l", "alt_r", "iso_level3_shift"}:
            self.capture_modifiers.add("alt")
            return "break"
        if keysym in {"shift_l", "shift_r"}:
            self.capture_modifiers.add("shift")
            return "break"
        if keysym in {"escape", "esc"}:
            self.stop_hotkey_capture(restore=True)
            self.test_status_var.set("Captura de atalho cancelada.")
            return "break"

        main_key = hotkey_capture_key_name(keysym)
        if not main_key:
            return "break"

        # Tk nem sempre envia KeyPress do Alt antes da tecla principal em todas as versões.
        # Por isso também lê alguns bits de estado conhecidos para Ctrl/Shift/Alt.
        state = int(getattr(event, "state", 0) or 0)
        modifiers = set(self.capture_modifiers)
        if state & 0x0004:
            modifiers.add("ctrl")
        if state & 0x0001:
            modifiers.add("shift")
        if state & 0x0008 or state & 0x20000:
            modifiers.add("alt")

        hotkey = normalize_hotkey("+".join(list(modifiers) + [main_key]))
        self.capture_target_var.set(hotkey)
        self.stop_hotkey_capture(restore=False)
        self.test_status_var.set(f"Atalho capturado: {hotkey}")
        return "break"

    def on_hotkey_capture_release(self, event) -> str | None:
        if self.capture_target_var is None:
            return None
        keysym = (getattr(event, "keysym", "") or "").lower()
        if keysym in {"control_l", "control_r", "ctrl_l", "ctrl_r"}:
            self.capture_modifiers.discard("ctrl")
        elif keysym in {"alt_l", "alt_r", "iso_level3_shift"}:
            self.capture_modifiers.discard("alt")
        elif keysym in {"shift_l", "shift_r"}:
            self.capture_modifiers.discard("shift")
        return "break"

    def collect_config(self) -> dict:
        try:
            temperature = float(str(self.temperature_var.get()).replace(",", "."))
        except Exception:
            temperature = DEFAULT_AI_CONFIG["temperature"]

        try:
            max_context = int(self.max_context_var.get())
        except Exception:
            max_context = DEFAULT_AI_CONFIG["max_context_chars"]

        try:
            max_output = int(self.max_output_var.get())
        except Exception:
            max_output = DEFAULT_AI_CONFIG["max_output_tokens"]

        max_context = max(1000, min(max_context, 100000))
        max_output = max(128, min(max_output, 8192))
        hotkeys = {
            "open_panel": normalize_hotkey(self.hotkey_open_var.get()),
            "read_screen": normalize_hotkey(self.hotkey_screen_var.get()),
            "paste_result": normalize_hotkey(self.hotkey_paste_var.get()),
        }
        return {
            "enabled": bool(self.enabled_var.get()),
            "provider": self.provider_var.get().strip() or "OpenAI",
            "api_format": ai_api_format_from_label(self.api_format_var.get()),
            "endpoint": self.endpoint_var.get().strip() or DEFAULT_AI_CONFIG["endpoint"],
            "model": self.model_var.get().strip() or DEFAULT_AI_CONFIG["model"],
            "temperature": temperature,
            "max_context_chars": max_context,
            "max_output_tokens": max_output,
            "company_instructions": self.instructions_box.get("1.0", tk.END).rstrip("\n"),
            "hotkeys": hotkeys,
        }

    def save(self) -> None:
        try:
            config = self.collect_config()
            ok, message = validate_ai_hotkeys(config.get("hotkeys", {}))
            if not ok:
                messagebox.showwarning(APP_NAME, message)
                return

            new_key = self.new_key_var.get().strip()
            if new_key:
                save_api_key(new_key)
                self.new_key_var.set("")
                self.status_var.set("Chave configurada")

            self.app.save_ai_config(config)
            self.app.set_status("Configurações de IA salvas.")
            self.close()
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Falha ao salvar IA:\n{sanitize_error(str(exc))}")

    def remove_key(self) -> None:
        if not messagebox.askyesno(APP_NAME, "Remover a API key configurada?"):
            return
        try:
            delete_api_key()
            self.new_key_var.set("")
            self.status_var.set("Chave não configurada")
            self.app.set_status("API key removida.")
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Falha ao remover chave:\n{sanitize_error(str(exc))}")

    def test_connection(self) -> None:
        self.test_status_var.set("Testando conexão...")
        config = self.collect_config()
        new_key = self.new_key_var.get().strip()

        def worker() -> None:
            try:
                api_key = new_key or load_api_key()
                result = call_ai_service(
                    config,
                    api_key,
                    "Criar texto",
                    "Responda apenas: conexão ok",
                    "Teste de conexão do Atende Rápido.",
                    "Teste",
                )
                status = "Conexão OK." if result else "Conexão respondeu sem texto."
            except Exception as exc:
                status = f"Falha no teste: {sanitize_error(str(exc))}"
            self.window.after(0, lambda: self.test_status_var.set(status))

        threading.Thread(target=worker, daemon=True).start()

    def close(self) -> None:
        self.stop_hotkey_capture(restore=True)
        self.app.engine.set_hotkeys_suspended(False)
        try:
            self.window.grab_release()
        except Exception:
            pass
        try:
            self.window.destroy()
        except Exception:
            pass


class AIPanel:
    def __init__(self, app: "AtendeRapidoApp", context: str = "", source_label: str = "Manual"):
        self.app = app
        self.window = tk.Toplevel(app.root)
        self.window.withdraw()
        self.window.title("Atende Rápido IA")
        self.window.geometry("760x680")
        self.window.minsize(560, 520)
        self.window.attributes("-topmost", True)
        self.source_label = source_label or "Manual"
        self.generating = False
        self.idle_alpha = 0.88
        self.active_alpha = 0.98

        self.action_var = tk.StringVar(value="Responder mensagem")
        self.source_var = tk.StringVar(value=self.source_label)
        self.context_label_var = tk.StringVar()
        self.context_help_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Edite o contexto/instrução e clique em Gerar.")

        self.set_idle_transparency()
        self.build_ui(context)
        self.update_action_hint()
        self.window.bind("<ButtonPress>", self.on_user_interaction, add="+")
        self.window.bind("<KeyPress>", self.on_user_interaction, add="+")
        self.window.bind("<Escape>", lambda _event: self.window.withdraw())
        self.window.bind("<Control-Return>", lambda _event: self.generate())
        self.window.protocol("WM_DELETE_WINDOW", self.window.withdraw)

    def build_ui(self, context: str) -> None:
        frame = ttk.Frame(self.window, padding=12)
        frame.pack(fill=tk.BOTH, expand=True)

        header = ttk.Frame(frame)
        header.pack(fill=tk.X)
        ttk.Label(header, text="Atende Rápido IA", font=("Segoe UI", 15, "bold")).pack(side=tk.LEFT)
        hotkeys_help = format_ai_hotkeys_help(get_ai_config(self.app.config_data))
        ttk.Label(header, text=hotkeys_help, foreground="#555555").pack(side=tk.RIGHT)

        top = ttk.Frame(frame)
        top.pack(fill=tk.X, pady=(10, 6))
        top.columnconfigure(1, weight=1)
        top.columnconfigure(3, weight=1)

        ttk.Label(top, text="Fonte").grid(row=0, column=0, sticky=tk.W)
        ttk.Entry(top, textvariable=self.source_var, state="readonly").grid(row=0, column=1, sticky=tk.EW, padx=(8, 16))
        ttk.Label(top, text="Ação").grid(row=0, column=2, sticky=tk.W)
        self.action_combo = ttk.Combobox(top, textvariable=self.action_var, values=AI_ACTIONS, state="readonly", width=24)
        self.action_combo.grid(row=0, column=3, sticky=tk.EW, padx=(8, 0))
        self.action_combo.bind("<<ComboboxSelected>>", self.on_action_change)

        ttk.Label(frame, textvariable=self.context_label_var).pack(anchor=tk.W, pady=(6, 2))
        ttk.Label(frame, textvariable=self.context_help_var, foreground="#555555", wraplength=710).pack(anchor=tk.W, pady=(0, 2))
        self.context_box = tk.Text(frame, height=9, wrap=tk.WORD, font=("Segoe UI", 10), relief=tk.SOLID, bd=1)
        self.context_box.pack(fill=tk.BOTH, expand=True)
        self.context_box.insert("1.0", context or "")

        ttk.Label(frame, text="Instrução extra").pack(anchor=tk.W, pady=(8, 2))
        self.instruction_box = tk.Text(frame, height=3, wrap=tk.WORD, font=("Segoe UI", 10), relief=tk.SOLID, bd=1)
        self.instruction_box.pack(fill=tk.X)

        actions = ttk.Frame(frame)
        actions.pack(fill=tk.X, pady=(10, 8))
        ttk.Button(actions, text="Gerar", command=self.generate).pack(side=tk.LEFT)
        ttk.Button(actions, text="Copiar resultado", command=self.copy_result).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(actions, text="Preparar inserção", command=self.prepare_insert).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(actions, text="Limpar", command=self.clear_result).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(actions, text="Fechar", command=self.window.withdraw).pack(side=tk.RIGHT)

        ttk.Label(frame, text="Resultado editável").pack(anchor=tk.W, pady=(2, 2))
        self.result_box = tk.Text(frame, height=9, wrap=tk.WORD, font=("Segoe UI", 10), relief=tk.SOLID, bd=1)
        self.result_box.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, textvariable=self.status_var, foreground="#555555").pack(anchor=tk.W, pady=(8, 0))

    def set_idle_transparency(self) -> None:
        try:
            self.window.attributes("-alpha", self.idle_alpha)
        except Exception:
            pass

    def set_active_transparency(self) -> None:
        try:
            self.window.attributes("-alpha", self.active_alpha)
        except Exception:
            pass

    def on_user_interaction(self, _event=None) -> None:
        self.set_active_transparency()

    def on_action_change(self, _event=None) -> None:
        self.set_active_transparency()
        self.update_action_hint()

    def update_action_hint(self) -> None:
        action = self.action_var.get() or "Personalizado"
        if action == "Responder mensagem":
            self.context_label_var.set("Mensagem a responder")
            self.context_help_var.set(
                "Cole, selecione ou leia a mensagem que precisa de resposta. A IA vai gerar somente a resposta, usando a instrução extra ou as instruções padrão da IA."
            )
        elif action in ("Responder", "Responder conversa"):
            self.context_label_var.set("Conversa cliente/atendente")
            self.context_help_var.set(
                "Cole ou selecione a conversa com cliente e atendente. A IA deve gerar somente a próxima resposta do atendente para o cliente."
            )
        else:
            self.context_label_var.set("Texto/contexto")
            self.context_help_var.set("Texto selecionado, texto lido da janela ativa ou conteúdo manual que a IA deve usar como base.")

    def position_near_cursor(self) -> None:
        try:
            self.window.update_idletasks()
            width = max(self.window.winfo_width(), 760)
            height = max(self.window.winfo_height(), 680)
            cursor_x, cursor_y = pyautogui.position()
            screen_w = self.window.winfo_screenwidth()
            screen_h = self.window.winfo_screenheight()
            x = int(cursor_x) + 18
            y = int(cursor_y) + 18
            if x + width > screen_w - 10:
                x = max(10, int(cursor_x) - width - 18)
            if y + height > screen_h - 50:
                y = max(10, int(cursor_y) - height - 18)
            self.window.geometry(f"{width}x{height}+{x}+{y}")
        except Exception:
            pass

    def show(self) -> None:
        try:
            self.set_idle_transparency()
            self.position_near_cursor()
            self.window.deiconify()
            self.window.lift()
        except Exception:
            pass

    def update_context(self, context: str, source_label: str) -> None:
        self.source_label = source_label or "Manual"
        self.source_var.set(self.source_label)
        self.context_box.delete("1.0", tk.END)
        self.context_box.insert("1.0", context or "")
        self.status_var.set("Contexto atualizado. Revise antes de enviar para a IA.")
        self.show()

    def get_context(self) -> str:
        return self.context_box.get("1.0", tk.END).rstrip("\n")

    def get_instruction(self) -> str:
        return self.instruction_box.get("1.0", tk.END).rstrip("\n")

    def get_result(self) -> str:
        return self.result_box.get("1.0", tk.END).rstrip("\n")

    def generate(self) -> None:
        if self.generating:
            return

        ai_config = get_ai_config(self.app.config_data)
        if not ai_config.get("enabled"):
            messagebox.showwarning(APP_NAME, "Ative a IA nas configurações antes de gerar.")
            return

        try:
            api_key = load_api_key()
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Não foi possível ler a API key protegida:\n{sanitize_error(str(exc))}")
            return

        if not api_key:
            messagebox.showwarning(APP_NAME, "Configure a API key antes de usar a IA.")
            return

        context = self.get_context()
        instruction = self.get_instruction()
        action = self.action_var.get() or "Personalizado"
        source_label = self.source_var.get() or self.source_label
        max_chars = int(ai_config.get("max_context_chars", DEFAULT_AI_CONFIG["max_context_chars"]))
        if len(context) > max_chars:
            context = context[:max_chars]

        self.generating = True
        self.status_var.set("Gerando resposta...")

        def worker() -> None:
            try:
                result = call_ai_service(ai_config, api_key, action, instruction, context, source_label)
                def ok() -> None:
                    self.result_box.delete("1.0", tk.END)
                    self.result_box.insert("1.0", result)
                    self.app.last_ai_result = result
                    self.status_var.set("Resultado gerado. Revise, copie ou prepare a inserção.")
                    self.app.set_status("IA: resultado gerado.")
                self.window.after(0, ok)
            except Exception as exc:
                message = sanitize_error(str(exc))
                self.window.after(0, lambda: self.status_var.set(f"Falha ao gerar: {message}"))
                self.app.set_status_threadsafe(f"IA: falha ao gerar resposta.")
            finally:
                self.generating = False

        threading.Thread(target=worker, daemon=True).start()

    def copy_result(self) -> None:
        result = self.get_result()
        if not result.strip():
            self.status_var.set("Não há resultado para copiar.")
            return
        pyperclip.copy(result)
        self.app.last_ai_result = result
        self.status_var.set("Resultado copiado.")
        self.app.set_status("IA: resultado copiado.")

    def prepare_insert(self) -> None:
        result = self.get_result()
        if not result.strip():
            self.status_var.set("Não há resultado para inserir.")
            return
        self.app.last_ai_result = result
        paste_hotkey = get_ai_hotkeys(get_ai_config(self.app.config_data)).get("paste_result", DEFAULT_AI_HOTKEYS["paste_result"])
        insert_hint = f"pressione {paste_hotkey}"
        self.status_var.set(f"Pronto. Clique no campo desejado e {insert_hint}.")
        self.app.set_status(f"IA: clique no campo desejado e {insert_hint}.")

    def clear_result(self) -> None:
        self.result_box.delete("1.0", tk.END)
        self.status_var.set("Resultado limpo.")


class AtendeRapidoApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(f"{APP_NAME} - v{APP_VERSION}")
        self.root.geometry("900x560")
        self.root.minsize(820, 500)

        try:
            icon_file = resource_path("icons/icon.ico")
            if icon_file.exists():
                self.root.iconbitmap(str(icon_file))
        except Exception:
            pass

        self.config_data = load_config()
        self.triggers = self.config_data.get("triggers", [])
        self.selected_index: int | None = None
        self.ai_panel: AIPanel | None = None
        self.last_ai_result = ""

        self.sequence_var = tk.StringVar()
        self.title_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ativado — digite uma sequência em qualquer campo de texto.")
        self.active_var = tk.BooleanVar(value=True)
        self.startup_var = tk.BooleanVar(value=bool(self.config_data.get("start_with_windows", False)))

        self.engine = SequenceEngine(
            self.set_status_threadsafe,
            ai_callback=self.handle_ai_hotkey,
            paste_ai_callback=self.paste_ai_result,
        )
        self.tray_icon = None
        self.tray_thread = None
        self.tray_lock = threading.Lock()
        self.quitting = False
        self.window_hidden = False

        self.build_ui()
        self.refresh_table(select_index=0)
        self.apply_engine_config()
        self.engine.start()
        self.update_toggle_button()

        self.root.protocol("WM_DELETE_WINDOW", self.hide_to_tray)
        self.root.bind("<Unmap>", self.on_unmap)

    def build_ui(self) -> None:
        style = ttk.Style()
        style.configure("Title.TLabel", font=("Segoe UI", 18, "bold"))
        style.configure("Sub.TLabel", font=("Segoe UI", 10))
        style.configure("Status.TLabel", font=("Segoe UI", 10, "bold"))
        style.configure("Primary.TButton", font=("Segoe UI", 11, "bold"), padding=(14, 7))

        root_frame = ttk.Frame(self.root, padding=14)
        root_frame.pack(fill=tk.BOTH, expand=True)

        header = ttk.Frame(root_frame)
        header.pack(fill=tk.X)

        title_area = ttk.Frame(header)
        title_area.pack(side=tk.LEFT, fill=tk.X, expand=True)

        ttk.Label(title_area, text=APP_NAME, style="Title.TLabel").pack(anchor=tk.W)
        ttk.Label(
            title_area,
            text="Digite uma sequência curta, como q1 ou q-, e ela será substituída pelo texto configurado.",
            style="Sub.TLabel",
        ).pack(anchor=tk.W, pady=(2, 0))
        ttk.Label(
            title_area,
            text="Criado por: Gaier_On_Board",
            font=("Segoe UI", 8),
            foreground="#777777",
        ).pack(anchor=tk.W, pady=(2, 0))

        self.toggle_button = ttk.Button(header, command=self.toggle_active, style="Primary.TButton")
        self.toggle_button.pack(side=tk.RIGHT)

        main = ttk.Frame(root_frame)
        main.pack(fill=tk.BOTH, expand=True, pady=(14, 10))

        left = ttk.Frame(main)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=False)

        right = ttk.Frame(main)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(14, 0))

        ttk.Label(left, text="Textos configurados", font=("Segoe UI", 11, "bold")).pack(anchor=tk.W, pady=(0, 6))

        columns = ("sequencia", "titulo")
        self.table = ttk.Treeview(left, columns=columns, show="headings", selectmode="browse", height=16)
        self.table.heading("sequencia", text="Seq.")
        self.table.heading("titulo", text="Título")
        self.table.column("sequencia", width=75, anchor=tk.CENTER, stretch=False)
        self.table.column("titulo", width=250, anchor=tk.W)
        self.table.pack(fill=tk.BOTH, expand=True)
        self.table.bind("<<TreeviewSelect>>", self.on_select)

        table_buttons = ttk.Frame(left)
        table_buttons.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(table_buttons, text="Novo", command=self.add_new).pack(side=tk.LEFT)
        ttk.Button(table_buttons, text="Excluir", command=self.delete_selected).pack(side=tk.LEFT, padx=(8, 0))

        ttk.Label(right, text="Configuração do texto", font=("Segoe UI", 11, "bold")).pack(anchor=tk.W, pady=(0, 6))

        form = ttk.Frame(right)
        form.pack(fill=tk.BOTH, expand=True)

        row1 = ttk.Frame(form)
        row1.pack(fill=tk.X)

        seq_frame = ttk.Frame(row1)
        seq_frame.pack(side=tk.LEFT, fill=tk.X, expand=False)
        ttk.Label(seq_frame, text="Sequência").pack(anchor=tk.W)
        self.sequence_entry = ttk.Entry(seq_frame, textvariable=self.sequence_var, width=16)
        self.sequence_entry.pack(anchor=tk.W, pady=(2, 0))

        title_frame = ttk.Frame(row1)
        title_frame.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(12, 0))
        ttk.Label(title_frame, text="Título").pack(anchor=tk.W)
        self.title_entry = ttk.Entry(title_frame, textvariable=self.title_var)
        self.title_entry.pack(fill=tk.X, pady=(2, 0))

        ttk.Label(form, text="Texto").pack(anchor=tk.W, pady=(10, 2))
        self.text_box = tk.Text(form, height=12, wrap=tk.WORD, font=("Segoe UI", 10), relief=tk.SOLID, bd=1)
        self.text_box.pack(fill=tk.BOTH, expand=True)

        helper = (
            "Evite sequências que começam igual a outra já existente. "
            "Ex.: q11 conflita com q1. Para novos textos, prefira q-, q=, q/, q. ou qq."
        )
        ttk.Label(form, text=helper, wraplength=500, foreground="#555555").pack(anchor=tk.W, pady=(8, 0))

        form_buttons = ttk.Frame(form)
        form_buttons.pack(fill=tk.X, pady=(10, 0))
        ttk.Button(form_buttons, text="Aplicar alteração", command=self.apply_edit).pack(side=tk.RIGHT)

        footer = ttk.Frame(root_frame)
        footer.pack(fill=tk.X)

        ttk.Button(footer, text="Salvar Config.", command=self.save).pack(side=tk.LEFT)
        ttk.Button(footer, text="Carregar Config.", command=self.reload).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Checkbutton(footer, text="Iniciar com o Windows", variable=self.startup_var).pack(side=tk.LEFT, padx=(10, 0))
        ttk.Button(footer, text="Abrir IA", command=lambda: self.show_ai_panel("", "Manual")).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(footer, text="Configurar IA", command=self.open_ai_settings).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(footer, text="Sair", command=self.quit_app).pack(side=tk.LEFT, padx=(8, 0))

        ttk.Label(footer, text="Ao fechar ou minimizar, o app fica na bandeja.", foreground="#555555").pack(side=tk.LEFT, padx=(14, 0))
        ttk.Label(footer, textvariable=self.status_var, style="Status.TLabel").pack(side=tk.RIGHT)

    def set_status_threadsafe(self, message: str) -> None:
        try:
            self.root.after(0, lambda: self.status_var.set(message))
        except Exception:
            pass

    def set_status(self, message: str) -> None:
        self.status_var.set(message)

    def current_config_payload(self) -> dict:
        return {
            "app_name": APP_NAME,
            "version": APP_VERSION,
            "start_with_windows": bool(self.startup_var.get()),
            "replacement_timing": get_replacement_timing(self.config_data),
            "triggers": self.triggers,
            "ai": get_ai_config(self.config_data),
        }

    def save_ai_config(self, ai_config: dict) -> None:
        self.config_data["ai"] = get_ai_config({"ai": ai_config})
        save_config(self.current_config_payload())
        self.apply_engine_config()

    def open_ai_settings(self) -> None:
        AISettingsDialog(self)

    def show_ai_panel(self, context: str = "", source_label: str = "Manual") -> None:
        if self.ai_panel is None:
            self.ai_panel = AIPanel(self, context=context, source_label=source_label)
        else:
            try:
                self.ai_panel.update_context(context, source_label)
            except Exception:
                self.ai_panel = AIPanel(self, context=context, source_label=source_label)
        self.ai_panel.show()

    def handle_ai_hotkey(self, source: str) -> None:
        time.sleep(0.25)
        try:
            ai_config = get_ai_config(self.config_data)
            max_chars = int(ai_config.get("max_context_chars", DEFAULT_AI_CONFIG["max_context_chars"]))
        except Exception:
            max_chars = DEFAULT_AI_CONFIG["max_context_chars"]

        if source == "screen":
            context = read_active_window_text(max_chars=max_chars)
            source_label = "Leitura da janela ativa" if context else "Leitura da janela ativa (sem texto detectado)"
        else:
            context = capture_selected_text()
            source_label = "Texto selecionado" if context else "Manual (sem seleção detectada)"

        self.root.after(0, lambda: self.show_ai_panel(context, source_label))

    def paste_ai_result(self) -> None:
        time.sleep(0.22)
        result = (self.last_ai_result or "").strip()
        if not result:
            self.set_status_threadsafe("IA: nenhum resultado preparado para inserir.")
            return

        try:
            original_clipboard = pyperclip.paste()
        except Exception:
            original_clipboard = ""

        try:
            clipboard_token = begin_clipboard_operation()
            if not copy_clipboard_with_retry(result, attempts=3, delay=0.02):
                self.set_status_threadsafe("IA: falha ao preparar área de transferência. Resultado preservado no painel.")
                return
            pyautogui.hotkey("ctrl", "v")
            time.sleep(0.08)
            restore_clipboard_later(original_clipboard, delay=0.45, expected_current=result, token=clipboard_token)
            self.set_status_threadsafe("IA: resultado inserido no campo selecionado.")
        except Exception as exc:
            self.set_status_threadsafe(f"IA: falha ao inserir resultado: {sanitize_error(str(exc))}")

    def update_toggle_button(self) -> None:
        if self.active_var.get():
            self.toggle_button.configure(text="Desativar")
        else:
            self.toggle_button.configure(text="Ativar")
        self.update_tray_menu()

    def toggle_active(self) -> None:
        if self.active_var.get():
            self.engine.stop()
            self.active_var.set(False)
            self.set_status("Desativado")
        else:
            ok, message = validate_all_triggers(self.triggers)
            if not ok:
                messagebox.showwarning(APP_NAME, message)
                self.set_status("Corrija a configuração antes de ativar.")
                return
            self.apply_engine_config()
            self.engine.start()
            self.active_var.set(True)
            self.set_status("Ativado — digite uma sequência em qualquer campo de texto.")
        self.update_toggle_button()

    def toggle_active_from_tray(self, _icon=None, _item=None) -> None:
        self.root.after(0, self.toggle_active)

    def refresh_table(self, select_index: int | None = None) -> None:
        for item in self.table.get_children():
            self.table.delete(item)

        for index, row in enumerate(self.triggers):
            self.table.insert("", tk.END, iid=str(index), values=(row.get("sequencia", ""), row.get("titulo", "")))

        if self.triggers:
            if select_index is None or select_index < 0 or select_index >= len(self.triggers):
                select_index = 0
            self.table.selection_set(str(select_index))
            self.table.focus(str(select_index))
            self.load_form(select_index)
        else:
            self.clear_form()

    def on_select(self, _event=None) -> None:
        selection = self.table.selection()
        if not selection:
            return
        self.load_form(int(selection[0]))

    def load_form(self, index: int) -> None:
        if index < 0 or index >= len(self.triggers):
            return

        self.selected_index = index
        row = self.triggers[index]
        self.sequence_var.set(row.get("sequencia", ""))
        self.title_var.set(row.get("titulo", ""))
        self.text_box.delete("1.0", tk.END)
        self.text_box.insert("1.0", row.get("texto", ""))

    def clear_form(self) -> None:
        self.selected_index = None
        self.sequence_var.set("")
        self.title_var.set("")
        self.text_box.delete("1.0", tk.END)

    def get_form_data(self) -> dict:
        title = self.title_var.get().strip() or "Sem título"
        sequence = normalize_sequence(self.sequence_var.get())
        text = self.text_box.get("1.0", tk.END).rstrip("\n")
        return {
            "id": slugify(title),
            "sequencia": sequence,
            "titulo": title,
            "texto": text,
        }

    def apply_edit(self) -> None:
        if self.selected_index is None:
            messagebox.showwarning(APP_NAME, "Selecione um item para editar.")
            return

        row = self.get_form_data()
        ok, message = validate_sequence(row["sequencia"], self.triggers, skip_index=self.selected_index)
        if not ok:
            messagebox.showwarning(APP_NAME, message)
            self.set_status("Alteração não aplicada.")
            return

        self.triggers[self.selected_index] = row
        self.refresh_table(select_index=self.selected_index)
        self.apply_engine_config()
        self.set_status(f"Alteração aplicada: {row['sequencia']} — {row['titulo']}")

    def add_new(self) -> None:
        sequence = suggest_sequence(self.triggers)
        next_number = len(self.triggers) + 1
        row = {
            "id": f"novo_texto_{next_number}",
            "sequencia": sequence,
            "titulo": f"Novo texto {next_number}",
            "texto": "Digite aqui o texto que será colado.",
        }
        self.triggers.append(row)
        index = len(self.triggers) - 1
        self.refresh_table(select_index=index)
        self.apply_engine_config()
        self.set_status(f"Novo texto criado com sugestão de sequência: {sequence}")

    def delete_selected(self) -> None:
        if self.selected_index is None:
            messagebox.showwarning(APP_NAME, "Selecione um item para excluir.")
            return

        row = self.triggers[self.selected_index]
        confirmed = messagebox.askyesno(APP_NAME, f"Excluir '{row.get('titulo', '')}'?")
        if not confirmed:
            return

        old_index = self.selected_index
        del self.triggers[self.selected_index]
        self.selected_index = None
        next_index = min(old_index, len(self.triggers) - 1) if self.triggers else None
        self.refresh_table(select_index=next_index)
        self.apply_engine_config()
        self.set_status("Item excluído.")

    def apply_engine_config(self) -> None:
        self.engine.set_triggers(self.triggers)
        self.engine.set_ai_hotkeys(get_ai_config(self.config_data).get("hotkeys", {}))
        self.engine.set_replacement_timing(get_replacement_timing(self.config_data))

    def save(self) -> None:
        if self.selected_index is not None:
            row = self.get_form_data()
            ok, message = validate_sequence(row["sequencia"], self.triggers, skip_index=self.selected_index)
            if not ok:
                messagebox.showwarning(APP_NAME, message)
                self.set_status("Configuração não salva.")
                return
            self.triggers[self.selected_index] = row

        ok, message = validate_all_triggers(self.triggers)
        if not ok:
            messagebox.showwarning(APP_NAME, message)
            self.set_status("Configuração não salva.")
            return

        ok, message = validate_ai_hotkeys(get_ai_config(self.config_data).get("hotkeys", {}))
        if not ok:
            messagebox.showwarning(APP_NAME, message)
            self.set_status("Configuração não salva.")
            return

        data = self.current_config_payload()
        startup_ok, startup_message = set_startup_enabled(bool(data.get("start_with_windows", False)))
        if not startup_ok:
            messagebox.showwarning(APP_NAME, startup_message)
            self.set_status("Configuração não salva.")
            return

        save_config(data)
        self.config_data = normalize_config(data)
        self.refresh_table(select_index=self.selected_index)
        self.apply_engine_config()
        self.set_status("Configuração salva.")

    def reload(self) -> None:
        try:
            self.config_data = load_config()
            self.triggers = self.config_data.get("triggers", [])
            self.startup_var.set(bool(self.config_data.get("start_with_windows", False)))
            self.refresh_table(select_index=0)
            self.apply_engine_config()
            self.set_status("Configuração carregada.")
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Não foi possível carregar config.json:\n{exc}")
            self.set_status("Falha ao carregar configuração.")

    def on_unmap(self, event) -> None:
        if self.quitting or self.window_hidden or event.widget != self.root:
            return
        try:
            if self.root.state() == "iconic":
                self.root.after(100, self.hide_to_tray)
        except Exception:
            pass

    def hide_to_tray(self) -> None:
        if self.quitting or self.window_hidden:
            return

        self.window_hidden = True
        self.create_tray_icon()
        try:
            self.root.withdraw()
        except Exception:
            pass
        self.set_status("Minimizado na bandeja.")

    def show_window(self, _icon=None, _item=None) -> None:
        self.root.after(0, self._show_window)

    def _show_window(self) -> None:
        if self.quitting:
            return
        self.window_hidden = False
        try:
            self.root.deiconify()
            self.root.state("normal")
            self.root.lift()
            self.root.focus_force()
        except Exception:
            pass
        self.set_status("Janela aberta.")

    def create_tray_icon(self) -> None:
        with self.tray_lock:
            if self.tray_icon is not None:
                return

            image = load_icon_image()
            menu = pystray.Menu(
                pystray.MenuItem("Abrir", self.show_window, default=True),
                pystray.MenuItem("Abrir IA", self.open_ai_from_tray),
                pystray.MenuItem("Configurar IA", self.open_ai_settings_from_tray),
                pystray.MenuItem(lambda _item: "Desativar" if self.active_var.get() else "Ativar", self.toggle_active_from_tray),
                pystray.MenuItem("Sair", self.quit_app_from_tray),
            )
            self.tray_icon = pystray.Icon(APP_SLUG, image, APP_NAME, menu)
            self.tray_thread = threading.Thread(target=self.tray_icon.run, daemon=True)
            self.tray_thread.start()

    def update_tray_menu(self) -> None:
        if self.tray_icon is not None:
            try:
                self.tray_icon.update_menu()
            except Exception:
                pass

    def open_ai_from_tray(self, _icon=None, _item=None) -> None:
        self.root.after(0, lambda: self.show_ai_panel("", "Manual"))

    def open_ai_settings_from_tray(self, _icon=None, _item=None) -> None:
        self.root.after(0, self.open_ai_settings)

    def quit_app_from_tray(self, _icon=None, _item=None) -> None:
        self.root.after(0, self.quit_app)

    def quit_app(self) -> None:
        if self.quitting:
            return
        self.quitting = True
        try:
            self.engine.stop()
        except Exception:
            pass

        icon = self.tray_icon
        self.tray_icon = None
        if icon is not None:
            try:
                icon.visible = False
            except Exception:
                pass
            try:
                icon.stop()
            except Exception:
                pass

        try:
            self.root.destroy()
        except Exception:
            pass


def main() -> None:
    try:
        ensure_single_instance()
        root = tk.Tk()
        AtendeRapidoApp(root)
        root.mainloop()
    except Exception as exc:
        try:
            messagebox.showerror(APP_NAME, f"Falha inesperada:\n{exc}")
        except Exception:
            print(f"Falha inesperada: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
