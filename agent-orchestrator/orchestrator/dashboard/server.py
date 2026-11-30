"""本地 HTTP/JSON/SSE 工作台，同源会话及明确的指令入口。"""
from __future__ import annotations

import hmac
import ipaddress
import json
import os
import secrets
import socket
import threading
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from ..collaboration.service import Service
from ..collaboration.storage import Conflict
from ..collaboration.projection import read_artifact


class MissingField(ValueError):
    """请求体缺少必填字段：属于客户端错误（400），不是资源不存在（404）。"""

    def __init__(self, key):
        self.field = key
        super().__init__(f'请求缺少字段：{key}')


class RequestBody(dict):
    def __missing__(self, key):
        raise MissingField(key)


_STATIC_FILES = {
    '/': ('index.html', 'text/html; charset=utf-8'),
    '/i18n.js': ('i18n.js', 'text/javascript; charset=utf-8'),
    '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
    '/insights.js': ('insights.js', 'text/javascript; charset=utf-8'),
    '/style.css': ('style.css', 'text/css; charset=utf-8'),
}
_STATIC_CACHE: dict = {}
_STATIC_LOCK = threading.Lock()


def _static_asset(name, *, default_lang='zh', default_theme=''):
    """按 (mtime, size, 注入选项) 缓存原文、gzip 与 ETag；文件改动后自动失效。"""
    import gzip
    import hashlib
    path = Path(__file__).parent / 'static' / name
    info = path.stat()
    inject_lang = default_lang == 'en' and name == 'index.html'
    inject_theme = bool(default_theme) and name == 'index.html'
    cache_name = (name, 'en' if inject_lang else 'zh', default_theme if inject_theme else '')
    key = (info.st_mtime_ns, info.st_size)
    with _STATIC_LOCK:
        cached = _STATIC_CACHE.get(cache_name)
    if cached and cached[0] == key:
        return cached[1]
    raw = path.read_bytes()
    if inject_lang or inject_theme:
        attrs = []
        if inject_lang:
            attrs.append('lang="en" data-default-lang="en"')
        else:
            attrs.append('lang="zh-CN"')
        if inject_theme:
            attrs.append(f'data-default-theme="{default_theme}"')
        raw = raw.replace(b'<html lang="zh-CN">', f'<html {" ".join(attrs)}>'.encode('utf8'), 1)
    asset = {
        'raw': raw,
        'etag': f'"{hashlib.sha256(raw).hexdigest()[:16]}"',
        'gzip': gzip.compress(raw, compresslevel=6) if len(raw) >= 1024 else None,
    }
    with _STATIC_LOCK:
        _STATIC_CACHE[cache_name] = (key, asset)
    return asset


def _is_health_probe_host(host_header: str) -> bool:
    """仅用于只读 /api/health 探针：允许云端健康检查使用回环或私网 IP Host。"""
    raw = (host_header or '').strip()
    if not raw:
        return False
    try:
        hostname = (urlsplit(f'http://{raw}').hostname or '').lower()
    except ValueError:
        return False
    if not hostname:
        return False
    if hostname == 'localhost':
        return True
    try:
        addr = ipaddress.ip_address(hostname)
    except ValueError:
        return False
    return addr.is_loopback or addr.is_private


def _validate_public_demo_configs(service: Service) -> None:
    projects = service.list_projects()
    if not projects:
        raise ValueError('Public demo mode requires at least one offline fake-adapter simulation config')
    for project in projects:
        if project.get('unavailable'):
            raise ValueError(f'Public demo config is unavailable: {project.get("name")}')
        cfg = service.config(project['config'])
        if not cfg.adapters or any(adapter.type != 'fake' for adapter in cfg.adapters.values()):
            raise ValueError('Public demo mode only permits offline fake-adapter simulation configs')


