import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (os.path.join(ROOT, 'templates'), os.path.join(ROOT, 'web')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
