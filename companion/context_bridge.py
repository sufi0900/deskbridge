"""Foreground-bound website snapshots and non-replayed commands (bridge protocol 2)."""
import secrets
import hashlib
import time
import threading
import math
from urllib.parse import urlsplit

class ContextBridge:
    def __init__(self, authorized):
        self.authorized = authorized
        self.items = {}
        self.lock = threading.RLock()
        self.listeners = set()
        self.revision = 0
        self.boot_id = secrets.token_hex(16)
        self.active = None
        self.sessions = {}

    def subscribe(self, callback):
        with self.lock:
            self.listeners.add(callback)
        def remove():
            with self.lock:
                self.listeners.discard(callback)
        return remove

    def changed(self):
        self.revision += 1
        for callback in tuple(self.listeners):
            callback()

    def cancel_action(self, item, message):
        if item.get('queue'):
            q = item['queue']
            item['result'] = {'id': q['id'], 'kind': q['kind'], 'clicked': False,
                              'outcome': 'unknown' if q['dispatched'] else 'cancelled', 'message': message}
            item['queue'] = None

    def expire(self):
        now = time.monotonic()
        changed = False
        for key, item in list(self.items.items()):
            q = item.get('queue')
            if q and (now - q['at'] > (20 if q['kind'] in ('finish_send','dictation_finish') else 5) or not self.authorized(q['device'])):
                self.cancel_action(item, 'Action expired or permission withdrawn. Check the PC before retrying.')
                changed = True
            if now - item['at'] > 8:
                self.items.pop(key)
                changed = True
        if self.active and now - self.active['at'] > 8 and self.active['status'] != 'disconnected':
            self.active['status'] = 'disconnected'
            for item in self.items.values():
                self.cancel_action(item, 'Browser bridge disconnected. Check the PC before retrying.')
            changed = True
        if changed:
            self.changed()

    def activate(self, session, epoch, tab, status):
        if not isinstance(session, str) or not 1 <= len(session) <= 80:
            raise ValueError('Invalid browser session')
        if type(epoch) is not int or epoch < 1 or epoch > 2**53 - 1:
            raise ValueError('Invalid activation epoch')
        if tab is not None and (type(tab) is not int or tab < 0):
            raise ValueError('Invalid browser tab')
        if status not in ('enabled', 'disabled', 'unfocused') or (status == 'enabled' and tab is None):
            raise ValueError('Invalid browser status')
        with self.lock:
            self.expire()
            previous = self.sessions.get(session)
            if previous:
                if epoch < previous['epoch']:
                    return {'accepted': False, 'protocol': 2, 'boot': self.boot_id}
                if epoch == previous['epoch'] and (tab, status) != (previous['tab'], previous['status']):
                    raise ValueError('Activation epoch reused for another target')
            elif len(self.sessions) >= 128:
                raise ValueError('Too many browser sessions. Restart the companion.')
            self.sessions[session] = {'epoch': epoch, 'tab': tab, 'status': status}
            old = self.active
            # An inactive profile reports focus loss without claiming the shared desktop.
            if status == 'unfocused' and old and old['session'] != session:
                return {'accepted': True, 'selected': False, 'protocol': 2, 'boot': self.boot_id}
            if old and old['session'] == session and epoch == old['epoch']:
                if old['status'] == 'disconnected':
                    return {'accepted': False, 'protocol': 2, 'boot': self.boot_id}
                old['at'] = time.monotonic()
                return {'accepted': True, 'selected': status == 'enabled', 'protocol': 2, 'boot': self.boot_id}
            for item in self.items.values():
                item['focus'] = '0'
                self.cancel_action(item, 'Browser target changed. Check the PC before retrying.')
            self.active = {'session': session, 'epoch': epoch, 'tab': tab, 'base_status': status,
                           'status': 'awaiting_input' if status == 'enabled' else status,
                           'key': None, 'at': time.monotonic()}
            self.changed()
            return {'accepted': True, 'selected': status == 'enabled', 'protocol': 2, 'boot': self.boot_id}

    def eligible(self, item):
        a = self.active
        return bool(a and a['status'] != 'disconnected' and a['base_status'] == 'enabled'
                    and item['session'] == a['session'] and item['epoch'] == a['epoch']
                    and item['tab'] == a['tab'] and a['key'] == item['key'] and item['focus'] != '0')

    def sync(self, key, url, controls, ack=None, focus='0', *, session, epoch, tab, status='ready', observation=None):
        if not isinstance(key, str) or not 1 <= len(key) <= 120 or not isinstance(url, str):
            raise ValueError('Invalid context')
        parts = urlsplit(url)
        if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password:
            raise ValueError('Invalid origin')
        if not isinstance(controls, list) or len(controls) > 12:
            raise ValueError('Invalid controls')
        if not isinstance(focus, str) or len(focus) > 80:
            raise ValueError('Invalid focus')
        if not isinstance(session,str) or type(epoch) is not int or type(tab) is not int:
            raise ValueError('Invalid context identity')
        if status not in ('discovering', 'ready', 'unsupported', 'awaiting_input'):
            raise ValueError('Invalid discovery status')
        if observation is not None:
            if not isinstance(observation,dict) or not {'adapter','voice','mode','menu_open','menu_label'}<=set(observation) or set(observation)-{'adapter','voice','mode','menu_open','menu_label','level','stream_state'}:
                raise ValueError('Invalid website observation')
            if observation['adapter'] not in ('generic','chatgpt','gemini','whatsapp') or observation['voice'] not in ('unknown','idle','recording','paused','call_active','transcript_ready') or observation['mode'] not in ('none','dictation','voice_call','speech_input','voice_note') or type(observation['menu_open']) is not bool or not isinstance(observation['menu_label'],str) or len(observation['menu_label'])>120:
                raise ValueError('Invalid website observation')
            if 'level' in observation and (type(observation['level']) not in (int,float) or not math.isfinite(observation['level']) or not 0<=observation['level']<=1):raise ValueError('Invalid microphone level')
            if observation.get('stream_state','none') not in ('none','active','muted','ambiguous'):raise ValueError('Invalid microphone state')
        clean = []
        for c in controls:
            if not isinstance(c, dict) or set(c) != {'id', 'label', 'kind'} or not all(isinstance(v, str) for v in c.values()) or not 1 <= len(c['id']) <= 80 or not 1 <= len(c['label']) <= 120 or c['kind'] not in ('microphone', 'pause', 'resume', 'stop', 'cancel', 'attachment', 'send', 'dictation', 'dictation_finish', 'dictation_cancel', 'voice_call', 'voice_end', 'voice_mute', 'voice_unmute', 'speech_input', 'speech_stop', 'voice_note', 'voice_note_pause', 'voice_note_resume', 'voice_note_stop', 'voice_note_cancel', 'voice_note_send', 'message_send', 'finish_send', 'menu_up', 'menu_down', 'menu_enter', 'menu_escape','stream_pause','stream_resume'):
                raise ValueError('Invalid control')
            if any(x['id'] == c['id'] for x in clean):
                raise ValueError('Duplicate control')
            clean.append(c.copy())
        with self.lock:
            self.expire()
            a = self.active
            if not a or (session, epoch, tab) != (a['session'], a['epoch'], a['tab']) or a['base_status'] != 'enabled' or a['status'] == 'disconnected':
                return {'action': None, 'accepted': False, 'protocol': 2, 'boot': self.boot_id}
            route=hashlib.sha256((self.boot_id+':'+session+':'+key+':'+url).encode()).hexdigest()[:32]
            storage_key = session + ':' + key
            item = self.items.get(storage_key)
            if item is not None and item['id']!=route:
                self.cancel_action(item, 'Website route changed. Check the PC before retrying.')
                item=None
            if item is None:
                if len(self.items) >= 16:
                    raise ValueError('Too many website contexts')
                item = {'key': key, 'id': route, 'queue': None, 'result': None}
                self.items[storage_key] = item
            origin = parts.scheme + '://' + parts.netloc
            updated_status = status if focus != '0' else 'awaiting_input'
            before = (a['key'], a['status'], item.get('origin'), item.get('controls'), item.get('focus'), item.get('epoch'), item.get('observation'))
            if a['key'] != key:
                for other in self.items.values():
                    if other is not item:
                        other['focus'] = '0'
                        self.cancel_action(other, 'Browser document changed. Check the PC before retrying.')
            # Reject acknowledgements when their original input/activation changed.
            q = item['queue']
            if q and (q['epoch'] != epoch or q['focus'] != focus or item.get('origin') != origin):
                self.cancel_action(item, 'Website input changed. Check the PC before retrying.')
            q = item['queue']
            if isinstance(ack, dict) and q and ack.get('id') == q['id']:
                item['result'] = {'id': q['id'], 'kind': q['kind'], 'clicked': ack.get('clicked') is True,
                                  'outcome': ack.get('outcome') if ack.get('outcome') in ('observed','unknown','failed','attempted') else ('attempted' if ack.get('clicked') is True else 'failed'),
                                  'message': str(ack.get('message', 'Action attempted'))[:200]}
                item['queue'] = None
            # Nearby DOM changes only cancel commands whose exact target vanished.
            q = item['queue']
            if q and not q['dispatched'] and not any(c['id'] == q['control'] for c in clean):
                self.cancel_action(item, 'Website control changed. Check the PC before retrying.')
            item.update(origin=origin, controls=clean, focus=focus, epoch=epoch, session=session, tab=tab, observation=observation, at=time.monotonic())
            a.update(key=key, status=updated_status, at=time.monotonic())
            after = (key, updated_status, origin, clean, focus, epoch, observation)
            if before != after or ack is not None:
                self.changed()
            q = item['queue']
            if q and not q['dispatched'] and self.eligible(item):
                q['dispatched'] = True
                return {'action': {'id': q['id'], 'control': q['control'], 'source': q['source'],
                                   'epoch': epoch, 'focus': focus}, 'accepted': True, 'protocol': 2, 'boot': self.boot_id}
            return {'action': None, 'accepted': True, 'protocol': 2, 'boot': self.boot_id}

    def snapshot(self):
        with self.lock:
            self.expire()
            a = self.active
            items = [{'id': i['id'], 'origin': i['origin'], 'focus': i['focus'],
                      'active': self.eligible(i), 'epoch': i['epoch'],
                      'controls': i['controls'] if self.eligible(i) else [],
                      'observation': i.get('observation') if self.eligible(i) else None, 'pending': i['queue'] is not None, 'result': i['result']} for i in self.items.values()]
            selected = next((i['id'] for i in items if i['active']), None)
            return {'website_contexts': items, 'website_context_state': {
                'protocol': 2, 'revision': self.revision, 'status': a['status'] if a else 'disconnected',
                'epoch': a['epoch'] if a else 0, 'active_context': selected}}

    def state(self):
        return self.snapshot()['website_contexts']

    def press(self, context, control, device, source=None, *, focus, epoch):
        with self.lock:
            self.expire()
            item = next((v for v in self.items.values() if v['id'] == context), None)
            if not item or not self.eligible(item) or item['focus'] != focus or item['epoch'] != epoch:
                raise ValueError('Website target changed. Click the PC input again.')
            if self.active['status'] not in ('ready', 'unsupported'):
                raise ValueError('Website controls are still loading')
            chosen = next((c for c in item['controls'] if c['id'] == control), None)
            if not chosen:
                raise ValueError('Website control changed. Refresh and select again.')
            if source is not None and (source not in ('phone', 'pc') or chosen['kind'] != 'attachment'):
                raise ValueError('Invalid attachment source')
            if item['queue']:
                raise ValueError('An action is pending; wait for its result')
            if not self.authorized(device):
                raise ValueError('Device permission revoked')
            item['queue'] = {'id': secrets.token_hex(16), 'control': control, 'kind': chosen['kind'],
                             'device': device, 'source': source, 'at': time.monotonic(),
                             'epoch': epoch, 'focus': focus, 'dispatched': False}
            item['result'] = None
            self.changed()
            return {'queued': True, 'action_id': item['queue']['id']}

    def validate_target(self,context,focus,epoch):
        with self.lock:
            self.expire()
            item=next((i for i in self.items.values() if i['id']==context),None)
            if not item or not self.eligible(item) or item['focus']!=focus or item['epoch']!=epoch:
                raise ValueError('Website target changed. Select the PC input again.')

    def audio_binding(self,context,focus,epoch):
        with self.lock:
            self.validate_target(context,focus,epoch)
            item=next(i for i in self.items.values() if i['id']==context)
            return {'session':item['session'],'context':item['key']}
