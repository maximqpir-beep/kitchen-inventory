"""Проверка Nginx/Gunicorn/TLS в отдельной временной базе."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


def free_port():
    with closing(socket.socket()) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def verify(nginx, output, screenshots=False):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    results = []
    with tempfile.TemporaryDirectory(prefix="kitchen-deploy-") as temporary:
        work = Path(temporary)
        backend, http_port, https_port = free_port(), free_port(), free_port()
        base = f"https://localhost:{https_port}"
        password = secrets.token_urlsafe(24)
        env = {
            **os.environ,
            "DJANGO_SETTINGS_MODULE": "config.settings_production",
            "DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
            "DJANGO_ALLOWED_HOSTS": "localhost,127.0.0.1",
            "DJANGO_CSRF_TRUSTED_ORIGINS": base,
            "DJANGO_DB_PATH": str(work / "db.sqlite3"),
            "DJANGO_STATIC_ROOT": str(work / "staticfiles"),
            "DJANGO_MEDIA_ROOT": str(work / "media"),
            "DJANGO_HTTPS": "1",
            "DJANGO_TRUST_PROXY": "1",
            "QA_PASSWORD": password,
            "GUNICORN_BIND": f"127.0.0.1:{backend}",
            "GUNICORN_WORKERS": "2",
        }
        (work / "media").mkdir()

        def run(args):
            result = subprocess.run(
                args,
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=60,
            )
            if result.returncode:
                raise RuntimeError(result.stdout + result.stderr)
            return result.stdout + result.stderr

        for command in (
            ["migrate", "--noinput"],
            ["bootstrap_inventory"],
            ["collectstatic", "--noinput"],
            ["check", "--deploy"],
        ):
            response = run([sys.executable, "manage.py", *command])
            results.append(
                {
                    "check": "manage.py " + " ".join(command),
                    "result": "ok",
                    "output": response.strip(),
                }
            )
        run(
            [
                sys.executable,
                "manage.py",
                "shell",
                "-c",
                "import os; from django.contrib.auth import get_user_model; "
                "get_user_model().objects.create_superuser('deploy_demo', "
                "password=os.environ['QA_PASSWORD'])",
            ]
        )
        subprocess.run(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-keyout",
                str(work / "server.key"),
                "-out",
                str(work / "server.crt"),
                "-days",
                "1",
                "-subj",
                "/CN=localhost",
                "-addext",
                "subjectAltName=DNS:localhost,IP:127.0.0.1",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        os.chmod(work / "server.key", 0o600)
        ca = ssl.create_default_context(cafile=str(work / "server.crt"))
        mime = Path(nginx).resolve().parents[1] / "conf/mime.types"
        if not mime.is_file():
            mime = Path("/etc/nginx/mime.types")
        config = f"""
