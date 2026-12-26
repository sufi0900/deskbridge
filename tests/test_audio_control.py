import pytest
from companion.audio_control import WindowsAudio

class Endpoint:
    muted=False
    def GetMute(self):return self.muted
    def SetMute(self,value,_):self.muted=value

def test_selected_endpoint_and_verified_mute():
    virtual,physical=Endpoint(),Endpoint()
    rows=[{'id':'virtual','name':'Virtual Mic for AudioRelay','kind':'microphone','endpoint':virtual},{'id':'physical','name':'Headset','kind':'microphone','endpoint':physical}]
    audio=WindowsAudio(lambda:rows)
    assert len(audio.run('audio.list',{})['devices'])==2
    assert audio.run('audio.mute',{'device':'virtual','muted':True})['verified']
    assert virtual.muted and not physical.muted
    audio.run('audio.mute',{'device':'virtual','muted':False});assert not virtual.muted
    with pytest.raises(ValueError,match='disconnected'):audio.run('audio.mute',{'device':'gone','muted':True})

def test_mute_failure_is_not_claimed_as_success():
    class Refuses(Endpoint):
        def SetMute(self,*a):pass
    audio=WindowsAudio(lambda:[{'id':'virtual','name':'Mic','kind':'microphone','endpoint':Refuses()}])
    with pytest.raises(ValueError,match='did not change'):audio.run('audio.mute',{'device':'virtual','muted':True})
