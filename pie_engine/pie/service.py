"""The whole HTTP API, independent of any web framework:
handle(method, path, query, body) -> (status, content_type, bytes)."""
import json
import logging
import os
import re
from dataclasses import asdict

from pie.builtin import learning, library, projects, providers
from pie.builtin.engine import Engine
from pie.builtin.languages import ADAPTERS
from pie.builtin.natural import NAMES

VERSION = "1.0.0"
log = logging.getLogger("pie")


class ApiError(ValueError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class Service:
    def __init__(self, sandbox=None, store=None, orchestrator=None):
        self.engine = Engine(sandbox)
        self.store = store or learning.SqlProgressStore(":memory:")
        self.orchestrator = orchestrator

    @classmethod
    def from_env(cls):
        env, sandbox = os.environ, None
        if env.get("PIE_ENABLE_EXECUTION") == "1":
            from pie.execution.namespace import NamespaceSandbox
            candidate = NamespaceSandbox()
            if candidate.probe():
                sandbox = candidate
            else:
                log.warning("Execution requested but no safe sandbox works here; it stays off.")
        url = env.get("PIE_DATABASE_URL") or env.get("DATABASE_URL") or "sqlite:///pie_progress.db"
        return cls(sandbox, learning.SqlProgressStore(url), providers.from_env())

    # -- helpers --------------------------------------------------------------
    @staticmethod
    def _text(body, key, limit=20_000, required=True):
        value = body.get(key, "")
        if not isinstance(value, str):
            raise ApiError(400, f"{key} must be text")
        if required and not value.strip():
            raise ApiError(400, f"{key} is required")
        if len(value) > limit:
            raise ApiError(413, f"{key} is too long (limit {limit} characters)")
        return value

    def _language(self, body, key="language"):
        value = body.get(key)
        if value in (None, "", "auto"):
            return None
        value = {"c++": "cpp", "js": "javascript", "py": "python"}.get(str(value).lower(), str(value).lower())
        if value not in ADAPTERS:
            raise ApiError(400, "Unsupported language. Use one of: " + ", ".join(ADAPTERS))
        return value

    @staticmethod
    def _learner(value):
        if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{16,80}", value):
            raise ApiError(400, "learner must be a random id of 16 to 80 letters or digits")
        return value

    # -- routes ---------------------------------------------------------------
    def handle(self, method, path, query=None, body=None):
        try:
            result = self._route(method, path.rstrip("/") or "/", query or {}, body)
            if isinstance(result, tuple):
                return 200, result[0], result[1]
            return self._json(200, result)
        except ApiError as e:
            return self._json(e.status, {"error": str(e)})
        except ValueError as e:
            return self._json(400, {"error": str(e)[:300]})
        except Exception:
            log.exception("request failed: %s %s", method, path)
            return self._json(500, {"error": "Something went wrong inside PIE."})

    @staticmethod
    def _json(status, data):
        return status, "application/json; charset=utf-8", json.dumps(data, ensure_ascii=False).encode()

    def _route(self, method, path, q, body):
        if path.startswith("/api/v1/apec/"):
            from pie.apec import routes
            if isinstance(body, dict):              # APEC runs programs unless told not to: PIE's rule is the opposite
                body = dict(body, run=body.get("run") is True)
            return routes.handle(method, path, body, q)
        if method == "GET":
            return self._get(path, q)
        if method != "POST":
            raise ApiError(405, "Method not allowed")
        if not isinstance(body, dict):
            raise ApiError(400, "Send a JSON object")
        run = body.get("run") is True
        if path == "/api/v1/chat":
            message = self._text(body, "message")
            code = self._text(body, "code", 100_000, required=False)
            answer = self.engine.chat(message, code, self._language(body), run)
            if body.get("use_ai") is True or (not answer["solved"] and self.orchestrator):
                answer = providers.improve(self.orchestrator, message, code, answer, answer["locale"])
            return answer
        if path == "/api/v1/generate":
            return self.engine.generate(self._text(body, "prompt"), self._language(body), run)
        if path == "/api/v1/explain":
            return self.engine.explain(self._text(body, "code", 100_000), self._language(body))
        if path in ("/api/v1/debug", "/api/v1/analyze"):
            return self.engine.debug(self._text(body, "code", 100_000), self._language(body), self._text(body, "error", required=False), run=run)
        if path == "/api/v1/validate":
            code, language = self._text(body, "code", 100_000), self._language(body)
            if not language:
                raise ApiError(400, "language is required")
            return self.engine.check(code, language, self._text(body, "stdin", 16_000, required=False), run=run)
        if path == "/api/v1/convert":
            return self.engine.convert(self._text(body, "code", 100_000), self._language(body, "source"), self._language(body, "target") or "cpp")
        if path in ("/api/v1/projects", "/api/v1/projects/download"):
            files = projects.generate(str(body.get("kind", "landing")), self._text(body, "title", 80, required=False) or "My website")
            if path.endswith("download"):
                return "application/zip", projects.zip_bytes(files)
            return {"files": files, "listing": sorted(files)}
        m = re.fullmatch(r"/api/v1/exercises/([\w-]+)/submit", path)
        if m:
            ex = next((x for x in learning.EXERCISES if x["id"] == m.group(1)), None)
            if not ex:
                raise ApiError(404, "No such exercise")
            result = learning.grade(ex, self._text(body, "code", 50_000), self.engine)
            if result["graded"] and body.get("learner"):
                learning.record_exercise_attempt(self.store, self._learner(body["learner"]), ex["id"], result["score"])
            return result
        if path == "/api/v1/progress/lesson":
            learner, lesson = self._learner(body.get("learner")), self._text(body, "lesson", 80)
            if not any(l.id == lesson for c in learning.courses().values() for l in c.lessons):
                raise ApiError(404, "No such lesson")
            learning.record_lesson_completion(self.store, learner, lesson)
            return learning.summary(self.store, learner)
        raise ApiError(404, "Unknown endpoint")

    def _get(self, path, q):
        if path in ("/health/live", "/api/v1/health"):
            return {"status": "alive"}
        if path in ("/health/ready", "/api/v1/ready"):
            return {"status": "ready", "examples": len(library.examples()), "execution": self.engine.sandbox is not None,
                    "ai_provider_configured": self.orchestrator is not None}
        if path == "/api/v1/system/info":
            return {"name": "Bwiyando PIE", "version": VERSION, "languages": list(ADAPTERS), "built_in": True,
                    "execution": self.engine.sandbox is not None}
        if path == "/api/v1/languages":
            return {"languages": [{"id": k, "name": a.name, "topics": list(a.topics), "runs": bool(a.runner) and self.engine.sandbox is not None,
                                   "examples": len(a.knowledge())} for k, a in ADAPTERS.items()]}
        if path in ("/api/v1/knowledge/search", "/api/v1/examples"):
            hits = library.search(str(q.get("q", ""))[:300], self._language(q), q.get("topic"), q.get("difficulty"), limit=50)
            return {"results": [dict({k: e[k] for k in ("id", "title", "language", "topic", "difficulty", "description")}, score=s) for s, e in hits]}
        m = re.fullmatch(r"/api/v1/examples/([\w-]+)", path)
        if m:
            e = library.get(m.group(1))
            if not e:
                raise ApiError(404, "No such example")
            return e
        if path == "/api/v1/courses":
            return {"courses": [{"id": c.id, "title": c.title, "language": c.language, "lessons": len(c.lessons)} for c in learning.courses().values()]}
        m = re.fullmatch(r"/api/v1/courses/([\w-]+)", path)
        if m:
            c = learning.courses().get(m.group(1))
            if not c:
                raise ApiError(404, "No such course")
            return asdict(c)
        if path == "/api/v1/exercises":
            lang = self._language(q)
            return {"exercises": [{k: x[k] for k in ("id", "language", "lesson", "title", "prompt", "starter_code")}
                                  for x in learning.EXERCISES if not lang or x["language"] == lang]}
        if path == "/api/v1/progress":
            return learning.summary(self.store, self._learner(q.get("learner")))
        raise ApiError(404, "Unknown endpoint")
