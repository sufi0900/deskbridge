import argparse,json,os,urllib.request
from pathlib import Path
p=argparse.ArgumentParser(description='Owner pairing commands — run on the PC')
p.add_argument('command',choices=['code','pending','approve','devices','revoke','stop','grant','tools-on','tools-off'])
p.add_argument('id',nargs='?')
a=p.parse_args()
root=Path(os.getenv('PC_ASSISTANT_DATA',str(Path.home()/'PC-Assistant-Data')))
key=(root/'owner.key').read_text().strip()
path={'code':'code','pending':'requests','approve':'approve','devices':'devices','revoke':'revoke','stop':'stop','grant':'grant','tools-on':'tools-on','tools-off':'tools-off'}[a.command]
body=None
if a.command in ('approve','revoke','tools-on','tools-off'):
    if not a.id: p.error('request/device ID or device name required')
    from urllib.parse import quote
    path+='/'+quote(a.id,safe='')
if a.command=='grant':
    if not a.id:p.error('folder path required')
    body=json.dumps({'path':a.id}).encode()
req=urllib.request.Request('http://127.0.0.1:8765/owner/'+path,data=body,headers={'X-Owner-Key':key,'Content-Type':'application/json'},method='GET' if a.command in ('pending','devices') else 'POST')
try:
    with urllib.request.urlopen(req,timeout=5) as r: print(json.dumps(json.load(r),indent=2))
except Exception as e: print('Owner command failed:',e); raise SystemExit(1)
