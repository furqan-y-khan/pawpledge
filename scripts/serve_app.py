"""Local static server for the PawPledge app with correct WASM/JS MIME types on Windows."""
import http.server
import mimetypes
import os
import socketserver

mimetypes.add_type("application/javascript", ".mjs")
mimetypes.add_type("application/wasm", ".wasm")
mimetypes.add_type("application/json", ".json")

APP_DIR = r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle\app"
os.chdir(APP_DIR)


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "application/javascript",
        ".mjs": "application/javascript",
        ".wasm": "application/wasm",
        ".json": "application/json",
    }


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    with Server(("127.0.0.1", port), Handler) as httpd:
        print(f"serving {APP_DIR} on http://127.0.0.1:{port}", flush=True)
        httpd.serve_forever()
