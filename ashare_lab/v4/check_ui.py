"""Exercise the UI against a disposable SQLite file, never the real simulation ledger."""
from .serve import make
from .settings import *
import tempfile,threading,subprocess
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp, make(0,Path(tmp)/'paper.sqlite') as http:
        thread=threading.Thread(target=http.serve_forever,daemon=True)
        thread.start()
        try:
            subprocess.run(['node','v4/check-ui.cjs',f'http://127.0.0.1:{http.server_port}/','--temporary-db'],cwd=ROOT,check=True)
        finally:
            http.shutdown();thread.join()
