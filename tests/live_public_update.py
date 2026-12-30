"""Windows CI smoke test for a real, public GitHub release and its installer."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import updater

updater.VERSION = '0.0.0'
result = updater.release()
assert result['status'] == 'available'
download = updater.download(result)
try:
    print('Public installer downloaded and verified without credentials:', result['tag'], result['size'])
finally:
    download['path'].unlink()
    download['path'].parent.rmdir()
