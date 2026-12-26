"""Bounded Windows SendInput adapter and connection-scoped control lease."""
import asyncio
import ctypes
import os
import time
from ctypes import wintypes as w

KEYS = {'Enter':13,'Tab':9,'Escape':27,'Backspace':8,'Delete':46,'Left':37,'Up':38,'Right':39,'Down':40,'Home':36,'End':35,'PageUp':33,'PageDown':34}
SHORTCUTS = {'Select all':[17,65],'Copy':[17,67],'Paste':[17,86],'Cut':[17,88],'Undo':[17,90],'Redo':[17,89],'Save':[17,83],'Find':[17,70],'Switch app':[18,9]}

class WindowsInput:
    available = os.name == 'nt'
    def __init__(self):
        self.held=False
        if not self.available: return
        ptr=ctypes.c_size_t
        class M(ctypes.Structure):
            _fields_=[('dx',w.LONG),('dy',w.LONG),('mouseData',w.DWORD),('dwFlags',w.DWORD),('time',w.DWORD),('dwExtraInfo',ptr)]
        class K(ctypes.Structure):
            _fields_=[('wVk',w.WORD),('wScan',w.WORD),('dwFlags',w.DWORD),('time',w.DWORD),('dwExtraInfo',ptr)]
        class U(ctypes.Union): _fields_=[('mi',M),('ki',K)]
        class I(ctypes.Structure): _anonymous_=('u',); _fields_=[('type',w.DWORD),('u',U)]
        self.M,self.K,self.U,self.I=M,K,U,I
        self.user=ctypes.WinDLL('user32',use_last_error=True)
        self.user.SendInput.argtypes=[w.UINT,ctypes.POINTER(I),ctypes.c_int]
        self.user.SendInput.restype=w.UINT
        self.user.GetKeyboardLayout.argtypes=[w.DWORD]
        self.user.GetKeyboardLayout.restype=w.HANDLE
        self.user.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)]
        self.user.GetWindowThreadProcessId.restype=w.DWORD
        self.user.GetForegroundWindow.restype=w.HWND
        self.user.VkKeyScanExW.argtypes=[w.WCHAR,w.HANDLE]
        self.user.VkKeyScanExW.restype=ctypes.c_short
    def send(self,items):
        arr=(self.I*len(items))(*items)
        if self.user.SendInput(len(items),arr,ctypes.sizeof(self.I))!=len(items):
            raise RuntimeError('Windows blocked input. Use a normal, unlocked desktop and a non-administrator target app.')
    def mouse(self,flags,dx=0,dy=0,data=0):
        self.send([self.I(type=0,u=self.U(mi=self.M(dx,dy,data & 0xffffffff,flags,0,0)))])
    def key(self,vk,up=False,scan=0):
        return self.I(type=1,u=self.U(ki=self.K(vk,scan,(2 if up else 0)|(4 if scan else 0),0,0)))
    def release(self):
        if self.held:
            try: self.mouse(4)
            finally: self.held=False
    def perform(self,a):
        op=a['op']
        if op=='move': self.mouse(1,a['dx'],a['dy'])
        elif op=='scroll': self.mouse(0x800,data=a['steps']*120)
        elif op=='drag':
            if a['down']!=self.held:
                # Track before sending so a failed send still attempts release.
                self.held=a['down']; self.mouse(2 if a['down'] else 4)
        elif op=='click':
            if self.held: raise ValueError('End drag before clicking')
            down,up=(2,4) if a['button']=='left' else (8,16)
            for _ in range(a['count']):
                try: self.mouse(down)
                finally: self.mouse(up)
        elif op=='key':
            vk=KEYS[a['key']]; self.send([self.key(vk),self.key(vk,True)])
        elif op=='shortcut':
            keys=SHORTCUTS[a['key']]
            try: self.send([self.key(k) for k in keys]+[self.key(k,True) for k in reversed(keys)])
            finally: self.send([self.key(k,True) for k in reversed(keys)])
        elif op=='text':
            for char in a['text']:
                if char in ('\n','\t'):
                    vk=13 if char=='\n' else 9
                    self.send([self.key(vk),self.key(vk,True)])
                    continue
                # Prefer real virtual keys for ASCII: some modern text controls
                # handle rapid VK_PACKET Unicode input poorly.
                tid=self.user.GetWindowThreadProcessId(self.user.GetForegroundWindow(),None)
                layout=self.user.GetKeyboardLayout(tid)
                mapped=self.user.VkKeyScanExW(char,layout) if ord(char)<128 else -1
                if mapped!=-1:
                    mods=[k for bit,k in ((1,16),(2,17),(4,18)) if (mapped>>8)&bit]
                    vk=mapped & 255
                    try: self.send([self.key(k) for k in mods]+[self.key(vk),self.key(vk,True)]+[self.key(k,True) for k in reversed(mods)])
                    finally:
                        if mods: self.send([self.key(k,True) for k in reversed(mods)])
                else:
                    data=char.encode('utf-16-le'); items=[]
                    for i in range(0,len(data),2):
                        scan=int.from_bytes(data[i:i+2],'little')
                        items.extend([self.key(0,scan=scan),self.key(0,True,scan)])
                    self.send(items)


