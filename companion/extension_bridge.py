"""Bounded ephemeral transfers for the explicitly installed Chrome extension."""
import base64
import mimetypes
import secrets
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

class ExtensionBridge:
    def __init__(self,files):self.files=files;self.requests={};self.lock=threading.RLock();self.authorized=lambda device:True
    def expire(self):
        for token,item in list(self.requests.items()):
            if item['expires']<time.monotonic():self.requests.pop(token,None)
    def create(self,url,accept='',source='phone'):
        if source not in ('phone','pc'):raise ValueError('Invalid attachment source')
        if not isinstance(url,str) or not isinstance(accept,str):raise ValueError("Invalid website request")
        parts=urlsplit(url)
        if parts.scheme not in ('https','http') or not parts.hostname or parts.username or parts.password or len(url)>2000:raise ValueError('Unsupported website URL')
        with self.lock:
            self.expire()
            if len(self.requests)>=8:raise ValueError('Too many pending attachments. Cancel an old request.')
            token=secrets.token_hex(24)
            # Origin only: do not leak page paths/query strings into the phone prompt.
            self.requests[token]={'url':parts.scheme+'://'+parts.netloc,'accept':accept[:300],'source':source,'expires':time.monotonic()+120,'file':None}
            return {'token':token}
    def get(self,token):
        self.expire();item=self.requests.get(token)
        if not item:raise ValueError('Attachment expired or cancelled. Choose From phone again.')
        if item.get("device") and not self.authorized(item["device"]):
            self.requests.pop(token,None);raise ValueError("Phone permission revoked")
        return item
    def pending(self):
        with self.lock:
            self.expire()
            return [{'token':t,'url':r['url'],'accept':r['accept'],'source':r.get('source','phone')} for t,r in self.requests.items() if r['file'] is None]
    def attach(self,token,folder,path,device=None):
        with self.lock:
            item=self.get(token)
            if item['file'] is not None:raise ValueError('Attachment already selected')
            p=self.files.path(folder,path)
            if not p.is_file() or not 0<p.stat().st_size<=20*1024*1024:raise ValueError('Choose a non-empty file up to 20 MiB')
            # Bounded snapshot avoids reading an arbitrary changing path during download.
            with p.open("rb") as source:data=source.read(20*1024*1024+1)
            if len(data)>20*1024*1024:raise ValueError('File grew past transfer limit')
            item['file']={'name':p.name,'data':data};item['device']=device
            return {'attached':True}
    def status(self,token):
        with self.lock:
            item=self.get(token);file=item['file']
            return {'ready':file is not None,**({'name':file['name'],'size':len(file['data']),'mime':mimetypes.guess_type(file['name'])[0] or 'application/octet-stream'} if file else {})}
    def chunk(self,token,offset):
        with self.lock:
            file=self.get(token)['file']
            if not file:raise ValueError('No file selected yet')
            if offset<0 or offset>len(file['data']):raise ValueError('Invalid chunk offset')
            return {'data':base64.b64encode(file['data'][offset:offset+32768]).decode()}
    def cancel(self,token):
        with self.lock:self.requests.pop(token,None)
        return {'cancelled':True}
