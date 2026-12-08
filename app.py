#!/usr/bin/env python3
"""Dependency-free loopback dashboard, JSON API and scheduler entry point."""
import argparse
import hmac
import json
import mimetypes
import os
from pathlib import Path
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from core import Core, DomainError
from service import dispatch
from supervision import Supervisor

ROOT = Path(__file__).resolve().parent
MAX_BODY = 64 * 1024
MEDIA_BODY = 1_800_000
FILES = {"/":"index.html","/index.html":"index.html","/app.js":"app.js","/styles.css":"styles.css","/favicon.svg":"favicon.svg","/assets/garden.svg":"garden.svg","/garden.svg":"garden.svg"}
FILES.update({"/supervision":"supervision.html","/supervision.js":"supervision.js"})
PROFILE = re.compile(r"[a-zA-Z0-9_-]{1,64}",re.ASCII)

def data_dir(value=None):
    return Path(value or os.environ.get("GROW_DATA_DIR") or Path.home()/".growtogether").expanduser().resolve()

def core_for(directory, profile):
    if not PROFILE.fullmatch(profile):
        raise ValueError("Invalid profile identifier")
    directory.mkdir(parents=True,exist_ok=True,mode=0o700)
    db=directory / (profile+".sqlite3")
    if db.is_symlink() or (db.exists() and not db.is_file()):
        raise ValueError("Unsafe database path")
    if not db.exists():
        try:
            fd=os.open(db,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            os.close(fd)
        except FileExistsError:
            pass
    return Core(db)

def tokens():
    pairs=json.loads(os.environ.get("GROW_PROFILE_TOKENS","{}"))
    if (not isinstance(pairs,dict) or any(not PROFILE.fullmatch(k) or not isinstance(v,str)
            or len(v)<24 or len(v)>128 or not re.fullmatch(r"[A-Za-z0-9_-]+",v)
            for k,v in pairs.items()) or len(set(pairs.values())) != len(pairs)):
        raise ValueError("GROW_PROFILE_TOKENS must map profile IDs to distinct 24+ character URL-safe tokens")
    return pairs

def dispatch_local(core, action, body, role="owner"):
    if action.startswith("supervise_"):
        return Supervisor(core.path).call(action.removeprefix("supervise_"), body, role=role)
    return dispatch(core, action, body, role=role)

def make_server(directory, port):
    profiles=tokens()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            # Do not log URL/body; CLI reports startup and server-side exceptions.
            pass

        def send(self,status,body,ctype):
            self.send_response(status)
            self.send_header("Content-Type",ctype)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Content-Security-Policy",
                "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            self.end_headers()
            self.wfile.write(body)

        def json(self, status, obj):
            self.send(status,json.dumps(obj,ensure_ascii=False,allow_nan=False).encode(),"application/json; charset=utf-8")

        def safe_host(self):
            host=self.headers.get("Host","")
            return host in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}

        def do_GET(self):
            if not self.safe_host():
                self.json(403,{"ok":False,"error":"仅允许本机主机名"})
                return
            path=urlsplit(self.path).path
            if path=="/health":
                self.json(200,{"ok":True,"auth_required":bool(profiles)})
                return
            # Rooted asset allowlist; no arbitrary filesystem paths.
            filename=FILES.get(path)
            if filename is None and re.fullmatch(r"/(?:assets/)?[A-Za-z0-9_-]+\.(?:svg|png|webp)",path):
                filename=path.lstrip("/")
            file=(ROOT/"web"/filename) if filename else None
            if not file or not file.is_file():
                self.json(404,{"ok":False,"error":"未找到页面"})
                return
            ctype=mimetypes.guess_type(file.name)[0] or "application/octet-stream"
            self.send(200,file.read_bytes(),ctype+("; charset=utf-8" if ctype.startswith("text/") else ""))

        def do_POST(self):
            if not self.safe_host() or self.headers.get("Sec-Fetch-Site")=="cross-site":
                self.json(403,{"ok":False,"error":"拒绝跨站写入"})
                return
            origin=self.headers.get("Origin")
            if origin and origin!="http://"+self.headers["Host"]:
                self.json(403,{"ok":False,"error":"请求来源不匹配"})
                return
            action=urlsplit(self.path).path.removeprefix("/api/")
            if not self.path.startswith("/api/") or not re.fullmatch(r"[a-z_]+",action):
                self.json(404,{"ok":False,"error":"未知地址"})
                return
            try:
                size=int(self.headers.get("Content-Length","0"))
                if self.headers.get_content_type()!="application/json" or not 0<size<=(MEDIA_BODY if action=="reward_finish" else MAX_BODY):
                    self.json(415,{"ok":False,"error":"请求须为 JSON 且未超过对应操作的大小限制"})
                    return
                body=json.loads(self.rfile.read(size),parse_constant=lambda x: (_ for _ in ()).throw(ValueError("非有限数字")))
                if not isinstance(body,dict):
                    raise ValueError("JSON 须为对象")
                profile="local"
                if profiles:
                    token=self.headers.get("Authorization","").removeprefix("Bearer ")
                    if action=="login" and not token:
                        token=body.get("token","")
                    profile=next((k for k,v in profiles.items() if isinstance(token,str) and token.isascii() and hmac.compare_digest(v,token)),None)
                    if not profile:
                        self.json(401,{"ok":False,"error":"请输入当前配置的个人访问令牌"})
                        return
                if action=="login":
                    result={"profile":profile}
                else:
                    result=dispatch_local(core_for(directory,profile),action,body)
                self.json(200,{"ok":True,"result":result})
            except DomainError as exc:
                self.json(exc.status,{"ok":False,"error":str(exc)})
            except (ValueError,TypeError,OverflowError):
                self.json(400,{"ok":False,"error":"请求参数或格式无效"})
            except Exception:
                # Do not echo exception details or user records to callers.
                self.json(500,{"ok":False,"error":"本地存储操作失败；未确认完成，请重读状态"})
    return ThreadingHTTPServer(("127.0.0.1",port),Handler)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-dir")
    p.add_argument("--role",choices=["owner","mentor","scheduler"],default="owner")
    p.add_argument("--profile",default=os.environ.get("GROW_PROFILE","local"))
    sub=p.add_subparsers(dest="command",required=True)
    s=sub.add_parser("serve");s.add_argument("--port",type=int,default=8765)
    c=sub.add_parser("call");c.add_argument("action");c.add_argument("arguments",nargs="?",default="{}")
    sub.add_parser("due",help="print due events; does not send or acknowledge them")
    args=p.parse_args()
    directory=data_dir(args.data_dir)
    os.umask(0o077)
    if args.command=="serve":
        s=make_server(directory,args.port)
        print(f"GrowTogether http://127.0.0.1:{s.server_port}",flush=True)
        s.serve_forever()
    else:
        from sys import stderr
        try:
            obj=dispatch_local(core_for(directory,args.profile),"reminders" if args.command=="due" else args.action,
                         {} if args.command=="due" else json.loads(args.arguments),role=args.role)
            print(json.dumps(obj,ensure_ascii=False,allow_nan=False))
        except (DomainError,ValueError) as e:
            print(str(e),file=stderr)
            return 2
    return 0

if __name__=="__main__":
    raise SystemExit(main())
