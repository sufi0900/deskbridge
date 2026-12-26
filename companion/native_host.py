"""Chrome native messaging host: narrow loopback bridge, never arbitrary commands."""
import json
import os
from pathlib import Path
import struct
import sys
import urllib.request
from .install_extension import extension_ids

DEFAULT_DATA=Path(os.getenv('LOCALAPPDATA',str(Path.home())))/'PC-Assistant-Data'
ROOT=Path(os.getenv('PC_ASSISTANT_DATA',str(DEFAULT_DATA)))
def main():
    if os.name=='nt':
        import msvcrt
        msvcrt.setmode(sys.stdin.fileno(),os.O_BINARY);msvcrt.setmode(sys.stdout.fileno(),os.O_BINARY)
    config=json.loads((ROOT/'chrome-extension.json').read_text())
    allowed={'chrome-extension://'+identity+'/' for identity in extension_ids(config)}
    if len(sys.argv)<2 or sys.argv[1] not in allowed:return
    key=(ROOT/'extension.key').read_text().strip()
    while True:
        header=sys.stdin.buffer.read(4)
        if not header:return
        size=struct.unpack('=I',header)[0]
        if size>4096:return
        body=sys.stdin.buffer.read(size)
        if len(body)!=size:return
        try:
            message=json.loads(body)
            if message.get('op') not in ('create','status','chunk','cancel','context','activate'):raise ValueError('Unsupported operation')
            req=urllib.request.Request('http://127.0.0.1:8765/extension/message',data=json.dumps(message).encode(),headers={'Content-Type':'application/json','X-Extension-Key':key},method='POST')
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=10) as response:result=json.load(response)
        except Exception as e:result={'error':'Extension request failed. Check the PC server, request expiry and extension installation.'}
        output=json.dumps(result).encode()
        sys.stdout.buffer.write(struct.pack('=I',len(output))+output);sys.stdout.buffer.flush()
if __name__=='__main__':main()
