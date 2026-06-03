from __future__ import annotations

import os
import re
import socket
import threading
import xmlrpc.client
from pathlib import Path
from xmlrpc.server import SimpleXMLRPCServer

from .database import StudyDatabase


class P2PShareServer:
    def __init__(self, db: StudyDatabase, notes_root: Path):
        self.db = db
        self.notes_root = notes_root

    def get_friend_list(self):
        return [{"id": r[0], "content": r[1], "tag": r[2], "reflection": r[3]} for r in self.db.get_all_knowledge()]

    def download_item(self, k_id):
        cur = self.db.conn.cursor()
        cur.execute("SELECT content, reflection, tag FROM knowledge WHERE id=?", (k_id,))
        row = cur.fetchone()
        if not row:
            return None
        safe_c = re.sub(r'[\\/:*?"<>|]', "_", row[0])
        path = self.notes_root / f"{k_id}_{safe_c}"
        files_data = {}
        if path.exists():
            for file_path in path.iterdir():
                if file_path.is_file():
                    files_data[file_path.name] = xmlrpc.client.Binary(file_path.read_bytes())
        return {"content": row[0], "reflection": f"[来自好友] {row[1]}", "tag": row[2], "files": files_data}


class P2PService:
    def __init__(self, db: StudyDatabase, notes_root: Path, port: int = 8888):
        self.db = db
        self.notes_root = notes_root
        self.port = port
        self.server: SimpleXMLRPCServer | None = None
        self.thread: threading.Thread | None = None

    def tailscale_ip(self) -> str:
        try:
            for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
                if ip.startswith("100."):
                    return ip
        except Exception:
            pass
        return "请开启Tailscale"

    def start(self) -> None:
        if self.thread and self.thread.is_alive():
            return

        def run() -> None:
            self.server = SimpleXMLRPCServer(("0.0.0.0", self.port), allow_none=True, logRequests=False)
            self.server.register_instance(P2PShareServer(self.db, self.notes_root))
            self.server.serve_forever()

        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()

    def connect(self, ip: str):
        proxy = xmlrpc.client.ServerProxy(f"http://{ip}:{self.port}", allow_none=True)
        return proxy.get_friend_list()

    def download(self, ip: str, remote_id: int):
        proxy = xmlrpc.client.ServerProxy(f"http://{ip}:{self.port}", allow_none=True)
        return proxy.download_item(remote_id)
