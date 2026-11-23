from jarvis.memory import MemoryStore
from jarvis.planner import TaskPlanner
from jarvis.providers import ProviderRouter


def test_memory_is_local_and_persistent(tmp_path):
    path=tmp_path / "memory.json"
    first=MemoryStore(str(path)); first.set_preference("language","fr"); first.remember("L’utilisateur préfère les réponses courtes")
    second=MemoryStore(str(path))
    assert second.get_preference("language") == "fr"
    assert "réponses courtes" in second.snapshot()["facts"][0]


def test_planner_distinguishes_simple_and_mission():
    planner=TaskPlanner()
    assert planner.classify("quelle heure est-il").kind == "simple"
    assert planner.classify("organise mes fichiers puis prépare un rapport et ouvre le résultat").kind == "mission"


def test_provider_catalog_is_explicit():
    router=ProviderRouter()
    assert {"ollama","openrouter","anthropic","gemini"}.issubset(set(router.SUPPORTED))
    router.configure("openrouter", "openai/gpt-4o-mini", True)
    assert router.status()["online"] is True
