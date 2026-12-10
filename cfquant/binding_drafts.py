"""Unapplied binding forms, encrypted for the local Windows user."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import threading
import time
import uuid

from . import qmt_credentials

_LOCK = threading.RLock()
_MAX_BYTES = 131072


class BindingDraftStore:
    def __init__(self, config_path):
        self.directory = Path(config_path).parent / 'binding_drafts'

    def _path(self, draft_id):
        if not re.fullmatch(r'[a-f0-9]{32}', str(draft_id or '')):
            raise ValueError('草稿标识无效')
        return self.directory / (draft_id + '.json')

    @staticmethod
    def _entropy(draft_id):
        return hashlib.sha256(('cfquant-binding-draft:' + draft_id).encode('ascii')).digest()

    def save(self, draft_id, draft):
        target = self._path(draft_id)
        if not isinstance(draft, dict) or draft.get('schema') != 1 or not isinstance(draft.get('fields'), dict):
            raise ValueError('草稿格式无效')
        raw = json.dumps(draft, ensure_ascii=False).encode('utf-8')
        if len(raw) > _MAX_BYTES:
            raise ValueError('草稿内容过大')
        encrypted = qmt_credentials._protect(raw, self._entropy(draft_id))
        saved_at = time.time()
        payload = {'saved_at': saved_at, 'secret': base64.b64encode(encrypted).decode('ascii')}
        with _LOCK:
            self.directory.mkdir(parents=True, exist_ok=True)
            temporary = target.with_suffix('.' + uuid.uuid4().hex + '.tmp')
            try:
                temporary.write_text(json.dumps(payload), encoding='utf-8')
                os.replace(str(temporary), str(target))
            finally:
                if temporary.exists():
                    temporary.unlink()
        return {'draft_id': draft_id, 'saved_at': saved_at}

    def load(self, draft_id):
        target = self._path(draft_id)
        with _LOCK:
            if not target.is_file():
                return {'draft_id': draft_id, 'draft': None}
            payload = json.loads(target.read_text(encoding='utf-8'))
        try:
            raw = qmt_credentials._unprotect(base64.b64decode(payload['secret']), self._entropy(draft_id))
            draft = json.loads(raw.decode('utf-8'))
        except Exception:
            raise ValueError('无法读取草稿，请使用暂存时的 Windows 用户运行服务') from None
        return {'draft_id': draft_id, 'saved_at': payload['saved_at'], 'draft': draft}

    def delete(self, draft_id):
        target = self._path(draft_id)
        with _LOCK:
            if target.exists():
                target.unlink()
        return {'deleted': True, 'draft_id': draft_id}