class Application:
    def __init__(self, database, configs, *, recover=True, language='zh',
                 bootstrap_token=None, public_demo=False):
        from .._version import __version__
        self.version = __version__
        self.language = 'en' if language == 'en' else 'zh'
        self.public_demo = bool(public_demo)
        if bootstrap_token is not None:
            token = str(bootstrap_token).strip()
            if len(token) < 12 or any(ch.isspace() for ch in token):
                raise ValueError('Dashboard bootstrap token must be at least 12 non-whitespace characters')
            self.bootstrap = token
            self.require_token = True
        else:
            self.bootstrap = secrets.token_urlsafe(32)
            self.require_token = not self.public_demo
        self.service = Service(database, configs, recover=recover)
        if self.public_demo:
            _validate_public_demo_configs(self.service)
        self.session = secrets.token_urlsafe(32)
        self.csrf = secrets.token_urlsafe(24)
        self.origin = ''
        self.streams = threading.BoundedSemaphore(12)
        self.closed = self.service.closed
        self.projection_thread = None
        self.requests = threading.Condition()
        self.active_requests = 0
        self.request_slots = threading.BoundedSemaphore(64)
        self.connections = set()

    def start_projection(self):
        def loop():
            while not self.closed.wait(.75):
                try:
                    self.service.sync(recover=self.service.recover, incremental=True)
                except Exception as error:
                    # 单轮投影失败（含畸形状态/坏配置/数据库瞬时错误）不得结束线程；
                    # 保留最后错误供诊断，并在页面上不做成“同步成功”。
                    reason = self.service.redact(str(error) or error.__class__.__name__)
                    self.service.last_sync_error = reason[:500]
        self.projection_thread = threading.Thread(target=loop, daemon=True)
        self.projection_thread.start()

    def close(self):
        with self.requests:
            self.closed.set()
            connections = list(self.connections)
        for connection in connections:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        thread = self.projection_thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(10)
            if thread.is_alive():
                raise RuntimeError('工作台投影线程尚未退出，不能确认资源已释放')
        self.service._background_sync.close()
        with self.requests:
            if not self.requests.wait_for(lambda: self.active_requests == 0, timeout=10):
                raise RuntimeError('工作台请求会话尚未退出，不能确认资源已释放')


def _normalise_origin(value: str) -> str:
    try:
        parts = urlsplit(str(value or '').strip())
        port = parts.port
    except ValueError as error:
        raise ValueError('工作台 origin 必须是合法的 HTTP(S) 地址') from error
    if (parts.scheme not in ('http', 'https') or not parts.hostname
            or parts.username or parts.password or parts.path not in ('', '/')
            or parts.query or parts.fragment):
        raise ValueError('工作台 origin 必须是无路径、无凭据的 HTTP(S) 地址')
    default_port = 443 if parts.scheme == 'https' else 80
    host = parts.hostname.lower()
    if ':' in host:
        host = f'[{host}]'
    netloc = host if port in (None, default_port) else f'{host}:{port}'
    return f'{parts.scheme}://{netloc}'


class WorkbenchServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, server_address, RequestHandlerClass, bind_and_activate=True):
        if isinstance(server_address, tuple) and server_address and ':' in str(server_address[0]):
            self.address_family = socket.AF_INET6
        super().__init__(server_address, RequestHandlerClass, bind_and_activate=bind_and_activate)

    def serve_forever(self, poll_interval=0.05):
        """缩短唤醒间隔，避免本地停服额外等待 0.5 秒。"""
        return super().serve_forever(poll_interval)

    def server_close(self):
        try:
            app = getattr(self, 'application', None)
            if app is not None:
                app.close()
        finally:
            super().server_close()


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    timeout = 20

    @property
    def app(self):
        return self.server.application

    def setup(self):
        super().setup()
        with self.app.requests:
            self.app.connections.add(self.connection)

    def finish(self):
        try:
            super().finish()
        finally:
            with self.app.requests:
                self.app.connections.discard(self.connection)

    def log_message(self, *args):
        pass  # 不把本地会话、任务文本或产物内容写入访问日志。

    def headers_common(self):
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'")

    def respond(self, value, status=200, cookie=False):
        data = json.dumps(self.app.service.redact(value), ensure_ascii=False).encode('utf8')
        self.send_response(status)
        self.headers_common()
        if status >= 400:
            self.close_connection = True
            self.send_header('Connection', 'close')
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        if cookie:
            secure_attr = '; Secure' if self.app.origin.startswith('https://') else ''
            self.send_header('Set-Cookie', f'workbench_session={self.app.session}; HttpOnly; SameSite=Strict; Path=/{secure_attr}')
        self.end_headers()
        self.wfile.write(data)

    def authorised(self):
        try:
            cookie = SimpleCookie(self.headers.get('Cookie', ''))
            actual = cookie.get('workbench_session')
            return actual is not None and hmac.compare_digest(actual.value, self.app.session)
        except Exception:
            return False

    def _msg(self, zh, en):
        return en if getattr(self.app, 'language', 'zh') == 'en' else zh

    def handle_request(self, method):
        # 限制同时处理的请求数，避免线程与 SQLite 会话无界增长。
        if not self.app.request_slots.acquire(blocking=False):
            try:
                return self.respond({'error': self._msg('工作台繁忙，请稍后重试', 'Workbench is busy; please retry shortly')}, 503)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                self.close_connection = True
                return
        try:
            # 响应字节发完不等于 SQLite 会话已关闭；关闭服务须等待 finally。
            with self.app.requests:
                if self.app.closed.is_set():
                    self.close_connection = True
                    return
                self.app.active_requests += 1
            try:
                with self.app.service.store.session():
                    return self.handle_session_request(method)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                self.close_connection = True
            finally:
                with self.app.requests:
                    self.app.active_requests -= 1
                    self.app.requests.notify_all()
        finally:
            self.app.request_slots.release()

    def handle_session_request(self, method):
        try:
            expected_host = urlsplit(self.app.origin).netloc
            parsed = urlsplit(self.path)
            path = unquote(parsed.path)
            query = parse_qs(parsed.query, keep_blank_values=True)
            req_host = (self.headers.get('Host') or '').strip()
            host_ok = req_host.lower() == expected_host.lower()
            if not host_ok and not (path == '/api/health' and method == 'GET' and _is_health_probe_host(req_host)):
                return self.respond({'error': self._msg('不接受其他 Host', 'Host header is not allowed')}, 403)
            if path == '/api/health' and method == 'GET':
                stats = self.app.service.last_sync_stats
                return self.respond({
                    'status': 'ok', 'pid': os.getpid(), 'version': self.app.version,
                    'public_demo': self.app.public_demo,
                    'projection': {
                        'errors': stats.get('errors', 0),
                        'last_error': self.app.service.last_sync_error or stats.get('last_error', ''),
                    },
                })
            if method == 'GET' and path in _STATIC_FILES:
                name, content_type = _STATIC_FILES[path]
                asset = _static_asset(
                    name,
                    default_lang=self.app.language,
                    default_theme='kiroween' if self.app.public_demo else '',
                )
                etag = asset['etag']
                if self.headers.get('If-None-Match') == etag:
                    self.send_response(304)
                    self.headers_common()
                    self.send_header('ETag', etag)
                    self.end_headers()
                    return
                use_gzip = asset['gzip'] is not None and 'gzip' in self.headers.get('Accept-Encoding', '').lower()
                body = asset['gzip'] if use_gzip else asset['raw']
                self.send_response(200)
                self.headers_common()
                self.send_header('ETag', etag)
                self.send_header('Vary', 'Accept-Encoding')
                if use_gzip:
                    self.send_header('Content-Encoding', 'gzip')
                self.send_header('Content-Type', content_type)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            body = RequestBody()
            if method == 'POST':
                if self.headers.get('Origin') != self.app.origin:
                    return self.respond({'error': self._msg('写操作必须来自同一工作台', 'Write requests must originate from the same workbench')}, 403)
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 256000 or self.headers.get('Content-Type', '').split(';')[0].strip().lower() != 'application/json':
                    return self.respond({'error': self._msg('请求必须为有界 JSON 对象', 'Request body must be a bounded JSON object')}, 400)
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict):
                    raise ValueError(self._msg('请求必须为 JSON 对象', 'Request body must be a JSON object'))
                body = RequestBody(body)
            if path == '/api/session' and method == 'POST':
                token = body.get('token')
                if not isinstance(token, str) or not hmac.compare_digest(token, self.app.bootstrap):
                    return self.respond({'error': self._msg('请使用终端中本次启动的工作台链接', 'Invalid session token; open the full workbench URL or check your access token')}, 401)
                return self.respond({'csrf': self.app.csrf, 'single_user': True, 'public_demo': self.app.public_demo, 'version': self.app.version}, cookie=True)
            if path == '/api/session' and method == 'GET' and self.app.public_demo and not self.app.require_token:
                return self.respond({'csrf': self.app.csrf, 'single_user': True, 'public_demo': True, 'version': self.app.version}, cookie=True)
            if not self.authorised():
                return self.respond({'error': self._msg('请使用本机终端中的工作台链接建立会话', 'Session required; open the workbench link or enter your access token')}, 401)
            if method == 'POST' and not hmac.compare_digest(self.headers.get('X-Workbench-CSRF', ''), self.app.csrf):
                return self.respond({'error': self._msg('请求令牌无效', 'Invalid CSRF token')}, 403)
            if path == '/api/session' and method == 'GET':
                return self.respond({'csrf': self.app.csrf, 'single_user': True, 'public_demo': self.app.public_demo, 'version': self.app.version})
            service, store = self.app.service, self.app.service.store
            from ..collaboration import insights
            parts = path.strip('/').split('/')
            if path == '/api/templates':
                if method == 'GET':
                    return self.respond({'templates': insights.templates(service)})
                if method == 'POST':
                    self.idem()  # 保存为按项目+名称的幂等 upsert，不执行任务。
                    return self.respond(insights.save_template(service, body['project_id'], body['name'],
                                        body['task'], body['expected_config_hash']), 201)
            if path == '/api/compare' and method == 'GET':
                if any(len(query.get(k, [])) != 1 for k in ('left', 'right')):
                    raise ValueError('left/right 各提供一个运行 ID')
                return self.respond(insights.compare(service, query['left'][0], query['right'][0]))
            if path == '/api/failures' and method == 'GET':
                if any(len(v) != 1 for v in query.values()): raise ValueError('查询参数不可重复')
                return self.respond(insights.failure_page(service, query.get('after', [None])[0],
                                                         int(query.get('limit', ['50'])[0])))
            if path == '/api/models/catalog' and method == 'GET':
                if self.app.public_demo:
                    return self.respond({'adapters': {}, 'public_demo': True})
                from ..collaboration.model_catalog import discover_local_catalog
                force = query.get('refresh', ['0'])[0] in ('1', 'true', 'yes')
                proxy_url = ''
                api_base_url = ''
                api_key_env = ''
                api_allow_insecure_http = False
                config_warnings = []
                for proj in service.list_projects():
                    try:
                        cfg = service.config(proj['config'])
                        for ad in cfg.adapters.values():
                            if not proxy_url and ad.type == 'cli_agy' and ad.options.get('proxy_url'):
                                proxy_url = ad.options['proxy_url']
                            if not api_base_url and ad.type == 'openai_compat' and ad.options.get('base_url') and ad.options.get('api_key_env'):
                                api_base_url = ad.options['base_url']
                                api_key_env = ad.options['api_key_env']
                                api_allow_insecure_http = ad.options.get('allow_insecure_http') is True
                    except Exception as error:
                        # 单个项目配置损坏不阻断目录探测，但要让页面知道跳过了哪个项目。
                        reason = str(error) or error.__class__.__name__
                        config_warnings.append({'project_id': proj.get('id'), 'error': reason[:300]})
                    if proxy_url and api_base_url:
                        break
                kwargs = {'proxy_url': proxy_url, 'force': force}
                if api_base_url and api_key_env:
                    kwargs.update(api_base_url=api_base_url, api_key_env=api_key_env,
                                  api_allow_insecure_http=api_allow_insecure_http)
                catalog = discover_local_catalog(**kwargs)
                if config_warnings:
                    catalog = {**catalog, 'config_warnings': config_warnings}
                return self.respond(catalog)
            if path == '/api/projects' and method == 'GET':
                return self.respond({'projects': service.list_projects()})
            if path == '/api/projects/register' and method == 'POST':
                if self.app.public_demo:
                    return self.respond({'error': self._msg('公开演示模式下不可新增或修改项目配置', 'Registering or editing projects is disabled in public demo mode')}, 403)
                self.idem()
                from ..collaboration import project_manager
                return self.respond(project_manager.register_managed_project(service, body), 201)
            if len(parts) == 4 and parts[:2] == ['api', 'projects']:
                project_id, action = parts[2], parts[3]
                from ..collaboration import project_manager
                if action == 'route-recommend' and method == 'GET':
                    if 'min_runs' in query and len(query['min_runs']) != 1:
                        raise ValueError('min_runs 不可重复提供')
                    min_runs = int(query.get('min_runs', ['2'])[0])
                    return self.respond(project_manager.project_route_recommend(service, project_id, min_runs=min_runs))
                if action == 'lessons' and method == 'GET':
                    if 'min_occurrences' in query and len(query['min_occurrences']) != 1:
                        raise ValueError('min_occurrences 不可重复提供')
                    min_occ = int(query.get('min_occurrences', ['2'])[0])
                    return self.respond(project_manager.project_lessons(service, project_id, min_occurrences=min_occ))
                if action == 'stages' and method == 'GET':
                    return self.respond(project_manager.project_stage_definition(service, project_id))
                if action == 'remove' and method == 'POST':
                    if self.app.public_demo:
                        return self.respond({'error': self._msg('公开演示模式下不可移除项目配置', 'Removing projects is disabled in public demo mode')}, 403)
                    self.idem()
                    raw_del = body.get('delete_config_file', False)
                    if type(raw_del) is not bool:
                        raise ValueError('delete_config_file 必须是布尔值')
                    return self.respond(project_manager.remove_managed_project(
                        service, project_id, delete_config_file=raw_del
                    ))
                if action == 'arena':
                    if method == 'POST' and self.app.public_demo:
                        return self.respond({'error': self._msg('公开演示模式下不可启动双模型竞技场', 'Dual-model arena is disabled in public demo mode')}, 403)
                    from ..collaboration import arena_jobs
                    entry = store.project(project_id)
                    cfg = service.config(entry['config'])
                    if method == 'GET':
                        return self.respond(service.redact({'jobs': arena_jobs.list_jobs(cfg, project_id)}))
                    if method == 'POST':
                        from ..collaboration import project_manager
                        from ..collaboration.execution_scope import execution_scope
                        scope = execution_scope(cfg)
                        if scope['mode'] != 'development':
                            raise Conflict('离线演练、固定测试或分析流程不会启动本机真实 CLI；请使用代码开发项目')
                        idem_key = self.idem()
                        with service.operations:
                            if (not arena_jobs.has_idempotent_job(cfg, project_id, idem_key)
                                    and project_manager.has_active_project_work(service, project_id, include_arena=False)):
                                raise Conflict('该项目尚有运行中的任务或会诊，请先停止后再启动竞技场')
                            job = arena_jobs.start_job(cfg, entry['config'], project_id, idem_key, body)
                        return self.respond(service.redact(job), 202)
            if len(parts) in (5, 6) and parts[:2] == ['api', 'projects'] and parts[3] == 'arena' and parts[4] != 'apply':
                from ..collaboration import arena_jobs
                project_id, job_id = parts[2], parts[4]
                cfg = service.config(store.project(project_id)['config'])
                if len(parts) == 5 and method == 'GET':
                    return self.respond(service.redact(arena_jobs.get_job(cfg, project_id, job_id)))
                if len(parts) == 6 and parts[5] == 'cancel' and method == 'POST':
                    self.idem()
                    return self.respond(service.redact(arena_jobs.cancel_job(cfg, project_id, job_id)), 202)
                if len(parts) == 6 and parts[5] == 'events' and method == 'GET':
                    events = lambda cursor: arena_jobs.read_events(cfg, project_id, job_id, cursor)
                    return self.arena_stream(events, query)
            if len(parts) == 5 and parts[:2] == ['api', 'projects'] and parts[3:] == ['arena', 'apply'] and method == 'POST':
                if self.app.public_demo:
                    return self.respond({'error': self._msg('公开演示模式下不可合入竞技场候选', 'Applying arena candidates is disabled in public demo mode')}, 403)
                self.idem()
                from ..arena import apply_arena_winner
                from ..collaboration import arena_jobs, project_manager
                from ..collaboration.execution_scope import execution_scope
                project_id = parts[2]
                entry = store.project(project_id)
                cfg = service.config(entry['config'])
                if execution_scope(cfg)['mode'] != 'development':
                    raise Conflict('离线演练、固定测试或分析流程不会启动本机真实 CLI；请使用代码开发项目')
                job_id = str(body.get('arena_id') or '')
                try:
                    with service.operations:
                        if project_manager.has_active_project_work(service, project_id):
                            raise Conflict('该项目尚有运行中的任务或会诊，请先停止后再合入竞技场方案')
                        if arena_jobs.is_job_id(job_id) and arena_jobs.get_job(cfg, project_id, job_id)['status'] != 'done':
                            raise Conflict('只能采纳已完成的竞技场任务')
                        return self.respond(apply_arena_winner(
                            cfg,
                            job_id,
                            str(body.get('label') or ''),
                            str(body.get('expected_base_sha') or ''),
                            str(body.get('expected_candidate_sha') or ''),
                            str(body.get('expected_evidence_sha256') or ''),
                        ))
                except RuntimeError as error:
                    raise Conflict(str(error)) from error
            if len(parts) == 5 and parts[:2] == ['api', 'projects'] and parts[3:] == ['lessons', 'approve'] and method == 'POST':
                self.idem()
                from ..collaboration import project_manager
                raw_max = body.get('max_items', 12)
                if type(raw_max) is not int:
                    raise ValueError('max_items 必须是整数')
                return self.respond(project_manager.approve_project_lessons(service, parts[2], body.get('proposal'), max_items=raw_max))
            if path == '/api/runs':
                if method == 'GET':
                    for name in ('limit', 'before', 'cursor', 'q', 'project_id', 'status', 'sort'):
                        if name in query and len(query[name]) != 1:
                            raise ValueError(f'{name} 不可重复提供')
                    raw_limit = int(query.get('limit', ['50'])[0])
                    raw_before = float(query['before'][0]) if 'before' in query else None
                    raw_cursor = query['cursor'][0] if 'cursor' in query else None
                    raw_q = query['q'][0] if 'q' in query else None
                    raw_project_id = query['project_id'][0] if 'project_id' in query else None
                    raw_status = query['status'][0] if 'status' in query else None
                    raw_sort = query['sort'][0] if 'sort' in query else None
                    # 非法参数或游标不一致由 service 层抛 ValueError → 400
                    page = service.list_runs_page(raw_limit, raw_before, raw_cursor,
                                                  raw_q, raw_project_id, raw_status, raw_sort)
                    return self.respond(page)
                if method == 'POST':
                    value = service.create_run(body['project_id'], body['task'], self.idem(),
                                               body.get('parent_id'), body.get('expected_config_hash'), body.get('execution_options'))
                    return self.respond(value, 202)
            if len(parts) == 3 and parts[:2] == ['api', 'commands'] and method == 'GET':
                return self.respond(store.command(parts[2]))
            if len(parts) >= 4 and parts[:2] == ['api', 'runs']:
                key, action = parts[2:4]
                run = store.run(key)
                if len(parts) == 4:
                    if action == 'snapshot' and method == 'GET':
                        snap = service.snapshot(key)
                        snap['archived'] = store.is_run_archived(key)
                        return self.respond(snap)
                    if action == 'usage' and method == 'GET':
                        return self.respond(insights.run_summary(service, key))
                    if action == 'export-report' and method == 'GET':
                        return self.respond(insights.export_run_report(service, key))
                    if action == 'archive' and method == 'POST':
                        self.idem()
                        raw_arch = body.get('archived', True)
                        if type(raw_arch) is not bool:
                            raise ValueError('archived 必须是布尔值')
                        if raw_arch and service.snapshot(key)['lifecycle'] in ('pending', 'running', 'recovering'):
                            raise Conflict('运行中的任务请先暂停或停止后再归档')
                        return self.respond(store.set_run_archived(key, raw_arch))
                    if action == 'events' and method == 'GET':
                        service.sync_run_events(run)
                        if 'before' in query:
                            events = store.history(key, int(query['before'][0]), int(query.get('limit', ['100'])[0]))
                        else:
                            events = store.events(key, int(query.get('after', ['0'])[0]), int(query.get('limit', ['100'])[0]))
                        return self.respond({'events': events, 'last_cursor': store.last_cursor(key)})
                    if action == 'stream' and method == 'GET':
                        return self.stream(run, query)
                    if action == 'messages' and method == 'POST':
                        return self.respond(store.message(key, body['body'], self.idem()), 201)
                    if action == 'commands' and method == 'POST':
                        return self.respond(service.command(key, body['intent'], body.get('payload', {}), self.idem()), 202)
                    if action == 'discussions':
                        if method == 'GET':
                            return self.respond({'threads': store.threads(key)})
                        if method == 'POST':
                            return self.respond(service.discuss(
                                key, body['question'], body.get('roles', ['developer', 'reviewer']),
                                body.get('budget', 6000), self.idem(),
                                rounds=body.get('rounds', 1),
                                role_models=body.get('role_models'),
                                role_adapters=body.get('role_adapters'),
                                context_files=body.get('context_files'),
                                consensus=body.get('consensus', False),
                            ), 202)
                if action == 'artifacts' and method == 'GET' and len(parts) == 7:
                    return self.respond(read_artifact(run, '/'.join(parts[4:])))
                if action == 'diff' and method == 'GET' and len(parts) == 5:
                    from ..collaboration.projection import code_diff
                    return self.respond(code_diff(run, parts[4], query.get('mode', ['previous'])[0]))
            return self.respond({'error': self._msg('接口不存在', 'Endpoint not found')}, 404)
        except Conflict as error:
            body = {'error': str(error)}
            if error.run_id:
                body['run_id'] = error.run_id
            return self.respond(body, 409)
        except MissingField as error:
            return self.respond({'error': self._msg(str(error), f'Missing required field: {error.field}')}, 400)
        except KeyError as error:
            return self.respond({'error': str(error)}, 404)
        except (ValueError, TypeError) as error:
            return self.respond({'error': str(error)}, 400)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            raise
        except (OSError, RuntimeError) as error:
            return self.respond({'error': str(error)}, 503)

    def idem(self):
        value = self.headers.get('Idempotency-Key', '')
        if not 8 <= len(value) <= 160:
            raise ValueError(self._msg('缺少合法幂等标识', 'Missing or invalid Idempotency-Key'))
        return value

    def arena_stream(self, events, query):
        cursor = max(0, int(self.headers.get('Last-Event-ID') or query.get('after', ['0'])[0]))
        # 先占实时连接名额再查首批事件：名额已满时不做无用的读盘和查询。
        if not self.app.streams.acquire(blocking=False):
            return self.respond({'error': self._msg('实时连接数量已到上限', 'Maximum live stream limit reached')}, 429)
        try:
            rows, terminal = events(cursor)
        except BaseException:
            # 任务不存在等错误仍按原映射返回 404/400，名额立即归还。
            self.app.streams.release()
            raise
        try:
            self.send_response(200)
            self.headers_common()
            self.send_header('Content-Type', 'text/event-stream; charset=utf-8')
            self.send_header('Connection', 'close')
            self.end_headers()
            self.close_connection = True
            self.app.service.store.release_session()
            try:
                self.connection.settimeout(None)
            except OSError:
                pass
            heartbeat = time.monotonic()
            while not self.app.closed.is_set():
                for event in self.app.service.redact(rows) if rows else ():
                    cursor = event['cursor']
                    data = json.dumps(event, ensure_ascii=False)
                    self.wfile.write(f'id: {cursor}\nevent: update\ndata: {data}\n\n'.encode('utf8'))
                if rows or time.monotonic() - heartbeat >= 12:
                    self.wfile.write(b': heartbeat\n\n')
                    self.wfile.flush()
                    heartbeat = time.monotonic()
                if terminal or self.app.closed.wait(.5):
                    break
                rows, terminal = events(cursor)
        except (OSError, ValueError, KeyError):
            pass
        finally:
            self.app.streams.release()

    def stream(self, run, query):
        if not self.app.streams.acquire(blocking=False):
            return self.respond({'error': self._msg('实时连接数量已到上限', 'Maximum live stream limit reached')}, 429)
        headers_sent = False
        try:
            cursor = max(0, int(self.headers.get('Last-Event-ID') or query.get('after', ['0'])[0]))
            self.send_response(200)
            self.headers_common()
            self.send_header('Content-Type', 'text/event-stream; charset=utf-8')
            self.send_header('Connection', 'keep-alive')
            self.end_headers()
            headers_sent = True
            self.app.service.store.release_session()
            try:
                self.connection.settimeout(None)
            except OSError:
                pass
            self.wfile.write(b'retry: 1500\n\n')
            self.wfile.flush()
            last_heartbeat = time.monotonic()
            while not self.app.closed.is_set():
                with self.app.service.store.session():
                    self.app.service.sync_run_events(run)
                    events = self.app.service.store.events(run['id'], cursor, 100)
                for event in self.app.service.redact(events) if events else ():
                    packet = 'id: ' + str(event['cursor']) + '\nevent: update\ndata: ' + json.dumps(
                        event, ensure_ascii=False) + '\n\n'
                    self.wfile.write(packet.encode('utf8'))
                    cursor = event['cursor']
                if events or time.monotonic() - last_heartbeat > 12:
                    if not events:
                        self.wfile.write(b': heartbeat\n\n')
                    self.wfile.flush()
                    last_heartbeat = time.monotonic()
                self.app.closed.wait(.5)
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        except Exception:
            # 响应头已发出时不能再回写错误 JSON，直接安全结束当前 SSE 连接由前端自动重连。
            if not headers_sent:
                raise
        finally:
            self.close_connection = True
            self.app.streams.release()

    def do_GET(self):
        self.handle_request('GET')

    def do_POST(self):
        self.handle_request('POST')


