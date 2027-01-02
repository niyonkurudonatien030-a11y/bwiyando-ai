"""APEC's own routes, so mounting it inside PIE is two lines and nothing else.

    /api/v1/apec/solve     understand -> plan -> write -> compile -> run -> test -> repair -> verdict
    /api/v1/apec/review    somebody's code, checked and repaired, without rewriting the task
    /api/v1/apec/plan      only the task representation and the plan (good in class: no code yet)
    /api/v1/apec/recall    what APEC already verified for this kind of task, and its lessons
    /api/v1/apec/stats     versions, which jail is in use, how much is remembered

Add this to pie/service.py inside _route, just after the POST check:

    if path.startswith("/api/v1/apec/"):
        from pie.apec import routes
        return routes.handle(method, path, body, q)
"""
from pie.apec import api

POST_ROUTES = {"/api/v1/apec/solve": api.solve, "/api/v1/apec/review": api.review,
               "/api/v1/apec/plan": api.plan_only, "/api/v1/apec/recall": api.recall}
GET_ROUTES = {"/api/v1/apec/stats": api.stats}


def handle(method, path, body=None, query=None):
    """Returns a dict (pie/service.py turns it into JSON) or raises ValueError for a 400."""
    if method == "GET":
        if path not in GET_ROUTES:
            raise ValueError("unknown APEC endpoint")
        return GET_ROUTES[path](query or {})
    if path not in POST_ROUTES:
        raise ValueError("unknown APEC endpoint")
    if not isinstance(body, dict):
        raise ValueError("send a JSON object")
    return POST_ROUTES[path](body)
