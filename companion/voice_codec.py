"""Bounded, local-only Opus encoding. No website or capture-device access."""
from functools import lru_cache
from pathlib import Path
import os
import re
import subprocess

@lru_cache(maxsize=1)
def executable():
    try:
        import imageio_ffmpeg
    except ImportError as exc:
        raise RuntimeError('Voice copy encoder is missing. Stop the running PC Assistant task, run Setup.ps1, then restart the companion.') from exc
    path=imageio_ffmpeg.get_ffmpeg_exe()
    result=subprocess.run([path,'-hide_banner','-encoders'],capture_output=True,timeout=10,
                          creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    if result.returncode or b'libopus' not in result.stdout:
        raise RuntimeError('The audio encoder is unavailable. Run Setup.ps1 again.')
    return path

def run(arguments,timeout=30):
    result=subprocess.run([executable(),'-hide_banner','-nostdin','-v','error',*arguments],
                          capture_output=True,timeout=timeout,
                          creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    if result.returncode:
        raise RuntimeError('Audio processing failed. Your committed segments remain recoverable.')
    return result.stdout

class OpusSegment:
    def __init__(self,path,rate,channels):
        self.path=Path(path)
        self.error_log=self.path.with_suffix('.encoder-log')
        self.log=self.error_log.open('wb')
        try:
            self.process=subprocess.Popen([executable(),'-hide_banner','-nostdin','-v','error',
                '-f','s16le','-ar',str(rate),'-ac',str(channels),'-i','pipe:0',
                '-ac','1','-ar','48000','-c:a','libopus','-b:a','24000','-application','voip',
                '-vbr','on','-page_duration','200000','-f','ogg','-y',str(self.path)],
                stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=self.log,bufsize=0,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        except Exception:
            self.log.close()
            raise
    def write(self,data):
        view=memoryview(data)
        while view:
            n=self.process.stdin.write(view)
            if not n:raise RuntimeError('Audio encoder stopped accepting samples')
            view=view[n:]
    def finish(self):
        try:
            self.process.stdin.close()
            if self.process.wait(timeout=10):raise RuntimeError('Audio encoder could not finish the segment')
            if not self.path.is_file() or self.path.stat().st_size<64:raise RuntimeError('Encoded segment is empty')
        finally:
            if self.process.poll() is None:self.process.kill();self.process.wait(timeout=5)
            self.log.close()
            self.error_log.unlink(missing_ok=True)
    def abort(self):
        if self.process.poll() is None:self.process.kill()
        try:self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:pass
        self.log.close()


def assemble(folder,segments,destination):
    """Stream-copy committed segments; memory does not scale with recording duration."""
    folder=Path(folder);destination=Path(destination)
    if not segments:raise ValueError('This copy has no committed audio yet')
    listing=folder/'concat.txt'
    lines=[]
    for segment in segments:
        name=segment['name']
        if not re.fullmatch(r'seg-\d{6}\.ogg',name):
            raise ValueError('Invalid audio segment')
        p=folder/name
        if p.is_symlink() or not p.is_file():raise ValueError('Audio segment is unavailable')
        lines.append("file '"+name+"'")
    listing.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    temp=destination.with_suffix('.ogg.tmp')
    run(['-f','concat','-safe','1','-i',str(listing),'-c:a','copy','-f','ogg','-y',str(temp)])
    if temp.stat().st_size<64:raise RuntimeError('Audio export is empty')
    os.replace(temp,destination)
    listing.unlink(missing_ok=True)
    return destination


def recover_part(path):
    """Recover complete Ogg pages from an interrupted segment, where decodable."""
    path=Path(path);destination=path.with_suffix('.ogg');temp=path.with_suffix('.recovery.tmp')
    output=run(['-progress','pipe:1','-i',str(path),'-c:a','copy','-f','ogg','-y',str(temp)],timeout=10)
    duration=0.
    for line in output.decode('utf-8',errors='replace').splitlines():
        if line.startswith('out_time_us='):
            try:duration=max(duration,int(line.split('=',1)[1])/1_000_000)
            except ValueError:pass
    if temp.stat().st_size<64 or duration<=0:
        temp.unlink(missing_ok=True)
        raise ValueError('The interrupted segment has no recoverable audio pages')
    os.replace(temp,destination)
    path.unlink(missing_ok=True)
    return {'name':destination.name,'seconds':duration}


def duration(path):
    output=run(['-progress','pipe:1','-i',str(path),'-f','null','-'],timeout=15)
    values=[]
    for line in output.decode('utf-8',errors='replace').splitlines():
        if line.startswith('out_time_us='):
            try:values.append(int(line.split('=',1)[1])/1_000_000)
            except ValueError:pass
    return max(values,default=0.)
