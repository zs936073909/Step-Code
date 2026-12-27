import http.client
import json
from urllib.parse import urlsplit


def post_json_http_client(sink_url, payload, timeout=2.0):
    """使用 http.client 而非 urllib 实现 POST。"""
    parts = urlsplit(sink_url)
    conn_cls = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    host = parts.hostname or "127.0.0.1"
    port = parts.port
    conn = conn_cls(host, port=port, timeout=timeout)
    path = parts.path or "/"
    if parts.query:
        path = path + "?" + parts.query
    try:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        conn.request("POST", path, body=body, headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        resp.read()
        return 200 <= resp.status < 300
    except Exception:
        return False
    finally:
        try:
            conn.close()
        except Exception:
            pass