def validate_action(a):
    if not isinstance(a,dict): raise ValueError('Action must be an object')
    op=a.get('op')
    fields={'move':{'op','dx','dy'},'scroll':{'op','steps'},'drag':{'op','down'},'click':{'op','button','count'},'key':{'op','key'},'shortcut':{'op','key'},'text':{'op','text'},'edit':{'op','backspaces','text'}}
    if op not in fields or set(a)!=fields[op]: raise ValueError('Unsupported action or fields')
    def integer(k,n):
        if type(a[k]) is not int or abs(a[k])>n: raise ValueError('Invalid '+k)
    if op=='move': integer('dx',200); integer('dy',200)
    elif op=='scroll': integer('steps',5)
    elif op=='drag' and type(a['down']) is not bool: raise ValueError('Invalid drag state')
    elif op=='click' and (a['button'] not in ('left','right') or type(a['count']) is not int or a['count'] not in (1,2)): raise ValueError('Invalid click')
    elif op in ('key','shortcut') and a['key'] not in (KEYS if op=='key' else SHORTCUTS): raise ValueError('Unsupported key')
    elif op=='text' and (not isinstance(a['text'],str) or not 1<=len(a['text'])<=500 or any(ord(c)<32 and c not in '\n\t' for c in a['text'])): raise ValueError('Invalid text')
    if op=='edit':
        integer('backspaces',128)
        if a['backspaces']<0 or not isinstance(a['text'],str) or len(a['text'])>128 or any(ord(c)<32 and c not in '\n\t' for c in a['text']): raise ValueError('Invalid live edit')
    return a

class Control:
    def __init__(self,backend=None,clock=time.monotonic):
        self.backend=backend or WindowsInput(); self.clock=clock
        self.owner=None; self.name=None; self.deadline=0; self.seq=0
        self.window=0; self.count=0
    def stop(self):
        try: self.backend.release()
        finally: self.owner=None; self.name=None; self.deadline=0
    def expire(self):
        if self.owner and self.clock()>=self.deadline: self.stop()
    def acquire(self,connection,name):
        self.expire()
        if not self.backend.available: raise ValueError('Desktop input requires Windows')
        if self.owner and self.owner!=connection: raise ValueError('Another connection has control')
        self.owner=connection; self.name=name; self.deadline=self.clock()+6; self.seq=0
    def heartbeat(self,connection):
        self.expire()
        if self.owner==connection: self.deadline=self.clock()+6
    def action(self,connection,seq,action):
        self.expire()
        if self.owner!=connection: raise ValueError('Take control first')
        if type(seq) is not int or seq!=self.seq+1: raise ValueError('Input sequence rejected; take control again')
        a=validate_action(action)
        now=self.clock()
        if now-self.window>=1: self.window=now; self.count=0
        self.count+=1
        if self.count>80: raise ValueError('Input rate exceeded')
        self.seq=seq
        self.backend.perform(a)

    async def action_async(self,connection,seq,action,authorize=lambda:None):
        if not isinstance(action,dict) or action.get('op') not in ('edit','text'):
            self.action(connection,seq,action); return
        # Validate and claim sequence without executing the transaction twice.
        self.expire()
        if self.owner!=connection: raise ValueError('Take control first')
        if type(seq) is not int or seq!=self.seq+1: raise ValueError('Input sequence rejected')
        a=validate_action(action)
        now=self.clock()
        if now-self.window>=1: self.window=now; self.count=0
        self.count+=1
        if self.count>80: raise ValueError('Input rate exceeded')
        self.seq=seq
        count=a.get('backspaces',0)
        for unit in ([{'op':'key','key':'Backspace'}]*count + [{'op':'text','text':c} for c in a['text']]):
            authorize()
            self.expire()
            if self.owner!=connection: raise ValueError('Typing stopped; control was released')
            self.backend.perform(unit)
            await asyncio.sleep(0.012)
