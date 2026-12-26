import sys
import pytest
from companion import voice_codec


def test_missing_encoder_provides_setup_and_restart_instructions(monkeypatch):
    monkeypatch.setitem(sys.modules,'imageio_ffmpeg',None)
    with pytest.raises(RuntimeError,match=r'Setup.ps1.*restart'):
        voice_codec.executable.__wrapped__()
