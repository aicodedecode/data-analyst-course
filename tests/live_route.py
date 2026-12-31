"""Route a Playwright context's requests through Python's urllib.

Used only for live checks from sandboxes where the browser cannot use the
environment's HTTP proxy (it answers 407) but Python can."""
import urllib.request, urllib.error


def _handler(route):
    req = route.request
    try:
        r = urllib.request.Request(req.url, method=req.method, headers={"User-Agent": req.headers.get("user-agent", "Mozilla/5.0")})
        with urllib.request.urlopen(r, timeout=30) as resp:
            body, status, headers = resp.read(), resp.status, dict(resp.headers)
    except urllib.error.HTTPError as e:
        body, status, headers = e.read(), e.code, dict(e.headers)
    except Exception:
        return route.abort()
    headers = {k: v for k, v in headers.items() if k.lower() not in ("content-encoding", "transfer-encoding", "content-length", "connection")}
    route.fulfill(status=status, headers=headers, body=body)


def attach(ctx, base):
    if base.startswith("https://"):
        ctx.route("**/*", _handler)
