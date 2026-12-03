"""Team knowledge that grows with use: verified answers rechecked after a sync, statistics of reuse, verified knowledge
and decisions given to the model, modules known by one person with nothing verified, and recorded decisions."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import git  # noqa: E402
import pytest  # noqa: E402

from core import decisions as D  # noqa: E402
from core import feedback  # noqa: E402
from core import insight  # noqa: E402
from core import team  # noqa: E402
from core import verification as V  # noqa: E402
from core.config import AIProviderConfig  # noqa: E402
from core.engine.backends import OllamaBackend  # noqa: E402
from core.engine.indexer import CodebaseIndexer  # noqa: E402
from core.engine.rag_engine import RAGEngine  # noqa: E402
from core.engine.retrieval import RetrievedChunk  # noqa: E402
from core.projects import ProjectContext  # noqa: E402
from hub import roles as R  # noqa: E402
from hub.security import load_or_create_key, public_key_text, sign_token  # noqa: E402


@pytest.fixture
def key(tmp_path):
    k = load_or_create_key(tmp_path / "k.pem")
    return k, public_key_text(k)


def _token(k, ref, content):
    return sign_token(k, {"typ": "verification", "org": 1, "project": "api", "kind": "answer", "ref": ref,
                          "digest": V.digest(content), "reviewer": "Tania", "iat": 0, "exp": 4_000_000_000})


def _repo(tmp_path):
    path = tmp_path / "repo"
    repo = git.Repo.init(path)
    (path / "auth.py").write_text("def login(): pass\n", encoding="utf-8")
    repo.index.add(["auth.py"])
    repo.index.commit("inicial")
    return repo, path


def _commit_change(repo, path):
    (path / "auth.py").write_text("def login(user): pass\n", encoding="utf-8")
    repo.index.add(["auth.py"])
    repo.index.commit("cambio")


def _verify(project_dir, repo_path, k, answer_id, question, answer, embedding):
    V.add_answer(project_dir, str(repo_path), question, answer, [{"file_path": "auth.py", "chunk_type": "function"}],
                 embedding, _token(k, answer_id, answer), "Tania", corrected=False, answer_id=answer_id)


# ---------------------------------------------------------------- 1. recheck after a sync
def test_a_sync_sends_verified_answers_whose_code_changed_back_to_review(tmp_path, key):
    k, _ = key
    repo, path = _repo(tmp_path)
    project_dir = tmp_path / "data"
    _verify(project_dir, path, k, "a1", "¿Dónde está el login?", "En auth.login.", [1.0, 0.0])
    assert V.recheck_stale(project_dir, str(path)) == 0
    _commit_change(repo, path)
    assert V.recheck_stale(project_dir, str(path)) == 1
    assert V.recheck_stale(project_dir, str(path)) == 0  # already in the queue
    queued = feedback.queue(project_dir)["to_verify"]
    assert [i["recheck"] for i in queued] == [["auth.py"]]


# ---------------------------------------------------------------- 2. how verified knowledge grows
def test_stats_count_verified_knowledge_reuse_and_review_time(tmp_path, key):
    k, pub = key
    repo, path = _repo(tmp_path)
    project_dir = tmp_path / "data"
    feedback.add(project_dir, "up", "¿Dónde está el login?", "En auth.login.", [])
    item = feedback.queue(project_dir)["to_verify"][0]
    _verify(project_dir, path, k, "a1", "¿Dónde está el login?", "En auth.login.", [1.0, 0.0])
    feedback.resolve_question(project_dir, "¿Dónde está el login?")
    V.offer(project_dir, str(path), [1.0, 0.0], pub)
    V.offer(project_dir, str(path), [0.99, 0.05], pub)
    s = V.stats(project_dir, str(path), {"auth.py": "verified", "util.py": "draft", "db.py": "pending"}, pub)
    assert (s["answers"], s["answers_pending"], s["reuses"], s["answers_reused"]) == (1, 0, 2, 1)
    assert (s["docs"], s["docs_verified"], s["docs_pending"], s["queue"]) == (3, 1, 1, 0)
    assert s["median_review_hours"] is not None and s["median_review_hours"] >= 0 and item["status"] == "open"

    _commit_change(repo, path)
    s = V.stats(project_dir, str(path), {}, pub)
    assert (s["answers"], s["answers_pending"]) == (0, 1)


# ---------------------------------------------------------------- 3. verified knowledge as context for the model
def test_related_answers_are_valid_current_and_close_enough(tmp_path, key):
    k, pub = key
    repo, path = _repo(tmp_path)
    project_dir = tmp_path / "data"
    _verify(project_dir, path, k, "a1", "¿Dónde está el login?", "En auth.login.", [1.0, 0.0])
    _verify(project_dir, path, k, "a2", "¿Cómo se conecta a la base?", "Con db.connect.", [0.0, 1.0])
    assert [a["id"] for a in V.related(project_dir, str(path), [0.8, 0.45], pub)] == ["a1"]
    assert V.related(project_dir, str(path), [0.8, 0.45], None) == []  # without the Hub's key nothing is trusted
    _commit_change(repo, path)
    assert V.related(project_dir, str(path), [1.0, 0.0], pub) == []  # its code changed


class _Backend:
    def embed(self, model, input, **kwargs):
        return {"embeddings": [[0.1, 0.2, 0.3] for _ in input]}

    def chat(self, **kwargs):
        self.last = kwargs
        return {"message": {"content": "respuesta"}, "prompt_eval_count": 10, "eval_count": 3}


def test_the_model_receives_team_knowledge_first_and_rules_to_use_it(tmp_path):
    repo, path = _repo(tmp_path)
    ctx = ProjectContext(id="t", name="t", repo_path=str(path), chroma_dir=str(tmp_path / "chroma"), docs_dir=str(tmp_path / "docs"))
    ai = AIProviderConfig(provider="ollama", host="http://127.0.0.1:9", embedding_model="qwen3-embedding:0.6b", llm_model="l")
    CodebaseIndexer(ctx, ai, backend=OllamaBackend(_Backend())).sync()
    fake = _Backend()
    engine = RAGEngine(ctx, ai, backend=OllamaBackend(fake))
    seen = []

    def knowledge(chunks):
        seen.extend(c.file_path for c in chunks)
        return [RetrievedChunk("decisión del equipo: login sin estado", "decision", "login sin estado", 0, 0, "Porqué: escalar.", -1.0)]

    result = engine.ask("¿Qué hace login?", knowledge=knowledge)
    assert "auth.py" in seen  # it is built from the retrieved code
    assert result.sources[0].chunk_type == "decision"
    system, user = fake.last["messages"][0]["content"], fake.last["messages"][1]["content"]
    assert "CONOCIMIENTO DEL EQUIPO" in system and "[decisión del equipo: login sin estado]" in user

    engine.ask("¿Qué hace login?")
    assert "CONOCIMIENTO DEL EQUIPO" not in fake.last["messages"][0]["content"]  # unchanged without team knowledge


# ---------------------------------------------------------------- 4. knowledge in one person's head
def test_modules_known_by_one_person_with_nothing_verified_are_flagged():
    km = {"modules": [
        {"module": "api/auth", "bus_factor": 1}, {"module": "api/db", "bus_factor": 1}, {"module": "web", "bus_factor": 3}]}
    out = insight.protect(km, {"api/auth/login.py"}, depth=2)
    flags = {m["module"]: (m["verified"], m["unprotected"]) for m in out["modules"]}
    assert flags == {"api/auth": (1, False), "api/db": (0, True), "web": (0, False)} and out["unprotected"] == 1


# ---------------------------------------------------------------- 5. decisions
def test_decisions_are_recorded_and_found_by_file_or_folder(tmp_path):
    d = D.add(tmp_path, "Sesiones sin estado", "Para escalar horizontalmente.", ["api/auth", "./api/tokens.py"],
              "https://github.com/org/repo/pull/7", "Tania")
    assert d["files"] == ["api/auth", "api/tokens.py"] and d["author"] == "Tania"
    assert [x["id"] for x in D.for_files(tmp_path, ["api/auth/login.py"])] == [d["id"]]
    assert D.for_files(tmp_path, ["api/authz.py"]) == []  # a folder covers what is inside it, not similar names
    assert D.remove(tmp_path, d["id"]) and D.list_all(tmp_path) == []


@pytest.mark.parametrize("files,link", [(["../secreto"], ""), (["/etc/passwd"], ""), (["C:/x"], ""), ([], "javascript:alert(1)")])
def test_decisions_reject_paths_outside_the_repository_and_bad_links(tmp_path, files, link):
    with pytest.raises(D.InvalidDecisionError):
        D.add(tmp_path, "Título", "Porqué", files, link)


def test_anyone_who_works_with_code_records_decisions_and_only_who_verifies_removes_them():
    assert team.required_permission("POST", "/projects/api/decisions") == (R.CODE, "api")
    assert team.required_permission("GET", "/projects/api/decisions") == (R.CODE, "api")
    assert team.required_permission("DELETE", "/projects/api/decisions/abc") == (R.VERIFY, "api")
    assert team.required_permission("GET", "/projects/api/knowledge/stats") == (R.CODE, "api")
