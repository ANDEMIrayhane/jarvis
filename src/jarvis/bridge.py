"""Pont Python ↔ JavaScript.

Toutes les méthodes renvoient une chaîne JSON valide. Aucune exception ne
remonte à l'interface : les erreurs sont structurées et sans traceback.

Trois garde-fous structurent ce pont :

* **surface fermée** : `DesktopApi` n'est jamais transmis à pywebview.
  `build_bridge()` construit un dictionnaire de fonctions nommées, sans
  attribut, que la fenêtre enregistre une par une avec `Window.expose()`. Le
  pont est donc créé avec `js_api=None` : pywebview ne peut résoudre que ces
  noms exacts, jamais un chemin imbriqué du type `assistant.handle` ;
* **appels sérialisés** : l'état du pont est mutable et partagé entre le
  thread de la fenêtre et les threads audio/OCR. Sans verrou, deux clics
  peuvent exécuter deux fois la même étape de mission ou écraser le callback
  de streaming ;
* **jetons à usage unique** : les opérations à effet durable exigent un jeton
  émis par le pont lui-même. Un simple booléen venant du JavaScript n'est pas
  une preuve de confirmation : le jeton est lié à une action et à une cible
  précises, et n'est consommable qu'une fois.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from functools import wraps
import json
import logging
import os
from pathlib import Path
from threading import RLock
from typing import Any, Callable

from .actions import CATALOG, SafeActionExecutor
from .apps import InstalledApps
from .assistant import JarvisAssistant
from .audio import BargeInMonitor, Microphone
from .config import Settings
from .confirmations import ConfirmationRegistry
from .events import EventBus
from .hotkey import HotkeyManager
from .models import ModelCatalog
from .module_manager import ModuleManager
from .monitor import SystemMonitor
from .tasks import TaskRegistry
from .vision import ScreenVision

LOG = logging.getLogger("jarvis.bridge")

_CONFIRMABLE = frozenset(
    {
        "install_module",
        "uninstall_module",
        "complete_onboarding",
        "pull_model",
        "mission_next",
    }
)


def serialized(method: Callable[..., str]) -> Callable[..., str]:
    """Sérialise les appels du pont ; un appel bloqué répond `busy`."""

    @wraps(method)
    def wrapper(self: "DesktopApi", *args: Any, **kwargs: Any) -> str:
        if not self._lock.acquire(timeout=self._busy_timeout):
            return self._encode(
                {
                    "ok": False,
                    "code": "busy",
                    "message": "Une opération est déjà en cours. Réessaie dans un instant.",
                }
            )
        try:
            return method(self, *args, **kwargs)
        finally:
            self._lock.release()

    return wrapper


class DesktopApi:
    _busy_timeout = 5.0

    def __init__(self, settings: Settings | None = None, bus: EventBus | None = None) -> None:
        self._lock = RLock()
        self._window: Any | None = None
        self._confirmations = ConfirmationRegistry()
        self._bus = bus or EventBus()
        self._tasks = TaskRegistry(bus=self._bus)
        self._settings = settings or Settings.from_env()
        self._assistant = JarvisAssistant(
            self._settings,
            bus=self._bus,
            confirmations=self._confirmations,
            # Le texte arrive du pont JS : il ne peut pas prouver un geste
            # humain. Les actions passent par confirm_action(action, jeton).
            allow_text_confirmation=False,
            on_mode_change=self._sync_model_mode,
        )
        self._monitor = SystemMonitor()
        self._vision = ScreenVision(bus=self._bus)
        self._microphone = Microphone(bus=self._bus)
        self._microphone.vad = self._assistant.memory.get_preference("vad", "on") != "off"
        self._apps = InstalledApps()
        self._modules = ModuleManager(bus=self._bus)
        self._hotkey = HotkeyManager(bus=self._bus)
        self._barge_in = BargeInMonitor(bus=self._bus)
        voices_dir = os.getenv("JARVIS_PIPER_MODELS_DIR", "")
        if not voices_dir and self._settings.piper_model:
            voices_dir = str(Path(self._settings.piper_model).parent)
        self._models = ModelCatalog(
            self._settings.base_url,
            models_dir=voices_dir or None,
            online=self._settings.online,
        )
        # Une préférence de mode persistée peut contredire l'environnement :
        # le catalogue suit le routeur, pas les variables d'environnement.
        self._sync_model_mode(self._assistant.providers.config.online)

    def _sync_model_mode(self, online: bool) -> None:
        """Applique le mode au catalogue de modèles, pas seulement au routeur."""
        self._settings = replace(self._settings, online=bool(online))
        self._models.online = bool(online)

    def _attach_window(self, window: Any) -> None:
        """Associe la fenêtre native, sans l'exposer à JavaScript."""
        self._window = window

    def window_control(self, action: str = "") -> str:
        """Minimise, agrandit/restaure ou ferme la fenêtre native.

        Seules ces trois opérations et la fenêtre associée sont acceptées :
        aucun objet pywebview, aucune méthode arbitraire n'est transmissible
        depuis le JavaScript.
        """
        def operation() -> dict[str, Any]:
            name = str(action or "").strip().casefold()
            if name not in {"minimize", "maximize", "close"}:
                return {"ok": False, "code": "unknown_action", "message": "Contrôle de fenêtre inconnu."}
            window = self._window
            if window is None:
                return {"ok": False, "code": "window_unavailable", "message": "Fenêtre native indisponible."}
            if name == "minimize":
                window.minimize()
            elif name == "maximize":
                if bool(getattr(window, "maximized", False)):
                    window.restore()
                else:
                    window.maximize()
            else:
                window.destroy()
            return {"ok": True, "action": name}

        return self._call(operation)

    @staticmethod
    def _encode(payload: Any) -> str:
        return json.dumps(payload, ensure_ascii=False)

    def _call(self, operation: Callable[[], Any]) -> str:
        try:
            return self._encode(operation())
        except Exception as exc:  # ne jamais exposer de traceback dans l'UI
            LOG.error("Erreur de pont : %s", type(exc).__name__)
            return self._encode(
                {
                    "ok": False,
                    "code": "internal_error",
                    "message": "Une erreur interne est survenue. L'interface reste utilisable.",
                }
            )

    @staticmethod
    def _fingerprint(action: str, target: str) -> str:
        return f"{action}|{target}"

    def _target(self, action: str, value: Any) -> str | None:
        """Normalise et valide la cible d'une confirmation."""
        raw = str(value or "").strip()
        if action in {"install_module", "uninstall_module"}:
            key = raw.casefold()
            return key if self._modules.has_profile(key) else None
        if action == "complete_onboarding":
            try:
                keys = self._modules.parse_selection(raw)
            except ValueError:
                return None
            if not keys or not all(self._modules.has_profile(key) for key in keys):
                return None
            return ",".join(sorted(keys))
        if action == "pull_model":
            return raw if ModelCatalog.is_valid(raw) else None
        if action == "mission_next":
            return ""
        return None

    def _confirm(
        self, action: str, target: str, candidate: Any
    ) -> tuple[bool, dict[str, Any] | None]:
        if self._confirmations.consume(candidate, self._fingerprint(action, target)):
            return True, None
        return False, {
            "ok": False,
            "code": "confirmation_required",
            "message": "Confirmation absente, expirée ou déjà utilisée. Recommence depuis le bouton.",
        }

    def _start_task(
        self,
        kind: str,
        target: str,
        work: Callable[[Any], dict[str, Any]],
        message: str,
    ) -> dict[str, Any]:
        """Lance une opération longue sans retenir le verrou du pont."""
        if self._tasks.has_running():
            return {
                "ok": False,
                "code": "task_busy",
                "message": "Une opération est déjà en cours. Attends sa fin avant d'en lancer une autre.",
            }
        task = self._tasks.start(kind, target, work)
        return {
            "ok": True,
            "code": "task_started",
            "task_id": task["id"],
            "task": task,
            "message": message,
        }

    @serialized
    def get_tasks(self) -> str:
        """État des opérations longues : aucune valeur n'est inventée ici."""
        return self._call(lambda: self._tasks.snapshot())

    @serialized
    def cancel_task(self, task_id: str = "") -> str:
        return self._call(lambda: self._tasks.cancel(str(task_id or "")))

    def wait_task(self, task_id: str = "", timeout: float = 30.0) -> str:
        """Attend une tâche ; lecteur non sérialisé, pour les tests et le diagnostic."""
        def operation() -> dict[str, Any]:
            task = self._tasks.wait(str(task_id or ""), float(timeout))
            if task is None:
                return {
                    "ok": False,
                    "code": "unknown_task",
                    "message": "Tâche inconnue.",
                }
            return {"ok": task["status"] == "done", "code": task["status"], **task}

        return self._call(operation)

    @serialized
    def request_confirmation(self, action: str, target: str = "") -> str:
        """Émet un jeton lié à une action et à sa cible, valable une seule fois."""

        def operation() -> dict[str, Any]:
            name = str(action or "")
            if name not in _CONFIRMABLE:
                return {
                    "ok": False,
                    "code": "unknown_confirmation",
                    "message": "Action confirmable inconnue.",
                }
            normalized = self._target(name, target)
            if normalized is None:
                return {
                    "ok": False,
                    "code": "invalid_target",
                    "message": "Cible de confirmation invalide.",
                }
            token = self._confirmations.issue(self._fingerprint(name, normalized))
            return {
                "ok": True,
                "token": token,
                "action": name,
                "target": normalized,
                "expires_in": int(self._confirmations.ttl),
            }

        return self._call(operation)

    @serialized
    def send_message(self, text: str) -> str:
        def operation() -> dict[str, Any]:
            self._assistant.speaker.stop()
            self._barge_in.stop()
            reply = self._assistant.handle(text)
            if self._assistant.speaker.available and reply.text:
                speaker = self._assistant.speaker
                speaker.speak_async(reply.text)
                self._barge_in.watch_async(lambda: speaker.is_speaking, speaker.stop)
            return {
                "ok": True,
                "text": reply.text,
                "level": reply.level,
                "kind": reply.kind,
                "pending_action": reply.pending_action,
                "metrics": reply.metrics,
                "mission": reply.mission,
                "confirmation_token": reply.confirmation_token,
            }

        return self._call(operation)

    @serialized
    def confirm_action(self, action: str = "", token: str = "") -> str:
        """Exécute une action proposée, avec le jeton émis à la proposition.

        Le texte « oui » envoyé par JavaScript ne peut pas exécuter une action :
        seul ce jeton à usage unique, lié à l'action, est accepté.
        """
        def operation() -> dict[str, Any]:
            name = str(action or "").strip()
            if not SafeActionExecutor.known(name):
                return {"ok": False, "code": "unknown_action", "message": "Action inconnue."}
            if not self._confirmations.consume(token, self._fingerprint("action", name)):
                return {
                    "ok": False,
                    "code": "confirmation_required",
                    "message": "Confirmation absente, expirée ou déjà utilisée.",
                }
            reply = self._assistant.execute_action(name)
            return {
                "ok": reply.level == "success",
                "level": reply.level,
                "text": reply.text,
                "pending_action": reply.pending_action,
            }

        return self._call(operation)

    @serialized
    def stop_speaking(self) -> str:
        def operation() -> dict[str, Any]:
            self._assistant.speaker.stop()
            return {"ok": True}

        return self._call(operation)

    @serialized
    def listen(self) -> str:
        return self._call(self._microphone.listen)

    # Le bus est déjà thread-safe et ne touche pas à l'état du pont : ce
    # lecteur reste disponible pendant une opération longue (progression).
    def get_events(self) -> str:
        return self._call(lambda: {"ok": True, "events": self._bus.drain()})

    @serialized
    def get_dashboard(self) -> str:
        def operation() -> dict[str, Any]:
            return {
                "ok": True,
                "clock": datetime.now().astimezone().isoformat(timespec="minutes"),
                "system": self._monitor.snapshot(),
                "metrics": self._assistant.metrics.snapshot(),
                "vision": self._vision.snapshot(),
                "speech_available": self._assistant.speaker.available,
                "provider": self._assistant.providers.status(),
                "memory": self._assistant.memory.snapshot(),
                "mission": self._assistant.missions.snapshot(),
                "tools": self._assistant.tools.snapshot(),
                "history_count": self._assistant.audit.snapshot(limit=1)["count"],
                "pending_action": self._assistant.pending_action,
                "presence": "idle",
            }

        return self._call(operation)

    @serialized
    def get_actions(self) -> str:
        return self._call(lambda: {"ok": True, "actions": CATALOG})

    @serialized
    def get_installed_apps(self) -> str:
        return self._call(self._apps.list)

    @serialized
    def save_api_key(self, provider: str, api_key: str) -> str:
        def operation() -> dict[str, Any]:
            saved = self._assistant.providers.save_key(provider, api_key)
            return {
                "ok": saved,
                "message": "Clé enregistrée dans le coffre système."
                if saved
                else "Enregistrement impossible : vérifie le coffre système.",
            }

        return self._call(operation)

    @serialized
    def configure_provider(self, provider: str, model: str, online: bool) -> str:
        def operation() -> dict[str, Any]:
            if not ModelCatalog.is_valid(model):
                return {"ok": False, "code": "invalid_model", "message": "Nom de modèle invalide."}
            self._assistant.providers.configure(provider, model, online)
            self._sync_model_mode(bool(online))
            return {"ok": True, **self._assistant.providers.status()}

        return self._call(operation)

    @serialized
    def set_mode(self, online: bool) -> str:
        return self._call(
            lambda: {"ok": True, "mode": self._assistant.set_mode(bool(online))}
        )

    @serialized
    def start_vision(self) -> str:
        return self._call(self._vision.start)

    @serialized
    def stop_vision(self) -> str:
        return self._call(self._vision.stop)

    @serialized
    def get_modules(self) -> str:
        return self._call(self._modules.list_profiles)

    @serialized
    def verify_module(self, profile: str) -> str:
        return self._call(lambda: self._modules.verify(profile))

    @serialized
    def install_module(self, profile: str, confirmation: str = "") -> str:
        def operation() -> dict[str, Any]:
            key = str(profile or "").strip().casefold()
            target = self._target("install_module", key)
            if target is None:
                return {"ok": False, "code": "unknown_profile", "message": "Profil inconnu."}
            granted, error = self._confirm("install_module", target, confirmation)
            if not granted:
                return error
            return self._start_task(
                "install_module",
                target,
                lambda ctx: self._modules.install(
                    target, True, progress=ctx.progress, cancel=lambda: ctx.cancelled
                ),
                f"Installation de {target} lancée. La progression est affichée en direct.",
            )

        return self._call(operation)

    @serialized
    def uninstall_module(self, profile: str, confirmation: str = "") -> str:
        def operation() -> dict[str, Any]:
            key = str(profile or "").strip().casefold()
            target = self._target("uninstall_module", key)
            if target is None:
                return {"ok": False, "code": "unknown_profile", "message": "Profil inconnu."}
            granted, error = self._confirm("uninstall_module", target, confirmation)
            if not granted:
                return error
            return self._start_task(
                "uninstall_module",
                target,
                lambda ctx: self._modules.uninstall(
                    target, True, progress=ctx.progress, cancel=lambda: ctx.cancelled
                ),
                f"Retrait de {target} lancé. La progression est affichée en direct.",
            )

        return self._call(operation)

    @serialized
    def complete_onboarding(self, selection: Any, confirmation: str = "") -> str:
        def operation() -> dict[str, Any]:
            try:
                keys = self._modules.parse_selection(selection)
            except ValueError:
                return {
                    "ok": False,
                    "code": "invalid_selection",
                    "message": "Sélection de modules invalide.",
                }
            target = self._target("complete_onboarding", ",".join(keys))
            if target is None:
                return {
                    "ok": False,
                    "code": "invalid_selection",
                    "message": "Sélection de modules invalide.",
                }
            granted, error = self._confirm("complete_onboarding", target, confirmation)
            if not granted:
                return error
            return self._start_task(
                "complete_onboarding",
                target,
                lambda ctx: self._modules.complete_onboarding(
                    keys, True, progress=ctx.progress, cancel=lambda: ctx.cancelled
                ),
                "Premier lancement lancé. Chaque module sera vérifié avant d'être annoncé prêt.",
            )

        return self._call(operation)

    @serialized
    def remember_fact(self, fact: str) -> str:
        return self._call(lambda: {"ok": self._assistant.memory.remember(fact)})

    @serialized
    def forget_fact(self, fact: str) -> str:
        return self._call(lambda: {"ok": self._assistant.memory.forget(fact)})

    # ---------- Vague 1 : audit, modèles, streaming ----------

    @serialized
    def get_history(self, limit: int = 50) -> str:
        def operation() -> dict[str, Any]:
            return self._assistant.audit.snapshot(max(1, min(int(limit), 100)))

        return self._call(operation)

    @serialized
    def get_models(self) -> str:
        def operation() -> dict[str, Any]:
            return {
                "ok": True,
                "current_model": self._assistant.providers.config.model,
                "current_voice": str(self._assistant.speaker.model_path or ""),
                "ollama": self._models.ollama_models(),
                "voices": [
                    {"name": voice.name, "path": voice.path}
                    for voice in self._models.piper_voices()
                ],
            }

        return self._call(operation)

    def _download_model(self, target: str) -> dict[str, Any]:
        outcome = self._models.pull_ollama(target, True)
        if outcome.get("ok"):
            self._assistant.audit.record("model_downloaded", target)
            self._assistant.providers.configure(
                self._assistant.providers.config.name,
                target,
                self._assistant.providers.config.online,
            )
        return outcome

    @serialized
    def pull_model(self, model: str, confirmation: str = "") -> str:
        def operation() -> dict[str, Any]:
            target = self._target("pull_model", model)
            if target is None:
                return {"ok": False, "code": "invalid_model", "message": "Nom de modèle invalide."}
            granted, error = self._confirm("pull_model", target, confirmation)
            if not granted:
                return error
            return self._start_task(
                "pull_model",
                target,
                lambda ctx: self._download_model(target),
                f"Téléchargement de {target} lancé. Le modèle ne sera annoncé prêt qu'après vérification.",
            )

        return self._call(operation)

    @serialized
    def set_model(self, model: str) -> str:
        def operation() -> dict[str, Any]:
            if not ModelCatalog.is_valid(model):
                return {"ok": False, "code": "invalid_model", "message": "Nom de modèle invalide."}
            self._assistant.providers.configure(
                self._assistant.providers.config.name,
                str(model).strip(),
                self._assistant.providers.config.online,
            )
            self._assistant.audit.record("model_selected", str(model))
            return {"ok": True, **self._assistant.providers.status()}

        return self._call(operation)

    @serialized
    def set_voice(self, path: str) -> str:
        def operation() -> dict[str, Any]:
            if not path:
                return {"ok": False, "code": "invalid_voice", "message": "Voix invalide."}
            available = self._assistant.speaker.set_voice(path)
            if not available:
                return {"ok": False, "code": "voice_missing", "message": "Modèle Piper introuvable."}
            self._assistant.audit.record("voice_selected", path)
            return {"ok": True, "voice": path, "message": "Voix locale sélectionnée."}

        return self._call(operation)

    @serialized
    def get_hotkey(self) -> str:
        return self._call(self._hotkey.snapshot)

    @serialized
    def start_hotkey(self) -> str:
        return self._call(self._hotkey.start)

    @serialized
    def stop_hotkey(self) -> str:
        return self._call(self._hotkey.stop)

    @serialized
    def set_vad(self, enabled: bool) -> str:
        def operation() -> dict[str, Any]:
            self._assistant.memory.set_preference("vad", "on" if enabled else "off")
            self._microphone.vad = bool(enabled)
            self._barge_in.stop()
            return {"ok": True, "vad": bool(enabled)}

        return self._call(operation)

    # ---------- Vague 2 : outils locaux et missions ----------

    @serialized
    def get_tools(self) -> str:
        return self._call(self._assistant.tools.snapshot)

    @serialized
    def tool_action(self, name: str, argument: str = "", extra: str = "") -> str:
        def operation() -> dict[str, Any]:
            tools = self._assistant.tools
            operation_name = str(name)
            if operation_name == "task_list":
                result = tools.task_list()
            elif operation_name == "export_calendar":
                result = tools.export_calendar()
            elif operation_name == "note":
                result = tools.note(argument)
            elif operation_name == "task_add":
                result = tools.task_add(argument)
            elif operation_name == "task_done":
                result = tools.task_done(argument)
            elif operation_name in {"reminder", "calendar", "search"}:
                pieces = str(argument).split("|", 1)
                if len(pieces) != 2:
                    return {
                        "ok": False,
                        "code": "invalid_arguments",
                        "message": "Sépare les deux champs avec « | ».",
                    }
                if operation_name == "reminder":
                    result = tools.reminder(pieces[0], pieces[1])
                elif operation_name == "calendar":
                    try:
                        minutes = int(extra or 30)
                    except (TypeError, ValueError):
                        minutes = 30
                    result = tools.calendar(pieces[0], pieces[1], minutes)
                else:
                    result = tools.search(pieces[0], pieces[1])
            else:
                return {"ok": False, "code": "unknown_tool", "message": "Outil inconnu."}
            self._assistant.audit.record("tool_" + operation_name, str(argument)[:200], ok=str(result.get("ok")))
            return result

        return self._call(operation)

    @serialized
    def tool_undo(self, token: str) -> str:
        def operation() -> dict[str, Any]:
            outcome = self._assistant.tools.undo(token)
            self._assistant.audit.record("tool_undo" if outcome.get("ok") else "tool_undo_failed", token)
            return outcome

        return self._call(operation)

    @serialized
    def get_mission(self) -> str:
        return self._call(self._assistant.missions.snapshot)

    @serialized
    def mission_next(self, confirmation: str = "") -> str:
        def operation() -> dict[str, Any]:
            granted, error = self._confirm("mission_next", "", confirmation)
            if not granted:
                return error
            return self._assistant.missions.next(True)

        return self._call(operation)

    @serialized
    def mission_undo(self) -> str:
        return self._call(self._assistant.missions.undo)

    @serialized
    def mission_cancel(self) -> str:
        return self._call(self._assistant.missions.cancel)

    def shutdown(self) -> None:
        """Arrête les composants natifs lors de la fermeture de la fenêtre.

        Idempotent : une erreur d'arrêt ne doit jamais empêcher la fermeture.
        """
        for name in ("_vision", "_barge_in", "_hotkey"):
            component = getattr(self, name, None)
            try:
                if component is not None:
                    component.stop()
            except Exception as exc:  # fermeture : on journalise le type seul
                LOG.error("Arrêt incomplet de %s : %s", name, type(exc).__name__)
        try:
            self._assistant.speaker.stop()
        except Exception as exc:
            LOG.error("Arrêt incomplet de la synthèse : %s", type(exc).__name__)


