import os
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import signal
import sys
import time
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

celsius = 10

# BLANK 1 - which metric type only ever goes up? (how many requests were served)
REQUESTS = Counter("http_requests_total", "Requests served, by method, route and status code.",
                ["method", "route", "code"])

# BLANK 2 - which metric type sorts each duration into buckets, so that a percentile can be
# computed later - even across many Pods?
DURATION = Histogram("http_request_duration_seconds", "Time to answer a request, in seconds.",
                ["method", "route"])

# BLANK 3 - the label value must come from a SMALL, FIXED set. Which set of paths is that?
# (Anything else - /favicon.ico, /notes/42, a scanner's /wp-admin - becomes "unmatched".)
ROUTES = {"/healthz","/","/converter","/metrics"}

messageSecret = os.environ.get("MSGSEC", "have a great day sir!")

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        start = time.perf_counter()
        if self.path == "/healthz":
            code, body, ctype = 200, b"ok", "text/plain"
        elif self.path == "/":
            code, body, ctype = 200, f"{messageSecret} - from the converter service".encode(), "text/plain"
        elif self.path == "/converter":
            code, body, ctype = 200, str(f"{celsius} celsius is {(celsius * 1.8) + 32} fahrenheit").encode(), "text/plain"
        elif self.path == "/metrics":
            code, body, ctype = 200, generate_latest(), CONTENT_TYPE_LATEST
        else:
            code, body, ctype = 404, b"not found", "text/plain"
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        seconds = time.perf_counter() - start
        route = self.path if self.path in ROUTES else "unmatched"
        REQUESTS.labels("GET", route, str(code)).inc()
        DURATION.labels("GET", route).observe(seconds)
        print(json.dumps({"level": "info", "msg": "request", "method": "GET", "route": route,
                          "status": code, "duration_s": round(seconds, 4)}), flush=True)
                          
                          
    def log_message(self, *a):
        pass

def make_server(port):
    return HTTPServer(("0.0.0.0", port), Handler)

if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda signum, frame: sys.exit(0))
    srv = make_server(int(os.environ.get("PORT", "8080")))
    host, port = srv.server_address[:2]
    print(json.dumps({"level": "info", "msg": f"notes service listening on {host}:{port}"}),
          flush=True)
    srv.serve_forever()
