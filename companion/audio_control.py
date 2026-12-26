"""Selected Windows endpoint mute control. Does not stop a website recording."""
import os
import threading
from contextlib import contextmanager, nullcontext

class WindowsAudio:
    def __init__(self,provider=None):
        self.provider=provider;self.lock=threading.RLock()
    @contextmanager
    def devices(self):
        if os.name!='nt':raise ValueError('Live audio endpoint controls require Windows')
        try:
            import comtypes
            from pycaw.pycaw import AudioUtilities
        except ImportError:raise ValueError('Audio dependency missing. Stop the server, run Setup.ps1 and restart.')
        comtypes.CoInitialize()
        try:
            rows=[]
            for flow,kind in ((1,'microphone'),(0,'speaker')):
                for device in AudioUtilities.GetAllDevices(data_flow=flow,device_state=1):
                    try:rows.append({'id':device.id,'name':device.FriendlyName or 'Unnamed audio device','kind':kind,'endpoint':device.EndpointVolume})
                    except Exception:continue
            yield rows
        except ValueError:raise
        except Exception:raise ValueError('Windows audio devices could not be read. Check the bridge connection and refresh.')
        finally:comtypes.CoUninitialize()
    def run(self,tool,a):
        with self.lock:
            context=nullcontext(self.provider()) if self.provider else self.devices()
            with context as rows:
                if tool=='audio.list':
                    result=[]
                    for row in rows:
                        try:result.append({k:row[k] for k in ('id','name','kind')}|{'muted':bool(row['endpoint'].GetMute())})
                        except Exception:continue
                    return {'devices':result,'note':'Windows endpoints refreshed. Select the exact device used by your app.'}
                row=next((r for r in rows if r['id']==a['device']),None)
                if not row:raise ValueError('Audio device disconnected or changed. Refresh and select it again.')
                try:
                    row['endpoint'].SetMute(bool(a['muted']),None)
                    actual=bool(row['endpoint'].GetMute())
                except Exception:raise ValueError('Windows refused the audio mute change. The website recording was not stopped.')
                if actual!=a['muted']:raise ValueError('Audio mute state did not change as requested')
                return {'verified':True,'device':row['id'],'muted':actual,'note':('Muted' if actual else 'Unmuted')+' selected Windows '+row['kind']+'. This does not stop or submit a website recording.'}