# Surface publique du pont. Toute méthode ajoutée ici doit être une méthode
# sans état exposé de `DesktopApi`, avec des paramètres simples (str, bool,
# int, listes) : pywebview sérialise les arguments en JSON.
PUBLIC_METHODS: tuple[str, ...] = (
    "send_message",
    "confirm_action",
    "stop_speaking",
    "listen",
    "get_events",
    "get_dashboard",
    "get_actions",
    "get_installed_apps",
    "save_api_key",
    "configure_provider",
    "set_mode",
    "start_vision",
    "stop_vision",
    "get_modules",
    "verify_module",
    "install_module",
    "uninstall_module",
    "complete_onboarding",
    "request_confirmation",
    "remember_fact",
    "forget_fact",
    "get_history",
    "get_models",
    "pull_model",
    "set_model",
    "set_voice",
    "get_hotkey",
    "start_hotkey",
    "stop_hotkey",
    "set_vad",
    "get_tools",
    "tool_action",
    "tool_undo",
    "get_mission",
    "mission_next",
    "mission_undo",
    "mission_cancel",
    "get_tasks",
    "cancel_task",
    "window_control",
)


def build_bridge(controller: DesktopApi) -> dict[str, Callable[..., str]]:
    """Construit la seule surface que JavaScript peut appeler.

    Chaque entrée est une fonction ordinaire qui capture le contrôleur dans sa
    fermeture. L'objet obtenu n'a ni attribut, ni méthode liée, ni référence
    navigable : `Window.expose()` n'enregistre que le nom exact, et pywebview
    est créé avec `js_api=None`, donc `js_bridge_call()` ne peut pas résoudre
    `assistant.handle`, `modules.install` ou `Path.unlink`.
    """
    missing = [name for name in PUBLIC_METHODS if not callable(getattr(controller, name, None))]
    if missing:
        raise TypeError(f"Méthodes de pont absentes : {', '.join(missing)}")

    def send_message(text: str = "") -> str:
        return controller.send_message(text)

    def confirm_action(action: str = "", token: str = "") -> str:
        return controller.confirm_action(action, token)

    def stop_speaking() -> str:
        return controller.stop_speaking()

    def listen() -> str:
        return controller.listen()

    def get_events() -> str:
        return controller.get_events()

    def get_dashboard() -> str:
        return controller.get_dashboard()

    def get_actions() -> str:
        return controller.get_actions()

    def get_installed_apps() -> str:
        return controller.get_installed_apps()

    def save_api_key(provider: str = "", api_key: str = "") -> str:
        return controller.save_api_key(provider, api_key)

    def configure_provider(provider: str = "", model: str = "", online: bool = False) -> str:
        return controller.configure_provider(provider, model, online)

    def set_mode(online: bool = False) -> str:
        return controller.set_mode(online)

    def start_vision() -> str:
        return controller.start_vision()

    def stop_vision() -> str:
        return controller.stop_vision()

    def get_modules() -> str:
        return controller.get_modules()

    def verify_module(profile: str = "") -> str:
        return controller.verify_module(profile)

    def install_module(profile: str = "", confirmation: str = "") -> str:
        return controller.install_module(profile, confirmation)

    def uninstall_module(profile: str = "", confirmation: str = "") -> str:
        return controller.uninstall_module(profile, confirmation)

    def complete_onboarding(selection: Any = None, confirmation: str = "") -> str:
        return controller.complete_onboarding(selection, confirmation)

    def request_confirmation(action: str = "", target: str = "") -> str:
        return controller.request_confirmation(action, target)

    def remember_fact(fact: str = "") -> str:
        return controller.remember_fact(fact)

    def forget_fact(fact: str = "") -> str:
        return controller.forget_fact(fact)

    def get_history(limit: int = 50) -> str:
        return controller.get_history(limit)

    def get_models() -> str:
        return controller.get_models()

    def pull_model(model: str = "", confirmation: str = "") -> str:
        return controller.pull_model(model, confirmation)

    def set_model(model: str = "") -> str:
        return controller.set_model(model)

    def set_voice(path: str = "") -> str:
        return controller.set_voice(path)

    def get_hotkey() -> str:
        return controller.get_hotkey()

    def start_hotkey() -> str:
        return controller.start_hotkey()

    def stop_hotkey() -> str:
        return controller.stop_hotkey()

    def set_vad(enabled: bool = False) -> str:
        return controller.set_vad(enabled)

    def get_tools() -> str:
        return controller.get_tools()

    def tool_action(name: str = "", argument: str = "", extra: str = "") -> str:
        return controller.tool_action(name, argument, extra)

    def tool_undo(token: str = "") -> str:
        return controller.tool_undo(token)

    def get_mission() -> str:
        return controller.get_mission()

    def mission_next(confirmation: str = "") -> str:
        return controller.mission_next(confirmation)

    def mission_undo() -> str:
        return controller.mission_undo()

    def mission_cancel() -> str:
        return controller.mission_cancel()

    def get_tasks() -> str:
        return controller.get_tasks()

    def cancel_task(task_id: str = "") -> str:
        return controller.cancel_task(task_id)

    def window_control(action: str = "") -> str:
        return controller.window_control(action)

    functions = (
        send_message,
        confirm_action,
        stop_speaking,
        listen,
        get_events,
        get_dashboard,
        get_actions,
        get_installed_apps,
        save_api_key,
        configure_provider,
        set_mode,
        start_vision,
        stop_vision,
        get_modules,
        verify_module,
        install_module,
        uninstall_module,
        complete_onboarding,
        request_confirmation,
        remember_fact,
        forget_fact,
        get_history,
        get_models,
        pull_model,
        set_model,
        set_voice,
        get_hotkey,
        start_hotkey,
        stop_hotkey,
        set_vad,
        get_tools,
        tool_action,
        tool_undo,
        get_mission,
        mission_next,
        mission_undo,
        mission_cancel,
        get_tasks,
        cancel_task,
        window_control,
    )
    bridge = {function.__name__: function for function in functions}
    if set(bridge) != set(PUBLIC_METHODS):
        raise AssertionError("La surface du pont ne correspond pas à PUBLIC_METHODS.")
    return bridge