def create_server(database, configs, port=8765, *, recover=True, host='127.0.0.1', origin=None,
                  language='zh', bootstrap_token=None, public_demo=False):
    expected_origin = _normalise_origin(origin) if origin else None
    app = Application(database, configs, recover=recover, language=language,
                      bootstrap_token=bootstrap_token, public_demo=public_demo)
    server = WorkbenchServer((host, port), Handler)
    server.application = app
    default_host = 'localhost' if host.lower() == 'localhost' else f'[{host}]' if ':' in host else '127.0.0.1'
    app.origin = expected_origin or f'http://{default_host}:{server.server_port}'
    app.start_projection()
    return server


def serve(database, configs, port=8765, *, open_browser=False, language='zh', host='127.0.0.1',
          origin=None, bootstrap_token=None, public_demo=False):
    create_kwargs = dict(host=host, origin=origin)
    if language != 'zh':
        create_kwargs['language'] = language
    if bootstrap_token is not None:
        create_kwargs['bootstrap_token'] = bootstrap_token
    if public_demo:
        create_kwargs['public_demo'] = True
    server = create_server(database, configs, port, **create_kwargs)
    app = server.application
    if public_demo and bootstrap_token is None:
        url = f'{app.origin}/?lang=en' if language == 'en' else f'{app.origin}/'
    else:
        url = (f'{app.origin}/?lang=en#token={app.bootstrap}' if language == 'en'
               else f'{app.origin}/#token={app.bootstrap}')
    if language == 'en':
        print(f'Workbench: {url}', flush=True)
        if public_demo:
            print('Hosted public demo mode (offline fake-adapter simulation only; host project registration disabled).', flush=True)
        else:
            print('Local single-user service. Closing the page does not stop independently running tasks.', flush=True)
    else:
        print(f'工作台：{url}', flush=True)
        if public_demo:
            print('公开演示模式（仅限离线模拟配置；已禁用项目注册与本机工具探测）。', flush=True)
        else:
            print('仅本机单用户。关闭页面不停止已启动的独立任务进程。', flush=True)
    if host != '127.0.0.1' and not (public_demo and bootstrap_token is None):
        warning = ('Listening beyond loopback; keep the bootstrap token private and restrict network access.'
                   if language == 'en' else
                   '监听地址不限于回环；请保密启动令牌，并用防火墙或 SSH 隧道限制访问。')
        print(warning, flush=True)
    if open_browser:
        import webbrowser
        threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
    try:
        server.serve_forever()
    finally:
        app.closed.set()
        server.server_close()