worker_processes 1;
pid {work}/nginx.pid;
error_log {work}/nginx-error.log warn;
events {{ worker_connections 128; }}
http {{
 include {mime};
 server_tokens off;
 log_format safe '$remote_addr $request_method $uri $status $request_time';
 access_log {work}/nginx-access.log safe;
 client_body_temp_path {work}/client_temp;
 proxy_temp_path {work}/proxy_temp;
 server {{
  listen 127.0.0.1:{http_port};
  return 301 https://localhost:{https_port}$request_uri;
 }}
 server {{
  listen 127.0.0.1:{https_port} ssl;
  server_name localhost;
  ssl_certificate {work}/server.crt;
  ssl_certificate_key {work}/server.key;
  ssl_protocols TLSv1.2 TLSv1.3;
  client_max_body_size 8m;
  location /media/ {{ alias {work}/media/; autoindex off; }}
  location / {{
   proxy_pass http://127.0.0.1:{backend};
   proxy_set_header Host $http_host;
   proxy_set_header X-Forwarded-Proto https;
   proxy_set_header X-Forwarded-For $remote_addr;
  }}
 }}
}}
"""
        conf = work / "nginx.conf"
        conf.write_text(config)
        run([nginx, "-t", "-p", str(work), "-c", str(conf)])
        gunicorn_log = (work / "gunicorn.log").open("w")
        gunicorn = None
        proxy = None

        def start_gunicorn():
            return subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "gunicorn",
                    "config.wsgi:application",
                    "-c",
                    "deploy/gunicorn.conf.py",
                ],
                cwd=ROOT,
                env=env,
                stdout=gunicorn_log,
                stderr=subprocess.STDOUT,
            )

        def request(path, *, method="GET", data=None, token=None):
            headers = {"Accept": "*/*"}
            if data is not None:
                headers["Content-Type"] = "application/json"
            if token:
                headers["Authorization"] = "Token " + token
            req = Request(
                base + path,
                method=method,
                headers=headers,
                data=json.dumps(data).encode() if data is not None else None,
            )
            try:
                with urlopen(req, context=ca, timeout=5) as response:
                    return (
                        response.status,
                        response.read(),
                        dict(response.headers),
                    )
            except HTTPError as error:
                return error.code, error.read(), dict(error.headers)

        def wait_ready():
            for _ in range(80):
                try:
                    if request("/health/ready/")[0] == 200:
                        return
                except (URLError, TimeoutError):
                    pass
                time.sleep(0.1)
            raise RuntimeError("Server startup failed")

        try:
            gunicorn = start_gunicorn()
            proxy = subprocess.Popen(
                [nginx, "-p", str(work), "-c", str(conf), "-g", "daemon off;"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            wait_ready()
            for path in (
                "/",
                "/items/",
                "/movements/",
                "/statistics/",
                "/admin/login/",
                "/health/live/",
                "/health/ready/",
                "/static/homepage/css/style.css",
                "/api/v1/docs/",
            ):
                code, body, headers = request(path)
                assert code == 200, (path, code)
                assert "includeSubDomains" in headers.get(
                    "Strict-Transport-Security", ""
                ), path
                results.append({"check": "HTTPS " + path, "status": code})
            code, _, _ = request("/api/v1/items/")
            assert code == 401
            results.append(
                {"check": "unauthenticated API denied", "status": code}
            )
            code, body, _ = request(
                "/api/v1/auth/token/",
                method="POST",
                data={"username": "deploy_demo", "password": password},
            )
            assert code == 200
            token = json.loads(body)["token"]
            code, body, _ = request("/api/v1/items/", token=token)
            assert code == 200 and json.loads(body)["count"] == 8
            code, body, _ = request(
                "/api/v1/rooms/",
                method="POST",
                token=token,
                data={"name": "Проверка сохранности после рестарта"},
            )
            assert code == 201
            pk = json.loads(body)["id"]
            results.append({"check": "API CRUD via TLS/token", "status": code})
            code, _, _ = request("/not-found/")
            assert code == 404
            results.append(
                {"check": "custom 404 with DEBUG=False", "status": code}
            )
            probe = run(
                [
                    sys.executable,
                    "deploy/probe.py",
                    base + "/health/ready/",
                    "--ca-file",
                    str(work / "server.crt"),
                ]
            )
            results.append(
                {
                    "check": "independent readiness probe",
                    "result": probe.strip(),
                }
            )
            if screenshots:
                from playwright.sync_api import sync_playwright

                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(
                        headless=True,
                        args=["--no-sandbox"],
                    )
                    context = browser.new_context(
                        ignore_https_errors=True,
                        viewport={"width": 1360, "height": 900},
                    )
                    page = context.new_page()
                    for name, path in (
                        ("01_site_tls", "/"),
                        ("02_swagger", "/api/v1/docs/"),
                        ("03_health", "/health/ready/"),
                    ):
                        page.goto(base + path)
                        page.wait_for_load_state("networkidle")
                        page.screenshot(
                            path=str(output / (name + ".jpg")),
                            type="jpeg",
                            quality=70,
                            full_page=True,
                        )
                    browser.close()
            gunicorn.terminate()
            gunicorn.wait(timeout=15)
            gunicorn = None
            failed_probe = subprocess.run(
                [
                    sys.executable,
                    "deploy/probe.py",
                    base + "/health/ready/",
                    "--ca-file",
                    str(work / "server.crt"),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            assert failed_probe.returncode == 1
            results.append(
                {
                    "check": "stopped backend detected",
                    "result": "unavailable, exit=1",
                }
            )
            gunicorn = start_gunicorn()
            wait_ready()
            code, body, _ = request(f"/api/v1/rooms/{pk}/", token=token)
            assert code == 200 and json.loads(body)["id"] == pk
            results.append(
                {"check": "restart preserves database", "result": "ok"}
            )
            run(
                [
                    sys.executable,
                    "deploy/backup.py",
                    "--source",
                    str(work / "db.sqlite3"),
                    "--directory",
                    str(work / "backups"),
                ]
            )
            results.append(
                {"check": "SQLite backup and integrity_check", "result": "ok"}
            )
            results.append({"check": "non-root execution", "uid": os.getuid()})
        finally:
            for process in (gunicorn, proxy):
                if process and process.poll() is None:
                    process.terminate()
                    process.wait(timeout=15)
            gunicorn_log.close()
            # Запросы/логи не содержат пароль или выданный токен.
            for path in (work / "gunicorn.log", work / "nginx-access.log"):
                text = path.read_text() if path.exists() else ""
                assert password not in text
                if "token" in locals():
                    assert token not in text
                if path.exists():
                    shutil.copy2(path, output / path.name)
        (output / "verification.json").write_text(
            json.dumps(
                {
                    "stack": "Nginx + Gunicorn + WhiteNoise",
                    "debug": False,
                    "tls": "self-signed localhost, explicitly trusted",
                    "docker_executed": False,
                    "checks": results,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        print(
            f"Production verification: {len(results)} checks passed; "
            "Docker not executed."
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nginx", default=shutil.which("nginx"))
    parser.add_argument(
        "--output", default=str(ROOT / "reports/PR13/verification")
    )
    parser.add_argument("--screenshots", action="store_true")
    args = parser.parse_args()
    if not args.nginx:
        parser.error("Нужен установленный Nginx (или --nginx /путь/к/nginx).")
    verify(str(Path(args.nginx).resolve()), args.output, args.screenshots)
